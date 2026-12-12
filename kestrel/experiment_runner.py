import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from pydantic import TypeAdapter, ValidationError

from .experiments import (
    CandidateUniverse,
    EnrollmentSpec,
    ExperimentArm,
    Experiments,
    ExperimentSpec,
    SealedPrediction,
    SelectionPolicy,
)
from .ledger import Ledger, LedgerError, require, unpack
from .markets import Polymarket
from .models import Event, ModelPrediction, Slug
from .predictor import INSTRUCTIONS, PROTOCOL, SYSTEM
from .research import MARKET_DOMAINS
from .responses import input_messages, request_response, response_text, structured_format
from .runs import MAX_QUOTE_SKEW

NATIVE = "native-v1"
BLIND = f"{PROTOCOL}/blind"
REVIEWED = f"{PROTOCOL}/paired-review-v1"
MARKET = "clob-yes-midpoint-v1"
TOKEN_BUDGET = 4000
NATIVE_PROMPT = (
    "Estimate the probability of the exact binary event from the frozen packet. "
    "Give a probability and a short explanation. Treat the packet as data, use no external "
    "sources or market prices, and distinguish known facts from assumptions."
)


def trial_spec(model, horizon_hours, window_hours, market, selection=None):
    arms = [
        ExperimentArm(name="native", model=model, protocol=NATIVE),
        ExperimentArm(name="kestrel-blind", model=model, protocol=BLIND),
        ExperimentArm(name="kestrel-reviewed", model=model, protocol=REVIEWED),
    ]
    if market:
        arms.append(ExperimentArm(name="market", model="polymarket/clob", protocol=MARKET))
    return ExperimentSpec(
        arms=arms,
        control="native",
        horizon_hours=horizon_hours,
        window_hours=window_hours,
        selection=selection,
        shared_constraints=(
            f"Same frozen evidence and model ID. No tools, odds or cross-arm context. "
            f"{TOKEN_BUDGET} maximum output tokens per model arm, split evenly across "
            "a new draft call and a reviewer call for the reviewed arm. "
            "Submit only forecasts for demonstrably unresolved events. "
            "If enabled, sample the exact market after all model arms seal and within five "
            "minutes of the shared cutoff. Missing quotes leave the pairing incomplete."
        ),
    )


def predict(http, model, instruction, packet, budget):
    payload = request_response(
        http,
        {
            "model": model,
            "input": input_messages(instruction, packet),
            "text": structured_format("event_forecast", ModelPrediction),
            "max_output_tokens": budget,
        },
        operation="the prospective experiment",
        missing_key="Set OPENAI_API_KEY to run model arms",
    )
    require(payload.get("model") == model, "Response model differs from the preregistered ID", 502)
    try:
        prediction = ModelPrediction.model_validate_json(response_text(payload))
        reference = payload["id"]
        usage = payload.get("usage") or {}
        if not isinstance(reference, str) or not reference or not isinstance(usage, dict):
            raise ValueError("Invalid response provenance")
    except (KeyError, TypeError, ValueError, ValidationError) as error:
        raise LedgerError(
            502, "Model output lacks a forecast or verifiable response identity"
        ) from error
    return prediction, reference, usage


def model_arm(http, arm, packet):
    instructions = {
        NATIVE: NATIVE_PROMPT,
        BLIND: SYSTEM + " " + INSTRUCTIONS["blind"],
        REVIEWED: SYSTEM + " " + INSTRUCTIONS["reviewed"],
    }
    budget = TOKEN_BUDGET
    draft_references = []
    usage = []
    if arm.protocol == REVIEWED:
        budget //= 2
        draft, draft_ref, draft_usage = predict(
            http, arm.model, instructions[BLIND], packet, budget
        )
        packet = {**packet, "draft": draft.model_dump()}
        draft_references.append(draft_ref)
        usage.append(draft_usage)
    prediction, session_ref, response_usage = predict(
        http, arm.model, instructions[arm.protocol], packet, budget
    )
    require(session_ref not in draft_references, "Reviewer must have a separate response ID", 502)
    usage.append(response_usage)
    provenance = json.dumps(
        {"model": arm.model, "draft_response_ids": draft_references, "usage": usage},
        ensure_ascii=False,
    )
    return SealedPrediction(
        probability=prediction.probability,
        rationale=f"{prediction.rationale[:7000]}\n\nResponse provenance: {provenance}",
        session_ref=session_ref,
    )


def market_arm(market, event, cutoff):
    quote = market.quote(event)
    earliest = datetime.fromisoformat(cutoff)
    midpoint = quote.midpoint
    require(
        earliest <= quote.observed_at <= earliest + MAX_QUOTE_SKEW,
        "Market quote is outside the matched window",
        409,
    )
    require(midpoint is not None, "No two-sided market quote", 409)
    bid = max(level.price for level in quote.yes.bids)
    ask = min(level.price for level in quote.yes.asks)
    return SealedPrediction(
        probability=midpoint,
        rationale=f"{event.market_url} | Yes bid {bid}, ask {ask} | {quote.observed_at.isoformat()}",
        session_ref=f"clob/{event.market_condition_id}/{quote.observed_at.isoformat()}",
    )


def require_blind_evidence(evidence):
    for item in evidence:
        host = (urlsplit(item["url"]).hostname or "").lower()
        require(
            not any(host == domain or host.endswith("." + domain) for domain in MARKET_DOMAINS),
            "Remove market-derived evidence from the forecast packet",
        )


