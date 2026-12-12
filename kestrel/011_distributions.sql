CREATE TABLE distribution_targets (
    slug text PRIMARY KEY,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE distribution_forecasts (
    target_slug text NOT NULL REFERENCES distribution_targets(slug),
    id uuid NOT NULL,
    payload jsonb NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (target_slug, id)
);

CREATE TABLE distribution_resolutions (
    target_slug text PRIMARY KEY REFERENCES distribution_targets(slug),
    payload jsonb NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TRIGGER distribution_targets_append_only BEFORE UPDATE OR DELETE ON distribution_targets
    FOR EACH ROW EXECUTE FUNCTION kestrel_agent.reject_mutation();
CREATE TRIGGER distribution_forecasts_append_only BEFORE UPDATE OR DELETE ON distribution_forecasts
    FOR EACH ROW EXECUTE FUNCTION kestrel_agent.reject_mutation();
CREATE TRIGGER distribution_resolutions_append_only BEFORE UPDATE OR DELETE ON distribution_resolutions
    FOR EACH ROW EXECUTE FUNCTION kestrel_agent.reject_mutation();
