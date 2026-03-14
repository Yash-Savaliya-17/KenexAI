from langchain_openai.chat_models import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from rag.prompts import (
    SYSTEM_TALENT_ACQUISITION,
    SYSTEM_RESUME_ANALYST,
    SYSTEM_SUBQUESTION_GENERATOR,
    SUBQUESTION_ONESHOT_USER,
    SUBQUESTION_ONESHOT_RESPONSE,
)


class ChatBot:
    def __init__(self, api_key: str, model: str, base_url: str = ""):
        llm_kwargs = {
            "model": model,
            "api_key": api_key,
            "temperature": 0.1,
        }
        if base_url:
            llm_kwargs["base_url"] = base_url

        self.llm = ChatOpenAI(**llm_kwargs)

    def generate_subquestions(self, question: str) -> list:
        """Decompose a job description into 3-4 focused sub-queries for RAG Fusion."""
        system_message = SystemMessage(content=SYSTEM_SUBQUESTION_GENERATOR)

        oneshot_example = HumanMessage(content=SUBQUESTION_ONESHOT_USER)
        oneshot_response = AIMessage(content=SUBQUESTION_ONESHOT_RESPONSE)

        user_message = HumanMessage(content=f"""
      Generate 3 to 4 sub-queries based on this initial job description:
      {question}
    """)

        response = self.llm.invoke([system_message, oneshot_example, oneshot_response, user_message])
        result = response.content.split("\n\n")
        return result

    def generate_message_stream(self, question: str, docs: list, history: list, prompt_cls: str):
        """Generate a streaming LLM response with context and history."""
        context = "\n\n".join(doc for doc in docs)

        if prompt_cls == "retrieve_applicant_jd":
            system_message = SystemMessage(content=SYSTEM_TALENT_ACQUISITION)
            user_message = HumanMessage(content=f"""
        Chat history: {history}
        Context: {context}
        Question: {question}
      """)
        else:
            system_message = SystemMessage(content=SYSTEM_RESUME_ANALYST)
            user_message = HumanMessage(content=f"""
        Chat history: {history}
        Question: {question}
        Context: {context}
      """)

        stream = self.llm.stream([system_message, user_message])
        return stream
