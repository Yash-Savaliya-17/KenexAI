import streamlit as st

from config.settings import get_settings


def render_sidebar():
    """Render shared sidebar configuration used across all pages."""
    settings = get_settings()

    default_api_key = settings.api_key
    default_base_url = settings.base_url
    default_model = settings.LLM_MODEL

    with st.sidebar:
        st.markdown("# Control Panel")

        st.text_input(
            "API Key (Nebius/OpenAI-compatible)",
            type="password",
            value=default_api_key,
            key="api_key",
        )
        st.text_input(
            "Base URL (optional)",
            value=default_base_url,
            key="base_url",
        )
        st.selectbox(
            "RAG Mode",
            ["Generic RAG", "RAG Fusion"],
            placeholder="Generic RAG",
            key="rag_selection",
        )
        st.text_input("LLM Model", default_model, key="gpt_selection")

        st.divider()

        # Navigation
        st.markdown("### Navigation")
        st.page_link("ui/app.py", label="Home")
        st.page_link("ui/pages/1_Chatbot.py", label="RAG Chatbot")
        st.page_link("ui/pages/2_Analytics.py", label="Talent Analytics")
        st.page_link("ui/pages/3_Matching.py", label="Job Matching")
        st.page_link("ui/pages/4_Data_Pipeline.py", label="Data Pipeline")
