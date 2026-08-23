from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base, utcnow


class Job(Base):
    """A scraped posting that matched our FPGA / chip-DV / design filters."""

    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("dedupe_hash", name="uq_jobs_dedupe_hash"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company: Mapped[str] = mapped_column(String(120), index=True)
    title: Mapped[str] = mapped_column(String(300))
    team: Mapped[str | None] = mapped_column(String(200))
    location: Mapped[str | None] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(Text)

    # greenhouse | lever | workday | other
    source: Mapped[str] = mapped_column(String(40), index=True)

    # fpga | design_verification | chip_design | hardware_other
    category: Mapped[str] = mapped_column(String(40), index=True)
    # intern | new_grad | experienced
    level: Mapped[str] = mapped_column(String(20), index=True)

    role_score: Mapped[float] = mapped_column(Float, default=0.0)

    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    description_snippet: Mapped[str | None] = mapped_column(Text)
    highlights: Mapped[list | None] = mapped_column(JSON, default=list)
    is_prestige: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    dedupe_hash: Mapped[str] = mapped_column(String(64))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)


class Application(Base):
    """One job application the user has (or plans to) submit."""

    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"))

    company: Mapped[str] = mapped_column(String(120))
    title: Mapped[str] = mapped_column(String(300))
    url: Mapped[str | None] = mapped_column(Text)

    # saved | applied | in_progress | oa | technical_interview | onsite |
    # hiring_manager | offer | rejected
    status: Mapped[str] = mapped_column(String(32), default="saved", index=True)

    resume_version: Mapped[str | None] = mapped_column(String(120))
    notes: Mapped[str | None] = mapped_column(Text)

    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    job: Mapped[Job | None] = relationship()
    history: Mapped[list["StatusEvent"]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="StatusEvent.occurred_at",
    )


class StatusEvent(Base):
    """Immutable log entry for each status transition of an application."""

    __tablename__ = "status_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(32))
    note: Mapped[str | None] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    application: Mapped[Application] = relationship(back_populates="history")


class Concept(Base):
    """Node in the interview-prep concept map."""

    __tablename__ = "concepts"
    __table_args__ = (UniqueConstraint("name", name="uq_concepts_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    cluster: Mapped[str] = mapped_column(String(80), index=True)  # e.g. "RTL & Digital Design"
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("concepts.id", ondelete="SET NULL"))

    parent: Mapped["Concept | None"] = relationship(remote_side=[id])


class PrepQuestion(Base):
    """A technical interview question tied to one or more concepts."""

    __tablename__ = "prep_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    question_text: Mapped[str | None] = mapped_column(Text)
    answer_notes: Mapped[str | None] = mapped_column(Text)

    concepts: Mapped[list | None] = mapped_column(JSON, default=list)  # concept names
    cluster: Mapped[str | None] = mapped_column(String(80), index=True)

    # easy | medium | hard
    difficulty: Mapped[str] = mapped_column(String(10), default="medium")
    # 0 unseen .. 3 mastered
    confidence: Mapped[int] = mapped_column(Integer, default=0, index=True)

    external_source: Mapped[str | None] = mapped_column(String(300))
    times_reviewed: Mapped[int] = mapped_column(Integer, default=0)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (UniqueConstraint("title", name="uq_prep_questions_title"),)


class DailyQuestionLog(Base):
    """Which question was served on which day, and whether it was completed."""

    __tablename__ = "daily_question_log"
    __table_args__ = (UniqueConstraint("day", name="uq_daily_question_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    day: Mapped[str] = mapped_column(String(10))  # YYYY-MM-DD
    question_id: Mapped[int] = mapped_column(ForeignKey("prep_questions.id", ondelete="CASCADE"))
    completed: Mapped[bool] = mapped_column(Boolean, default=False)

    question: Mapped[PrepQuestion] = relationship()
