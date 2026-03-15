import sys
import os
import re
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

import pandas as pd
import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage
from langchain_openai.chat_models import ChatOpenAI

from langchain_community.vectorstores import FAISS
from langchain_community.vectorstores.faiss import DistanceStrategy
from langchain_community.embeddings import HuggingFaceEmbeddings

from config.settings import get_settings
from rag.llm_agent import ChatBot
from rag.retriever import SelfQueryRetriever
from matching.embeddings import EmbeddingGenerator
from ingestion.sources import load_uploaded_files
from warehouse.database import get_session, init_db
from warehouse.queries import get_candidates_dataframe
import ui.components.verbosity as verbosity
from ui.components.theme import apply_theme

settings = get_settings()

st.set_page_config(page_title="RAG Chatbot", page_icon="💬", layout="wide")
apply_theme()

st.markdown(
    "<h1 style='margin-bottom:0;font-size:1.8rem'>RAG Chatbot</h1>"
    "<p style='color:#8C857E; font-size:0.85rem; margin-top:0.25rem; margin-bottom:1.5rem;"
    " font-family:Space Grotesk,sans-serif; letter-spacing:0.01em'>"
    "Retrieval-Augmented Generation for intelligent resume screening"
    "</p>",
    unsafe_allow_html=True,
)

# ─── Welcome Message ──────────────────────────────────────────────────────────

welcome_message = """
#### Resume Screening Chatbot

This chatbot uses **Retrieval-Augmented Generation (RAG)** to help you screen resumes.

**Getting started:**
1. Set your API key in the sidebar
2. Type a **job description** to find matching candidates
3. Or type an **applicant ID** to retrieve a specific resume
4. Ask follow-up questions about retrieved candidates

**Modes:**
- **Generic RAG**: Direct similarity search
- **RAG Fusion**: Decomposes query into sub-queries + Reciprocal Rank Fusion
"""

# ─── Helper: build combined DataFrame (CSV + DB candidates) ─────────────────

def _load_combined_df():
    """Load candidates from both the CSV file and the Gold layer database."""
    # Start with the CSV data
    csv_df = pd.read_csv(settings.DATA_PATH)
    csv_df["ID"] = csv_df["ID"].astype(str)

    # Merge in Gold layer candidates from the database
    try:
        init_db()
        with get_session() as session:
            db_df = get_candidates_dataframe(session)
        if not db_df.empty:
            db_df["ID"] = db_df["ID"].astype(str)
            combined = pd.concat([csv_df, db_df], ignore_index=True)
            combined = combined.drop_duplicates(subset=["Resume"], keep="last")
            return combined
    except Exception:
        pass

    return csv_df


def _load_faiss_and_pipeline(df):
    """Load FAISS index from disk and create the RAG pipeline."""
    try:
        hf_model = HuggingFaceEmbeddings(
            model_name=settings.EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
        )
        vectordb = FAISS.load_local(
            settings.FAISS_PATH,
            hf_model,
            distance_strategy=DistanceStrategy.COSINE,
            allow_dangerous_deserialization=True,
        )
        return SelfQueryRetriever(vectordb, df)
    except Exception:
        return None


# ─── Session State Init ──────────────────────────────────────────────────────

if "chat_history" not in st.session_state:
    st.session_state.chat_history = [AIMessage(content=welcome_message)]

if "df" not in st.session_state:
    st.session_state.df = _load_combined_df()

if "embedding_model" not in st.session_state:
    st.session_state.embedding_model = EmbeddingGenerator(settings.EMBEDDING_MODEL)

if "rag_pipeline" not in st.session_state:
    st.session_state.rag_pipeline = _load_faiss_and_pipeline(st.session_state.df)

if "resume_list" not in st.session_state:
    st.session_state.resume_list = []


# ─── Helper Functions ─────────────────────────────────────────────────────────

def check_api_key(api_key: str, model_name: str, base_url: str = ""):
    try:
        llm_kwargs = {"model": model_name, "api_key": api_key, "temperature": 0}
        if base_url:
            llm_kwargs["base_url"] = base_url
        _ = ChatOpenAI(**llm_kwargs).invoke("Hello")
        return True, ""
    except Exception as e:
        return False, str(e)


def clear_message():
    st.session_state.resume_list = []
    st.session_state.chat_history = [AIMessage(content=welcome_message)]


def build_history_for_prompt(max_turns: int = 8):
    history = []
    for message in st.session_state.chat_history:
        if isinstance(message, HumanMessage):
            history.append(f"Human: {message.content}")
        elif isinstance(message, AIMessage):
            history.append(f"AI: {message.content}")
    return history[-max_turns:]


