import logging
from pathlib import Path

import pandas as pd
from sqlalchemy.orm import Session

from pipeline.bronze import BronzeLayer
from pipeline.silver import SilverLayer
from pipeline.gold import GoldLayer
from ingestion.sources import load_all_resumes, read_csv_resumes

logger = logging.getLogger(__name__)


def run_full_pipeline(
    session: Session,
    source_path: str = None,
    df: pd.DataFrame = None,
    batch_size: int = 500,
    pii_enabled: bool = None,
) -> dict:
    """Run the full ETL pipeline: source → bronze → silver → gold.

    Args:
        session: SQLAlchemy session
        source_path: Path to a CSV file or directory of resumes
        df: Alternatively, pass a DataFrame directly
        batch_size: Records per batch
        pii_enabled: Override PII anonymization setting

    Returns dict with counts at each stage.
    """
    stats = {"bronze": 0, "silver": 0, "gold": 0}

    # Load data
    if df is None and source_path:
        path = Path(source_path)
        if path.is_file() and path.suffix == ".csv":
            df = read_csv_resumes(path)
        elif path.is_dir():
            df = load_all_resumes(path)
        else:
            raise ValueError(f"Invalid source path: {source_path}")

    if df is None or df.empty:
        logger.warning("No data to process.")
        return stats

    # Bronze: ingest raw data
    bronze_layer = BronzeLayer(session)
    records = []
    for _, row in df.iterrows():
        records.append({
            "raw_text": str(row.get("Resume", "")),
            "source_file": str(row.get("source_file", "")),
            "file_type": str(row.get("file_type", "csv")),
        })
    bronze_ids = bronze_layer.ingest_batch(records)
    stats["bronze"] = len(bronze_ids)
    session.commit()

    # Silver: process bronze records
    silver_layer = SilverLayer(session, pii_enabled=pii_enabled)
    stats["silver"] = silver_layer.promote_batch(limit=batch_size * 10)
    stats["silver_profile"] = silver_layer.last_batch_profile
    session.commit()

    # Gold: promote to star schema
    gold_layer = GoldLayer(session)
    stats["gold"] = gold_layer.promote_to_warehouse(limit=batch_size * 10)
    session.commit()

    logger.info(f"Pipeline complete. Stats: {stats}")
    return stats


def run_incremental(session: Session, batch_size: int = 500, pii_enabled: bool = None) -> dict:
    """Process only unprocessed records through silver and gold.

    Returns dict with counts.
    """
    stats = {"silver": 0, "gold": 0}

    silver_layer = SilverLayer(session, pii_enabled=pii_enabled)
    stats["silver"] = silver_layer.promote_batch(limit=batch_size)
    stats["silver_profile"] = silver_layer.last_batch_profile
    session.commit()

    gold_layer = GoldLayer(session)
    stats["gold"] = gold_layer.promote_to_warehouse(limit=batch_size)
    session.commit()

    logger.info(f"Incremental pipeline complete. Stats: {stats}")
    return stats
