import numpy as np


def compute_cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    """Compute cosine similarity between two vectors."""
    dot = np.dot(vec_a, vec_b)
    norm_a = np.linalg.norm(vec_a)
    norm_b = np.linalg.norm(vec_b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(dot / (norm_a * norm_b))


def rank_candidates(
    job_embedding: np.ndarray,
    candidate_embeddings: np.ndarray,
    candidate_ids: list,
) -> list:
    """Rank candidates by cosine similarity to a job embedding.

    Args:
        job_embedding: 1D array for the job description
        candidate_embeddings: 2D array (n_candidates x embedding_dim)
        candidate_ids: list of candidate identifiers

    Returns sorted list of dicts: [{"candidate_id": ..., "score": float}]
    """
    # Batch cosine similarity
    job_norm = np.linalg.norm(job_embedding)
    if job_norm == 0:
        return [{"candidate_id": cid, "score": 0.0} for cid in candidate_ids]

    job_unit = job_embedding / job_norm
    cand_norms = np.linalg.norm(candidate_embeddings, axis=1, keepdims=True)
    cand_norms = np.where(cand_norms == 0, 1, cand_norms)
    cand_unit = candidate_embeddings / cand_norms

    scores = cand_unit @ job_unit

    results = [
        {"candidate_id": cid, "score": round(float(score), 4)}
        for cid, score in zip(candidate_ids, scores)
    ]
    results.sort(key=lambda x: x["score"], reverse=True)
    return results
