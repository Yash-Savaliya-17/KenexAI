import re
from typing import List

from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate

from rag.prompts import SELF_QUERY_SYSTEM
from config.settings import get_settings


RAG_K_THRESHOLD = get_settings().RAG_K_THRESHOLD


class ApplicantID(BaseModel):
    """List of IDs of the applicants to retrieve resumes for"""
    id_list: List[str] = Field(..., description="List of IDs of the applicants to retrieve resumes for")


class CandidateName(BaseModel):
    """Name of a candidate to search for in the resume database"""
    candidate_name: str = Field(..., description="Full or partial name of the candidate to search for")


class JobDescription(BaseModel):
    """Descriptions of a job to retrieve similar resumes for"""
    job_description: str = Field(..., description="Descriptions of a job to retrieve similar resumes for")


class RAGRetriever:
    """Base retriever with similarity search and name-based lookup."""

    def __init__(self, vectorstore, df):
        self.vectorstore = vectorstore
        self.df = df

    def _extract_name_from_resume(self, resume_text: str) -> str:
        name_match = re.search(r"(?im)^name\s*[:\-]\s*([^\n\r]+)", resume_text)
        if name_match:
            return name_match.group(1).strip()
        for line in resume_text.splitlines()[:5]:
            clean_line = line.strip()
            if not clean_line:
                continue
            if len(clean_line) <= 60 and re.search(r"[A-Za-z]", clean_line):
                return clean_line
        return "Unknown"

    def search_by_name(self, name_query: str) -> list:
        """Search for candidates by name in the DataFrame.

        Looks at the first 5 lines of each resume for a name match.
        Returns list of formatted resume strings.
        """
        name_lower = name_query.lower().strip()
        # Remove common filler words from the query
        for word in ["details", "detail", "resume", "give", "show", "find", "about", "of", "me", "the"]:
            name_lower = name_lower.replace(word, "")
        name_lower = " ".join(name_lower.split()).strip()

        if not name_lower or len(name_lower) < 2:
            return []

        # Also create a version with no spaces for fuzzy matching (e.g. "Bhanu Priya" vs "BhanuPriya")
        name_nospace = name_lower.replace(" ", "")

        matches = []
        for _, row in self.df.iterrows():
            resume_text = str(row.get("Resume", ""))
            # Check the first 5 lines for the name (where names typically appear)
            first_lines = "\n".join(resume_text.splitlines()[:5]).lower()
            first_lines_nospace = first_lines.replace(" ", "")
            if name_lower in first_lines or name_nospace in first_lines_nospace:
                candidate_name = self._extract_name_from_resume(resume_text)
                formatted = (
                    "Applicant ID " + str(row["ID"])
                    + "\nCandidate Name: " + candidate_name
                    + "\n" + resume_text
                )
                matches.append(formatted)

        return matches

    def __reciprocal_rank_fusion__(self, document_rank_list: list, k=50):
        fused_scores = {}
        for doc_list in document_rank_list:
            for rank, (doc, _) in enumerate(doc_list.items()):
                if doc not in fused_scores:
                    fused_scores[doc] = 0
                fused_scores[doc] += 1 / (rank + k)
        reranked_results = {
            doc: score
            for doc, score in sorted(fused_scores.items(), key=lambda x: x[1], reverse=True)
        }
        return reranked_results

    def __retrieve_docs_id__(self, question: str, k=50):
        """Retrieve document IDs with scores. Returns dict {ID: score}."""
        result = self.vectorstore.similarity_search_with_score(question, k=k)

        # ChromaVectorStore already returns a dict
        if isinstance(result, dict):
            return result

        # FAISS returns list of (Document, score) tuples — convert to dict
        scores = {}
        for doc, score in result:
            doc_id = str(doc.metadata.get("ID", doc.metadata.get("id", "")))
            if doc_id:
                scores[doc_id] = float(score)
        return scores

    def retrieve_id_and_rerank(self, subquestion_list: list):
        document_rank_list = []
        for subquestion in subquestion_list:
            document_rank_list.append(self.__retrieve_docs_id__(subquestion, RAG_K_THRESHOLD))
        reranked_documents = self.__reciprocal_rank_fusion__(document_rank_list)
        return reranked_documents

    def retrieve_documents_with_id(self, doc_id_with_score: dict, threshold=5):
        id_resume_dict = dict(zip(self.df["ID"].astype(str), self.df["Resume"]))
        retrieved_ids = list(sorted(doc_id_with_score, key=doc_id_with_score.get, reverse=True))[:threshold]
        retrieved_documents = []
        for rid in retrieved_ids:
            if rid in id_resume_dict:
                retrieved_documents.append(id_resume_dict[rid])
            else:
                retrieved_documents.append(f"[Resume ID {rid} not found in dataset]")

        for i in range(len(retrieved_documents)):
            candidate_name = self._extract_name_from_resume(retrieved_documents[i])
            retrieved_documents[i] = (
                "Applicant ID " + retrieved_ids[i] + "\nCandidate Name: " + candidate_name + "\n" + retrieved_documents[i]
            )
        return retrieved_documents


