import logging

import numpy as np
from sqlalchemy.orm import Session

from matching.embeddings import EmbeddingGenerator
from matching.scorer import rank_candidates, compute_cosine_similarity
from warehouse.models import DimCandidate
from config.settings import get_settings

logger = logging.getLogger(__name__)


class MatchEngine:
    """End-to-end job-candidate matching using SBERT embeddings."""

    def __init__(self, embedding_generator: EmbeddingGenerator = None):
        self.embedder = embedding_generator or EmbeddingGenerator()

    def match_job_to_candidates(
        self,
        job_description: str,
        session: Session,
        top_k: int = None,
    ) -> list:
        """Match a job description against all candidates in the warehouse.

        Returns list of dicts: [{"candidate_id", "name", "category", "score", "resume_preview"}]
        """
        if top_k is None:
            top_k = get_settings().MATCH_TOP_K

        # Get all candidates
        candidates = session.query(DimCandidate).all()
        if not candidates:
            return []

        # Encode job description
        job_embedding = self.embedder.encode_text(job_description)

        # Encode candidate resume texts
        texts = [c.resume_text or "" for c in candidates]
        candidate_ids = [c.id for c in candidates]

        candidate_embeddings = self.embedder.encode_batch(texts)

        # Rank
        rankings = rank_candidates(
            job_embedding=job_embedding,
            candidate_embeddings=np.array(candidate_embeddings),
            candidate_ids=candidate_ids,
        )

        # Enrich results
        cand_map = {c.id: c for c in candidates}
        results = []
        for rank_item in rankings[:top_k]:
            cid = rank_item["candidate_id"]
            cand = cand_map.get(cid)
            if cand:
                results.append({
                    "candidate_id": cid,
                    "name": cand.name or "Unknown",
                    "category": cand.category or "",
                    "score": rank_item["score"],
                    "resume_preview": (cand.resume_text or "")[:500],
                })

        return results

    def match_candidate_to_jobs(
        self,
        candidate_text: str,
        job_descriptions: list,
        top_k: int = 5,
    ) -> list:
        """Match a candidate resume against multiple job descriptions.

        Args:
            candidate_text: Resume text
            job_descriptions: list of dicts with 'title' and 'description'
            top_k: Number of top matches

        Returns list of dicts: [{"title", "score"}]
        """
        cand_embedding = self.embedder.encode_text(candidate_text)

        job_texts = [jd["description"] for jd in job_descriptions]
        job_embeddings = self.embedder.encode_batch(job_texts)

        results = []
        for i, jd in enumerate(job_descriptions):
            score = compute_cosine_similarity(cand_embedding, job_embeddings[i])
            results.append({
                "title": jd.get("title", f"Job {i}"),
                "score": round(score, 4),
            })

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]
