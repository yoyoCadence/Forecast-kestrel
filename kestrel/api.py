import os
import secrets
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .ledger import Ledger, LedgerError, Saved, score
from .markets import Polymarket
from .models import Event, Evidence, Forecast, MarketImport, Resolution, Slug
from .predictor import OpenAIPredictor
from .runs import ForecastRuns


def create_app(dsn=None, token=None, *, market_client=None, predictor=None):
    dsn = dsn or os.environ.get("KESTREL_DATABASE_URL")
    token = token or os.environ.get("KESTREL_API_TOKEN")
    if not dsn or not token:
        raise RuntimeError("Set KESTREL_DATABASE_URL and KESTREL_API_TOKEN")
    ledger = Ledger(dsn)
    markets = market_client or Polymarket()
    model = predictor or OpenAIPredictor()
    runner = ForecastRuns(ledger, model, markets)

    @asynccontextmanager
    async def lifespan(_app):
        from starlette.concurrency import run_in_threadpool

        try:
            await run_in_threadpool(ledger.migrate)
            yield
        finally:
            if market_client is None:
                await run_in_threadpool(markets.http.close)
            if predictor is None:
                await run_in_threadpool(model.http.close)

    app = FastAPI(title="Forecast Kestrel", version="0.1.0", lifespan=lifespan)
    bearer = HTTPBearer(auto_error=False)

    def authorized(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
        if credentials is None or not secrets.compare_digest(
            credentials.credentials.encode(), token.encode()
        ):
            raise HTTPException(
                401, "Bearer authorization required", {"WWW-Authenticate": "Bearer"}
            )

    secured = [Depends(authorized)]

    @app.exception_handler(LedgerError)
    async def ledger_error(_request, error):
        return JSONResponse({"detail": str(error)}, status_code=error.status)

    @app.get("/health")
    def health():
        with ledger.connect() as conn:
            conn.execute("SELECT 1")
        return {"status": "ok"}

    def result(saved: Saved, response: Response):
        response.status_code = 201 if saved.created else 200
        return saved.data

    @app.post("/v1/events", dependencies=secured, status_code=201)
    def create_event(event: Event, response: Response):
        return result(ledger.create_event(event), response)

    @app.get("/v1/events", dependencies=secured)
    def list_events(limit: Annotated[int, Query(ge=1, le=100)] = 30, offset: int = Query(0, ge=0)):
        return ledger.list_events(limit, offset)

    @app.get("/v1/events/{slug}", dependencies=secured)
    def get_event(slug: Slug):
        return ledger.timeline(slug)

    @app.post("/v1/events/{slug}/evidence", dependencies=secured, status_code=201)
    def add_evidence(slug: Slug, evidence: Evidence, response: Response):
        return result(ledger.add_evidence(slug, evidence), response)

    @app.post("/v1/events/{slug}/forecasts", dependencies=secured, status_code=201)
    def add_forecast(slug: Slug, forecast: Forecast, response: Response):
        return result(ledger.add_forecast(slug, forecast), response)

    @app.put("/v1/events/{slug}/resolution", dependencies=secured, status_code=201)
    def resolve(slug: Slug, resolution: Resolution, response: Response):
        return result(ledger.resolve(slug, resolution), response)

    @app.get("/v1/events/{slug}/scores", dependencies=secured)
    def scores(slug: Slug):
        return score(ledger.timeline(slug))

    @app.post("/v1/markets/import", dependencies=secured, status_code=201)
    def import_market(spec: MarketImport, response: Response):
        return result(ledger.create_event(markets.import_event(spec)), response)

    @app.put("/v1/events/{slug}/runs/{run_id}", dependencies=secured)
    def run_forecast(slug: Slug, run_id: UUID):
        return runner.execute(slug, run_id)

    @app.get("/v1/events/{slug}/runs/{run_id}", dependencies=secured)
    def read_run(slug: Slug, run_id: UUID):
        return runner.read(slug, run_id)

    return app
