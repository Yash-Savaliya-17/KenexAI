import streamlit as st
import numpy as np


def render(document_list: list, meta_data: dict, time_elapsed: float):
    """Render retrieval debug/verbosity information."""
    retriever_message = st.expander("Verbosity")
    message_map = {
        "retrieve_applicant_jd": "**A job description is detected**. The system defaults to using RAG.",
        "retrieve_applicant_id": "**Applicant IDs are provided**. The system defaults to using exact ID retrieval.",
        "no_retrieve": "**No retrieval is required for this task**. The system will utilize chat history to answer.",
    }

    with retriever_message:
        st.markdown(f"Total time elapsed: {np.round(time_elapsed, 3)} seconds")
        st.markdown(f"{message_map.get(meta_data['query_type'], '')}")

        if meta_data["query_type"] == "retrieve_applicant_jd":
            st.markdown(f"Using {meta_data['rag_mode']} to retrieve.")
            st.markdown("Returning top 5 most similar resumes.")

            button_columns = st.columns([0.2, 0.2, 0.2, 0.2, 0.2], gap="small")
            for index, document in enumerate(document_list[:5]):
                with button_columns[index], st.popover(f"Resume {index + 1}"):
                    st.markdown(document)

            st.markdown(f"**Extracted query**:\n`{meta_data['extracted_input']}`\n")
            st.markdown(f"**Generated questions**:\n`{meta_data['subquestion_list']}`")
            st.markdown(f"**Document re-ranking scores**:\n`{meta_data['retrieved_docs_with_scores']}`")

        elif meta_data["query_type"] == "retrieve_applicant_id":
            st.markdown("Using the ID to retrieve.")

            button_columns = st.columns([0.2, 0.2, 0.2, 0.2, 0.2], gap="small")
            for index, document in enumerate(document_list[:5]):
                with button_columns[index], st.popover(f"Resume {index + 1}"):
                    st.markdown(document)

            st.markdown(f"**Extracted query**:\n`{meta_data['extracted_input']}`\n")
