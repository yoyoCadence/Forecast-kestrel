CREATE TABLE resolution_checks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_slug text NOT NULL REFERENCES events(slug),
    payload jsonb NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX resolution_checks_latest
    ON resolution_checks (event_slug, recorded_at DESC, id DESC);

CREATE TRIGGER resolution_checks_append_only
    BEFORE UPDATE OR DELETE ON resolution_checks
    FOR EACH ROW EXECUTE FUNCTION kestrel_agent.reject_mutation();
