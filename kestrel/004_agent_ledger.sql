-- Private, authenticated SQL connector entry points; no public grants.
CREATE SCHEMA kestrel_agent;
REVOKE ALL ON SCHEMA kestrel_agent FROM PUBLIC;

CREATE TABLE agent_calibration_audits (
    event_slug text NOT NULL,
    parent_id uuid NOT NULL,
    snapshot_token text NOT NULL,
    report jsonb NOT NULL,
    child_id uuid,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (event_slug, parent_id),
    FOREIGN KEY (event_slug, parent_id) REFERENCES forecasts(event_slug, id),
    FOREIGN KEY (event_slug, child_id) REFERENCES forecasts(event_slug, id)
);

CREATE FUNCTION kestrel_agent.require(ok boolean, message text)
RETURNS void LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
    IF ok IS NOT TRUE THEN RAISE EXCEPTION '%', message USING ERRCODE = '22023'; END IF;
END;
$$;

CREATE FUNCTION kestrel_agent.valid_slug(s text) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path = pg_catalog AS $$
    SELECT length(s) <= 80 AND s ~ '^[a-z0-9]+(-[a-z0-9]+)*$'
$$;

CREATE FUNCTION kestrel_agent.valid_text(s text, max_chars integer) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path = pg_catalog AS $$
    SELECT length(btrim(s)) BETWEEN 1 AND max_chars
$$;

CREATE FUNCTION kestrel_agent.valid_url(s text) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path = pg_catalog AS $$
    SELECT length(s) <= 2083 AND s ~ '^https?://[^[:space:]/?#]+[^[:space:]]*$'
$$;

CREATE FUNCTION kestrel_agent.aware(s text) RETURNS timestamptz
LANGUAGE plpgsql STABLE SET search_path = pg_catalog AS $$
BEGIN
    PERFORM kestrel_agent.require(s ~ 'T.*(Z|[+-][0-9]{2}:[0-9]{2})$', 'Aware ISO-8601 time required');
    RETURN s::timestamptz;
END;
$$;

CREATE FUNCTION kestrel_agent.same_payload(old jsonb, new jsonb)
RETURNS void LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
    PERFORM kestrel_agent.require(
        jsonb_strip_nulls(old) = jsonb_strip_nulls(new), 'Identifier already has different data');
END;
$$;

CREATE FUNCTION kestrel_agent.register_event(p jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE old public.events%ROWTYPE;
BEGIN
    PERFORM kestrel_agent.require(jsonb_typeof(p) = 'object', 'Object required');
    PERFORM kestrel_agent.require(
        p - ARRAY['slug','question','deadline','rules','resolution_sources','category','group']
        = '{}'::jsonb, 'Unknown or unsupported custom event fields');
    PERFORM kestrel_agent.require(
        kestrel_agent.valid_slug(p->>'slug') AND kestrel_agent.valid_slug(p->>'category')
        AND kestrel_agent.valid_slug(p->>'group')
        AND kestrel_agent.valid_text(p->>'question',240)
        AND kestrel_agent.valid_text(p->>'rules',8000), 'Invalid event fields');
    PERFORM kestrel_agent.aware(p->>'deadline');
    PERFORM kestrel_agent.require(jsonb_typeof(p->'resolution_sources') = 'array'
        AND jsonb_array_length(p->'resolution_sources') BETWEEN 1 AND 10
        AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements_text(p->'resolution_sources') AS s(url)
                        WHERE kestrel_agent.valid_url(s.url) IS NOT TRUE),
        'Provide valid resolution source URLs');
    INSERT INTO public.events(slug,payload) VALUES(p->>'slug',p)
        ON CONFLICT DO NOTHING RETURNING * INTO old;
    IF NOT FOUND THEN
        SELECT * INTO STRICT old FROM public.events WHERE slug = p->>'slug';
        PERFORM kestrel_agent.same_payload(old.payload,p);
    END IF;
    RETURN to_jsonb(old);
END;
$$;

