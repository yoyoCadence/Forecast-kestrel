from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    StringConstraints,
    field_validator,
    model_validator,
)

Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=80)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]
Probability = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
PositiveRatio = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Stage = Literal["blind", "reviewed", "market", "combined", "bayesian", "calibrated"]
Mode = Literal["live", "legacy", "replay"]
Outcome = Literal["yes", "no", "void"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("*", mode="after")
    @classmethod
    def normalize_timestamps(cls, value):
        return value.astimezone(UTC) if isinstance(value, datetime) else value


class Event(Input):
    slug: Slug
    question: ShortText
    deadline: AwareDatetime
    rules: Note
    resolution_sources: list[HttpUrl] = Field(min_length=1, max_length=10)
    category: Slug
    group: Slug
    market_url: HttpUrl | None = None
    market_condition_id: ShortText | None = None
    market_yes_token: ShortText | None = None
    market_no_token: ShortText | None = None


class Evidence(Input):
    id: UUID
    url: HttpUrl
    title: ShortText
    summary: Note
    source_cluster: Slug
    available_at: AwareDatetime


class Forecast(Input):
    id: UUID
    stage: Stage
    mode: Mode = "live"
    as_of: AwareDatetime
    probability: Probability
    rationale: Note
    method: ShortText
    evidence_ids: list[UUID] = Field(default_factory=list, max_length=100)
    parent_id: UUID | None = None
    likelihood_ratio: PositiveRatio | None = None
    run_id: UUID | None = None


class ResolutionTimes(Input):
    effective_at: AwareDatetime
    observed_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def validate_observation(self):
        if self.observed_at is not None and self.observed_at > self.effective_at:
            raise ValueError("Outcome observation must be no later than the effective time")
        return self


class Resolution(ResolutionTimes):
    outcome: Outcome
    source_url: HttpUrl
    rationale: Note


def outcome_known_at(resolution):
    return datetime.fromisoformat(resolution.get("observed_at") or resolution["effective_at"])


class MarketImport(Input):
    url: HttpUrl
    slug: Slug
    category: Slug
    group: Slug
    deadline: AwareDatetime


class BookLevel(Input):
    price: Annotated[float, Field(gt=0, lt=1)]
    size: PositiveRatio


class OrderBook(Input):
    bids: list[BookLevel]
    asks: list[BookLevel]


class MarketQuote(Input):
    observed_at: AwareDatetime
    yes: OrderBook
    no: OrderBook

    @property
    def midpoint(self):
        if not self.yes.bids or not self.yes.asks:
            return None
        bid = max(level.price for level in self.yes.bids)
        ask = min(level.price for level in self.yes.asks)
        return (bid + ask) / 2 if bid <= ask else None


class ModelPrediction(Input):
    probability: Probability
    rationale: Note


class ReplayMarket(Input):
    id: UUID
    as_of: AwareDatetime


class MarketSettlement(ResolutionTimes):
    rationale: Note
    source_url: HttpUrl | None = None


class MarketResolutionCheck(Input):
    status: Literal["provider_pending", "verified", "requires_review", "provider_unavailable"]
    reason: ShortText
    outcome: Literal["yes", "no"] | None = None
    provider_closed_at: AwareDatetime | None = None
    condition_id: ShortText


class BayesUpdate(Input):
    id: UUID
    parent_id: UUID
    as_of: AwareDatetime
    likelihood_ratio: PositiveRatio
    evidence_ids: list[UUID] = Field(min_length=1, max_length=100)
    rationale: Note


class PaperSpec(Input):
    shares: Annotated[float, Field(gt=0, le=100000)]
    fee_bps: Annotated[float, Field(ge=0, le=10000)]
    min_edge: Probability = 0.03
