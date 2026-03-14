import sys, os
sys.dont_write_bytecode = True

import time
import re
from dotenv import load_dotenv

import pandas as pd
import streamlit as st
from pypdf import PdfReader
import io
from streamlit_modal import Modal

from langchain_core.messages import AIMessage, HumanMessage
from langchain_openai.chat_models import ChatOpenAI
from langchain_community.vectorstores import FAISS
from langchain_community.vectorstores.faiss import DistanceStrategy
from langchain_community.embeddings import HuggingFaceEmbeddings

from llm_agent import ChatBot
from ingest_data import ingest
from retriever import SelfQueryRetriever
import chatbot_verbosity as chatbot_verbosity

load_dotenv()

DATA_PATH = os.getenv("DATA_PATH")
FAISS_PATH = os.getenv("FAISS_PATH")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL")
DEFAULT_API_KEY = os.getenv("NEBIUS_API_KEY") or os.getenv("NIBUS_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
DEFAULT_BASE_URL = os.getenv("LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL") or ""
DEFAULT_MODEL = os.getenv("LLM_MODEL") or "gpt-4o-mini"

print(DATA_PATH)
print(FAISS_PATH)

welcome_message = """
  #### Introduction 🚀

  The system is a RAG pipeline designed to assist hiring managers in searching for the most suitable candidates out of thousands of resumes more effectively. ⚡

  The idea is to use a similarity retriever to identify the most suitable applicants with job descriptions.
  This data is then augmented into an LLM generator for downstream tasks such as analysis, summarization, and decision-making. 

  #### Getting started 🛠️

  1. To set up, please add your API key (Nibusi/OpenAI-compatible). 🔑 
  2. Type in a job description query. 💬

  Hint: The knowledge base of the LLM has been loaded with a pre-existing vectorstore of [resumes](https://github.com/Hungreeee/Resume-Screening-RAG-Pipeline/blob/main/data/main-data/synthetic-resumes.csv) to be used right away. 
  In addition, you may also find example job descriptions to test [here](https://github.com/Hungreeee/Resume-Screening-RAG-Pipeline/blob/main/data/supplementary-data/job_title_des.csv).

  Please make sure to check the sidebar for more useful information. 💡
"""

info_message = """
  # Information

  ### 1. What if I want to use my own resumes?

  If you want to load in your own resumes file, simply use the uploading button above. 
  Please make sure to have the following column names: `Resume` and `ID`. 

  Keep in mind that the indexing process can take **quite some time** to complete. ⌛

  ### 2. What if I want to set my own parameters?

  You can change the RAG mode and the GPT's model type using the sidebar options above. 

  About the other parameters such as the generator's *temperature* or retriever's *top-K*, I don't want to allow modifying them for the time being to avoid certain problems. 
  FYI, the temperature is currently set at `0.1` and the top-K is set at `5`.  

  ### 3. Is my uploaded data safe? 

  Your data is not being stored anyhow by the program. Everything is recorded in a Streamlit session state and will be removed once you refresh the app. 

  However, it must be mentioned that the **uploaded data will be processed directly by your configured LLM provider**, which I do not have control over. 
  As such, it is highly recommended to use the default synthetic resumes provided by the program. 

  ### 4. How does the chatbot work? 

  The Chatbot works a bit differently to the original structure proposed in the paper so that it is more usable in practical use cases.

  For example, the system classifies the intent of every single user prompt to know whether it is appropriate to toggle RAG retrieval on/off. 
  The system also records the chat history and chooses to use it in certain cases, allowing users to ask follow-up questions or tasks on the retrieved resumes.
"""

about_message = """
  # About

  This small program is a prototype designed out of pure interest as additional work for the author's Bachelor's thesis project. 
  The aim of the project is to propose and prove the effectiveness of RAG-based models in resume screening, thus inspiring more research into this field.

  The program is very much a work in progress. I really appreciate any contribution or feedback on [GitHub](https://github.com/Hungreeee/Resume-Screening-RAG-Pipeline).

  If you are interested, please don't hesitate to give me a star. ⭐
"""


st.set_page_config(page_title="Resume Screening GPT")
st.title("Resume Screening GPT")

if "chat_history" not in st.session_state:
  st.session_state.chat_history = [AIMessage(content=welcome_message)]

if "df" not in st.session_state:
  st.session_state.df = pd.read_csv(DATA_PATH)

if "embedding_model" not in st.session_state:
  st.session_state.embedding_model = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL, model_kwargs={"device": "cpu"})

if "rag_pipeline" not in st.session_state:
  vectordb = FAISS.load_local(FAISS_PATH, st.session_state.embedding_model, distance_strategy=DistanceStrategy.COSINE, allow_dangerous_deserialization=True)
  st.session_state.rag_pipeline = SelfQueryRetriever(vectordb, st.session_state.df)

if "resume_list" not in st.session_state:
  st.session_state.resume_list = []



def _extract_text_from_pdf(file) -> str:
  reader = PdfReader(io.BytesIO(file.read()))
  return "\n".join(page.extract_text() or "" for page in reader.pages)


