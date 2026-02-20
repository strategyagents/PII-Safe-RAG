from __future__ import annotations

import hashlib
from typing import Iterable

from sqlalchemy.orm import Session

from pii_rag.models import AuditLog


def hash_query(query: str) -> str:
    return hashlib.sha256(query.encode("utf-8")).hexdigest()


def log_rehydration(
    session: Session,
    role: str,
    vault_id: str,
    token_count: int,
    document_ids: Iterable[str],
    query: str,
) -> None:
    record = AuditLog(
        role=role,
        vault_id=vault_id,
        token_count=token_count,
        document_ids=",".join(sorted(set(document_ids))),
        query_hash=hash_query(query),
    )
    session.add(record)
    session.commit()