def should_reuse_previous_docs(query: str, previous_docs: list) -> bool:
    if not previous_docs:
        return False
    explicit_id = re.search(r"(?:applicant\s*)?(?:id|#)\s*[:#-]?\s*\d+", query, flags=re.IGNORECASE)
    if explicit_id:
        return False
    followup_markers = [
        "name of them", "their name", "their names", "who are they",
        "who is he", "who is she", "compare them", "which one",
        "which candidate", "selected candidate", "those candidates", "them",
    ]
    normalized = query.lower()
    return any(marker in normalized for marker in followup_markers)


def upload_file():
    uploaded = st.session_state.uploaded_file
    files = uploaded if isinstance(uploaded, list) else ([uploaded] if uploaded else [])
    if files:
        df_load = load_uploaded_files(files)
        if not df_load.empty:
            with st.spinner("Indexing uploaded files..."):
                from langchain.text_splitter import RecursiveCharacterTextSplitter
                from langchain_community.document_loaders import DataFrameLoader

                st.session_state.df = df_load
                loader = DataFrameLoader(df_load, page_content_column="Resume")
                text_splitter = RecursiveCharacterTextSplitter(
                    chunk_size=settings.CHUNK_SIZE,
                    chunk_overlap=settings.CHUNK_OVERLAP,
                )
                documents = loader.load()
                document_chunks = text_splitter.split_documents(documents)

                hf_model = HuggingFaceEmbeddings(
                    model_name=settings.EMBEDDING_MODEL,
                    model_kwargs={"device": "cpu"},
                )
                vectordb = FAISS.from_documents(
                    document_chunks, hf_model,
                    distance_strategy=DistanceStrategy.COSINE,
                )
                st.session_state.rag_pipeline = SelfQueryRetriever(vectordb, st.session_state.df)
                st.session_state.resume_list = []
                st.session_state.chat_history = [AIMessage(content=welcome_message)]


# ─── Sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("# Control Panel")

    st.text_input("API Key (Nebius/OpenAI-compatible)", type="password", value=settings.api_key, key="api_key")
    st.text_input("Base URL (optional)", value=settings.base_url, key="base_url")
    st.selectbox("RAG Mode", ["Generic RAG", "RAG Fusion"], key="rag_selection")
    st.text_input("LLM Model", settings.LLM_MODEL, key="gpt_selection")
    st.file_uploader(
        "Upload resumes (CSV, PDF, or DOCX)",
        type=["csv", "pdf", "docx"],
        accept_multiple_files=True,
        key="uploaded_file",
        on_change=upload_file,
    )
    st.button("Clear conversation", on_click=clear_message)

    if st.button("🔄 Refresh Data"):
        st.session_state.df = _load_combined_df()
        st.session_state.rag_pipeline = _load_faiss_and_pipeline(st.session_state.df)
        st.session_state.resume_list = []
        st.toast("Data and FAISS index reloaded!")
        st.rerun()

# ─── Chat UI ──────────────────────────────────────────────────────────────────

user_query = st.chat_input("Type your message here...")

for message in st.session_state.chat_history:
    if isinstance(message, AIMessage):
        with st.chat_message("AI"):
            st.write(message.content)
    elif isinstance(message, HumanMessage):
        with st.chat_message("Human"):
            st.write(message.content)
    elif isinstance(message, tuple):
        with st.chat_message("AI"):
            verbosity.render(*message[1:])

if not st.session_state.api_key:
    st.info("Please add your API key in the sidebar to continue.")
    st.stop()

if st.session_state.api_key.startswith("v1.") and not st.session_state.base_url:
    st.error("Nebius-style API key detected. Please set Base URL in the sidebar.")
    st.stop()

if st.session_state.rag_pipeline is None:
    st.warning("No vector store loaded. Please upload resumes or run the migration script.")
    st.stop()

retriever = st.session_state.rag_pipeline

llm = ChatBot(
    api_key=st.session_state.api_key,
    model=st.session_state.gpt_selection,
    base_url=st.session_state.base_url,
)

if user_query is not None and user_query != "":
    with st.chat_message("Human"):
        st.markdown(user_query)
        st.session_state.chat_history.append(HumanMessage(content=user_query))

    with st.chat_message("AI"):
        start = time.time()
        with st.spinner("Generating answers..."):
            document_list = retriever.retrieve_docs(user_query, llm, st.session_state.rag_selection)
            query_type = retriever.meta_data["query_type"]
            if should_reuse_previous_docs(user_query, st.session_state.resume_list):
                document_list = st.session_state.resume_list
            elif not isinstance(document_list, list) or not document_list:
                document_list = st.session_state.resume_list
            elif document_list:
                st.session_state.resume_list = document_list

            history_for_prompt = build_history_for_prompt()
            stream_message = llm.generate_message_stream(
                user_query, document_list, history_for_prompt, query_type
            )
        end = time.time()

        response = st.write_stream(stream_message)

        verbosity.render(document_list, retriever.meta_data, end - start)

        st.session_state.chat_history.append(AIMessage(content=response))
        st.session_state.chat_history.append(
            (verbosity, document_list, retriever.meta_data, end - start)
        )