def upload_file():
  modal = Modal(key="Demo Key", title="File Error", max_width=500)
  uploaded = st.session_state.uploaded_file
  # accept_multiple_files=True always returns a list; empty list means no upload
  files = uploaded if isinstance(uploaded, list) else ([uploaded] if uploaded else [])
  if files:
    first_name = files[0].name.lower()

    if first_name.endswith(".pdf"):
      # PDF path: extract text from each PDF, build dataframe
      try:
        records = [{"ID": i, "Resume": _extract_text_from_pdf(f)} for i, f in enumerate(files)]
        df_load = pd.DataFrame(records)
      except Exception as error:
        with modal.container():
          st.markdown("Error reading PDF file(s). Please check your files and try again.")
          st.error(error)
        return
      with st.toast('Indexing uploaded PDFs. This may take a while...'):
        st.session_state.df = df_load
        vectordb = ingest(st.session_state.df, "Resume", st.session_state.embedding_model)
        st.session_state.rag_pipeline = SelfQueryRetriever(vectordb, st.session_state.df)
        st.session_state.resume_list = []
        st.session_state.chat_history = [AIMessage(content=welcome_message)]

    else:
      # CSV path: existing logic
      try:
        df_load = pd.read_csv(files[0])
      except Exception as error:
        with modal.container():
          st.markdown("The uploaded file returns the following error message. Please check your csv file again.")
          st.error(error)
        return
      if "Resume" not in df_load.columns or "ID" not in df_load.columns:
        with modal.container():
          st.error("Please include the following columns in your data: \"Resume\", \"ID\".")
      else:
        with st.toast('Indexing the uploaded data. This may take a while...'):
          st.session_state.df = df_load
          vectordb = ingest(st.session_state.df, "Resume", st.session_state.embedding_model)
          st.session_state.rag_pipeline = SelfQueryRetriever(vectordb, st.session_state.df)
          st.session_state.resume_list = []
          st.session_state.chat_history = [AIMessage(content=welcome_message)]
  else:
    st.session_state.df = pd.read_csv(DATA_PATH)
    vectordb = FAISS.load_local(FAISS_PATH, st.session_state.embedding_model, distance_strategy=DistanceStrategy.COSINE, allow_dangerous_deserialization=True)
    st.session_state.rag_pipeline = SelfQueryRetriever(vectordb, st.session_state.df)
    st.session_state.resume_list = []
    st.session_state.chat_history = [AIMessage(content=welcome_message)]


def check_api_key(api_key: str, model_name: str, base_url: str = ""):
  try:
    llm_kwargs = {
      "model": model_name,
      "api_key": api_key,
      "temperature": 0,
    }
    if base_url:
      llm_kwargs["base_url"] = base_url

    _ = ChatOpenAI(**llm_kwargs).invoke("Hello")
    return True, ""
  except Exception as e:
    return False, str(e)
  else:
    return True, ""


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

  # Follow-up references usually mean "use the candidates from the previous turn".
  followup_markers = [
    "name of them", "their name", "their names", "who are they", "who is he", "who is she",
    "compare them", "which one", "which candidate", "selected candidate", "those candidates", "them"
  ]
  normalized_query = query.lower()
  return any(marker in normalized_query for marker in followup_markers)



user_query = st.chat_input("Type your message here...")

with st.sidebar:
  st.markdown("# Control Panel")

  st.text_input("API Key (Nibusi/OpenAI-compatible)", type="password", value=DEFAULT_API_KEY, key="api_key")
  st.text_input("Base URL (optional)", value=DEFAULT_BASE_URL, key="base_url")
  st.selectbox("RAG Mode", ["Generic RAG", "RAG Fusion"], placeholder="Generic RAG", key="rag_selection")
  st.text_input("LLM Model", DEFAULT_MODEL, key="gpt_selection")
  st.file_uploader("Upload resumes (CSV or PDF)", type=["csv", "pdf"], accept_multiple_files=True, key="uploaded_file", on_change=upload_file)
  st.button("Clear conversation", on_click=clear_message)

  st.divider()
  st.markdown(info_message)

  st.divider()
  st.markdown(about_message)
  st.markdown("Made by [Hungreeee](https://github.com/Hungreeee)")


for message in st.session_state.chat_history:
  if isinstance(message, AIMessage):
    with st.chat_message("AI"):
      st.write(message.content)
  elif isinstance(message, HumanMessage):
    with st.chat_message("Human"):
      st.write(message.content)
  else:
    with st.chat_message("AI"):
      message[0].render(*message[1:])


if not st.session_state.api_key:
  st.info("Please add your API key to continue.")
  st.stop()

# Nibusi/OpenAI-compatible keys usually require a custom base URL endpoint.
if st.session_state.api_key.startswith("v1.") and not st.session_state.base_url:
  st.error("Nibusi-style API key detected. Please set Base URL in the sidebar (or LLM_BASE_URL in .env) before continuing.")
  st.stop()

is_valid, error_msg = check_api_key(st.session_state.api_key, st.session_state.gpt_selection, st.session_state.base_url)
if not is_valid:
  st.error(f"Unable to connect to the model provider with the current API key/model/base URL settings. Error: {error_msg}")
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
      stream_message = llm.generate_message_stream(user_query, document_list, history_for_prompt, query_type)
    end = time.time()

    response = st.write_stream(stream_message)
    
    retriever_message = chatbot_verbosity
    retriever_message.render(document_list, retriever.meta_data, end-start)

    st.session_state.chat_history.append(AIMessage(content=response))
    st.session_state.chat_history.append((retriever_message, document_list, retriever.meta_data, end-start))