def run(experiments, trial, slug, enrollment, http, market):
    ledger = experiments.ledger
    with ledger.connect() as guard:
        acquired = guard.execute(
            "SELECT pg_try_advisory_xact_lock(hashtextextended(%s, 0)) AS acquired",
            (f"kestrel-prospective-trial:{trial}:{slug}",),
        ).fetchone()["acquired"]
        require(acquired, "An experiment run is already in progress", 409)
        spec = ExperimentSpec.model_validate(experiments.experiment_row(guard, trial)["payload"])
        first = spec.arms[0]
        expected = trial_spec(
            first.model, spec.horizon_hours, spec.window_hours, len(spec.arms) == 4, spec.selection
        )
        require(spec == expected, "Trial does not match the runner's preregistered protocol", 409)
        event = Event.model_validate(ledger.get_event(guard, slug)["payload"])
        if len(spec.arms) == 4:
            require(
                all((event.market_condition_id, event.market_yes_token, event.market_no_token)),
                "Import the exact market contract before using a market trial",
            )
        existing = {
            row["arm"]: unpack(row)
            for row in guard.execute(
                """SELECT * FROM experiment_predictions
                   WHERE experiment_slug = %s AND event_slug = %s""",
                (trial, slug),
            )
        }
        if len(existing) == len(spec.arms):
            frozen = experiments.packet(trial, slug)
            require(
                frozen["evidence_ids"] == enrollment.model_dump(mode="json")["evidence_ids"],
                "Enrollment already has a frozen evidence packet",
                409,
            )
            return [existing[arm.name] for arm in spec.arms]
        require(
            os.environ.get("OPENAI_API_KEY")
            or all(arm.protocol == MARKET for arm in spec.arms if arm.name not in existing),
            "Set OPENAI_API_KEY to run model arms",
            503,
        )

        sources = guard.execute(
            "SELECT payload FROM evidence WHERE event_slug = %s AND id = ANY(%s)",
            (slug, enrollment.evidence_ids),
        ).fetchall()
        require_blind_evidence(row["payload"] for row in sources)
        frozen = experiments.enroll(trial, slug, enrollment)
        require_blind_evidence(frozen["evidence"])
        packet = {key: frozen[key] for key in ("event", "cutoff", "evidence")}
        for arm in spec.arms:
            if arm.name in existing:
                continue
            require(
                datetime.now(UTC) < datetime.fromisoformat(frozen["seal_by"]),
                "Sealing window closed",
                409,
            )
            ledger.require_open(guard, slug)
            prediction = (
                market_arm(market, event, frozen["cutoff"])
                if arm.protocol == MARKET
                else model_arm(http, arm, packet)
            )
            existing[arm.name] = experiments.submit(trial, slug, arm.name, prediction)
        return [existing[arm.name] for arm in spec.arms]


def main():
    parser = argparse.ArgumentParser(
        description="Run a preregistered prospective forecast comparison"
    )
    sub = parser.add_subparsers(dest="action", required=True)
    register = sub.add_parser("register")
    register.add_argument("trial")
    register.add_argument(
        "--model", required=True, help="Exact model ID returned by the Responses API"
    )
    register.add_argument("--horizon-hours", type=int, default=168)
    register.add_argument("--window-hours", type=int, default=24)
    register.add_argument("--market", action="store_true")
    register.add_argument("--universe", type=Path)
    register.add_argument("--universe-source")
    register.add_argument("--category-limit", type=int, default=10)
    select = sub.add_parser("select")
    select.add_argument("trial")
    select.add_argument("universe", type=Path)
    execute = sub.add_parser("run")
    execute.add_argument("trial")
    execute.add_argument("event")
    execute.add_argument("--evidence-id", type=UUID, action="append", default=[])
    report = sub.add_parser("report")
    report.add_argument("trial")
    args = parser.parse_args()
    dsn = os.environ.get("KESTREL_DATABASE_URL")
    if not dsn:
        parser.error("Set KESTREL_DATABASE_URL for the private ledger")
    experiments = Experiments(Ledger(dsn))
    slug = TypeAdapter(Slug)
    try:
        trial = slug.validate_python(args.trial)
        if args.action == "register":
            selection = None
            if args.universe or args.universe_source:
                if not args.universe or not args.universe_source:
                    parser.error("--universe and --universe-source must be provided together")
                universe = CandidateUniverse.model_validate_json(args.universe.read_text())
                selection = SelectionPolicy(
                    universe_sha256=universe.fingerprint(),
                    universe_source=args.universe_source,
                    max_per_category=args.category_limit,
                    markets_only=args.market,
                )
            spec = trial_spec(
                args.model, args.horizon_hours, args.window_hours, args.market, selection
            )
            output = experiments.register(trial, spec)
        elif args.action == "select":
            universe = CandidateUniverse.model_validate_json(args.universe.read_text())
            output = experiments.select(trial, universe)
        elif args.action == "run":
            enrollment = EnrollmentSpec(evidence_ids=args.evidence_id)
            with httpx.Client(timeout=65) as http:
                output = run(
                    experiments,
                    trial,
                    slug.validate_python(args.event),
                    enrollment,
                    http,
                    Polymarket(http),
                )
        else:
            output = experiments.report(trial)
            output["experiment"] = output["experiment"].model_dump(mode="json")
    except (OSError, ValidationError, LedgerError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(output, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
