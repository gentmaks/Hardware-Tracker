from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------- Jobs
class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company: str
    title: str
    team: str | None
    location: str | None
    url: str
    source: str
    category: str
    level: str
    role_score: float
    posted_at: datetime | None
    first_seen_at: datetime
    last_seen_at: datetime
    description_snippet: str | None
    highlights: list[str] | None
    is_prestige: bool
    is_active: bool


class JobPage(BaseModel):
    total: int
    items: list[JobOut]


# -------------------------------------------------------- Applications
class StatusEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    note: str | None
    occurred_at: datetime


class ApplicationCreate(BaseModel):
    company: str
    title: str
    url: str | None = None
    job_id: int | None = None
    status: str = "saved"
    resume_version: str | None = None
    notes: str | None = None
    applied_at: datetime | None = None


class ApplicationUpdate(BaseModel):
    company: str | None = None
    title: str | None = None
    url: str | None = None
    status: str | None = None
    resume_version: str | None = None
    notes: str | None = None
    applied_at: datetime | None = None


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int | None
    company: str
    title: str
    url: str | None
    status: str
    resume_version: str | None
    notes: str | None
    applied_at: datetime | None
    created_at: datetime
    updated_at: datetime
    history: list[StatusEventOut] = Field(default_factory=list)


# ----------------------------------------------------------- Prep
class ConceptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    cluster: str
    parent_id: int | None


class PrepQuestionCreate(BaseModel):
    title: str
    question_text: str | None = None
    answer_notes: str | None = None
    concepts: list[str] = Field(default_factory=list)
    cluster: str | None = None
    difficulty: str = "medium"
    external_source: str | None = None


class PrepQuestionUpdate(BaseModel):
    answer_notes: str | None = None
    confidence: int | None = Field(default=None, ge=0, le=3)


class PrepQuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    question_text: str | None
    answer_notes: str | None
    concepts: list[str] | None
    cluster: str | None
    difficulty: str
    confidence: int
    external_source: str | None
    times_reviewed: int
    last_reviewed_at: datetime | None


class DailyQuestionOut(BaseModel):
    day: str
    completed: bool
    question: PrepQuestionOut


# ----------------------------------------------------------- Stats
class SankeyNode(BaseModel):
    name: str


class SankeyLink(BaseModel):
    source: str
    target: str
    value: int


class SankeyData(BaseModel):
    nodes: list[SankeyNode]
    links: list[SankeyLink]


class StatsSummary(BaseModel):
    total_applications: int
    by_status: dict[str, int]
    per_week_last_8: list[dict]
    response_rate: float
    active_applications: int
