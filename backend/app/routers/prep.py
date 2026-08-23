from datetime import date as date_cls
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db, utcnow
from ..models import Concept, DailyQuestionLog, PrepQuestion
from ..schemas import (
    ConceptOut,
    DailyQuestionOut,
    PrepQuestionCreate,
    PrepQuestionOut,
    PrepQuestionUpdate,
)

router = APIRouter(prefix="/prep", tags=["prep"])


# ------------------------------------------------------------- Concepts
@router.get("/concepts", response_model=list[ConceptOut])
def list_concepts(db: Session = Depends(get_db)) -> list[ConceptOut]:
    rows = db.scalars(select(Concept)).all()
    return [ConceptOut.model_validate(c) for c in rows]


@router.post("/concepts", response_model=ConceptOut, status_code=201)
def create_concept(
    name: str, cluster: str, parent_id: int | None = None, db: Session = Depends(get_db)
) -> ConceptOut:
    existing = db.scalar(select(Concept).where(Concept.name == name))
    if existing:
        return ConceptOut.model_validate(existing)
    concept = Concept(name=name, cluster=cluster, parent_id=parent_id)
    db.add(concept)
    db.commit()
    db.refresh(concept)
    return ConceptOut.model_validate(concept)


@router.get("/concepts/graph")
def concept_graph(db: Session = Depends(get_db)) -> dict:
    """Nodes + links for the interactive concept map.

    Nodes: concepts (with aggregate mastery) and questions.
    Links: question -> each of its concepts.
    """
    questions = db.scalars(select(PrepQuestion)).all()

    concept_stats: dict[str, dict] = {}
    nodes: list[dict] = []
    links: list[dict] = []

    for q in questions:
        nodes.append(
            {
                "id": f"q{q.id}",
                "kind": "question",
                "name": q.title,
                "cluster": q.cluster or "General",
                "difficulty": q.difficulty,
                "confidence": q.confidence,
            }
        )
        for c in q.concepts or []:
            stats = concept_stats.setdefault(c, {"confidences": [], "cluster": None})
            stats["confidences"].append(q.confidence)
            if stats["cluster"] is None:
                row = db.scalar(select(Concept).where(Concept.name == c))
                stats["cluster"] = row.cluster if row else (q.cluster or "General")
            links.append({"source": f"q{q.id}", "target": f"c:{c}"})

    for name, stats in sorted(concept_stats.items()):
        scores = stats["confidences"]
        nodes.append(
            {
                "id": f"c:{name}",
                "kind": "concept",
                "name": name,
                "cluster": stats["cluster"],
                "avg_confidence": round(sum(scores) / len(scores), 2),
                "question_count": len(scores),
            }
        )

    return {"nodes": nodes, "links": links}


# ------------------------------------------------------------ Questions
@router.get("/questions", response_model=list[PrepQuestionOut])
def list_questions(
    cluster: str | None = None,
    concept: str | None = None,
    max_confidence: int | None = Query(None, ge=0, le=3),
    limit: int = Query(200, ge=1, le=1000),
    offset: int = 0,
    db: Session = Depends(get_db),
) -> list[PrepQuestionOut]:
    stmt = select(PrepQuestion)
    if cluster:
        stmt = stmt.where(PrepQuestion.cluster == cluster)
    if max_confidence is not None:
        stmt = stmt.where(PrepQuestion.confidence <= max_confidence)
    if concept:
        stmt = stmt.where(func.lower(PrepQuestion.concepts).like(f'%"{concept.lower()}"%'))
    stmt = stmt.order_by(PrepQuestion.confidence.asc(), PrepQuestion.id.asc())
    rows = db.scalars(stmt.limit(limit).offset(offset)).all()
    return [PrepQuestionOut.model_validate(r) for r in rows]


