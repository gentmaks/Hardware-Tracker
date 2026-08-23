"""Source adapters for the job boards used by target companies.

Each adapter is an async generator taking an httpx.AsyncClient and a config
dict, yielding RawJob items. Adapters never raise on individual failures —
they log and return, so one broken company doesn't kill a scrape run.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

log = logging.getLogger("scraper")


@dataclass
class RawJob:
    company: str
    title: str
    url: str
    location: str | None = None
    team: str | None = None
    posted_at: object | None = None  # ISO string or datetime
    description: str | None = None


def _strip_html(html: str) -> str:
    from selectolax.parser import HTMLParser

    tree = HTMLParser(html or "")
    return tree.text(separator=" ", deep=True).strip() if tree.body else (html or "")


# ------------------------------------------------------------------ Greenhouse
async def fetch_greenhouse(client, company: str, cfg: dict) -> list[RawJob]:
    token = cfg["token"]
    url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
    resp = await client.get(url)
    resp.raise_for_status()
    jobs = []
    for j in resp.json().get("jobs", []):
        content_html = j.get("content", "")
        import base64

        try:
            text = _strip_html(base64.b64decode(content_html).decode("utf-8", "ignore"))
        except Exception:
            text = _strip_html(content_html) if "<" in content_html else content_html
        jobs.append(
            RawJob(
                company=company,
                title=j.get("title", "").strip(),
                url=j.get("absolute_url", ""),
                location=(j.get("location") or {}).get("name"),
                posted_at=j.get("updated_at") or j.get("first_published"),
                description=text,
            )
        )
    return jobs


# ---------------------------------------------------------------------- Lever
async def fetch_lever(client, company: str, cfg: dict) -> list[RawJob]:
    token = cfg["token"]
    url = f"https://api.lever.co/v0/postings/{token}?mode=json"
    resp = await client.get(url)
    resp.raise_for_status()
    jobs = []
    for j in resp.json():
        from datetime import datetime, timezone

        created_ms = j.get("createdAt")
        posted_at = (
            datetime.fromtimestamp(created_ms / 1000, tz=timezone.utc) if created_ms else None
        )
        cats = j.get("categories") or {}
        desc = j.get("description") or ""
        lists = " ".join(
            " ".join(item.get("content", "") if isinstance(item, dict) else str(item) for item in (l.get("content") or []))
            for l in (j.get("lists") or [])
        )
        jobs.append(
            RawJob(
                company=company,
                title=j.get("text", "").strip(),
                url=j.get("hostedUrl", ""),
                location=cats.get("location"),
                team=cats.get("team"),
                posted_at=posted_at,
                description=f"{_strip_html(desc)} {lists}".strip(),
            )
        )
    return jobs


# --------------------------------------------------------------------- Workday
async def fetch_workday(client, company: str, cfg: dict, page_limit: int = 20, max_pages: int = 40) -> list[RawJob]:
    """Query Workday's internal CXS JSON API (the same endpoint the site uses).

    Config: { tenant: str, site: str, num?: int }
    If `num` is omitted the common subdomains are probed once per run.

    `postedOn` comes as relative strings ("Posted Today", "Posted 3 Days Ago").
    """
    tenant, site = cfg["tenant"], cfg["site"]

    # The numeric subdomain varies by org; probe common ones unless configured.
    base = None
    candidates = (
        [cfg["num"]] if cfg.get("num") else (1, 3, 5, 8)
    )
    for n in candidates:
        candidate = f"https://{tenant}.wd{n}.myworkdayjobs.com"
        try:
            probe = await client.post(
                f"{candidate}/wday/cxs/{tenant}/{site}/jobs",
                json={"limit": 1, "offset": 0, "searchText": ""},
                headers={"Accept": "application/json"},
            )
            if probe.status_code == 200:
                base = candidate
                break
        except Exception:
            continue
    if base is None:
        raise RuntimeError(f"Workday endpoint not found for {company} ({tenant}/{site})")

    jobs: list[RawJob] = []
    offset = 0
    total = None
    while total is None or offset < min(total, page_limit * max_pages):
        resp = await client.post(
            f"{base}/wday/cxs/{tenant}/{site}/jobs",
            json={"limit": page_limit, "offset": offset, "searchText": ""},
            headers={"Accept": "application/json"},
        )
        resp.raise_for_status()
        data = resp.json()
        total = data.get("total", 0)
        postings = data.get("jobPostings", [])
        if not postings:
            break
        for p in postings:
            title = p.get("title", "").strip()
            external_path = p.get("externalPath", "")
            jobs.append(
                RawJob(
                    company=company,
                    title=title,
                    url=f"{base}/en-US/{site}/job{external_path}" if external_path else "",
                    location=p.get("locationsText"),
                    posted_at=parse_workday_posted_on(p.get("postedOn")),
                    description=" ".join(
                        b.get("value", "") for b in (p.get("bulletFields") or []) if isinstance(b, dict)
                    ),
                )
            )
        offset += page_limit
    return jobs


def parse_workday_posted_on(raw: str | None):
    """'Posted Today' / 'Posted 30+ Days Ago' -> datetime | None."""
    if not raw:
        return None
    from datetime import datetime, timedelta, timezone

    text = raw.removeprefix("Posted ").strip().lower()
    now = datetime.now(timezone.utc)
    if text == "today":
        return now
    m = __import__("re").match(r"(\d+)\+?\s*days?\s*ago", text)
    if m:
        return now - timedelta(days=int(m.group(1)))
    return None


ADAPTERS = {
    "greenhouse": fetch_greenhouse,
    "lever": fetch_lever,
    "workday": fetch_workday,
}
