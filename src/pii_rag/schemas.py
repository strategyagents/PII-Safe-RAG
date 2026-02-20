from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field


class DocumentIn(BaseModel):
    text: str
    document_id: str | None = None


class IngestRequest(BaseModel):
    documents: List[DocumentIn]
    vault_id: str = Field(default="default")


class IngestResponse(BaseModel):
    documents_processed: int
    chunks_created: int
    pii_items_tokenized: int
    vault_id: str


class QueryRequest(BaseModel):
    query: str
    role: str = Field(default="public")
    vault_id: str = Field(default="default")


class QueryResponse(BaseModel):
    role: str
    vault_id: str
    rehydrated: bool
    answer: str
    tokens_rehydrated: int
    chunks_used: int
