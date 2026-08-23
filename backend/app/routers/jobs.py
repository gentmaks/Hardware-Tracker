from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Application, Job, StatusEvent
from ..schemas import ApplicationOut, JobOut, JobPage
from ..statuses import normalize_status

router = APIRouter(prefix="/jobs", tags=["jobs"])

CATEGORY_MAP = {
    "fpga": "fpga",
    "design_verification": "design_verification",
    "dv": "design_verification",
    "chip_design": "chip_design",
    "hardware_other": "hardware_other",
}

LEVEL_MAP = {"intern": "intern", "new_grad": "new_grad", "experienced": "experienced"}


@router.get("", response_model=JobPage)
def list_jobs(
    q: str | None = Query(None, description="Free-text search over company/title/team"),
    category: str | None = Query(None, description="fpga|design_verification|chip_design"),
    level: str | None = Query(None, description="intern|new_grad"),
    company: str | None = None,
    active_only: bool = True,
    prestige_only: bool = False,
    since_days: int | None = Query(None, ge=1, le=365),
    sort: str = Query("newest", pattern="^(newest|score|company)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = 0,
    db: Session = Depends(get_db),
) -> JobPage:
    stmt = select(Job)

    if active_only:
        stmt = stmt.where(Job.is_active.is_(True))
    if prestige_only:
        stmt = stmt.where(Job.is_prestige.is_(True))
    if category:
        cat = CATEGORY_MAP.get(category.lower())
        if not cat:
            raise HTTPException(400, f"Unknown category {category!r}")
        stmt = stmt.where(Job.category == cat)
    if level:
        lvl = LEVEL_MAP.get(level.lower())
        if not lvl:
            raise HTTPException(400, f"Unknown level {level!r}")
        stmt = stmt.where(Job.level == lvl)
    if company:
        stmt = stmt.where(func.lower(Job.company) == company.lower())
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Job.company).like(like),
                func.lower(Job.title).like(like),
                func.lower(func.coalesce(Job.team, "")).like(like),
            )
        )
    if since_days:
        cutoff = datetime.utcnow().replace(tzinfo=None) - timedelta(days=since_days)
        stmt = stmt.where(func.coalesce(Job.posted_at, Job.first_seen_at) >= cutoff)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    order_by = {
        "newest": func.coalesce(Job.posted_at, Job.first_seen_at).desc(),
        "score": Job.role_score.desc(),
        "company": Job.company.asc(),
    }[sort]
    rows = db.scalars(stmt.order_by(order_by).limit(limit).offset(offset)).all()
    return JobPage(total=total, items=[JobOut.model_validate(r) for r in rows])


@router.get("/companies")
def list_companies(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.execute(
        select(Job.company, func.count().label("n"))
        .where(Job.is_active.is_(True))
        .group_by(Job.company)
        .order_by(func.count().desc())
    ).all()
    return [{"company": c, "job_count": n} for c, n in rows]


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)) -> JobOut:
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return JobOut.model_validate(job)


@router.delete("/{job_id}")
def hide_job(job_id: int, db: Session = Depends(get_db)) -> dict:
    """Soft-hide a posting the user isn't interested in (stays out of the feed)."""
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    job.is_active = False
    db.commit()
    return {"ok": True}


@router.post("/{job_id}/track", response_model=ApplicationOut, status_code=201)
def track_job(job_id: int, db: Session = Depends(get_db)) -> Application:
    """Create an application entry from a scraped job."""
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    app = Application(
        job_id=job.id,
        company=job.company,
        title=job.title,
        url=job.url,
        status="saved",
    )
    app.history.append(StatusEvent(status="saved"))
    # If a saved application already exists for this job, don't duplicate.
    existing = db.scalar(select(Application).where(Application.job_id == job.id))
    if existing:
        return existing
    db.add(app)
    db.commit()
    db.refresh(app)
    return app
