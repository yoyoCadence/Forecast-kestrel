CREATE FUNCTION kestrel_agent.followup_queue(
    at_time timestamptz DEFAULT statement_timestamp(), max_events integer DEFAULT 50
) RETURNS TABLE (
    event_slug text,
    question text,
    event_deadline timestamptz,
    action text,
    resolution_sources jsonb,
    reviewed_id uuid,
    reviewed_cutoff timestamptz,
    pending_blind_id uuid,
    newest_evidence_at timestamptz
)
LANGUAGE plpgsql STABLE SET search_path = pg_catalog, public AS $$
BEGIN
    PERFORM kestrel_agent.require(isfinite(at_time) AND at_time <= statement_timestamp(),
        'Queue time must be finite and no later than the statement time');
    PERFORM kestrel_agent.require(max_events BETWEEN 1 AND 200,
        'Queue limit must be between 1 and 200');

    RETURN QUERY
    WITH candidates AS (
        SELECT e.slug, e.payload->>'question' AS question,
            kestrel_agent.aware(e.payload->>'deadline') AS deadline,
            e.payload->'resolution_sources' AS sources,
            review.id AS reviewed_id, review.cutoff AS reviewed_cutoff,
            pending.id AS pending_id, evidence.latest AS evidence_at
        FROM public.events e
        LEFT JOIN LATERAL (
            SELECT f.id, kestrel_agent.aware(f.payload->>'as_of') AS cutoff
            FROM public.forecasts f
            WHERE f.event_slug = e.slug AND f.recorded_at <= at_time
                AND f.payload->>'mode' = 'live' AND f.payload->>'stage' = 'reviewed'
            ORDER BY cutoff DESC, f.version DESC LIMIT 1
        ) review ON true
        LEFT JOIN LATERAL (
            SELECT b.id FROM public.forecasts b
            WHERE b.event_slug = e.slug AND b.recorded_at <= at_time
                AND b.payload->>'mode' = 'live' AND b.payload->>'stage' = 'blind'
                AND NOT EXISTS (
                    SELECT 1 FROM public.forecasts r
                    WHERE r.event_slug = e.slug AND r.recorded_at <= at_time
                        AND r.payload->>'mode' = 'live' AND r.payload->>'stage' = 'reviewed'
                        AND r.payload->>'parent_id' = b.id::text
                )
            ORDER BY b.version DESC LIMIT 1
        ) pending ON true
        LEFT JOIN LATERAL (
            SELECT max(v.recorded_at) AS latest FROM public.evidence v
            WHERE v.event_slug = e.slug AND v.recorded_at <= at_time
                AND kestrel_agent.aware(v.payload->>'available_at') <= at_time
        ) evidence ON true
        WHERE e.created_at <= at_time
            AND NOT EXISTS (
                SELECT 1 FROM public.resolutions r
                WHERE r.event_slug = e.slug AND r.recorded_at <= at_time
            )
    ), prioritized AS (
        SELECT c.*, CASE
            WHEN c.deadline <= at_time THEN 1
            WHEN c.pending_id IS NOT NULL THEN 2
            WHEN c.reviewed_id IS NULL THEN 3
            WHEN c.evidence_at > c.reviewed_cutoff THEN 4
            ELSE 5
        END AS priority
        FROM candidates c
    )
    SELECT p.slug, p.question, p.deadline,
        (ARRAY['settlement_due', 'review_pending', 'unforecasted', 'new_evidence', 'watch'])[p.priority],
        p.sources, p.reviewed_id, p.reviewed_cutoff, p.pending_id, p.evidence_at
    FROM prioritized p
    ORDER BY p.priority, p.deadline, p.slug
    LIMIT max_events;
END;
$$;

REVOKE ALL ON FUNCTION kestrel_agent.followup_queue(timestamptz, integer) FROM PUBLIC;
