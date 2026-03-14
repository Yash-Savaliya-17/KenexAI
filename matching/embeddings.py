import numpy as np
from sentence_transformers import SentenceTransformer
from config.settings import get_settings


class EmbeddingGenerator:
    """SBERT embedding generator for resume and job description matching."""

    def __init__(self, model_name: str = None):
        if model_name is None:
            model_name = get_settings().EMBEDDING_MODEL
        self.model = SentenceTransformer(model_name)

    def encode_text(self, text: str) -> np.ndarray:
        """Encode a single text into an embedding vector."""
        return self.model.encode(text, show_progress_bar=False)

    def encode_batch(self, texts: list) -> np.ndarray:
        """Encode a batch of texts into embedding vectors."""
        return self.model.encode(texts, show_progress_bar=False, batch_size=64)

    def embed_documents(self, texts: list) -> list:
        """LangChain-compatible interface: returns list of lists."""
        embeddings = self.model.encode(texts, show_progress_bar=False, batch_size=64)
        return embeddings.tolist()

    def embed_query(self, text: str) -> list:
        """LangChain-compatible interface: returns a single list."""
        return self.model.encode(text, show_progress_bar=False).tolist()
