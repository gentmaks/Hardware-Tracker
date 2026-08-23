from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from ..db import get_db
from ..models import Application
from ..schemas import SankeyData, SankeyLink, SankeyNode, StatsSummary
from ..statuses import PIPELINE, TERMINAL_STATUSES, stage_index

router = APIRouter(prefix="/stats", tags=["stats"])

# Funnel order for the Sankey; rejected is the sink alongside offer.
FUNNEL = [*PIPELINE, "rejected"]
SINK = "no_response"


@router.get("/summary", response_model=StatsSummary)
def summary(db: Session = Depends(get_db)) -> StatsSummary:
    rows = db.execute(select(Application.status, func.count()).group_by(Application.status)).all()
    by_status = {status: n for status, n in rows}

    total = sum(by_status.values())
    terminal = sum(by_status.get(s, 0) for s in TERMINAL_STATUSES)
    responded = terminal + sum(
        by_status.get(s, 0) for s in ("oa", "technical_interview", "onsite", "hiring_manager")
    )

    # Applications per week for the last 8 weeks.
    now = datetime.utcnow()
    week_start = now - timedelta(days=now.weekday() + 7 * 7)
    per_week_rows = db.execute(
        select(func.strftime("%Y-%W", Application.applied_at), func.count())
        .where(Application.applied_at.is_not(None), Application.applied_at >= week_start)
        .group_by(func.strftime("%Y-%W", Application.applied_at))
    ).all()
    per_week_map = {week: n for week, n in per_week_rows}
    per_week = []
    for i in range(8):
        start = week_start + timedelta(days=7 * i)
        key = start.strftime("%Y-%W")
        per_week.append({"week_start": start.date().isoformat(), "count": per_week_map.get(key, 0)})

    return StatsSummary(
        total_applications=total,
        by_status=by_status,
        per_week_last_8=per_week,
        response_rate=round(responded / total, 3) if total else 0.0,
        active_applications=total - terminal,
    )


@router.get("/sankey", response_model=SankeyData)
def sankey(db: Session = Depends(get_db)) -> SankeyData:
    """Application funnel as a Sankey graph.

    Each application's status history is replayed to reconstruct every stage
    it reached, producing flows between consecutive stages. Applications whose
    latest stage is non-terminal flow into a `no_response` bucket so partial
    progress stays visible.
    """
    apps = (
        db.scalars(select(Application).options(joinedload(Application.history))).unique().all()
    )

    link_counts: dict[tuple[str, str], int] = {}

    for app in apps:
        stages = sorted({stage_index(e.status) for e in app.history} | {stage_index(app.status)})
        if not stages:
            continue
        for i in range(len(stages) - 1):
            key = (FUNNEL[stages[i]], FUNNEL[stages[i + 1]])
            link_counts[key] = link_counts.get(key, 0) + 1

        last_name = FUNNEL[stages[-1]]
        if last_name not in TERMINAL_STATUSES:
            key = (last_name, SINK)
            link_counts[key] = link_counts.get(key, 0) + 1

    all_nodes = FUNNEL + [SINK]
    used_nodes = {n for src, dst in link_counts for n in (src, dst)}
    node_list = [n for n in all_nodes if n in used_nodes]

    def label(slug: str) -> str:
        if slug == "oa":
            return "OA"
        return slug.replace("_", " ").title()

    return SankeyData(
        nodes=[SankeyNode(name=label(n)) for n in node_list],
        links=[
            SankeyLink(source=label(src), target=label(dst), value=value)
            for (src, dst), value in link_counts.items()
        ],
    )
