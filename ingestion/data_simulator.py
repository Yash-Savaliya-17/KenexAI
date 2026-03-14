import time
import logging
from typing import Callable, Optional

import pandas as pd

logger = logging.getLogger(__name__)


class DataSourceSimulator:
    """Simulate real-world resume ingestion by streaming data at intervals."""

    def __init__(self, interval_sec: float = 2.0):
        self.interval_sec = interval_sec
        self._running = False

    def stream_rows(self, df: pd.DataFrame, callback: Callable, limit: Optional[int] = None):
        """Stream DataFrame rows to a callback at configured intervals.

        Args:
            df: DataFrame with resume data
            callback: Function called with (index, row_dict) for each row
            limit: Max rows to stream (None = all)
        """
        self._running = True
        count = 0

        for idx, row in df.iterrows():
            if not self._running:
                logger.info("Simulator stopped.")
                break
            if limit and count >= limit:
                break

            callback(count, row.to_dict())
            count += 1

            if self._running and (limit is None or count < limit):
                time.sleep(self.interval_sec)

        self._running = False
        logger.info(f"Simulator finished. Streamed {count} records.")
        return count

    def stop(self):
        """Stop the streaming."""
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running
