import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from warehouse.models import BronzeResume

logger = logging.getLogger(__name__)


class BronzeLayer:
    """Bronze layer: stores raw unprocessed resume data."""

    def __init__(self, session: Session):
        self.session = session

    def ingest_raw(
        self,
        raw_text: str,
        source_file: str = "",
        file_type: str = "csv",
    ) -> int:
        """Insert a single raw resume into the bronze table. Returns the record ID."""
        record = BronzeResume(
            source_file=source_file,
            raw_text=raw_text,
            file_type=file_type,
            received_at=datetime.now(timezone.utc),
            processed=False,
        )
        self.session.add(record)
        self.session.flush()
        return record.id

    def ingest_batch(self, records: list) -> list:
        """Bulk insert raw resumes.

        Args:
            records: list of dicts with keys: raw_text, source_file, file_type

        Returns list of inserted IDs.
        """
        ids = []
        for rec in records:
            bronze = BronzeResume(
                source_file=rec.get("source_file", ""),
                raw_text=rec["raw_text"],
                file_type=rec.get("file_type", "csv"),
                received_at=datetime.now(timezone.utc),
                processed=False,
            )
            self.session.add(bronze)
            self.session.flush()
            ids.append(bronze.id)

        logger.info(f"Bronze: ingested {len(ids)} records.")
        return ids

    def get_unprocessed(self, limit: int = 100) -> list:
        """Get unprocessed bronze records."""
        return (
            self.session.query(BronzeResume)
            .filter(BronzeResume.processed == False)
            .limit(limit)
            .all()
        )

    def count(self) -> int:
        return self.session.query(BronzeResume).count()

    def count_unprocessed(self) -> int:
        return (
            self.session.query(BronzeResume)
            .filter(BronzeResume.processed == False)
            .count()
        )
