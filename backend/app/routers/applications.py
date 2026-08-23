from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..db import get_db
from ..models import Application, StatusEvent
from ..schemas import ApplicationCreate, ApplicationOut, ApplicationUpdate
from ..statuses import normalize_status, stage_index

router = APIRouter(prefix="/applications", tags=["applications"])


def _get(db: Session, application_id: int) -> Application:
    app = (
        db.scalars(
            select(Application)
            .options(joinedload(Application.history))
            .where(Application.id == application_id)
        )
        .unique()
        .first()
    )
    if not app:
        raise HTTPException(404, "Application not found")
    return app


@router.get("", response_model=list[ApplicationOut])
def list_applications(
    status: str | None = None,
    db: Session = Depends(get_db),
) -> list[ApplicationOut]:
    stmt = select(Application).options(joinedload(Application.history))
    if status:
        stmt = stmt.where(Application.status == normalize_status(status))
    stmt = stmt.order_by(Application.updated_at.desc())
    rows = db.scalars(stmt).unique().all()
    return [ApplicationOut.model_validate(a) for a in rows]


@router.post("", response_model=ApplicationOut, status_code=201)
def create_application(payload: ApplicationCreate, db: Session = Depends(get_db)) -> ApplicationOut:
    status = normalize_status(payload.status)
    app = Application(
        company=payload.company.strip(),
        title=payload.title.strip(),
        url=payload.url,
        job_id=payload.job_id,
        status=status,
        resume_version=payload.resume_version,
        notes=payload.notes,
        applied_at=payload.applied_at if payload.applied_at else None,
    )
    app.history.append(StatusEvent(status=status, note="created"))
    db.add(app)
    db.commit()
    return ApplicationOut.model_validate(_get(db, app.id))


@router.patch("/{application_id}", response_model=ApplicationOut)
def update_application(
    application_id: int, payload: ApplicationUpdate, db: Session = Depends(get_db)
) -> ApplicationOut:
    app = _get(db, application_id)
    data = payload.model_dump(exclude_unset=True)

    new_status = data.pop("status", None)
    if new_status is not None:
        canonical = normalize_status(new_status)
        if canonical != app.status:
            # Only allow forward moves through the funnel; rejection allowed anytime.
            if canonical != "rejected" and stage_index(canonical) < stage_index(app.status):
                raise HTTPException(
                    400,
                    f"Cannot move backwards from {app.status} to {canonical}; "
                    "set status to 'rejected' instead.",
                )
            app.status = canonical
            app.history.append(StatusEvent(status=canonical))

    if "applied_at" in data and data["applied_at"] is None and app.applied_at is None and (
        app.status != "saved"
    ):
        from ..db import utcnow

        app.applied_at = utcnow()

    for field, value in data.items():
        setattr(app, field, value)

    db.commit()
    return ApplicationOut.model_validate(_get(db, app.id))


@router.delete("/{application_id}", status_code=204)
def delete_application(application_id: int, db: Session = Depends(get_db)) -> None:
    app = _get(db, application_id)
    db.delete(app)
    db.commit()
