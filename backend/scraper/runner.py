"""Scraper orchestrator: fetch all configured sources concurrently, classify,
dedupe, and upsert into the shared database.

Usage:
    python -m scraper.runner                 # full run
    python -m scraper.runner --dry-run       # fetch + classify, no DB writes
    python -m scraper.runner --validate      # check each source returns data
    python -m scraper.runner --only NVIDIA,AMD
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import Base, create_db_engine, init_db, utcnow  # noqa: E402
from app.models import Job  # noqa: E402
from scraper.classifier import Classification, classify, extract_highlights  # noqa: E402
from scraper.dedupe import ExistingJob, is_duplicate, make_dedupe_hash  # noqa: E402
from scraper.sources import ADAPTERS, RawJob  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("scraper")

COMPANIES_FILE = Path(__file__).resolve().parent / "companies.yaml"
STALE_AFTER_DAYS = 21


def load_registry(path: Path = COMPANIES_FILE) -> tuple[list[dict], int]:
    data = yaml.safe_load(path.read_text())
    return data["companies"], data.get("prestige_tier_cutoff", 2)


async def fetch_company(client: httpx.AsyncClient, entry: dict) -> list[RawJob]:
    adapter = ADAPTERS[entry["source"]]
    cfg = entry.get(entry["source"], {})
    try:
        return await adapter(client, entry["name"], cfg)
    except Exception as exc:  # noqa: BLE001
        log.warning("%s: source failed: %s", entry["name"], exc)
        return []


def to_job_row(raw: RawJob, cls: Classification, is_prestige: bool) -> Job:
    return Job(
        company=raw.company,
        title=raw.title,
        team=raw.team,
        location=raw.location,
        url=raw.url,
        source="",
        category=cls.category or "hardware_other",
        level=cls.level or "experienced",
        role_score=cls.role_score,
        posted_at=_coerce_dt(raw.posted_at),
        first_seen_at=utcnow(),
        last_seen_at=utcnow(),
        description_snippet=(raw.description or "")[:600],
        highlights=extract_highlights(raw.description or ""),
        is_prestige=is_prestige,
        dedupe_hash=make_dedupe_hash(raw.company, raw.title, raw.location, raw.url),
        is_active=True,
    )


def _coerce_dt(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


async def run(dry_run: bool = False, only: set[str] | None = None, page_limit: int = 20) -> dict:
    companies, prestige_cutoff = load_registry()
    if only:
        wanted = {n.strip().lower() for n in only}
        companies = [c for c in companies if c["name"].lower() in wanted]

    settings_timeout = float(os.environ.get("SCRAPE_TIMEOUT_SECONDS", "25"))
    async with httpx.AsyncClient(
        timeout=settings_timeout,
        follow_redirects=True,
        headers={"User-Agent": os.environ.get("SCRAPE_USER_AGENT", "Mozilla/5.0")},
    ) as client:
        sem = asyncio.Semaphore(int(os.environ.get("SCRAPE_MAX_CONCURRENCY", "6")))

        async def guarded(entry):
            async with sem:
                return entry, await fetch_company(client, entry)

        results = await asyncio.gather(*(guarded(e) for e in companies))

    new_rows: list[Job] = []
    stats = {"scraped": 0, "target": 0, "new": 0, "seen": 0, "failed": []}

    engine = create_db_engine()
    seen_hashes: dict[str, int] = {}
    existing_by_company: list[ExistingJob] = []
    if not dry_run:
        Base.metadata.create_all(engine)
        from sqlalchemy import select as sa_select

        with engine.begin() as conn:
            pass
        from app.db import SessionLocal

        db = SessionLocal()
        for j in db.scalars(sa_select(Job)).all():
            seen_hashes[j.dedupe_hash] = j.id
            existing_by_company.append(ExistingJob(id=j.id, company=j.company, title=j.title, dedupe_hash=j.dedupe_hash))
    else:
        from app.db import SessionLocal  # still need tables absent? dry-run skips DB entirely
        db = None

    for entry, raw_jobs in results:
        company = entry["name"]
        stats["scraped"] += len(raw_jobs)
        if not raw_jobs:
            stats["failed"].append(company)
            continue
        is_prestige = int(entry.get("tier", 3)) <= prestige_cutoff

        company_existing = [e for e in existing_by_company if e.company.lower() == company.lower()]

        for raw in raw_jobs:
            blob = f"{raw.title} {raw.description or ''}"
            cls = classify(blob)
            if not cls.is_target:
                continue
            stats["target"] += 1

            dup_id = is_duplicate(raw.title, company, company_existing)
            h = make_dedupe_hash(company, raw.title, raw.location, raw.url)
            if dup_id is not None or h in seen_hashes:
                stats["seen"] += 1
                continue

            row = to_job_row(raw, cls, is_prestige)
            row.source = entry["source"]
            new_rows.append(row)
            seen_hashes[h] = -1
            company_existing.append(ExistingJob(id=-1, company=company, title=raw.title, dedupe_hash=h))
            stats["new"] += 1

    if not dry_run and new_rows:
        db.add_all(new_rows)
        # mark jobs we haven't seen recently as inactive (closed postings)
        cutoff = utcnow() - timedelta(days=STALE_AFTER_DAYS)
        stale = (
            db.query(Job)
            .filter(Job.last_seen_at < cutoff, Job.is_active.is_(True))
            .update({Job.is_active: False}, synchronize_session=False)
        )
        db.commit()
        log.info("Marked %s stale jobs inactive", stale)
        db.close()

    log.info(
        "Scrape done: scraped=%d target=%d new=%d already_known=%d empty_sources=%s",
        stats["scraped"], stats["target"], stats["new"], stats["seen"], stats["failed"],
    )
    return stats


async def validate() -> None:
    """Report which company sources are healthy; prints a fix-up table."""
    companies, _ = load_registry()
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        results = await asyncio.gather(*(fetch_company(client, e) for e in companies))
    print(f"{'company':<24} {'source':<11} jobs")
    for entry, jobs in zip(companies, results):
        status = len(jobs) if jobs else "EMPTY/BROKEN"
        print(f"{entry['name']:<24} {entry['source']:<11} {status}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Hardware job scraper")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--only", type=str, default=None, help="Comma-separated company names")
    args = parser.parse_args()

    if args.validate:
        asyncio.run(validate())
        return
    stats = asyncio.run(run(dry_run=args.dry_run, only=set(args.only.split(",")) if args.only else None))
    failed = stats.get("failed") or []
    if len(failed) > len(load_registry()[0]) * 0.5:
        log.error("More than half of sources returned nothing — check --validate output")
        sys.exit(1)


if __name__ == "__main__":
    main()