class SelfQueryRetriever(RAGRetriever):
    """Self-query retriever that classifies user intent and routes to appropriate retrieval."""

    def __init__(self, vectorstore, df):
        super().__init__(vectorstore, df)

        self.prompt = ChatPromptTemplate.from_messages([
            ("system", SELF_QUERY_SYSTEM),
            ("user", "{input}"),
        ])
        self.meta_data = {
            "rag_mode": "",
            "query_type": "no_retrieve",
            "extracted_input": "",
            "subquestion_list": [],
            "retrieved_docs_with_scores": [],
        }

    def retrieve_docs(self, question: str, llm, rag_mode: str):
        """Classify user query and retrieve relevant documents."""
        self.meta_data = {
            "rag_mode": rag_mode,
            "query_type": "no_retrieve",
            "extracted_input": "",
            "subquestion_list": [],
            "retrieved_docs_with_scores": [],
        }

        def retrieve_applicant_id(id_list: list):
            retrieved_resumes = []
            for _id in id_list:
                try:
                    resume_df = self.df[self.df["ID"].astype(str) == str(_id)].iloc[0][["ID", "Resume"]]
                    resume_with_id = "Applicant ID " + str(resume_df["ID"]) + "\n" + resume_df["Resume"]
                    retrieved_resumes.append(resume_with_id)
                except Exception:
                    pass
            return retrieved_resumes

        def retrieve_applicant_name(candidate_name: str):
            return self.search_by_name(candidate_name)

        def retrieve_applicant_jd(job_description: str):
            subquestion_list = [job_description]
            if rag_mode == "RAG Fusion":
                subquestion_list += llm.generate_subquestions(question)
            self.meta_data["subquestion_list"] = subquestion_list
            retrieved_ids = self.retrieve_id_and_rerank(subquestion_list)
            self.meta_data["retrieved_docs_with_scores"] = retrieved_ids
            retrieved_resumes = self.retrieve_documents_with_id(retrieved_ids)
            return retrieved_resumes

        def extract_candidate_ids(text: str) -> list:
            id_matches = re.findall(
                r"(?:applicant\s*)?(?:id|#)\s*[:#-]?\s*(\d+)", text, flags=re.IGNORECASE
            )
            if not id_matches:
                return []
            seen = set()
            ordered_ids = []
            for candidate_id in id_matches:
                if candidate_id not in seen:
                    seen.add(candidate_id)
                    ordered_ids.append(candidate_id)
            return ordered_ids

        def detect_name_query(text: str) -> bool:
            """Check if the query is asking about a specific person by name."""
            name_patterns = [
                r"(?:details?\s+(?:of|about|for)\s+)([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)",
                r"(?:know|find|search|show|get)\s+(?:about\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)",
                r"(?:who\s+is\s+)([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)",
                r"([A-Z][a-z]+(?:\s*[A-Z][a-z]+)+)(?:'s?\s+resume)",
            ]
            for pattern in name_patterns:
                match = re.search(pattern, text)
                if match:
                    return True
            return False

        # Try LLM function-calling for query routing
        try:
            from langchain.agents.output_parsers import OpenAIFunctionsAgentOutputParser
            from langchain.agents import tool
            from langchain.schema.agent import AgentFinish
            from langchain.tools.render import format_tool_to_openai_function

            @tool(args_schema=ApplicantID)
            def _retrieve_id(id_list: list):
                """Retrieve resumes for applicants in the id_list"""
                return retrieve_applicant_id(id_list)

            @tool(args_schema=CandidateName)
            def _retrieve_name(candidate_name: str):
                """Search for a candidate by name and retrieve their resume"""
                return retrieve_applicant_name(candidate_name)

            @tool(args_schema=JobDescription)
            def _retrieve_jd(job_description: str):
                """Retrieve similar resumes given a job description"""
                return retrieve_applicant_jd(job_description)

            def router(response):
                if isinstance(response, AgentFinish):
                    return response.return_values["output"]
                else:
                    toolbox = {
                        "_retrieve_id": _retrieve_id,
                        "_retrieve_name": _retrieve_name,
                        "_retrieve_jd": _retrieve_jd,
                    }
                    tool_name = response.tool
                    if "id" in tool_name:
                        self.meta_data["query_type"] = "retrieve_applicant_id"
                    elif "name" in tool_name:
                        self.meta_data["query_type"] = "retrieve_applicant_name"
                    else:
                        self.meta_data["query_type"] = "retrieve_applicant_jd"
                    self.meta_data["extracted_input"] = response.tool_input
                    return toolbox[tool_name].run(response.tool_input)

            llm_func_call = llm.llm.bind(
                functions=[format_tool_to_openai_function(t) for t in [_retrieve_id, _retrieve_name, _retrieve_jd]]
            )
            chain = self.prompt | llm_func_call | OpenAIFunctionsAgentOutputParser() | router
            result = chain.invoke({"input": question})
        except Exception:
            result = None

        # Fallback: deterministic routing
        if self.meta_data["query_type"] == "no_retrieve":
            explicit_ids = extract_candidate_ids(question)
            if explicit_ids:
                self.meta_data["query_type"] = "retrieve_applicant_id"
                self.meta_data["extracted_input"] = {"id_list": explicit_ids}
                result = retrieve_applicant_id(explicit_ids)
            elif detect_name_query(question):
                # Name-based search fallback
                self.meta_data["query_type"] = "retrieve_applicant_name"
                name_results = retrieve_applicant_name(question)
                if name_results:
                    result = name_results
                else:
                    # No name match found, fall through to JD search
                    self.meta_data["query_type"] = "retrieve_applicant_jd"
                    result = retrieve_applicant_jd(question)
            else:
                self.meta_data["query_type"] = "retrieve_applicant_jd"
                result = retrieve_applicant_jd(question)

        # If LLM routed to name search but got no results, try name fallback
        if self.meta_data["query_type"] == "retrieve_applicant_name" and (not result or result == []):
            name_results = self.search_by_name(question)
            if name_results:
                result = name_results

        return result
