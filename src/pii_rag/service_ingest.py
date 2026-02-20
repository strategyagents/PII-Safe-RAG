from __future__ import annotations

from typing import List
from uuid import uuid4

from sqlalchemy.orm import Session

from pii_rag.chunking import chunk_text
from pii_rag.config import settings
from pii_rag.file_search_store import get_or_create_store_name, upload_texts
from pii_rag.pii import tokenize_text
from pii_rag.schemas import DocumentIn
from pii_rag.vault import upsert_tokens


def ingest_documents(
    session: Session,
    documents: List[DocumentIn],
    vault_id: str = "default",
) -> tuple[int, int, int]:
    documents_processed = len(documents)
    chunks_created = 0
    pii_items_tokenized = 0

    token_plain_map: dict[str, str] = {}
    token_type_map: dict[str, str] = {}

    file_records: List[tuple[str, str, str]] = []

    for doc in documents:
        document_id = doc.document_id or str(uuid4())
        chunks = chunk_text(doc.text, settings.chunk_size, settings.chunk_overlap)
        for chunk in chunks:
            sanitized, type_map, token_to_plain = tokenize_text(chunk, vault_id=vault_id)
            tokens = list(type_map.keys())

            pii_items_tokenized += len(tokens)
            for token, plaintext in token_to_plain.items():
                if token not in token_plain_map:
                    token_plain_map[token] = plaintext
                    token_type_map[token] = type_map[token]

            chunk_id = str(uuid4())
            file_records.append((document_id, chunk_id, sanitized))
            chunks_created += 1

    if token_plain_map:
        upsert_tokens(session, token_plain_map, token_type_map, vault_id=vault_id)

    if file_records:
        store_name = get_or_create_store_name(vault_id=vault_id)
        upload_texts(store_name=store_name, records=file_records)

    return documents_processed, chunks_created, pii_items_tokenized
