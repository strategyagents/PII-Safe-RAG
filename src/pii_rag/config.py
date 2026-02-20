from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-2.0-flash", alias="GEMINI_MODEL")
    gemini_file_search_store_name: str | None = Field(
        default=None,
        alias="GEMINI_FILE_SEARCH_STORE_NAME",
    )
    gemini_file_search_store_display_name: str = Field(
        default="pii-rag-store",
        alias="GEMINI_FILE_SEARCH_STORE_DISPLAY_NAME",
    )
    gemini_store_state_path: str = Field(
        default="/data/gemini_file_search_stores.json",
        alias="GEMINI_STORE_STATE_PATH",
    )
    default_vault_id: str = Field(default="default", alias="DEFAULT_VAULT_ID")

    vault_db_url: str = Field(default="sqlite:///./vault.db", alias="VAULT_DB_URL")

    pii_token_key: str = Field(default="change-me", alias="PII_TOKEN_KEY")
    pii_policy_dir: str = Field(default="src/pii_rag/policies", alias="PII_POLICY_DIR")
    auth_allow_rehydrate: bool = Field(default=False, alias="AUTH_ALLOW_REHYDRATE")

    chunk_size: int = Field(default=800, alias="CHUNK_SIZE")
    chunk_overlap: int = Field(default=120, alias="CHUNK_OVERLAP")


settings = Settings()
