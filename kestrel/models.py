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
)

Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=80)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]
Probability = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
PositiveRatio = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Stage = Literal["blind", "reviewed", "market", "combined"]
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


class Resolution(Input):
    outcome: Outcome
    effective_at: AwareDatetime
    source_url: HttpUrl
    rationale: Note
