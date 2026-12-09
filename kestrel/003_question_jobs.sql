CREATE TABLE question_jobs (
    id uuid PRIMARY KEY,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    search_notes jsonb,
    research jsonb,
    finished_at timestamptz,
    forecast_result jsonb,
    last_attempt_at timestamptz,
    last_error text
);
