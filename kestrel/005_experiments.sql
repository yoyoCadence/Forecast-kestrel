CREATE TABLE experiments (
    slug text PRIMARY KEY,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE experiment_events (
    experiment_slug text NOT NULL REFERENCES experiments(slug),
    event_slug text NOT NULL REFERENCES events(slug),
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (experiment_slug, event_slug)
);

CREATE TABLE experiment_predictions (
    experiment_slug text NOT NULL,
    event_slug text NOT NULL,
    arm text NOT NULL,
    payload jsonb NOT NULL,
    recorded_at timestamptz NOT NULL,
    PRIMARY KEY (experiment_slug, event_slug, arm),
    FOREIGN KEY (experiment_slug, event_slug)
        REFERENCES experiment_events(experiment_slug, event_slug)
);
