import logging

import pandas as pd
from langchain.text_splitter import RecursiveCharacterTextSplitter

from config.settings import get_settings

logger = logging.getLogger(__name__)

try:
    from rag.vectorstore import ChromaVectorStore, _HAS_CHROMADB
except ImportError:
    _HAS_CHROMADB = False


def ingest(
    df: pd.DataFrame,
    content_column: str,
    embedding_model,
    chroma_path: str = None,
    collection_name: str = None,
):
    """Ingest a DataFrame of resumes into a vector store.

    Uses ChromaDB if available, otherwise falls back to FAISS.
    """
    settings = get_settings()

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
    )

    if _HAS_CHROMADB:
        chroma_path = chroma_path or settings.CHROMA_PATH
        collection_name = collection_name or settings.CHROMA_COLLECTION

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
    else:
        # Fallback to FAISS
        from langchain_community.vectorstores import FAISS
        from langchain_community.vectorstores.faiss import DistanceStrategy
        from langchain_community.document_loaders import DataFrameLoader

        loader = DataFrameLoader(df, page_content_column=content_column)
        documents = loader.load()
        document_chunks = text_splitter.split_documents(documents)

        vectorstore_db = FAISS.from_documents(
            document_chunks, embedding_model,
            distance_strategy=DistanceStrategy.COSINE,
        )
        logger.info(f"Ingested {len(df)} documents into FAISS.")
        return vectorstore_db
