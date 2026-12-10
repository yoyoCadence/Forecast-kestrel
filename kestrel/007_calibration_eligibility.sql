CREATE FUNCTION kestrel_agent.calibration_blocker(s text, parent uuid) RETURNS text
LANGUAGE sql STABLE SET search_path = pg_catalog, public AS $$
    SELECT CASE
        WHEN 'unverified' = ANY(string_to_array(lower(f.payload->>'method'), '/'))
            THEN 'unverified_model_identity'
        WHEN EXISTS (
            SELECT 1 FROM public.events related
             WHERE related.slug <> e.slug
               AND related.payload->>'group' = e.payload->>'group'
               AND related.created_at <= kestrel_agent.aware(f.payload->>'as_of')
        ) THEN 'related_event_group_requires_joint_calibration'
        ELSE NULL
    END
    FROM public.events e
    JOIN public.forecasts f ON f.event_slug = e.slug AND f.id = parent
    WHERE e.slug = s
$$;
REVOKE ALL ON FUNCTION kestrel_agent.calibration_blocker(text, uuid) FROM PUBLIC;

-- Preserve the original snapshot format for eligible parents and any legacy
-- audit that already exists. A rejected snapshot has no training observations.
ALTER FUNCTION kestrel_agent.calibration_input(text, uuid) RENAME TO calibration_input_v1;

CREATE FUNCTION kestrel_agent.calibration_input(s text, parent uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path = pg_catalog, public SET timezone = 'UTC' AS $$
DECLARE packet jsonb; reason text;
BEGIN
    packet := kestrel_agent.calibration_input_v1(s, parent);
    reason := kestrel_agent.calibration_blocker(s, parent);
    IF reason IS NULL OR EXISTS (
        SELECT 1 FROM public.agent_calibration_audits a WHERE a.event_slug = s
          AND a.parent_id = parent AND a.snapshot_token = packet->>'snapshot_token'
    ) THEN
        RETURN packet;
    END IF;
    packet := (packet - 'snapshot_token') || jsonb_build_object(
        'blocked_reason', reason, 'observations', '[]'::jsonb
    );
    RETURN packet || jsonb_build_object('snapshot_token',md5(packet::text));
END;
$$;
REVOKE ALL ON FUNCTION kestrel_agent.calibration_input(text, uuid) FROM PUBLIC;

CREATE FUNCTION kestrel_agent.prevent_ineligible_correction() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
BEGIN
    IF NEW.payload->>'stage' = 'calibrated' THEN
        PERFORM kestrel_agent.require(
            EXISTS (
                SELECT 1 FROM public.forecasts raw
                 WHERE raw.event_slug = NEW.event_slug AND raw.id = (NEW.payload->>'parent_id')::uuid
                   AND raw.payload->>'stage' = 'reviewed' AND raw.payload->>'mode' = 'live'
                   AND kestrel_agent.aware(raw.payload->>'as_of')
                     = kestrel_agent.aware(NEW.payload->>'as_of')
                   AND (raw.payload->>'run_id') IS NOT DISTINCT FROM (NEW.payload->>'run_id')
            ) AND kestrel_agent.calibration_blocker(
                NEW.event_slug, (NEW.payload->>'parent_id')::uuid
            ) IS NULL,
            'Calibrated child requires an eligible reviewed parent and matching round'
        );
    END IF;
    RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION kestrel_agent.prevent_ineligible_correction() FROM PUBLIC;
CREATE TRIGGER forecasts_check_calibration_eligibility
    BEFORE INSERT ON forecasts
    FOR EACH ROW EXECUTE FUNCTION kestrel_agent.prevent_ineligible_correction();
