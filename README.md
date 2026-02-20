# PII-Safe RAG with Multi-Vault Gemini File Search

A demo showing how to keep raw PII out of retrieval data while supporting controlled, auditable rehydration for authorized roles.

## Highlights
- Gemini File Search backend (`google-genai`)
- Multiple vaults (each vault maps to its own file-search store)
- Deterministic per-vault PII tokenization (`<<TYPE:tok_xxx>>`)
- Vault-scoped rehydration (`privacy_officer` + `AUTH_ALLOW_REHYDRATE=true`)
- Audit logging for rehydration events
- Docker-served UI and API at `http://localhost:8000`
- YAML-based PII masking policies (no code edits required to update patterns)

## Run
1. Set your API key (env or `.env`):
   - `GEMINI_API_KEY=...`
2. Start:

```bash
docker compose up --build --remove-orphans
```

## Main UI Flow
![User Interface](/images/FIleSearchUI.png)
- Create/list/delete vaults
- Upload text files into selected vault
- Ask questions against selected vault and role

## Examples
### Public Role
![User Interface](/images/publicRole.png)

### Elevated Role
![User Interface](/images/officerRole.png)

## Key API Endpoints
- `GET /api/vaults`
- `POST /api/vaults` (form field: `name`)
- `DELETE /api/vaults/{vault_id}`
- `GET /api/vaults/{vault_id}/documents`
- `POST /api/upload` (multipart: `vault_id`, `files`)
- `POST /api/ask` (`query`, `role`, `vault_id`)
- `POST /ingest` and `POST /query` remain available

## PII Policy Files
PII detection/masking rules are loaded from YAML files in `PII_POLICY_DIR` (default: `src/pii_rag/policies`).

Default policy file:
- `src/pii_rag/policies/default.yaml`

Example format:

```yaml
version: 1
types:
  - name: EMAIL
    enabled: true
    pattern: "\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}\\b"
    flags: [IGNORECASE]
    normalize: lower_strip

  - name: PHONE
    enabled: true
    pattern: "\\b(?:\\+?1[\\s.-]?)?(?:\\(?\\d{3}\\)?[\\s.-]?)\\d{3}[\\s.-]?\\d{4}\\b"
    flags: []
    normalize: digits
```

Supported normalize strategies:
- `strip`
- `lower_strip`
- `digits`

## Environment Variables
- `GEMINI_API_KEY`
- `GEMINI_MODEL=gemini-2.0-flash`
- `GEMINI_FILE_SEARCH_STORE_NAME=` (optional fixed store)
- `GEMINI_FILE_SEARCH_STORE_DISPLAY_NAME=pii-rag-store`
- `GEMINI_STORE_STATE_PATH=/data/gemini_file_search_stores.json`
- `DEFAULT_VAULT_ID=default`
- `VAULT_DB_URL=sqlite:////data/vault.db`
- `PII_TOKEN_KEY=change-me`
- `PII_POLICY_DIR=src/pii_rag/policies`
- `AUTH_ALLOW_REHYDRATE=false`
- `CHUNK_SIZE=800`
- `CHUNK_OVERLAP=120`

## Notes
- Uploaded files are decoded as UTF-8 text for ingestion/tokenization.
- If upgrading from older single-vault DB state, schema compatibility runs automatically at startup.
