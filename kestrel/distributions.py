from datetime import UTC, datetime
from math import log
from statistics import fmean
from typing import Annotated, Literal

from psycopg.types.json import Jsonb
from pydantic import AwareDatetime, Field, HttpUrl, model_validator

from .calibration import LOG_LOSS_EPSILON
from .ledger import require, saved, unpack
from .models import Input, Note, Probability, ShortText

Price = Annotated[float, Field(ge=-1e100, le=1e100, allow_inf_nan=False)]
QUANTILES = (0.1, 0.5, 0.9)


class Target(Input):
    question: ShortText
    rules: Note
    resolution_sources: list[HttpUrl] = Field(min_length=1, max_length=10)


class PriceTarget(Target):
    kind: Literal["price"]
    instrument: ShortText
    unit: ShortText
    price_at: AwareDatetime


class TimingTarget(Target):
    kind: Literal["timing"]
    cutoffs: list[AwareDatetime] = Field(min_length=2, max_length=24)

    @model_validator(mode="after")
    def validate_cutoffs(self):
        self.cutoffs = [date.astimezone(UTC) for date in self.cutoffs]
        if self.cutoffs != sorted(set(self.cutoffs)):
            raise ValueError("Timing cutoffs must strictly increase")
        return self


DistributionTarget = Annotated[PriceTarget | TimingTarget, Field(discriminator="kind")]


class ForecastSpec(Input):
    as_of: AwareDatetime
    method: ShortText
    rationale: Note
    evidence_sources: list[HttpUrl] = Field(default_factory=list, max_length=30)


class PriceForecast(ForecastSpec):
    kind: Literal["price"]
    p10: Price
    p50: Price
    p90: Price

    @model_validator(mode="after")
    def validate_quantiles(self):
        if not self.p10 <= self.p50 <= self.p90:
            raise ValueError("Price quantiles must be ordered P10, P50, P90")
        return self


class TimingForecast(ForecastSpec):
    kind: Literal["timing"]
    cumulative: list[Probability] = Field(min_length=2, max_length=24)

    @model_validator(mode="after")
    def validate_cdf(self):
        if self.cumulative != sorted(self.cumulative):
            raise ValueError("Cumulative event probabilities must be nondecreasing")
        return self


DistributionForecast = Annotated[PriceForecast | TimingForecast, Field(discriminator="kind")]


class ResolutionSpec(Input):
    observed_at: AwareDatetime
    source_url: HttpUrl
    rationale: Note


class PriceResolution(ResolutionSpec):
    kind: Literal["price"]
    value: Price


class TimingResolution(ResolutionSpec):
    kind: Literal["timing"]
    occurred_at: AwareDatetime | None


class VoidResolution(ResolutionSpec):
    kind: Literal["void"]


DistributionResolution = Annotated[
    PriceResolution | TimingResolution | VoidResolution, Field(discriminator="kind")
]


def first_cutoff(target):
    return datetime.fromisoformat(
        target["price_at"] if target["kind"] == "price" else target["cutoffs"][0]
    )


