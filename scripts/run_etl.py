"""CLI script to run the full ETL pipeline."""
import sys
import os
import argparse
import logging

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import get_settings
from warehouse.database import init_db, get_session
from pipeline.etl_runner import run_full_pipeline, run_incremental

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description="Run the resume ETL pipeline.")
    parser.add_argument("--source", type=str, default=None, help="Path to CSV file or directory of resumes")
    parser.add_argument("--incremental", action="store_true", help="Only process unprocessed records")
    parser.add_argument("--batch-size", type=int, default=500, help="Batch size for processing")
    parser.add_argument("--no-synthetic-fill", action="store_true", help="Disable synthetic data fill for missing fields")
    args = parser.parse_args()

    settings = get_settings()
    init_db()

    pii_enabled = not args.no_synthetic_fill

    if args.incremental:
        logger.info("Running incremental pipeline...")
        with get_session() as session:
            stats = run_incremental(session, batch_size=args.batch_size, pii_enabled=pii_enabled)
    else:
        source = args.source or settings.DATA_PATH
        logger.info(f"Running full pipeline from: {source}")
        with get_session() as session:
            stats = run_full_pipeline(
                session=session,
                source_path=source,
                batch_size=args.batch_size,
                pii_enabled=pii_enabled,
            )

    logger.info(f"Pipeline complete. Stats: {stats}")


if __name__ == "__main__":
    main()
