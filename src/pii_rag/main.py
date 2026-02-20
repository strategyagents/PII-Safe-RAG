from __future__ import annotations

from pathlib import Path
from typing import List

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from pii_rag.db import engine, ensure_schema_compatibility, get_session
from pii_rag.file_search_store import (
    FileSearchError,
    create_vault,
    delete_vault,
    list_documents,
    list_vaults,
)
from pii_rag.models import Base
from pii_rag.schemas import DocumentIn, IngestRequest, IngestResponse, QueryRequest, QueryResponse
from pii_rag.service_ingest import ingest_documents
from pii_rag.service_query import query_documents

app = FastAPI(title="PII-Safe RAG")

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)
    ensure_schema_compatibility()


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(TEMPLATES_DIR / "index.html")


@app.get("/api/vaults")
def get_vaults() -> dict:
    try:
        return {"vaults": list_vaults()}
    except FileSearchError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/vaults")
def create_vault_endpoint(name: str = Form(...)) -> dict:
    try:
        return {"vault": create_vault(name)}
    except FileSearchError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.delete("/api/vaults/{vault_id:path}")
def delete_vault_endpoint(vault_id: str) -> dict:
    try:
        return delete_vault(vault_id)
    except FileSearchError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/vaults/{vault_id:path}/documents")
def get_vault_documents(vault_id: str) -> dict:
    try:
        return {"documents": list_documents(vault_id)}
    except FileSearchError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/upload")
async def upload_documents(
    vault_id: str = Form(...),
    files: List[UploadFile] = File(...),
    session: Session = Depends(get_session),
) -> dict:
    docs: List[DocumentIn] = []
    for f in files:
        content = await f.read()
        text = content.decode("utf-8", errors="ignore")
        if text.strip():
            docs.append(DocumentIn(document_id=f.filename, text=text))

    if not docs:
        raise HTTPException(status_code=400, detail="No text content found in uploaded files")

    try:
        documents, chunks, pii_items = ingest_documents(session, docs, vault_id=vault_id)
    except FileSearchError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return {
        "message": "uploaded",
        "vault_id": vault_id,
        "files": [d.document_id for d in docs],
        "documents_processed": documents,
        "chunks_created": chunks,
        "pii_items_tokenized": pii_items,
    }


@app.post("/ingest", response_model=IngestResponse)
def ingest(request: IngestRequest, session: Session = Depends(get_session)) -> IngestResponse:
    try:
        documents, chunks, pii_items = ingest_documents(
            session,
            request.documents,
            vault_id=request.vault_id,
        )
    except FileSearchError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return IngestResponse(
        documents_processed=documents,
        chunks_created=chunks,
        pii_items_tokenized=pii_items,
        vault_id=request.vault_id,
    )


@app.post("/query", response_model=QueryResponse)
def query(request: QueryRequest, session: Session = Depends(get_session)) -> QueryResponse:
    try:
        answer, rehydrated, token_count, chunks_used = query_documents(
            session=session,
            query=request.query,
            role=request.role,
            vault_id=request.vault_id,
        )
    except FileSearchError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return QueryResponse(
        role=request.role,
        vault_id=request.vault_id,
        rehydrated=rehydrated,
        answer=answer,
        tokens_rehydrated=token_count,
        chunks_used=chunks_used,
    )


@app.post("/api/ask")
def ask(payload: QueryRequest, session: Session = Depends(get_session)) -> dict:
    try:
        answer, rehydrated, token_count, chunks_used = query_documents(
            session=session,
            query=payload.query,
            role=payload.role,
            vault_id=payload.vault_id,
        )
    except FileSearchError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return {
        "answer": answer,
        "references": [],
        "rehydrated": rehydrated,
        "tokens_rehydrated": token_count,
        "chunks_used": chunks_used,
    }
