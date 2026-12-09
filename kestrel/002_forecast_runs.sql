CREATE TABLE forecast_runs (
    event_slug text NOT NULL REFERENCES events(slug),
    id uuid NOT NULL,
    as_of timestamptz NOT NULL,
    payload jsonb NOT NULL,
    completed_at timestamptz,
    PRIMARY KEY (event_slug, id)
);
