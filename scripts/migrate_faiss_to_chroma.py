"""One-time migration: FAISS indexes → ChromaDB collections."""
import sys
import os
import logging

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import get_settings
from rag.vectorstore import ChromaVectorStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def migrate():
    settings = get_settings()

    try:
        from langchain_community.embeddings import HuggingFaceEmbeddings
        from langchain_community.vectorstores import FAISS
        from langchain_community.vectorstores.faiss import DistanceStrategy
    except ImportError:
        logger.error("langchain-community with FAISS support required for migration.")
        return

    embedding_model = HuggingFaceEmbeddings(
        model_name=settings.EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
    )

    # Migrate each FAISS index
    faiss_dirs = {
        "vectorstore": "resumes_synthetic",
        "vectorstore-pdf": "resumes_pdf",
        "vectorstore-synthetic": "resumes_synthetic_alt",
    }

    for faiss_dir, collection_name in faiss_dirs.items():
        faiss_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), faiss_dir)
        if not os.path.exists(os.path.join(faiss_path, "index.faiss")):
            logger.info(f"Skipping {faiss_dir} (not found).")
            continue

        logger.info(f"Migrating {faiss_dir} → ChromaDB collection '{collection_name}'...")

        try:
            faiss_store = FAISS.load_local(
                faiss_path,
                embedding_model,
                distance_strategy=DistanceStrategy.COSINE,
                allow_dangerous_deserialization=True,
            )

            # Extract all documents from FAISS
            docstore = faiss_store.docstore
            index_to_id = faiss_store.index_to_docstore_id

            texts = []
            metadatas = []
            ids = []

            for idx, doc_id in index_to_id.items():
                doc = docstore.search(doc_id)
                if doc and hasattr(doc, "page_content"):
                    texts.append(doc.page_content)
                    meta = dict(doc.metadata) if doc.metadata else {}
                    # Ensure ID is in metadata
                    if "ID" in meta:
                        meta["ID"] = str(meta["ID"])
                    metadatas.append(meta)
                    ids.append(f"{collection_name}_{idx}")

            if texts:
                chroma_store = ChromaVectorStore(
                    path=settings.CHROMA_PATH,
                    collection_name=collection_name,
                    embedding_function=embedding_model,
                )
                chroma_store.add_documents(texts=texts, metadatas=metadatas, ids=ids)
                logger.info(f"  Migrated {len(texts)} documents.")
            else:
                logger.warning(f"  No documents found in {faiss_dir}.")

        except Exception as e:
            logger.error(f"  Failed to migrate {faiss_dir}: {e}")
            continue

    # Also create the default 'resumes' collection from the primary FAISS index
    primary_faiss = settings.FAISS_PATH
    if os.path.exists(os.path.join(primary_faiss, "index.faiss")):
        logger.info(f"Creating default '{settings.CHROMA_COLLECTION}' collection from {primary_faiss}...")
        try:
            faiss_store = FAISS.load_local(
                primary_faiss,
                embedding_model,
                distance_strategy=DistanceStrategy.COSINE,
                allow_dangerous_deserialization=True,
            )
            docstore = faiss_store.docstore
            index_to_id = faiss_store.index_to_docstore_id

            texts, metadatas, ids = [], [], []
            for idx, doc_id in index_to_id.items():
                doc = docstore.search(doc_id)
                if doc and hasattr(doc, "page_content"):
                    texts.append(doc.page_content)
                    meta = dict(doc.metadata) if doc.metadata else {}
                    if "ID" in meta:
                        meta["ID"] = str(meta["ID"])
                    metadatas.append(meta)
                    ids.append(f"primary_{idx}")

            if texts:
                chroma_store = ChromaVectorStore(
                    path=settings.CHROMA_PATH,
                    collection_name=settings.CHROMA_COLLECTION,
                    embedding_function=embedding_model,
                )
                chroma_store.add_documents(texts=texts, metadatas=metadatas, ids=ids)
                logger.info(f"  Migrated {len(texts)} documents to '{settings.CHROMA_COLLECTION}'.")
        except Exception as e:
            logger.error(f"  Failed: {e}")

    logger.info("Migration complete.")


if __name__ == "__main__":
    migrate()
