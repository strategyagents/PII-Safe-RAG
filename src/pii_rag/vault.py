from __future__ import annotations

from datetime import datetime
from typing import Dict, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from pii_rag.models import TokenVault


def upsert_tokens(
    session: Session,
    token_map: Dict[str, str],
    type_map: Dict[str, str],
    vault_id: str,
) -> int:
    created = 0
    for token, plaintext in token_map.items():
        pii_type = type_map[token]
        existing = session.execute(
            select(TokenVault).where(TokenVault.token == token, TokenVault.vault_id == vault_id)
        ).scalar_one_or_none()
        if existing:
            continue
        session.add(
            TokenVault(
                token=token,
                vault_id=vault_id,
                pii_type=pii_type,
                plaintext_value=plaintext,
            )
        )
        created += 1
    session.commit()
    return created


def fetch_tokens(session: Session, tokens: Iterable[str], vault_id: str) -> Dict[str, str]:
    token_list = list(tokens)
    if not token_list:
        return {}

    result = session.execute(
        select(TokenVault).where(TokenVault.token.in_(token_list), TokenVault.vault_id == vault_id)
    )
    rows = result.scalars().all()
    now = datetime.utcnow()
    mapping: Dict[str, str] = {}
    for row in rows:
        row.access_count += 1
        row.last_accessed_at = now
        mapping[row.token] = row.plaintext_value
    session.commit()
    return mapping
