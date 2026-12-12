CREATE TABLE kestrel_agent.followup_runs (
    id uuid PRIMARY KEY,
    lane text NOT NULL,
    planned text[] NOT NULL,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE kestrel_agent.followup_checks (
    run_id uuid NOT NULL REFERENCES kestrel_agent.followup_runs(id),
    event_slug text NOT NULL REFERENCES public.events(slug),
    payload jsonb NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (run_id, event_slug)
);

CREATE TABLE kestrel_agent.followup_finishes (
    run_id uuid PRIMARY KEY REFERENCES kestrel_agent.followup_runs(id),
    finished_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TRIGGER followup_runs_append_only BEFORE UPDATE OR DELETE ON kestrel_agent.followup_runs
    FOR EACH ROW EXECUTE FUNCTION kestrel_agent.reject_mutation();
CREATE TRIGGER followup_checks_append_only BEFORE UPDATE OR DELETE ON kestrel_agent.followup_checks
    FOR EACH ROW EXECUTE FUNCTION kestrel_agent.reject_mutation();
CREATE TRIGGER followup_finishes_append_only BEFORE UPDATE OR DELETE ON kestrel_agent.followup_finishes
    FOR EACH ROW EXECUTE FUNCTION kestrel_agent.reject_mutation();

CREATE FUNCTION kestrel_agent.start_followup(run uuid, lane_name text, planned_events text[])
RETURNS jsonb LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE item kestrel_agent.followup_runs%ROWTYPE;
BEGIN
    PERFORM kestrel_agent.require(kestrel_agent.valid_slug(lane_name)
        AND cardinality(planned_events) <= 200
        AND cardinality(planned_events) = (SELECT count(DISTINCT slug) FROM unnest(planned_events) AS p(slug))
        AND NOT EXISTS (
            SELECT 1 FROM unnest(planned_events) AS p(slug)
            WHERE NOT EXISTS (SELECT 1 FROM public.events e WHERE e.slug = p.slug)
        ), 'Invalid follow-up plan');
    INSERT INTO kestrel_agent.followup_runs(id, lane, planned)
        VALUES (run, lane_name, planned_events) ON CONFLICT DO NOTHING RETURNING * INTO item;
    IF NOT FOUND THEN
        SELECT * INTO item FROM kestrel_agent.followup_runs WHERE id = run;
        PERFORM kestrel_agent.require(item.lane = lane_name AND item.planned = planned_events,
            'Run already has a different plan');
    END IF;
    RETURN to_jsonb(item);
END;
$$;

CREATE FUNCTION kestrel_agent.record_followup(run uuid, s text, p jsonb)
RETURNS jsonb LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE started kestrel_agent.followup_runs%ROWTYPE; item kestrel_agent.followup_checks%ROWTYPE;
BEGIN
    SELECT * INTO started FROM kestrel_agent.followup_runs WHERE id = run FOR UPDATE;
    PERFORM kestrel_agent.require(FOUND AND s = ANY(started.planned), 'Event is outside the run plan');
    PERFORM kestrel_agent.require(jsonb_typeof(p) = 'object'
        AND p - ARRAY['status','sources','note'] = '{}'::jsonb
        AND p->>'status' IN ('no_change','evidence_found','settled','requires_review',
                             'source_unavailable','skipped')
        AND kestrel_agent.valid_text(p->>'note', 2000)
        AND jsonb_typeof(p->'sources') = 'array',
        'Invalid follow-up receipt');
    PERFORM kestrel_agent.require(jsonb_array_length(p->'sources') <= 20
        AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements_text(p->'sources') AS t(url)
                        WHERE kestrel_agent.valid_url(t.url) IS NOT TRUE)
        AND (p->>'status' = 'skipped' OR jsonb_array_length(p->'sources') >= 1),
        'Record the sources attempted');
    SELECT * INTO item FROM kestrel_agent.followup_checks WHERE run_id = run AND event_slug = s;
    IF FOUND THEN
        PERFORM kestrel_agent.same_payload(item.payload,p);
        RETURN to_jsonb(item);
    END IF;
    PERFORM kestrel_agent.require(NOT EXISTS (
        SELECT 1 FROM kestrel_agent.followup_finishes WHERE run_id = run), 'Follow-up run has finished');
    PERFORM kestrel_agent.require(p->>'status' <> 'settled' OR EXISTS (
        SELECT 1 FROM public.resolutions r WHERE r.event_slug = s),
        'A settled receipt requires a ledger resolution');
    INSERT INTO kestrel_agent.followup_checks(run_id,event_slug,payload)
        VALUES (run,s,p) RETURNING * INTO item;
    RETURN to_jsonb(item);
END;
$$;

CREATE FUNCTION kestrel_agent.finish_followup(run uuid)
RETURNS jsonb LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE item kestrel_agent.followup_finishes%ROWTYPE;
BEGIN
    PERFORM 1 FROM kestrel_agent.followup_runs WHERE id = run FOR UPDATE;
    PERFORM kestrel_agent.require(FOUND, 'Unknown follow-up run');
    INSERT INTO kestrel_agent.followup_finishes(run_id) VALUES(run)
        ON CONFLICT DO NOTHING RETURNING * INTO item;
    IF NOT FOUND THEN
        SELECT * INTO item FROM kestrel_agent.followup_finishes WHERE run_id = run;
    END IF;
    RETURN to_jsonb(item);
END;
$$;

CREATE VIEW kestrel_agent.followup_history AS
SELECT run.id, run.lane, run.started_at, done.finished_at, run.planned,
       cardinality(run.planned) AS planned_count,
       receipts.checked_count, receipts.source_failures, overdue.event_slugs AS overdue_at_start,
       CASE WHEN done.finished_at IS NULL THEN 'unfinished'
            WHEN receipts.checked_count < cardinality(run.planned) THEN 'partial'
            ELSE 'finished' END AS status
  FROM kestrel_agent.followup_runs run
  LEFT JOIN kestrel_agent.followup_finishes done ON done.run_id = run.id
 CROSS JOIN LATERAL (
     SELECT count(*)::integer AS checked_count,
            count(*) FILTER (WHERE c.payload->>'status' = 'source_unavailable')::integer AS source_failures
       FROM kestrel_agent.followup_checks c WHERE c.run_id = run.id
 ) receipts
 CROSS JOIN LATERAL (
     SELECT coalesce(array_agg(e.slug ORDER BY e.slug), ARRAY[]::text[]) AS event_slugs
       FROM public.events e
      WHERE e.slug = ANY(run.planned) AND (e.payload->>'deadline')::timestamptz <= run.started_at
        AND NOT EXISTS (SELECT 1 FROM public.resolutions r
            WHERE r.event_slug = e.slug AND r.recorded_at <= run.started_at)
 ) overdue;

REVOKE ALL ON ALL TABLES IN SCHEMA kestrel_agent FROM PUBLIC;
REVOKE ALL ON FUNCTION kestrel_agent.start_followup(uuid,text,text[]),
    kestrel_agent.record_followup(uuid,text,jsonb), kestrel_agent.finish_followup(uuid) FROM PUBLIC;

-- Use the earliest confirmed observation when it precedes adjudication.
CREATE OR REPLACE FUNCTION kestrel_agent.settle_event(s text, p jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE e public.events%ROWTYPE; old public.resolutions%ROWTYPE; effective timestamptz;
BEGIN
    SELECT * INTO e FROM public.events WHERE slug = s FOR UPDATE;
    PERFORM kestrel_agent.require(FOUND, 'Unknown event');
    PERFORM kestrel_agent.require(jsonb_typeof(p) = 'object'
        AND p - ARRAY['outcome','effective_at','observed_at','source_url','rationale'] = '{}'::jsonb
        AND p->>'outcome' IN ('yes','no','void') AND kestrel_agent.valid_url(p->>'source_url')
        AND kestrel_agent.valid_text(p->>'rationale',8000), 'Invalid resolution');
    SELECT * INTO old FROM public.resolutions WHERE event_slug = s;
    IF FOUND THEN
        PERFORM kestrel_agent.same_payload(old.payload,p);
        RETURN to_jsonb(old);
    END IF;
    effective := kestrel_agent.aware(p->>'effective_at');
    PERFORM kestrel_agent.require(effective <= clock_timestamp()
        AND (p->>'observed_at' IS NULL OR kestrel_agent.aware(p->>'observed_at') <= effective)
        AND (p->>'outcome' <> 'no' OR effective >= kestrel_agent.aware(e.payload->>'deadline'))
        AND (p->>'outcome' <> 'yes' OR effective < kestrel_agent.aware(e.payload->>'deadline')),
        'Resolution must respect the event deadline and effective time');
    INSERT INTO public.resolutions(event_slug,payload) VALUES(s,p) RETURNING * INTO old;
    RETURN to_jsonb(old);
END;
$$;

CREATE OR REPLACE FUNCTION kestrel_agent.calibration_input_v1(s text, parent uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path = pg_catalog, public SET timezone = 'UTC' AS $$
DECLARE e jsonb; f jsonb; cutoff timestamptz; bucket jsonb; obs jsonb; packet jsonb;
BEGIN
    SELECT payload INTO e FROM public.events WHERE slug = s;
    SELECT payload INTO f FROM public.forecasts WHERE event_slug = s AND id = parent;
    PERFORM kestrel_agent.require(e IS NOT NULL AND f->>'stage' = 'reviewed'
        AND f->>'mode' = 'live', 'Calibration requires a live reviewed parent');
    cutoff := kestrel_agent.aware(f->>'as_of');
    bucket := kestrel_agent.horizon_bucket(extract(epoch FROM
        (kestrel_agent.aware(e->>'deadline') - cutoff))/3600);
    SELECT coalesce(jsonb_agg(to_jsonb(o) ORDER BY o.as_of,o.forecast_recorded,o.forecast_id),
                    '[]'::jsonb) INTO obs
    FROM (
        SELECT ev.payload->>'group' AS "group", hist.id::text AS forecast_id,
            kestrel_agent.aware(hist.payload->>'as_of') AS as_of,
            hist.recorded_at AS forecast_recorded,
            kestrel_agent.aware(coalesce(r.payload->>'observed_at',r.payload->>'effective_at')) AS resolved_at,
            r.recorded_at AS resolution_recorded,
            (hist.payload->>'probability')::double precision AS probability,
            CASE WHEN r.payload->>'outcome' = 'yes' THEN 1 ELSE 0 END AS outcome
        FROM public.forecasts hist JOIN public.events ev ON hist.event_slug = ev.slug
        JOIN public.resolutions r ON r.event_slug = ev.slug
        WHERE hist.payload->>'stage' = 'reviewed' AND hist.payload->>'mode' = 'live'
            AND hist.payload->>'method' = f->>'method'
            AND ev.payload->>'category' = e->>'category' AND ev.payload->>'group' <> e->>'group'
            AND r.payload->>'outcome' IN ('yes','no')
            AND hist.recorded_at < cutoff AND r.recorded_at < cutoff
            AND kestrel_agent.aware(ev.payload->>'deadline') > kestrel_agent.aware(hist.payload->>'as_of')
            AND kestrel_agent.horizon_bucket(extract(epoch FROM
                (kestrel_agent.aware(ev.payload->>'deadline') -
                 kestrel_agent.aware(hist.payload->>'as_of')))/3600) = bucket
    ) o;
    packet := jsonb_build_object('event_slug',s,'parent_id',parent,'probability',f->'probability',
        'cutoff',cutoff,'exclude_group',e->>'group','category',e->>'category',
        'method',f->>'method','horizon_bucket',bucket,'observations',obs);
    RETURN packet || jsonb_build_object('snapshot_token',md5(packet::text));
END;
$$;

