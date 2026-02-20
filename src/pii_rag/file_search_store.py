from __future__ import annotations

import json
import re
import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Dict, Iterable, List, Tuple

from google import genai
from google.genai import types

from pii_rag.config import settings


class FileSearchError(RuntimeError):
    pass


def _client() -> genai.Client:
    if not settings.gemini_api_key:
        raise FileSearchError("GEMINI_API_KEY is required")
    client = genai.Client(api_key=settings.gemini_api_key)
    if not hasattr(client, "file_search_stores"):
        raise FileSearchError(
            "Installed google-genai SDK does not support File Search stores. "
            "Use google-genai>=1.50.1 and rebuild the Docker image."
        )
    return client


def _wait_for_operation(client: genai.Client, operation, timeout_seconds: int = 180) -> None:
    deadline = time.time() + timeout_seconds
    current = operation
    while not current.done:
        if time.time() >= deadline:
            raise FileSearchError("Timed out while waiting for file indexing to complete")
        time.sleep(2)
        try:
            current = client.operations.get(current)
        except TypeError:
            current = client.operations.get(operation=current)


def _normalize_vault_id(vault_id: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "-", (vault_id or "").strip())
    return cleaned or settings.default_vault_id


def _state_path() -> Path:
    return Path(settings.gemini_store_state_path)


def _load_store_mapping() -> Dict[str, str]:
    path = _state_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {}
        return {str(k): str(v) for k, v in data.items()}
    except Exception:
        return {}


def _save_store_mapping(mapping: Dict[str, str]) -> None:
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(mapping, indent=2, sort_keys=True), encoding="utf-8")


def _store_to_dict(store) -> Dict[str, str]:
    store_id = getattr(store, "name", "")
    short_name = store_id.rsplit("/", 1)[-1] if store_id else ""
    display_name = getattr(store, "display_name", None) or short_name
    return {
        "id": store_id,
        "label": display_name,
        "display_name": display_name,
        "short_name": short_name,
    }


def _list_remote_stores() -> List[Dict[str, str]]:
    client = _client()
    try:
        stores = client.file_search_stores.list()
    except Exception as exc:
        raise FileSearchError(f"Failed to list file-search stores: {exc}") from exc
    return [_store_to_dict(s) for s in stores or []]


def list_vaults() -> List[Dict[str, str]]:
    mapping = _load_store_mapping()
    stores: List[Dict[str, str]] = []
    try:
        stores = _list_remote_stores()
    except FileSearchError:
        stores = []
    by_id = {store["id"]: store for store in stores}

    vaults: List[Dict[str, str]] = []
    for vault_id, store_name in mapping.items():
        store = by_id.get(store_name)
        label = store["label"] if store else vault_id
        vaults.append({"id": vault_id, "label": label, "store_name": store_name})

    if not vaults:
        default_store = mapping.get(settings.default_vault_id, "")
        vaults = [
            {
                "id": settings.default_vault_id,
                "label": settings.default_vault_id,
                "store_name": default_store,
            }
        ]

    vaults.sort(key=lambda item: item["label"].lower())
    return vaults


def get_or_create_store_name(vault_id: str) -> str:
    vault_id = _normalize_vault_id(vault_id)

    if settings.gemini_file_search_store_name:
        return settings.gemini_file_search_store_name

    client = _client()
    mapping = _load_store_mapping()

    existing = mapping.get(vault_id)
    if existing:
        try:
            client.file_search_stores.get(name=existing)
            return existing
        except Exception:
            mapping.pop(vault_id, None)

    display_name = f"{settings.gemini_file_search_store_display_name}-{vault_id}"
    try:
        stores = client.file_search_stores.list()
        for store in stores or []:
            if getattr(store, "display_name", "") == display_name:
                mapping[vault_id] = store.name
                _save_store_mapping(mapping)
                return store.name

        store = client.file_search_stores.create(config={"display_name": display_name})
        mapping[vault_id] = store.name
        _save_store_mapping(mapping)
        return store.name
    except Exception as exc:
        raise FileSearchError(f"Failed to create file search store: {exc}") from exc


def create_vault(vault_id: str) -> Dict[str, str]:
    vault_id = _normalize_vault_id(vault_id)
    store_name = get_or_create_store_name(vault_id)
    return {"id": vault_id, "label": vault_id, "store_name": store_name}


def delete_vault(vault_id: str) -> Dict[str, str]:
    vault_id = _normalize_vault_id(vault_id)
    mapping = _load_store_mapping()
    store_name = mapping.get(vault_id)
    if not store_name:
        return {"deleted": vault_id, "store_deleted": ""}

    client = _client()
    try:
        client.file_search_stores.delete(name=store_name)
    except Exception:
        pass

    mapping.pop(vault_id, None)
    _save_store_mapping(mapping)
    return {"deleted": vault_id, "store_deleted": store_name}


def list_documents(vault_id: str) -> List[Dict[str, str]]:
    store_name = get_or_create_store_name(vault_id)
    client = _client()
    docs: List[Dict[str, str]] = []

    try:
        if hasattr(client.file_search_stores, "documents"):
            results = client.file_search_stores.documents.list(parent=store_name)
            for doc in results or []:
                docs.append(
                    {
                        "name": getattr(doc, "name", ""),
                        "display_name": getattr(doc, "display_name", ""),
                        "state": str(getattr(doc, "state", "")),
                    }
                )
    except Exception:
        pass

    return docs


def upload_texts(store_name: str, records: Iterable[Tuple[str, str, str]]) -> int:
    client = _client()
    uploaded = 0

    for document_id, chunk_id, text in records:
        if not text.strip():
            continue

        with NamedTemporaryFile(mode="w", suffix=".txt", delete=True, encoding="utf-8") as tmp:
            tmp.write(text)
            tmp.flush()
            try:
                operation = client.file_search_stores.upload_to_file_search_store(
                    file=tmp.name,
                    file_search_store_name=store_name,
                    config={"display_name": f"{document_id}-{chunk_id}"},
                )
                _wait_for_operation(client, operation)
            except Exception as exc:
                raise FileSearchError(f"Failed uploading file-search chunk: {exc}") from exc
            uploaded += 1

    return uploaded


def generate_file_search_answer(store_name: str, query: str) -> tuple[str, int]:
    client = _client()
    try:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=(
                "Answer the question using file search context. Preserve token markers in the "
                "form <<TYPE:tok_xxx>> exactly when present.\n\n"
                f"Question: {query}"
            ),
            config=types.GenerateContentConfig(
                tools=[
                    types.Tool(
                        file_search=types.FileSearch(file_search_store_names=[store_name])
                    )
                ]
            ),
        )
    except Exception as exc:
        raise FileSearchError(f"File search query failed: {exc}") from exc

    text = response.text or ""
    citations = 0
    try:
        candidate = response.candidates[0]
        grounding_metadata = getattr(candidate, "grounding_metadata", None)
        if grounding_metadata:
            grounding_chunks = getattr(grounding_metadata, "grounding_chunks", None)
            grounding_supports = getattr(grounding_metadata, "grounding_supports", None)
            citations = len(grounding_chunks or grounding_supports or [])
    except Exception:
        citations = 0

    return text, citations