@router.get("/questions/daily", response_model=DailyQuestionOut)
def daily_question(db: Session = Depends(get_db)) -> DailyQuestionOut:
    """Deterministic daily pick: unseen first, then lowest-confidence review-due."""
    tz = ZoneInfo(get_settings().daily_question_timezone)
    day = datetime.now(tz).date().isoformat()

    log = db.scalar(select(DailyQuestionLog).where(DailyQuestionLog.day == day))
    if log:
        q = db.get(PrepQuestion, log.question_id)
        return DailyQuestionOut(
            day=day, completed=log.completed, question=PrepQuestionOut.model_validate(q)
        )

    candidates = db.scalars(
        select(PrepQuestion).order_by(
            PrepQuestion.confidence.asc(),
            PrepQuestion.last_reviewed_at.asc().nullsfirst(),
            PrepQuestion.id.asc(),
        )
    ).all()
    if not candidates:
        raise HTTPException(404, "No prep questions seeded yet")

    # Rotate through the least-confident pool so the pick varies day to day.
    pool_size = min(len(candidates), max(5, len(candidates) // 10))
    seed = int(day.replace("-", ""))
    q = candidates[seed % pool_size]

    log = DailyQuestionLog(day=day, question_id=q.id, completed=False)
    db.add(log)
    q.last_reviewed_at = utcnow()
    q.times_reviewed += 1
    db.commit()
    return DailyQuestionOut(day=day, completed=False, question=PrepQuestionOut.model_validate(q))


@router.post("/questions/{question_id}/review", response_model=PrepQuestionOut)
def mark_reviewed(
    question_id: int,
    confidence: int = Query(..., ge=0, le=3),
    db: Session = Depends(get_db),
) -> PrepQuestionOut:
    q = db.get(PrepQuestion, question_id)
    if not q:
        raise HTTPException(404, "Question not found")
    q.confidence = confidence
    q.last_reviewed_at = utcnow()
    q.times_reviewed += 1

    tz = ZoneInfo(get_settings().daily_question_timezone)
    today = datetime.now(tz).date().isoformat()
    log = db.scalar(select(DailyQuestionLog).where(DailyQuestionLog.day == today))
    if log and log.question_id == question_id:
        log.completed = True

    db.commit()
    db.refresh(q)
    return PrepQuestionOut.model_validate(q)


@router.patch("/questions/{question_id}", response_model=PrepQuestionOut)
def update_question(
    question_id: int, payload: PrepQuestionUpdate, db: Session = Depends(get_db)
) -> PrepQuestionOut:
    q = db.get(PrepQuestion, question_id)
    if not q:
        raise HTTPException(404, "Question not found")
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(q, field, value)
    db.commit()
    db.refresh(q)
    return PrepQuestionOut.model_validate(q)


@router.post("/questions", response_model=PrepQuestionOut, status_code=201)
def create_question(payload: PrepQuestionCreate, db: Session = Depends(get_db)) -> PrepQuestionOut:
    existing = db.scalar(select(PrepQuestion).where(PrepQuestion.title == payload.title))
    if existing:
        return PrepQuestionOut.model_validate(existing)

    _ensure_concepts(db, payload.concepts, payload.cluster or "General")
    cluster = payload.cluster or _infer_cluster(payload.concepts, db)
    q = PrepQuestion(
        title=payload.title,
        question_text=payload.question_text,
        answer_notes=payload.answer_notes,
        concepts=payload.concepts,
        cluster=cluster,
        difficulty=payload.difficulty,
        external_source=payload.external_source,
    )
    db.add(q)
    db.commit()
    db.refresh(q)
    return PrepQuestionOut.model_validate(q)


def _infer_cluster(concepts: list[str], db: Session) -> str:
    if not concepts:
        return "General"
    row = db.scalar(select(Concept).where(Concept.name.in_(concepts)))
    return row.cluster if row else "General"


def _ensure_concepts(db: Session, names: list[str], default_cluster: str) -> None:
    existing = {c.name for c in db.scalars(select(Concept)).all()}
    for name in names:
        if name not in existing:
            db.add(Concept(name=name, cluster=default_cluster))
            existing.add(name)
    db.flush()


# ------------------------------------------------------------- Clusters
@router.get("/clusters")
def list_clusters(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.execute(
        select(
            func.coalesce(PrepQuestion.cluster, "General").label("cluster"),
            func.count(),
            func.avg(PrepQuestion.confidence),
        )
        .group_by(func.coalesce(PrepQuestion.cluster, "General"))
        .order_by(func.count().desc())
    ).all()
    return [
        {"cluster": c, "question_count": n, "avg_confidence": round(float(a or 0), 2)}
        for c, n, a in rows
    ]
