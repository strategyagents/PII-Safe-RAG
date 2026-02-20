from __future__ import annotations

from sqlalchemy.orm import Session

from pii_rag.audit import log_rehydration
from pii_rag.config import settings
from pii_rag.file_search_store import generate_file_search_answer, get_or_create_store_name
from pii_rag.pii import extract_tokens, rehydrate_text, unique_tokens
from pii_rag.vault import fetch_tokens


def query_documents(
    session: Session,
    query: str,
    role: str,
    vault_id: str = "default",
) -> tuple[str, bool, int, int]:
    store_name = get_or_create_store_name(vault_id=vault_id)
    sanitized_answer, chunks_used = generate_file_search_answer(store_name=store_name, query=query)

    if not sanitized_answer:
        return "", False, 0, chunks_used

    allow_rehydrate = role == "privacy_officer" and settings.auth_allow_rehydrate
    if not allow_rehydrate:
        return sanitized_answer, False, 0, chunks_used

    token_list = unique_tokens(extract_tokens(sanitized_answer))
    token_map = fetch_tokens(session, token_list, vault_id=vault_id)
    rehydrated_text = rehydrate_text(sanitized_answer, token_map)
    if token_map:
        log_rehydration(
            session=session,
            role=role,
            vault_id=vault_id,
            token_count=len(token_map),
            document_ids=[],
            query=query,
        )
    return rehydrated_text, True, len(token_map), chunks_used
