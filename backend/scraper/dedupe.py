"""Dedupe helpers: exact hash matching + fuzzy same-company title matching."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from difflib import SequenceMatcher

NOISE_WORDS = {
    "the", "a", "an", "of", "for", "and", "in", "to", "ii", "iii", "iv",
    "intern", "internship", "new", "grad", "graduate", "university", "2026",
    "2027", "summer", "fall", "spring", "winter",
}


def normalize_title(title: str) -> str:
    slug = re.sub(r"[^a-z0-9 ]+", " ", title.lower()).strip()
    words = [w for w in slug.split() if w not in NOISE_WORDS]
    return " ".join(sorted(words))


def make_dedupe_hash(company: str, title: str, location: str | None, url: str) -> str:
    # url keeps distinct req-titles at different locations separate even when
    # titles collide; title normalization handles wording tweaks.
    raw = f"{company.strip().lower()}|{normalize_title(title)}|{(location or '').strip().lower()}|{url.split('?')[0]}"
    return hashlib.sha256(raw.encode()).hexdigest()


@dataclass
class ExistingJob:
    id: int
    company: str
    title: str
    dedupe_hash: str


def is_duplicate(candidate_title: str, company: str, existing: list[ExistingJob], threshold: float = 0.90) -> int | None:
    """Return the existing job ID this candidate duplicates, if any.

    Fuzzy match is scoped to the same company so 'FPGA Engineer' at two
    companies never collides.
    """
    norm = normalize_title(candidate_title)
    for job in existing:
        if job.company.strip().lower() != company.strip().lower():
            continue
        ratio = SequenceMatcher(None, norm, normalize_title(job.title)).ratio()
        if ratio >= threshold:
            return job.id
    return None
