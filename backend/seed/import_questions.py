"""Import the curated question bank (and optionally community-repo questions)
into the database. Idempotent: existing question titles are skipped.

Usage:
    python -m seed.import_questions                 # load seed/questions.json
    python -m seed.import_questions --file x.json   # custom file, same schema
    python -m seed.import_questions --repo-url URL  # import from a GitHub repo
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal, init_db  # noqa: E402
from app.models import Concept, PrepQuestion  # noqa: E402

DEFAULT_FILE = Path(__file__).resolve().parent / "questions.json"


def ensure_concepts(db: SessionLocal, names: list[str], cluster: str, cache: set[str]) -> None:
    existing = {c.name for c in db.scalars(select(Concept)).all()} | cache
    for name in names:
        if name not in existing:
            db.add(Concept(name=name, cluster=cluster))
            existing.add(name)
            cache.add(name)


def import_records(db: SessionLocal, records: list[dict]) -> tuple[int, int]:
    added = skipped = 0
    concept_cache: set[str] = set()
    for rec in records:
        title = rec.get("title", "").strip()
        if not title:
            continue
        if db.scalar(select(PrepQuestion).where(PrepQuestion.title == title)):
            skipped += 1
            continue

        concepts = rec.get("concepts") or []
        cluster = rec.get("cluster") or "General"
        ensure_concepts(db, concepts, cluster, concept_cache)

        db.add(
            PrepQuestion(
                title=title,
                question_text=rec.get("question_text"),
                answer_notes=rec.get("notes") or rec.get("answer_notes"),
                concepts=concepts,
                cluster=cluster,
                difficulty=rec.get("difficulty", "medium"),
                external_source=rec.get("external_source"),
            )
        )
        added += 1
    db.commit()
    return added, skipped


def fetch_repo_questions(repo_url: str) -> list[dict]:
    """Shallow-clone a repo and extract question-like lines from .md/.txt files.

    Community repos store plain-text question lists; each line ending with '?'
    becomes a candidate question titled by that line.
    """
    records: list[dict] = []
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            ["git", "clone", "--depth", "1", repo_url, tmp],
            check=True,
            capture_output=True,
        )
        for path in Path(tmp).rglob("*"):
            if path.suffix.lower() not in (".md", ".txt"):
                continue
            try:
                text = path.read_text(errors="ignore")
            except OSError:
                continue
            for line in text.splitlines():
                line = line.strip().lstrip("-*0123456789. ")
                if len(line) > 25 and line.endswith("?") and "http" not in line:
                    records.append(
                        {
                            "title": line[:290],
                            "cluster": "Imported",
                            "concepts": [],
                            "difficulty": "medium",
                            "external_source": repo_url,
                        }
                    )
    return records


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    parser.add_argument("--repo-url", type=str, default=None, help="GitHub repo to harvest")
    args = parser.parse_args()

    init_db()
    db = SessionLocal()

    total_added = total_skipped = 0
    if args.file.exists():
        data = json.loads(args.file.read_text())
        records = data["questions"] if isinstance(data, dict) else data
        added, skipped = import_records(db, records)
        print(f"{args.file.name}: +{added} ({skipped} already present)")
        total_added += added
        total_skipped += skipped

    if args.repo_url:
        records = fetch_repo_questions(args.repo_url)
        added, skipped = import_records(db, records)
        print(f"repo {args.repo_url}: +{added} ({skipped} already present)")
        total_added += added
        total_skipped += skipped

    n_concepts = len(db.scalars(select(Concept)).all())
    n_questions = len(db.scalars(select(PrepQuestion)).all())
    db.close()
    print(f"Done. DB now has {n_questions} questions across {n_concepts} concepts.")


if __name__ == "__main__":
    main()
