import os

import psycopg
import pytest


@pytest.fixture(scope="session", autouse=True)
def fresh_test_database():
    """Start each session from an empty schema so integration tests can be rerun.

    Aggregate queries (evaluation, follow-up queues) read every row, so rows left by
    an earlier run change their results. CI gets a new database per job; a developer
    database does not. Only a database whose name contains "test" is ever reset.
    """
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        yield
        return
    with psycopg.connect(dsn, autocommit=True) as conn:
        name = conn.execute("SELECT current_database()").fetchone()[0]
        if "test" not in name.casefold():
            pytest.exit(
                f"KESTREL_TEST_DATABASE_URL points at {name!r}; use a dedicated database "
                "whose name contains 'test'. It is reset at the start of every run.",
                returncode=2,
            )
        conn.execute("DROP SCHEMA IF EXISTS kestrel_agent CASCADE")
        conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        conn.execute("CREATE SCHEMA public")
    yield
