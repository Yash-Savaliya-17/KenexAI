import logging
from typing import Optional

logger = logging.getLogger(__name__)

try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    _HAS_CHROMADB = True
except ImportError:
    _HAS_CHROMADB = False
    logger.info("chromadb not installed — ChromaVectorStore unavailable, using FAISS instead.")


class ChromaVectorStore:
    """ChromaDB wrapper for vector storage and similarity search."""

    def __init__(
        self,
        path: str = "./chromadb",
        collection_name: str = "resumes",
        embedding_function=None,
    ):
        if not _HAS_CHROMADB:
            raise ImportError(
                "chromadb is not installed. Install it with: pip install chromadb"
            )

        self.path = path
        self.collection_name = collection_name
        self._embedding_function = embedding_function

        self.client = chromadb.PersistentClient(
            path=path,
            settings=ChromaSettings(anonymized_telemetry=False),
        )

        ef = None
        if embedding_function is not None:
            ef = self._wrap_embedding_function(embedding_function)

        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            embedding_function=ef,
            metadata={"hnsw:space": "cosine"},
        )

    def _wrap_embedding_function(self, model):
        """Wrap a HuggingFaceEmbeddings or SentenceTransformer model into ChromaDB's format."""

        class _EmbeddingFn(chromadb.EmbeddingFunction):
            def __call__(self, input: list) -> list:
                if hasattr(model, "embed_documents"):
                    return model.embed_documents(input)
                elif hasattr(model, "encode"):
                    return model.encode(input, show_progress_bar=False).tolist()
                else:
                    raise ValueError("Unsupported embedding model type")

        return _EmbeddingFn()

    def add_documents(
        self,
        texts: list,
        metadatas: Optional[list] = None,
        ids: Optional[list] = None,
    ):
        """Add documents to the collection in batches."""
        if ids is None:
            ids = [str(i) for i in range(len(texts))]
        if metadatas is None:
            metadatas = [{}] * len(texts)

        batch_size = 5000
        for i in range(0, len(texts), batch_size):
            batch_texts = texts[i : i + batch_size]
            batch_ids = ids[i : i + batch_size]
            batch_meta = metadatas[i : i + batch_size]

            self.collection.upsert(
                documents=batch_texts,
                metadatas=batch_meta,
                ids=batch_ids,
            )

        logger.info(f"Added {len(texts)} documents to collection '{self.collection_name}'.")

    def similarity_search(self, query: str, k: int = 5) -> list:
        """Search for similar documents. Returns list of tuples: (text, score, metadata)"""
        results = self.collection.query(
            query_texts=[query],
            n_results=k,
            include=["documents", "distances", "metadatas"],
        )

        output = []
        if results and results["documents"]:
            docs = results["documents"][0]
            distances = results["distances"][0] if results["distances"] else [0] * len(docs)
            metas = results["metadatas"][0] if results["metadatas"] else [{}] * len(docs)

            for doc, dist, meta in zip(docs, distances, metas):
                score = 1.0 - dist
                output.append((doc, score, meta))

        return output

    def similarity_search_with_score(self, query: str, k: int = 5) -> dict:
        """Search and return {ID: score} dict."""
        results = self.collection.query(
            query_texts=[query],
            n_results=k,
            include=["distances", "metadatas"],
        )

        scores = {}
        if results and results["metadatas"]:
            metas = results["metadatas"][0]
            distances = results["distances"][0] if results["distances"] else []

            for meta, dist in zip(metas, distances):
                doc_id = str(meta.get("ID", meta.get("id", "")))
                if doc_id:
                    scores[doc_id] = 1.0 - dist

        return scores

    def count(self) -> int:
        return self.collection.count()

    def delete_collection(self):
        self.client.delete_collection(self.collection_name)
        logger.info(f"Deleted collection '{self.collection_name}'.")
