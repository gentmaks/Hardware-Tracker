"""Keyword classifier that scores raw postings into category + level.

Only postings matching BOTH a target hardware category and a target
experience level (intern / new grad) are surfaced.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

CATEGORIES = {
    "fpga": "fpga",
    "design_verification": "design_verification",
    "chip_design": "chip_design",
    "hardware_other": "hardware_other",
}

LEVELS = {"intern": "intern", "new_grad": "new_grad", "experienced": "experienced"}

# (regex, weight) — weights are additive per match; strongest match wins the category.
CATEGORY_KEYWORDS: dict[str, list[tuple[re.Pattern, float]]] = {
    "fpga": [
        (re.compile(r"\bfpga\b", re.IGNORECASE), 3.0),
        (re.compile(r"\bverilog\b", re.IGNORECASE), 1.5),
        (re.compile(r"\bvhdl\b", re.IGNORECASE), 1.5),
        (re.compile(r"\bsystem\s*verilog\b", re.IGNORECASE), 1.2),
        (re.compile(r"\bvivado\b|\bquartus\b", re.IGNORECASE), 1.0),
        (re.compile(r"\bhigh[- ]?level synthesis\b|\bhls\b", re.IGNORECASE), 0.5),
    ],
    "design_verification": [
        (re.compile(r"design verification", re.IGNORECASE), 3.0),
        (re.compile(r"\bdv engineer\b|\bverification engineer\b", re.IGNORECASE), 3.0),
        (re.compile(r"\buvm\b", re.IGNORECASE), 2.0),
        (re.compile(r"\btestbench", re.IGNORECASE), 1.5),
        (re.compile(r"\bfunctional verification\b", re.IGNORECASE), 2.0),
        (re.compile(r"\bassertion[- ]based\b|\bsva\b", re.IGNORECASE), 1.0),
        (re.compile(r"\bformal verification\b", re.IGNORECASE), 1.0),
    ],
    "chip_design": [
        (re.compile(r"\basic\b", re.IGNORECASE), 2.0),
        (re.compile(r"\brtl design\b|\brtl engineer\b", re.IGNORECASE), 3.0),
        (re.compile(r"\bphysical design\b", re.IGNORECASE), 2.0),
        (re.compile(r"\bvlsi\b", re.IGNORECASE), 2.0),
        (re.compile(r"\bmicroarchitecture\b", re.IGNORECASE), 1.5),
        (re.compile(r"\bsoc design\b", re.IGNORECASE), 2.0),
        (re.compile(r"\bcircuit design\b|\banalog design\b", re.IGNORECASE), 1.5),
        (re.compile(r"\bstandard cell\b|\bplace and route\b|\btiming closure\b", re.IGNORECASE), 1.0),
    ],
    "hardware_other": [
        (re.compile(r"\bhardware engineer\b", re.IGNORECASE), 1.5),
        (re.compile(r"\bboard design\b|\bschematic\b|\bpcb\b", re.IGNORECASE), 1.0),
        (re.compile(r"\bemulation\b|\bprototyping\b", re.IGNORECASE), 0.8),
    ],
}

LEVEL_KEYWORDS: dict[str, list[re.Pattern]] = {
    "intern": [
        re.compile(r"\bintern(ship)?\b", re.IGNORECASE),
        re.compile(r"\bco[\s-]?op\b", re.IGNORECASE),
        re.compile(r"\bsummer (intern|program|project)\b", re.IGNORECASE),
    ],
    "new_grad": [
        re.compile(r"new\s*(college\s*)?grad", re.IGNORECASE),
        re.compile(r"\buniversity grad\b", re.IGNORECASE),
        re.compile(r"\brecent graduate\b", re.IGNORECASE),
        re.compile(r"\bcampus (hiring|recruit|program)\b", re.IGNORECASE),
        re.compile(r"\bearly career\b", re.IGNORECASE),
        re.compile(r"\bgraduate engineer\b|\bengineer(ing)? (rotational|development) program\b", re.IGNORECASE),
        re.compile(r"\bentry[\s-]level\b", re.IGNORECASE),
    ],
    # Explicit seniority signals disqualify a posting from the new-grad feed.
    "experienced": [
        re.compile(r"\bsenior\b", re.IGNORECASE),
        re.compile(r"\bstaff\b", re.IGNORECASE),
        re.compile(r"\bprincipal\b", re.IGNORECASE),
        re.compile(r"\b\d{1,2}\+?\s*years?\b", re.IGNORECASE),
        re.compile(r"\bmanager\b|\bdirector\b", re.IGNORECASE),
        re.compile(r"\bph\.?d\.?\b", re.IGNORECASE),  # PhD-only reqs aren't the target either,
    ],
}

MIN_CATEGORY_SCORE = 1.0


@dataclass
class Classification:
    level: str | None = None
    category: str | None = None
    role_score: float = 0.0
    matched_keywords: list[str] = field(default_factory=list)

    @property
    def is_target(self) -> bool:
        return (
            self.level in ("intern", "new_grad")
            and self.category is not None
            and self.role_score >= MIN_CATEGORY_SCORE
        )


def classify(text: str) -> Classification:
    """Classify a posting's title+description blob."""
    c = Classification()

    best_category, best_score = None, 0.0
    for category, patterns in CATEGORY_KEYWORDS.items():
        score = sum(w for pat, w in patterns if (m := pat.search(text)))
        if score > best_score:
            best_category, best_score = category, score

    exp_penalty = sum(
        len(pat.findall(text)) for pat in LEVEL_KEYWORDS["experienced"]
    )
    intern_score = sum(len(pat.findall(text)) for pat in LEVEL_KEYWORDS["intern"])
    newgrad_score = sum(len(pat.findall(text)) for pat in LEVEL_KEYWORDS["new_grad"])

    if intern_score > 0:
        c.level = "intern"
    elif newgrad_score > 0 and exp_penalty == 0:
        c.level = "new_grad"

    c.category = best_category
    c.role_score = round(best_score - 0.5 * min(exp_penalty, 4), 2)
    return c


def extract_highlights(text: str, max_items: int = 6) -> list[str]:
    """Pull the sentences/bullets most relevant to FPGA/DV out of a description."""
    if not text:
        return []
    highlight_pat = re.compile(
        r"[^.!?]*?(fpga|uvm|verilog|vhdl|testbench|asic|rtl|verification|"
        r"timing|cdc|clock|soc|intern|new grad)[^.!?]*[.!?]",
        re.IGNORECASE,
    )
    seen: set[str] = set()
    out: list[str] = []
    for m in highlight_pat.finditer(re.sub(r"\s+", " ", text)):
        snippet = m.group(0).strip()[:240]
        key = snippet.lower()
        if key not in seen:
            seen.add(key)
            out.append(snippet)
        if len(out) >= max_items:
            break
    return out
