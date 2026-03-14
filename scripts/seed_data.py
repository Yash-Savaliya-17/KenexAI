"""Seed the warehouse from existing CSV data files."""
import sys
import os
import logging

# Add project root to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import get_settings
from warehouse.database import init_db, get_session
from pipeline.etl_runner import run_full_pipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def seed():
    settings = get_settings()

    logger.info("Initializing database...")
    init_db()

    csv_files = [
        settings.DATA_PATH,
    ]

    for csv_path in csv_files:
        if not os.path.exists(csv_path):
            logger.warning(f"File not found, skipping: {csv_path}")
            continue

        logger.info(f"Processing: {csv_path}")
        with get_session() as session:
            stats = run_full_pipeline(
                session=session,
                source_path=csv_path,
                batch_size=500,
                pii_enabled=settings.SYNTHETIC_FILL_ENABLED,
            )
            logger.info(f"  Results: {stats}")

    logger.info("Seeding complete.")


if __name__ == "__main__":
    seed()
