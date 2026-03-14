"""Bronze layer: stores raw unstructured resume text as JSON files."""

import json
import uuid
from datetime import datetime
from pathlib import Path


class BronzeStore:
    """File-based storage for raw resume data."""

    def __init__(self, storage_path: str):
        self.path = Path(storage_path)
        self.path.mkdir(parents=True, exist_ok=True)

    def store(self, resume_id: str, raw_text: str, metadata: dict | None = None) -> str:
        """Store raw resume text as a JSON file. Returns the storage key."""
        metadata = metadata or {}
        key = f"{resume_id}_{uuid.uuid4().hex[:8]}.json"
        record = {
            "resume_id": resume_id,
            "raw_text": raw_text,
            "source": metadata.get("source", "unknown"),
            "filename": metadata.get("filename", ""),
            "is_anonymized": metadata.get("is_anonymized", False),
            "ingested_at": datetime.utcnow().isoformat(),
        }
        (self.path / key).write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        return key

    def load(self, key: str) -> dict:
        """Load a raw resume record by its storage key."""
        filepath = self.path / key
        return json.loads(filepath.read_text(encoding="utf-8"))

    def list_all(self) -> list[str]:
        """List all stored resume keys."""
        return [f.name for f in self.path.glob("*.json")]

    def count(self) -> int:
        return len(self.list_all())
