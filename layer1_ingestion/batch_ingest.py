"""Batch ingestion orchestrator: files → synthetic fill → Bronze storage."""

import pandas as pd

from layer1_ingestion.file_uploader import FileUploader
from layer1_ingestion.pii_synthesizer import PIISynthesizer
from layer2_warehouse.bronze import BronzeStore


class BatchIngestionPipeline:
    """Orchestrates ingestion of resumes into the Bronze layer."""

    def __init__(self, bronze_store: BronzeStore, synthetic_fill: bool = False, pii_seed: int = 42):
        self.bronze = bronze_store
        self.uploader = FileUploader()
        self.synthetic_fill = synthetic_fill
        self.pii = PIISynthesizer(seed=pii_seed) if synthetic_fill else None

    def _store_record(self, record: dict) -> str:
        text = record["raw_text"]
        is_filled = False

        if self.pii:
            parsed = {"name": self.pii._extract_name(text), "email": "", "phone": ""}
            text, _ = self.pii.fill_missing(text, parsed)
            is_filled = True

        return self.bronze.store(
            resume_id=record["original_id"],
            raw_text=text,
            metadata={
                "source": record.get("source", "unknown"),
                "filename": record.get("filename", ""),
                "is_filled": is_filled,
            },
        )

    def ingest_csv(self, csv_path: str) -> int:
        """Read a CSV with ID/Resume columns and store each in Bronze."""
        df = pd.read_csv(csv_path)
        count = 0
        for _, row in df.iterrows():
            record = {
                "original_id": str(row["ID"]),
                "raw_text": str(row["Resume"]),
                "source": "csv_file",
                "filename": csv_path,
            }
            self._store_record(record)
            count += 1
        return count

    def ingest_files(self, files: list) -> int:
        """Process uploaded file objects and store in Bronze."""
        records = self.uploader.process_files(files)
        for record in records:
            self._store_record(record)
        return len(records)
