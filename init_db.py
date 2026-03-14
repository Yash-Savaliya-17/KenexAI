"""Initialize database tables and required directories."""

import os
import sys
from pathlib import Path

# Ensure project root is on sys.path
sys.path.insert(0, os.path.dirname(__file__))

from config.settings import get_settings
from warehouse.database import get_engine, init_db as _init_db
from warehouse.models import Base


def _migrate_silver_columns(engine):
    """Add new columns to silver_resumes if they don't exist (SQLite safe)."""
    from sqlalchemy import inspect, text

    insp = inspect(engine)
    if "silver_resumes" not in insp.get_table_names():
        return

    existing = {col["name"] for col in insp.get_columns("silver_resumes")}

    new_columns = {
        "candidate_phone": "VARCHAR(50) DEFAULT ''",
        "candidate_summary": "TEXT DEFAULT ''",
        "quality_score": "FLOAT DEFAULT 1.0",
        "quality_flags_json": "TEXT DEFAULT '[]'",
        "content_hash": "VARCHAR(64) DEFAULT ''",
    }

    with engine.begin() as conn:
        for col_name, col_def in new_columns.items():
            if col_name not in existing:
                conn.execute(text(
                    f"ALTER TABLE silver_resumes ADD COLUMN {col_name} {col_def}"
                ))

        conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_silver_content_hash ON silver_resumes(content_hash)"
        ))


def init():
    settings = get_settings()

    # Create runtime directories
    Path("warehouse").mkdir(exist_ok=True)
    Path(settings.BRONZE_PATH).mkdir(parents=True, exist_ok=True)
    Path(settings.CHROMA_PATH).mkdir(parents=True, exist_ok=True)

    # Create all database tables
    engine = _init_db()

    # Migrate existing tables if needed
    _migrate_silver_columns(engine)

    print("Database tables created successfully.")
    print(f"  Bronze path: {settings.BRONZE_PATH}")
    print(f"  ChromaDB path: {settings.CHROMA_PATH}")
    print(f"  Database: {engine.url}")


if __name__ == "__main__":
    init()
