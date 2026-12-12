CREATE TABLE experiment_selections (
    experiment_slug text PRIMARY KEY REFERENCES experiments(slug),
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TRIGGER experiment_selections_append_only
BEFORE UPDATE OR DELETE ON experiment_selections
FOR EACH ROW EXECUTE FUNCTION kestrel_agent.reject_mutation();
