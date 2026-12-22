"""Find the passages of a learner's own material that match a topic or question."""

import re

from sqlalchemy import delete, func, insert, literal_column, or_, select
from sqlalchemy.orm import Session

from db.database import IS_POSTGRES
from db.models import MaterialChunk

STOPWORDS = set(
    "the and for with from that this what which how why when does are was were into about your you can explain question answer following between their have has not use used using".split()
)


def words(text: str) -> list[str]:
    found = re.findall(r"[^\W_]+", text.lower())
    return list(dict.fromkeys(word for word in found if len(word) > 1 and word not in STOPWORDS))


def chunks(text: str, size: int = 900) -> list[str]:
    """Split on paragraph and sentence boundaries; no sentence is cut unless it is longer than a chunk."""
    result, current = [], ""
    for part in re.split(r"\n\s*\n|\n|(?<=[.!?])\s+", text):
        part = part.strip()
        while len(part) > size:
            result.append(part[:size])
            part = part[size:]
        if current and len(current) + len(part) >= size:
            result.append(current)
            current = ""
        current = f"{current}\n{part}".strip()
    if current:
        result.append(current)
    return result


def index(db: Session, user_id: str, plan_id: int, kind: str, text: str, replace: bool = False) -> None:
    if replace:
        db.execute(delete(MaterialChunk).where(MaterialChunk.plan_id == plan_id, MaterialChunk.kind == kind))
    rows = [{"user_id": user_id, "plan_id": plan_id, "kind": kind, "content": chunk} for chunk in chunks(text)]
    if rows:
        db.execute(insert(MaterialChunk), rows)


def search(db: Session, plan_id: int, query: str, kinds: tuple[str, ...] = ("syllabus", "notes"), limit: int = 4) -> list[str]:
    terms = words(query)[:24]
    if not terms:
        return []
    scope = select(MaterialChunk.content).where(MaterialChunk.plan_id == plan_id, MaterialChunk.kind.in_(kinds))
    if IS_POSTGRES:
        # GIN index narrows the rows; ranking rewards passages where the terms sit close together.
        document = func.to_tsvector(literal_column("'english'"), MaterialChunk.content)
        wanted = func.to_tsquery("english", " | ".join(terms))
        # Bit 1 divides by log length, so long passages do not win on size alone.
        ranked = scope.where(document.op("@@")(wanted)).order_by(func.ts_rank_cd(document, wanted, 1).desc()).limit(limit)
        return list(db.scalars(ranked))
    rows = db.scalars(scope.where(or_(*[MaterialChunk.content.icontains(term) for term in terms])).limit(500)).all()
    rows = sorted(rows, key=lambda row: sum(term in row.lower() for term in terms), reverse=True)
    return rows[:limit]


def excerpt(passages: list[str], limit: int = 3000) -> str:
    return "\n---\n".join(passages)[:limit]