CREATE FUNCTION kestrel_agent.register_evidence(s text, p jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE old public.evidence%ROWTYPE; identifier uuid := (p->>'id')::uuid;
BEGIN
    PERFORM 1 FROM public.events WHERE slug = s FOR UPDATE;
    PERFORM kestrel_agent.require(FOUND, 'Unknown event');
    PERFORM kestrel_agent.require(identifier IS NOT NULL AND jsonb_typeof(p) = 'object'
        AND p - ARRAY['id','url','title','summary','source_cluster','available_at'] = '{}'::jsonb
        AND kestrel_agent.valid_url(p->>'url') AND kestrel_agent.valid_text(p->>'title',240)
        AND kestrel_agent.valid_text(p->>'summary',8000)
        AND kestrel_agent.valid_slug(p->>'source_cluster'), 'Invalid evidence');
    PERFORM kestrel_agent.require(kestrel_agent.aware(p->>'available_at') <= clock_timestamp(),
        'Evidence cannot be future-dated');
    SELECT * INTO old FROM public.evidence WHERE event_slug = s AND id = identifier;
    IF FOUND THEN
        PERFORM kestrel_agent.same_payload(old.payload,p);
    ELSE
        INSERT INTO public.evidence(event_slug,id,payload) VALUES(s,identifier,p) RETURNING * INTO old;
    END IF;
    RETURN to_jsonb(old);
END;
$$;

CREATE FUNCTION kestrel_agent.seal_forecast(s text, p jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE
    e public.events%ROWTYPE; old public.forecasts%ROWTYPE; previous public.forecasts%ROWTYPE;
    identifier uuid := (p->>'id')::uuid; parent uuid := (p->>'parent_id')::uuid;
    round_id uuid := (p->>'run_id')::uuid; cutoff timestamptz; next_version integer;
    stage text := p->>'stage'; mode text := p->>'mode';
BEGIN
    SELECT * INTO e FROM public.events WHERE slug = s FOR UPDATE;
    PERFORM kestrel_agent.require(FOUND, 'Unknown event');
    PERFORM kestrel_agent.require(jsonb_typeof(p) = 'object'
        AND p - ARRAY['id','stage','mode','as_of','probability','rationale','method',
                      'evidence_ids','parent_id','run_id'] = '{}'::jsonb
        AND identifier IS NOT NULL AND mode = 'live'
        AND stage IN ('blind','reviewed') AND round_id IS NOT NULL
        AND jsonb_typeof(p->'probability') = 'number'
        AND (p->>'probability')::numeric BETWEEN 0 AND 1
        AND kestrel_agent.valid_text(p->>'rationale',8000)
        AND kestrel_agent.valid_text(p->>'method',240)
        AND jsonb_typeof(p->'evidence_ids') = 'array'
        AND jsonb_array_length(p->'evidence_ids') BETWEEN 1 AND 100,
        'Use a live blind or reviewed forecast with valid fields and evidence');
    cutoff := kestrel_agent.aware(p->>'as_of');
    SELECT * INTO old FROM public.forecasts WHERE event_slug = s AND id = identifier;
    IF FOUND THEN
        PERFORM kestrel_agent.same_payload(old.payload,p);
        RETURN to_jsonb(old);
    END IF;
    PERFORM kestrel_agent.require(cutoff <= clock_timestamp()
        AND cutoff < kestrel_agent.aware(e.payload->>'deadline')
        AND clock_timestamp() < kestrel_agent.aware(e.payload->>'deadline')
        AND NOT EXISTS (SELECT 1 FROM public.resolutions WHERE event_slug = s),
        'Forecast must precede the deadline and resolution');
    PERFORM kestrel_agent.require(
        (SELECT count(*) FROM public.evidence ev WHERE ev.event_slug = s
           AND ev.id IN (SELECT value::uuid FROM jsonb_array_elements_text(p->'evidence_ids'))
           AND ev.recorded_at <= cutoff
           AND kestrel_agent.aware(ev.payload->>'available_at') <= cutoff)
        = jsonb_array_length(p->'evidence_ids'), 'Unknown, repeated, or late evidence');
    PERFORM kestrel_agent.require(NOT EXISTS(
        SELECT 1 FROM public.forecasts f WHERE f.event_slug = s
        AND f.payload->>'run_id' = round_id::text AND f.payload->>'stage' = stage),
        'A round already has this stage');
    IF stage = 'blind' THEN
        PERFORM kestrel_agent.require(parent IS NULL, 'Blind stage must have no parent');
    ELSE
        SELECT * INTO previous FROM public.forecasts WHERE event_slug = s AND id = parent;
        PERFORM kestrel_agent.require(FOUND AND previous.payload->>'stage' = 'blind'
            AND previous.payload->>'mode' = 'live'
            AND previous.payload->>'run_id' = round_id::text
            AND previous.payload->>'method' = p->>'method'
            AND kestrel_agent.aware(previous.payload->>'as_of') = cutoff
            AND (previous.payload->'evidence_ids') @> (p->'evidence_ids')
            AND (p->'evidence_ids') @> (previous.payload->'evidence_ids'),
            'Review must use the same blind round, method, cutoff and evidence');
    END IF;
    SELECT coalesce(max(version),0)+1 INTO next_version FROM public.forecasts WHERE event_slug = s;
    INSERT INTO public.forecasts(event_slug,id,version,payload)
        VALUES(s,identifier,next_version,p) RETURNING * INTO old;
    RETURN to_jsonb(old);
END;
$$;

CREATE FUNCTION kestrel_agent.settle_event(s text, p jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE e public.events%ROWTYPE; old public.resolutions%ROWTYPE; effective timestamptz;
BEGIN
    SELECT * INTO e FROM public.events WHERE slug = s FOR UPDATE;
    PERFORM kestrel_agent.require(FOUND, 'Unknown event');
    PERFORM kestrel_agent.require(jsonb_typeof(p) = 'object'
        AND p - ARRAY['outcome','effective_at','source_url','rationale'] = '{}'::jsonb
        AND p->>'outcome' IN ('yes','no','void') AND kestrel_agent.valid_url(p->>'source_url')
        AND kestrel_agent.valid_text(p->>'rationale',8000), 'Invalid resolution');
    SELECT * INTO old FROM public.resolutions WHERE event_slug = s;
    IF FOUND THEN
        PERFORM kestrel_agent.same_payload(old.payload,p);
        RETURN to_jsonb(old);
    END IF;
    effective := kestrel_agent.aware(p->>'effective_at');
    PERFORM kestrel_agent.require(effective <= clock_timestamp()
        AND (p->>'outcome' <> 'no' OR effective >= kestrel_agent.aware(e.payload->>'deadline'))
        AND (p->>'outcome' <> 'yes' OR effective < kestrel_agent.aware(e.payload->>'deadline')),
        'Resolution must respect the event deadline and effective time');
    INSERT INTO public.resolutions(event_slug,payload) VALUES(s,p) RETURNING * INTO old;
    RETURN to_jsonb(old);
END;
$$;

CREATE FUNCTION kestrel_agent.horizon_bucket(hours double precision) RETURNS jsonb
LANGUAGE sql IMMUTABLE SET search_path = pg_catalog AS $$
    SELECT CASE WHEN hours <= 24 THEN '24'::jsonb WHEN hours <= 168 THEN '168'::jsonb
        WHEN hours <= 720 THEN '720'::jsonb WHEN hours <= 2160 THEN '2160'::jsonb
        WHEN hours <= 8760 THEN '8760'::jsonb ELSE '"long"'::jsonb END
$$;

CREATE FUNCTION kestrel_agent.calibration_input(s text, parent uuid) RETURNS jsonb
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
            kestrel_agent.aware(r.payload->>'effective_at') AS resolved_at,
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

-- The owner-authenticated operator runs the canonical Python calibrator on this snapshot.
-- SQL verifies provenance and structural gate conditions, not the bootstrap calculation.
CREATE FUNCTION kestrel_agent.record_calibration(s text, parent uuid, token text,
    report jsonb, child uuid, rationale text) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, public SET timezone = 'UTC' AS $$
DECLARE e public.events%ROWTYPE; raw public.forecasts%ROWTYPE; prior public.agent_calibration_audits%ROWTYPE;
    packet jsonb; approved boolean; p double precision; alpha double precision;
    child_payload jsonb; next_version integer; existing_child public.forecasts%ROWTYPE;
BEGIN
    SELECT * INTO e FROM public.events WHERE slug = s FOR UPDATE;
    PERFORM kestrel_agent.require(FOUND,'Unknown event');
    SELECT * INTO raw FROM public.forecasts WHERE event_slug = s AND id = parent;
    PERFORM kestrel_agent.require(FOUND,'Unknown parent');
    packet := kestrel_agent.calibration_input(s,parent);
    PERFORM kestrel_agent.require(token = packet->>'snapshot_token'
        AND report->>'version' = 'shrink-v1'
        AND report->>'method' = packet->>'method' AND report->>'category' = packet->>'category'
        AND report->'horizon_bucket' = packet->'horizon_bucket'
        AND kestrel_agent.aware(report->>'cutoff') = kestrel_agent.aware(packet->>'cutoff')
        AND report->'raw_probability' = packet->'probability'
        AND report->>'fingerprint' ~ '^[a-f0-9]{64}$'
        AND jsonb_typeof(report->'approved') = 'boolean'
        AND jsonb_typeof(report->'probability') = 'number'
        AND jsonb_typeof(report->'alpha') = 'number'
        AND jsonb_typeof(report->'groups') = 'number'
        AND jsonb_typeof(report->'training_groups') = 'number'
        AND jsonb_typeof(report->'validation_groups') = 'number'
        AND (report->>'groups')::integer BETWEEN 0 AND jsonb_array_length(packet->'observations')
        AND (report->>'training_groups')::integer >= 0
        AND (report->>'validation_groups')::integer >= 0
        AND (report->>'training_groups')::integer + (report->>'validation_groups')::integer
            <= (report->>'groups')::integer
        AND rationale::jsonb = report AND length(rationale) <= 8000,
        'Report does not match the calibration snapshot or protocol');
    approved := (report->>'approved')::boolean;
    p := (report->>'probability')::double precision;
    alpha := (report->>'alpha')::double precision;
    PERFORM kestrel_agent.require(p BETWEEN 0 AND 1 AND
        abs(p - (0.5 + alpha*((packet->>'probability')::double precision-0.5))) <= 1e-9,
        'Incorrect calibrated probability');
    IF approved THEN
        PERFORM kestrel_agent.require(child IS NOT NULL AND child <> parent
            AND alpha IN (0.25,0.5,0.75,0.9) AND report->>'reason' = 'holdout_gain'
            AND (report->>'training_groups')::integer >= 30
            AND (report->>'validation_groups')::integer >= 20
            AND (report->>'brier_gain')::double precision >= 0.005
            AND (report->>'bootstrap_gain_lower')::double precision > 0,
            'Approved correction does not meet declared Python validation gate');
    ELSE
        PERFORM kestrel_agent.require(child IS NULL AND alpha = 1, 'Rejected gate must use identity');
    END IF;
    SELECT * INTO prior FROM public.agent_calibration_audits WHERE event_slug = s AND parent_id = parent;
    IF FOUND THEN
        PERFORM kestrel_agent.require(prior.snapshot_token = token AND prior.report = report
            AND prior.child_id IS NOT DISTINCT FROM child, 'Calibration audit already differs');
        RETURN to_jsonb(prior);
    END IF;
    IF approved THEN
        PERFORM kestrel_agent.require(clock_timestamp() < kestrel_agent.aware(e.payload->>'deadline')
            AND NOT EXISTS (SELECT 1 FROM public.resolutions WHERE event_slug = s),
            'Do not append a live correction after deadline or settlement');
        child_payload := jsonb_build_object('id',child,'stage','calibrated','mode','live',
            'as_of',raw.payload->'as_of','probability',p,'rationale',rationale,'method','shrink-v1',
            'evidence_ids',raw.payload->'evidence_ids','parent_id',parent,'run_id',raw.payload->'run_id');
        SELECT * INTO existing_child FROM public.forecasts WHERE event_slug = s AND id = child;
        IF FOUND THEN
            PERFORM kestrel_agent.same_payload(existing_child.payload,child_payload);
        ELSE
            PERFORM kestrel_agent.require(NOT EXISTS (SELECT 1 FROM public.forecasts
                WHERE event_slug = s AND payload->>'stage' = 'calibrated'
                AND payload->>'parent_id' = parent::text), 'Parent already has a calibrated child');
            SELECT coalesce(max(version),0)+1 INTO next_version FROM public.forecasts WHERE event_slug = s;
            INSERT INTO public.forecasts(event_slug,id,version,payload)
                VALUES(s,child,next_version,child_payload);
        END IF;
    END IF;
    INSERT INTO public.agent_calibration_audits(event_slug,parent_id,snapshot_token,report,child_id)
        VALUES(s,parent,token,report,child) RETURNING * INTO prior;
    RETURN to_jsonb(prior);
END;
$$;

-- The connector acts as a trusted database owner; these are accidental-write guards,
-- not a security boundary against the owner. Server operations only append these tables.
CREATE FUNCTION kestrel_agent.reject_mutation() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
    RAISE EXCEPTION 'Append-only ledger: add a new version, never overwrite' USING ERRCODE = '55000';
END;
$$;
CREATE TRIGGER events_append_only BEFORE UPDATE OR DELETE ON events
    FOR EACH ROW EXECUTE FUNCTION kestrel_agent.reject_mutation();
CREATE TRIGGER evidence_append_only BEFORE UPDATE OR DELETE ON evidence
    FOR EACH ROW EXECUTE FUNCTION kestrel_agent.reject_mutation();
CREATE TRIGGER forecasts_append_only BEFORE UPDATE OR DELETE ON forecasts
    FOR EACH ROW EXECUTE FUNCTION kestrel_agent.reject_mutation();
CREATE TRIGGER resolutions_append_only BEFORE UPDATE OR DELETE ON resolutions
    FOR EACH ROW EXECUTE FUNCTION kestrel_agent.reject_mutation();
CREATE TRIGGER calibration_audits_append_only BEFORE UPDATE OR DELETE ON agent_calibration_audits
    FOR EACH ROW EXECUTE FUNCTION kestrel_agent.reject_mutation();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA kestrel_agent FROM PUBLIC;
