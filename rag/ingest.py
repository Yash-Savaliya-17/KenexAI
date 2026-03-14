import logging

import pandas as pd
from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag.vectorstore import ChromaVectorStore
from config.settings import get_settings

logger = logging.getLogger(__name__)


def ingest(
    df: pd.DataFrame,
    content_column: str,
    embedding_model,
    chroma_path: str = None,
    collection_name: str = None,
) -> ChromaVectorStore:
    """Ingest a DataFrame of resumes into ChromaDB.

    Args:
        df: DataFrame with at least content_column and 'ID'
        content_column: Column name containing resume text
        embedding_model: HuggingFace embedding model or SentenceTransformer
        chroma_path: Path for ChromaDB persistence
        collection_name: ChromaDB collection name

    Returns ChromaVectorStore instance.
    """
    settings = get_settings()
    chroma_path = chroma_path or settings.CHROMA_PATH
    collection_name = collection_name or settings.CHROMA_COLLECTION

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
    )

    # Build ChromaDB vectorstore
    store = ChromaVectorStore(
        path=chroma_path,
        collection_name=collection_name,
        embedding_function=embedding_model,
    )

    texts = []
    metadatas = []
    ids = []
    chunk_counter = 0

    for _, row in df.iterrows():
        content = str(row[content_column])
        doc_id = str(row.get("ID", ""))

        chunks = text_splitter.split_text(content)
        for chunk in chunks:
            texts.append(chunk)
            metadatas.append({"ID": doc_id, "source": "ingestion"})
            ids.append(f"{doc_id}_chunk_{chunk_counter}")
            chunk_counter += 1

    if texts:
        store.add_documents(texts=texts, metadatas=metadatas, ids=ids)
        logger.info(f"Ingested {len(df)} documents ({chunk_counter} chunks) into ChromaDB.")

    return store
