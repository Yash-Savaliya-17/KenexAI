"""Simulates streaming resume ingestion at configurable intervals."""

import time
from datetime import datetime

import pandas as pd


class StreamSimulator:
    """Yields resume records from a DataFrame at periodic intervals."""

    def __init__(self, source_df: pd.DataFrame, interval_seconds: float = 2.0):
        self.source = source_df
        self.interval = interval_seconds

    def stream_resumes(self):
        """Yield one resume at a time with delay between each."""
        for _, row in self.source.iterrows():
            yield {
                "id": str(row["ID"]),
                "text": str(row["Resume"]),
                "timestamp": datetime.now().isoformat(),
            }
            time.sleep(self.interval)

    def batch_stream(self, batch_size: int = 50):
        """Yield batches of resumes with delay between batches."""
        batch = []
        for _, row in self.source.iterrows():
            batch.append({
                "id": str(row["ID"]),
                "text": str(row["Resume"]),
                "timestamp": datetime.now().isoformat(),
            })
            if len(batch) >= batch_size:
                yield batch
                batch = []
                time.sleep(self.interval)
        if batch:
            yield batch
