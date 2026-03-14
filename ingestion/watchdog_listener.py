"""
Watchdog Ingestion Service
==========================
Monitors a local folder (Test_folder) for new resume files (.pdf, .docx)
and automatically triggers the full ETL pipeline + FAISS vector indexing.

Usage:
    python -m ingestion.watchdog_listener

Flow:
    New file detected → Read file → Bronze → Silver → Gold → FAISS VectorDB
"""

import os
import sys
import time
import logging
from pathlib import Path

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# Ensure project root is on sys.path so imports work
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import get_settings
from ingestion.sources import read_pdf, read_word
from warehouse.database import get_session, init_db
from warehouse.models import DimCandidate
from pipeline.etl_runner import run_full_pipeline

import pandas as pd
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_community.vectorstores.faiss import DistanceStrategy
from langchain_community.embeddings import HuggingFaceEmbeddings

# ─── Logging Setup ───────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("watchdog_listener")

# ─── Supported file types ────────────────────────────────────────────────────

VALID_EXTENSIONS = {".pdf", ".docx"}

# ─── Settings ────────────────────────────────────────────────────────────────

settings = get_settings()

# Watch folder path
WATCH_FOLDER = PROJECT_ROOT / "data" / "supplementary-data" / "Test_folder"


class ResumeIngestionHandler(FileSystemEventHandler):
    """Handles new file creation events in the watch folder."""

    def __init__(self):
        super().__init__()
        # Track processed files to prevent duplicate processing
        self.processed_files = set()
        # Load the embedding model once (reused for all files)
        logger.info("Loading embedding model: %s", settings.EMBEDDING_MODEL)
        self.hf_model = HuggingFaceEmbeddings(
            model_name=settings.EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
        )
        # Load existing FAISS index (or start fresh)
        self._load_faiss_index()

    def _load_faiss_index(self):
        """Load the existing FAISS index from disk."""
        faiss_path = PROJECT_ROOT / settings.FAISS_PATH
        try:
            self.vectordb = FAISS.load_local(
                str(faiss_path),
                self.hf_model,
                distance_strategy=DistanceStrategy.COSINE,
                allow_dangerous_deserialization=True,
            )
            logger.info("FAISS index loaded from: %s", faiss_path)
        except Exception:
            self.vectordb = None
            logger.warning("No existing FAISS index found at %s. Will create new one on first file.", faiss_path)

    def on_created(self, event):
        """Called when a new file is created in the watch folder."""
        # Ignore directory creation events
        if event.is_directory:
            return

        file_path = Path(event.src_path)
        file_name = file_path.name
        file_ext = file_path.suffix.lower()

        # Step 1: Check if already processed
        if str(file_path) in self.processed_files:
            return

        logger.info("New file detected: %s", file_name)

        # Step 2: Validate file type
        if file_ext not in VALID_EXTENSIONS:
            logger.warning("Unsupported file skipped: %s (only .pdf and .docx accepted)", file_name)
            return

        logger.info("Valid resume file detected: %s", file_name)

        # Step 3: Wait for file write to complete (1-2 seconds)
        logger.info("Waiting for file write to complete...")
        time.sleep(2)

        # Step 4: Read the file content
        try:
            if file_ext == ".pdf":
                resume_text = read_pdf(file_path)
            elif file_ext == ".docx":
                resume_text = read_word(file_path)

            if not resume_text.strip():
                logger.warning("File is empty or unreadable: %s", file_name)
                return

            logger.info("File read successfully: %s (%d characters)", file_name, len(resume_text))
        except Exception as e:
            logger.error("Failed to read file %s: %s", file_name, e)
            return

        # Step 5: Build a DataFrame for the ETL pipeline
        df = pd.DataFrame([{
            "ID": file_path.stem,
            "Resume": resume_text,
            "source_file": file_name,
            "file_type": file_ext.lstrip("."),
        }])

        # Step 6: Run ETL Pipeline (Bronze → Silver → Gold)
        logger.info("Triggering ETL pipeline for: %s", file_name)
        candidate_id = None
        try:
            init_db()
            with get_session() as session:
                stats = run_full_pipeline(session, df=df, batch_size=10)

                # Get the Gold layer candidate ID for FAISS metadata
                candidate = (
                    session.query(DimCandidate)
                    .order_by(DimCandidate.id.desc())
                    .first()
                )
                if candidate:
                    candidate_id = str(candidate.id)

            logger.info("Bronze ingestion completed: %d record(s)", stats["bronze"])
            logger.info("Silver transformation completed: %d record(s)", stats["silver"])
            logger.info("Gold analytics updated: %d record(s)", stats["gold"])
        except Exception as e:
            logger.error("ETL pipeline failed for %s: %s", file_name, e)
            return

        # Step 7: Add to FAISS VectorDB for RAG Chatbot
        logger.info("Adding to FAISS vector index...")
        try:
            self._add_to_faiss(resume_text, file_name, file_ext.lstrip("."), candidate_id)
            logger.info("FAISS vector index updated successfully")
        except Exception as e:
            logger.error("FAISS indexing failed for %s: %s", file_name, e)

        # Step 8: Mark as processed
        self.processed_files.add(str(file_path))
        logger.info("Processing completed for: %s", file_name)
        logger.info("-" * 60)

    def _add_to_faiss(self, resume_text: str, source_file: str, file_type: str, candidate_id: str = None):
        """Chunk the resume text, embed it, and add to the FAISS index."""
        from langchain.schema import Document

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
        )
        chunks = text_splitter.split_text(resume_text)

        if not chunks:
            logger.warning("No chunks generated from resume text")
            return

        # Build Document objects with ID metadata so the retriever can look them up
        metadata = {}
        if candidate_id:
            metadata["ID"] = candidate_id
        documents = [Document(page_content=chunk, metadata=metadata) for chunk in chunks]

        if self.vectordb is None:
            # Create a new FAISS index from these chunks
            self.vectordb = FAISS.from_documents(
                documents, self.hf_model,
                distance_strategy=DistanceStrategy.COSINE,
            )
        else:
            # Add to existing FAISS index
            self.vectordb.add_documents(documents)

        # Save updated index to disk
        faiss_path = str(PROJECT_ROOT / settings.FAISS_PATH)
        self.vectordb.save_local(faiss_path)
        logger.info("FAISS index saved to: %s (%d chunks added, candidate_id=%s)",
                     faiss_path, len(chunks), candidate_id)


