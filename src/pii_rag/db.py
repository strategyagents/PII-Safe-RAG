from __future__ import annotations

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from pii_rag.config import settings

engine = create_engine(settings.vault_db_url, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def ensure_schema_compatibility() -> None:
    inspector = inspect(engine)
    with engine.begin() as conn:
        if inspector.has_table("token_vault"):
            columns = {col["name"] for col in inspector.get_columns("token_vault")}
            if "vault_id" not in columns:
                conn.execute(
                    text("ALTER TABLE token_vault ADD COLUMN vault_id VARCHAR(128) NOT NULL DEFAULT 'default'")
                )

        if inspector.has_table("audit_logs"):
            columns = {col["name"] for col in inspector.get_columns("audit_logs")}
            if "vault_id" not in columns:
                conn.execute(
                    text("ALTER TABLE audit_logs ADD COLUMN vault_id VARCHAR(128) NOT NULL DEFAULT 'default'")
                )


def get_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
