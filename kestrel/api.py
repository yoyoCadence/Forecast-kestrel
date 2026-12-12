import os
import secrets
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .dashboard import mount_dashboard
from .distributions import (
    DistributionForecast,
    DistributionResolution,
    Distributions,
    DistributionTarget,
)
from .evaluation import evaluate, paper_fill
from .experiments import (
    CandidateUniverse,
    EnrollmentSpec,
    Experiments,
    ExperimentSpec,
    SealedPrediction,
)
from .learning import calibrate_review
from .ledger import Ledger, LedgerError, Saved, bayes, require, score, unpack
from .markets import Polymarket
from .models import (
    BayesUpdate,
    Event,
    Evidence,
    Forecast,
    MarketImport,
    MarketQuote,
    MarketSettlement,
    PaperSpec,
    ReplayMarket,
    Resolution,
    Slug,
    outcome_known_at,
)
from .predictor import OpenAIPredictor
from .questions import QuestionResearch
from .research import OpenAIResearcher, QuestionRequest
from .runs import ForecastRuns
from .settlements import SettlementQueue


def create_app(dsn=None, token=None, *, market_client=None, predictor=None, researcher=None):
    dsn = dsn or os.environ.get("KESTREL_DATABASE_URL")
    token = token or os.environ.get("KESTREL_API_TOKEN")
    if not dsn or not token:
        raise RuntimeError("Set KESTREL_DATABASE_URL and KESTREL_API_TOKEN")
    ledger = Ledger(dsn)
    distributions = Distributions(ledger)
    experiments = Experiments(ledger)
    markets = market_client or Polymarket()
    settlements = SettlementQueue(ledger, markets)
    model = predictor or OpenAIPredictor()
    runner = ForecastRuns(ledger, model, markets)
    research_client = researcher or OpenAIResearcher(getattr(model, "http", None))
    questions = QuestionResearch(ledger, research_client, runner)

    @asynccontextmanager
    async def lifespan(_app):
        from starlette.concurrency import run_in_threadpool

        try:
            await run_in_threadpool(ledger.migrate)
            yield
        finally:
            if market_client is None:
                await run_in_threadpool(markets.http.close)
            if researcher is None and getattr(model, "http", None) is None:
                await run_in_threadpool(research_client.http.close)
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
        require(forecast.stage != "calibrated", "Use the validated calibration endpoint")
        return result(ledger.add_forecast(slug, forecast), response)

    @app.put("/v1/events/{slug}/resolution", dependencies=secured, status_code=201)
    def resolve(slug: Slug, resolution: Resolution, response: Response):
        return result(ledger.resolve(slug, resolution), response)

    @app.get("/v1/events/{slug}/scores", dependencies=secured)
    def scores(slug: Slug):
        return score(ledger.timeline(slug))

    @app.get("/v1/markets", dependencies=secured)
    def discover_markets(
        query: str = Query(min_length=2, max_length=120), limit: int = Query(10, ge=1, le=30)
    ):
        return markets.discover(query, limit)

    @app.post("/v1/markets/import", dependencies=secured, status_code=201)
    def import_market(spec: MarketImport, response: Response):
        return result(ledger.create_event(markets.import_event(spec)), response)

    @app.put("/v1/events/{slug}/runs/{run_id}", dependencies=secured)
    def run_forecast(slug: Slug, run_id: UUID):
        return runner.execute(slug, run_id)

    @app.get("/v1/events/{slug}/runs/{run_id}", dependencies=secured)
    def read_run(slug: Slug, run_id: UUID):
        return runner.read(slug, run_id)

    def market_event(slug):
        event = ledger.timeline(slug)["event"]
        event.pop("created_at")
        event = Event.model_validate(event)
        require(event.market_condition_id and event.market_yes_token, "Import a market first", 422)
        return event

    @app.post("/v1/events/{slug}/market-replay", dependencies=secured, status_code=201)
    def replay_market(slug: Slug, spec: ReplayMarket, response: Response):
        event = market_event(slug)
        require(spec.as_of < min(event.deadline, datetime.now(UTC)), "Use a historical cut-off")
        existing = next(
            (item for item in ledger.timeline(slug)["forecasts"] if item["id"] == spec.id), None
        )
        if existing:
            require(
                existing["stage"] == "market"
                and existing["mode"] == "replay"
                and existing["method"] == "polymarket-v2-price-history"
                and datetime.fromisoformat(existing["as_of"]) == spec.as_of,
                "Forecast UUID already exists with different data",
                409,
            )
            return result(Saved(existing, False), response)
        observed, probability = markets.historical_price(event, spec.as_of)
        return result(
            ledger.add_forecast(
                slug,
                Forecast(
                    id=spec.id,
                    stage="market",
                    mode="replay",
                    as_of=spec.as_of,
                    probability=probability,
                    method="polymarket-v2-price-history",
                    rationale=f"Last historical Yes price at {observed.isoformat()}.",
                ),
            ),
            response,
        )

    @app.get("/v1/resolution-queue", dependencies=secured)
    def settlement_queue(
        limit: int = Query(30, ge=1, le=100),
        offset: int = Query(0, ge=0),
        markets_only: bool = False,
    ):
        return settlements.list(limit, offset, markets_only=markets_only)

    @app.post("/v1/events/{slug}/market-resolution-check", dependencies=secured, status_code=201)
    def check_market_outcome(slug: Slug):
        return settlements.check(slug)

    @app.post("/v1/events/{slug}/market-settlement", dependencies=secured, status_code=201)
    def market_settlement(slug: Slug, spec: MarketSettlement, response: Response):
        return result(settlements.settle_market(slug, spec), response)

    @app.post("/v1/events/{slug}/bayesian-updates", dependencies=secured, status_code=201)
    def update_probability(slug: Slug, spec: BayesUpdate, response: Response):
        row = next(
            (row for row in ledger.timeline(slug)["forecasts"] if row["id"] == spec.parent_id), None
        )
        require(row is not None, "Parent forecast not found", 404)
        evidence = list(dict.fromkeys([*row["evidence_ids"], *(str(i) for i in spec.evidence_ids)]))
        return result(
            ledger.add_forecast(
                slug,
                Forecast(
                    id=spec.id,
                    as_of=spec.as_of,
                    stage="bayesian",
                    mode=row["mode"],
                    probability=bayes(row["probability"], spec.likelihood_ratio),
                    method="bayesian-odds",
                    likelihood_ratio=spec.likelihood_ratio,
                    rationale=spec.rationale,
                    evidence_ids=evidence,
                    parent_id=spec.parent_id,
                ),
            ),
            response,
        )

    @app.post("/v1/events/{slug}/forecasts/{forecast_id}/calibration", dependencies=secured)
    def calibrate_forecast(slug: Slug, forecast_id: UUID):
        timeline = ledger.timeline(slug)
        parent = next((r for r in timeline["forecasts"] if r["id"] == forecast_id), None)
        require(parent is not None, "Forecast not found", 404)
        require(
            parent["stage"] == "reviewed" and parent["mode"] == "live",
            "Calibration requires a live reviewed forecast",
        )
        event = Event.model_validate(
            {key: value for key, value in timeline["event"].items() if key != "created_at"}
        )
        return calibrate_review(ledger, event, parent)

    @app.get("/v1/evaluation", dependencies=secured)
    def evaluation(
        mode: Literal["live", "replay"] = "live",
        horizon_hours: int = Query(168, ge=1, le=175200),
        window_hours: int = Query(24, ge=1, le=8760),
    ):
        return evaluate(ledger, mode, horizon_hours, window_hours)

    @app.post("/v1/events/{slug}/runs/{run_id}/paper", dependencies=secured)
    def simulate_fill(slug: Slug, run_id: UUID, spec: PaperSpec):
        run = runner.read(slug, run_id)
        require(run["execution_quote"] is not None, "No post-forecast order book available", 409)
        review = next(row for row in run["forecast_versions"] if row["stage"] == "reviewed")
        quote = MarketQuote.model_validate(run["execution_quote"])
        resolution = ledger.timeline(slug)["resolution"]
        if resolution:
            require(
                quote.observed_at < outcome_known_at(resolution),
                "The order book was observed after this outcome became known",
                409,
            )
        return paper_fill(
            quote, review["probability"], spec, resolution["outcome"] if resolution else None
        )

    @app.put(
        "/v1/questions/{job_id}", dependencies=secured, responses={202: {"description": "Queued"}}
    )
    def research_question(
        job_id: UUID,
        question: QuestionRequest,
        background: BackgroundTasks,
        response: Response,
        wait: bool = True,
    ):
        questions.register(job_id, question)
        if wait:
            return questions.execute(job_id)
        job = questions.read(job_id)
        if not job["finished_at"]:
            response.status_code = 202
            background.add_task(questions.background, job_id)
        return job

    @app.get("/v1/questions/{job_id}", dependencies=secured)
    def read_question(job_id: UUID):
        return questions.read(job_id)

    @app.get("/v1/experiments", dependencies=secured)
    def list_experiments(limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0)):
        return experiments.list(limit, offset)

    @app.put("/v1/experiments/{trial}", dependencies=secured)
    def register_experiment(trial: Slug, spec: ExperimentSpec):
        return experiments.register(trial, spec)

    @app.put("/v1/experiments/{trial}/selection", dependencies=secured)
    def select_experiment_candidates(trial: Slug, universe: CandidateUniverse):
        return experiments.select(trial, universe)

    @app.get("/v1/experiments/{trial}/selection", dependencies=secured)
    def read_experiment_selection(trial: Slug):
        return experiments.selection(trial)

    @app.put("/v1/experiments/{trial}/events/{slug}", dependencies=secured)
    def enroll_event(trial: Slug, slug: Slug, spec: EnrollmentSpec):
        return experiments.enroll(trial, slug, spec)

    @app.get("/v1/experiments/{trial}/events/{slug}", dependencies=secured)
    def experiment_packet(trial: Slug, slug: Slug):
        return experiments.packet(trial, slug)

    @app.put("/v1/experiments/{trial}/events/{slug}/arms/{arm}", dependencies=secured)
    def seal_experiment_arm(trial: Slug, slug: Slug, arm: Slug, prediction: SealedPrediction):
        return experiments.submit(trial, slug, arm, prediction)

    @app.get("/v1/experiments/{trial}/report", dependencies=secured)
    def experiment_report(trial: Slug):
        return experiments.report(trial)

    @app.get("/v1/followup-runs", dependencies=secured)
    def followup_runs(limit: int = Query(30, ge=1, le=100)):
        with ledger.connect() as conn:
            return conn.execute(
                """SELECT * FROM kestrel_agent.followup_history
                   ORDER BY started_at DESC, id LIMIT %s""", (limit,)
            ).fetchall()

    @app.get("/v1/followup-runs/{run_id}", dependencies=secured)
    def followup_run(run_id: UUID):
        with ledger.connect() as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            row = conn.execute(
                "SELECT * FROM kestrel_agent.followup_history WHERE id = %s", (run_id,)
            ).fetchone()
            require(row is not None, "Follow-up run not found", 404)
            receipts = conn.execute(
                """SELECT * FROM kestrel_agent.followup_checks WHERE run_id = %s
                   ORDER BY recorded_at, event_slug""", (run_id,)
            ).fetchall()
            return {**row, "checks": [unpack(item) for item in receipts]}

    @app.get("/v1/distribution-targets", dependencies=secured)
    def list_distribution_targets(
        limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0)
    ):
        return distributions.list(limit, offset)

    @app.put("/v1/distribution-targets/{slug}", dependencies=secured)
    def register_distribution_target(slug: Slug, spec: DistributionTarget):
        return distributions.register(slug, spec)

    @app.get("/v1/distribution-targets/{slug}", dependencies=secured)
    def distribution_timeline(slug: Slug):
        return distributions.timeline(slug)

    @app.put("/v1/distribution-targets/{slug}/forecasts/{forecast_id}", dependencies=secured)
    def seal_distribution_forecast(slug: Slug, forecast_id: UUID, spec: DistributionForecast):
        return distributions.seal(slug, forecast_id, spec)

    @app.put("/v1/distribution-targets/{slug}/resolution", dependencies=secured)
    def resolve_distribution_target(slug: Slug, spec: DistributionResolution):
        return distributions.resolve(slug, spec)

    mount_dashboard(app, ledger, token, questions, settlements, experiments)
    return app