def main():
    """Start the watchdog observer to monitor the Test_folder."""
    # Ensure the watch folder exists
    WATCH_FOLDER.mkdir(parents=True, exist_ok=True)

    logger.info("=" * 60)
    logger.info("Resume Watchdog Ingestion Service")
    logger.info("=" * 60)
    logger.info("Watch folder : %s", WATCH_FOLDER)
    logger.info("FAISS path   : %s", PROJECT_ROOT / settings.FAISS_PATH)
    logger.info("Database     : %s", settings.DB_URL)
    logger.info("Embedding    : %s", settings.EMBEDDING_MODEL)
    logger.info("=" * 60)

    # Initialize the database tables
    init_db()
    logger.info("Database initialized")

    # Create the event handler and observer
    handler = ResumeIngestionHandler()
    observer = Observer()
    observer.schedule(handler, str(WATCH_FOLDER), recursive=False)

    # Start watching
    observer.start()
    logger.info("Watcher started. Monitoring: %s", WATCH_FOLDER)
    logger.info("Drop .pdf or .docx files into the folder to process them")
    logger.info("Press Ctrl+C to stop")
    logger.info("-" * 60)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Shutdown signal received. Stopping watcher...")
        observer.stop()

    observer.join()
    logger.info("Watcher stopped. Goodbye!")


if __name__ == "__main__":
    main()
