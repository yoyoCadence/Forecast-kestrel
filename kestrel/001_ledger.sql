CREATE TABLE events (
    slug text PRIMARY KEY,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE evidence (
    event_slug text NOT NULL REFERENCES events(slug),
    id uuid NOT NULL,
    payload jsonb NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (event_slug, id)
);

CREATE TABLE forecasts (
    event_slug text NOT NULL REFERENCES events(slug),
    id uuid NOT NULL,
    version integer NOT NULL,
    payload jsonb NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (event_slug, id),
    UNIQUE (event_slug, version)
);

CREATE TABLE resolutions (
    event_slug text PRIMARY KEY REFERENCES events(slug),
    payload jsonb NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
