"""Canonical status pipeline for applications and helper utilities."""

from datetime import datetime, timezone

PIPELINE: list[str] = [
    "saved",
    "applied",
    "in_progress",
    "oa",
    "technical_interview",
    "onsite",
    "hiring_manager",
    "offer",
]

TERMINAL_STATUSES = {"offer", "rejected"}
ALL_STATUSES = set(PIPELINE) | TERMINAL_STATUSES

STATUS_LABELS: dict[str, str] = {
    "saved": "Saved",
    "applied": "Applied",
    "in_progress": "In Progress",
    "oa": "OA",
    "technical_interview": "Technical Interview",
    "onsite": "Onsite",
    "hiring_manager": "Hiring Manager",
    "offer": "Offer",
    "rejected": "Rejected",
}


def normalize_status(raw: str | None) -> str:
    """Map user input to a canonical status slug; raises on unknown values."""
    if not raw:
        return "saved"
    slug = raw.strip().lower().replace(" ", "_").replace("-", "_")
    aliases = {
        "new": "saved",
        "applied": "applied",
        "submitted": "applied",
        "inprogress": "in_progress",
        "online_assessment": "oa",
        "assessment": "oa",
        "tech_interview": "technical_interview",
        "interview": "technical_interview",
        "final_round": "onsite",
        "hm": "hiring_manager",
        "rejection": "rejected",
        "declined": "rejected",
    }
    slug = aliases.get(slug, slug)
    if slug not in ALL_STATUSES:
        raise ValueError(f"Unknown status: {raw!r}. Valid: {sorted(ALL_STATUSES)}")
    return slug


def stage_index(status: str) -> int:
    try:
        return PIPELINE.index(status)
    except ValueError:
        # rejected sits at the end of the funnel for Sankey purposes
        return len(PIPELINE)


def utcnow_iso() -> datetime:
    return datetime.now(timezone.utc)
