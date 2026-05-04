import hashlib
from typing import Optional

import numpy as np
from diskcache import Cache
from loguru import logger

from autolytica.config import settings
from autolytica.sql.tools.embeddings import embeddings as _embeddings


class SemanticCache:
    """
    Disk-backed semantic query cache.
    Uses cosine similarity on Gemini embeddings to match
    semantically equivalent questions without hitting the LLM.
    """

    def __init__(self):
        self.enabled = settings.enable_semantic_cache
        self.threshold = settings.cache_similarity_threshold

        if not self.enabled:
            return

        self._cache = Cache(settings.cache_dir)
        self._embeddings = _embeddings
        logger.info(f"SemanticCache initialised (threshold={self.threshold})")

    def _embed(self, text: str) -> Optional[np.ndarray]:
        try:
            return np.array(self._embeddings.embed_query(text))
        except Exception as e:
            logger.error(f"Embedding error: {e}")
            return None

    @staticmethod
    def _cosine(a: np.ndarray, b: np.ndarray) -> float:
        na, nb = np.linalg.norm(a), np.linalg.norm(b)
        return float(np.dot(a, b) / (na * nb)) if na and nb else 0.0

    def get(self, question: str) -> Optional[dict]:
        if not self.enabled:
            return None
        try:
            qvec = self._embed(question)
            if qvec is None:
                return None
            best, best_sim = None, 0.0
            for key in self._cache:
                if not key.startswith("emb_"):
                    continue
                entry = self._cache[key]
                sim = self._cosine(qvec, np.array(entry["embedding"]))
                if sim > best_sim and sim >= self.threshold:
                    best_sim, best = sim, entry
            if best:
                logger.info(f"Cache HIT (similarity={best_sim:.3f})")
                return best["result"]
            logger.info("Cache MISS")
            return None
        except Exception as e:
            logger.error(f"Cache get error: {e}")
            return None

    def set(self, question: str, result: dict):
        if not self.enabled:
            return
        try:
            vec = self._embed(question)
            if vec is None:
                return
            key = f"emb_{hashlib.md5(question.encode()).hexdigest()}"
            self._cache[key] = {
                "question": question,
                "embedding": vec.tolist(),
                "result": result,
            }
            logger.info("Result cached")
        except Exception as e:
            logger.error(f"Cache set error: {e}")

    def clear(self):
        if self.enabled:
            self._cache.clear()


# Global singleton — initialised once at import time
semantic_cache = SemanticCache()
