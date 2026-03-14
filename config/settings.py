import os
from functools import lru_cache
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    # Data paths
    DATA_PATH: str = "./data/supplementary-data/pdf-resumes.csv"
    FAISS_PATH: str = "./vectorstore-pdf"
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"

    # LLM configuration
    NEBIUS_API_KEY: str = ""
    NIBUS_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    LLM_BASE_URL: str = ""
    OPENAI_BASE_URL: str = ""
    LLM_MODEL: str = "gpt-4o-mini"

    # ChromaDB
    CHROMA_PATH: str = "./chromadb"
    CHROMA_COLLECTION: str = "resumes"

    # Database
    DB_URL: str = "sqlite:///./warehouse.db"

    # Bronze storage
    BRONZE_PATH: str = "./warehouse/bronze"

    # Synthetic data fill (fills missing contact fields, never replaces real data)
    SYNTHETIC_FILL_ENABLED: bool = True
    PII_SEED: int = 42

    # Data Simulator
    SIMULATOR_INTERVAL_SEC: float = 2.0

    # Matching
    MATCH_TOP_K: int = 10

    # Preprocessing
    MIN_RESUME_LENGTH: int = 100
    MAX_RESUME_LENGTH: int = 50000

    # RAG
    RAG_K_THRESHOLD: int = 5
    CHUNK_SIZE: int = 1024
    CHUNK_OVERLAP: int = 500

    @property
    def api_key(self) -> str:
        return self.NEBIUS_API_KEY or self.NIBUS_API_KEY or self.OPENAI_API_KEY or ""

    @property
    def base_url(self) -> str:
        return self.LLM_BASE_URL or self.OPENAI_BASE_URL or ""

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