class Distributions:
    def __init__(self, ledger):
        self.ledger = ledger

    @staticmethod
    def target(conn, slug, *, lock=False):
        query = "SELECT * FROM distribution_targets WHERE slug = %s"
        if lock:
            query += " FOR UPDATE"
        target = conn.execute(query, (slug,)).fetchone()
        require(target is not None, "Distribution target not found", 404)
        return target

    def list(self, limit, offset):
        with self.ledger.connect() as conn:
            return [
                unpack(row)
                for row in conn.execute(
                    """SELECT * FROM distribution_targets
                   ORDER BY created_at DESC, slug LIMIT %s OFFSET %s""",
                    (limit, offset),
                )
            ]

    def register(self, slug, spec):
        payload = spec.model_dump(mode="json")
        with self.ledger.connect() as conn:
            row = conn.execute(
                """INSERT INTO distribution_targets (slug,payload) VALUES (%s,%s)
                   ON CONFLICT DO NOTHING RETURNING *""",
                (slug, Jsonb(payload)),
            ).fetchone()
            return unpack(row) if row else saved(self.target(conn, slug), payload).data

    def seal(self, slug, forecast_id, spec):
        payload = spec.model_dump(mode="json")
        with self.ledger.connect() as conn:
            target = self.target(conn, slug, lock=True)["payload"]
            existing = conn.execute(
                "SELECT * FROM distribution_forecasts WHERE target_slug = %s AND id = %s",
                (slug, forecast_id),
            ).fetchone()
            if existing:
                return saved(existing, payload).data
            require(spec.kind == target["kind"], "Forecast and target types must match")
            if isinstance(spec, TimingForecast):
                require(
                    len(spec.cumulative) == len(target["cutoffs"]),
                    "Supply one cumulative probability per cutoff",
                )
            require(self.resolution(conn, slug) is None, "Distribution target is settled", 409)
            now = conn.execute("SELECT clock_timestamp() AS now").fetchone()["now"]
            require(
                spec.as_of <= now < first_cutoff(target), "Forecast is outside the sealing window"
            )
            return unpack(
                conn.execute(
                    """INSERT INTO distribution_forecasts (target_slug,id,payload,recorded_at)
                   VALUES (%s,%s,%s,%s) RETURNING *""",
                    (slug, forecast_id, Jsonb(payload), now),
                ).fetchone()
            )

    @staticmethod
    def resolution(conn, slug):
        return conn.execute(
            "SELECT * FROM distribution_resolutions WHERE target_slug = %s", (slug,)
        ).fetchone()

    def resolve(self, slug, spec):
        payload = spec.model_dump(mode="json")
        with self.ledger.connect() as conn:
            target = self.target(conn, slug, lock=True)["payload"]
            existing = self.resolution(conn, slug)
            if existing:
                return saved(existing, payload).data
            require(spec.kind in (target["kind"], "void"), "Resolution and target types must match")
            now = conn.execute("SELECT clock_timestamp() AS now").fetchone()["now"]
            require(spec.observed_at <= now, "Outcome observation cannot be future-dated")
            if isinstance(spec, PriceResolution):
                require(
                    first_cutoff(target) <= spec.observed_at,
                    "The price fixing is not yet observable",
                )
            if isinstance(spec, TimingResolution):
                last = datetime.fromisoformat(target["cutoffs"][-1])
                if spec.occurred_at is None:
                    require(last <= spec.observed_at, "No occurrence requires the final cutoff")
                else:
                    require(
                        spec.occurred_at <= min(last, spec.observed_at),
                        "Occurrence must be observed by the declared horizon",
                    )
            return unpack(
                conn.execute(
                    """INSERT INTO distribution_resolutions (target_slug,payload)
                   VALUES (%s,%s) RETURNING *""",
                    (slug, Jsonb(payload)),
                ).fetchone()
            )

    def timeline(self, slug):
        with self.ledger.connect() as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            target = unpack(self.target(conn, slug))
            forecasts = [
                unpack(row)
                for row in conn.execute(
                    """SELECT * FROM distribution_forecasts WHERE target_slug = %s
                   ORDER BY recorded_at,id""",
                    (slug,),
                )
            ]
            result = self.resolution(conn, slug)
        resolution = unpack(result) if result else None
        return {
            "target": target,
            "forecasts": forecasts,
            "resolution": resolution,
            "scores": score_distributions(target, forecasts, resolution),
        }


def price_score(forecast, actual):
    estimates = [forecast[key] for key in ("p10", "p50", "p90")]
    errors = [
        (level if actual >= estimate else 1 - level) * abs(actual - estimate)
        for level, estimate in zip(QUANTILES, estimates, strict=True)
    ]
    return {
        "pinball": dict(zip(("p10", "p50", "p90"), errors, strict=True)),
        "mean_pinball": fmean(errors),
        "central_80_covered": estimates[0] <= actual <= estimates[-1],
        "central_80_width": estimates[-1] - estimates[0],
    }


def timing_score(cutoffs, cumulative, occurred):
    cutoffs = [datetime.fromisoformat(value) for value in cutoffs]
    occurrence = datetime.fromisoformat(occurred) if occurred is not None else None
    bucket = next(
        (i for i, cutoff in enumerate(cutoffs) if occurrence is not None and occurrence <= cutoff),
        len(cutoffs),
    )
    bounds = [0.0, *cumulative, 1.0]
    mass = bounds[bucket + 1] - bounds[bucket]
    return {
        "ranked_probability_score": sum(
            (chance - int(bucket <= i)) ** 2 for i, chance in enumerate(cumulative)
        ),
        "actual_bucket": bucket,
        "bucket_log_loss": -log(max(LOG_LOSS_EPSILON, mass)),
    }


def score_distributions(target, forecasts, resolution):
    if not resolution or resolution["kind"] == "void":
        return []
    observed = datetime.fromisoformat(resolution["observed_at"])
    scores = []
    for forecast in forecasts:
        if max(forecast["recorded_at"], datetime.fromisoformat(forecast["as_of"])) >= observed:
            continue
        metrics = (
            price_score(forecast, resolution["value"])
            if target["kind"] == "price"
            else timing_score(target["cutoffs"], forecast["cumulative"], resolution["occurred_at"])
        )
        scores.append({"forecast_id": forecast["id"], **metrics})
    return scores
