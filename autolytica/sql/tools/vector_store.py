import os
from typing import List, Dict

from langchain_chroma import Chroma
from langchain_core.documents import Document
from loguru import logger

from autolytica.config import settings
from autolytica.sql.tools.embeddings import embeddings as _embeddings


class FewShotRetriever:
    """
    ChromaDB-backed few-shot example store for SQL generation.
    Pre-seeded with AML-domain query patterns; supports runtime additions.
    """

    def __init__(self):
        self.enabled = settings.enable_dynamic_few_shot
        if not self.enabled:
            return

        self._embeddings = _embeddings
        os.makedirs(settings.vector_store_path, exist_ok=True)
        self._store = Chroma(
            collection_name=settings.chroma_collection_name,
            embedding_function=self._embeddings,
            persist_directory=settings.vector_store_path,
        )
        logger.info("FewShotRetriever initialised (ChromaDB)")

    def add_example(
        self,
        question: str,
        sql: str,
        explanation: str = "",
        schema_context: str = "",
        complexity: str = "medium",
    ):
        if not self.enabled:
            return
        try:
            self._store.add_documents([Document(
                page_content=question,
                metadata={
                    "sql": sql,
                    "explanation": explanation,
                    "schema_context": schema_context,
                    "complexity": complexity,
                },
            )])
        except Exception as e:
            logger.error(f"add_example error: {e}")

    def add_examples_batch(self, examples: List[Dict]):
        if not self.enabled:
            return
        try:
            docs = [
                Document(
                    page_content=ex["question"],
                    metadata={
                        "sql": ex.get("sql", ""),
                        "explanation": ex.get("explanation", ""),
                        "schema_context": ex.get("schema_context", ""),
                        "complexity": ex.get("complexity", "medium"),
                    },
                )
                for ex in examples
            ]
            self._store.add_documents(docs)
            logger.info(f"Added {len(docs)} examples to vector store")
        except Exception as e:
            logger.error(f"add_examples_batch error: {e}")

    def retrieve(self, question: str, k: int | None = None) -> List[Dict]:
        if not self.enabled:
            return []
        k = k or settings.few_shot_examples_count
        try:
            results = self._store.similarity_search(question, k=k)
            return [
                {
                    "question": doc.page_content,
                    "sql": doc.metadata.get("sql", ""),
                    "explanation": doc.metadata.get("explanation", ""),
                    "complexity": doc.metadata.get("complexity", "medium"),
                }
                for doc in results
            ]
        except Exception as e:
            logger.error(f"retrieve error: {e}")
            return []

    def seed_aml_examples(self):
        """Seed the store with built-in AML SQL patterns (idempotent — skips if already seeded)."""
        try:
            existing = self._store.get()
            if existing and len(existing.get("ids", [])) > 0:
                logger.info(f"Vector store already seeded ({len(existing['ids'])} examples)")
                return
        except Exception:
            pass

        from autolytica.db.seeds import AML_SQL_EXAMPLES
        self.add_examples_batch(AML_SQL_EXAMPLES)
        logger.info(f"Seeded {len(AML_SQL_EXAMPLES)} AML SQL examples")

    def clear(self):
        if self.enabled:
            self._store.delete_collection()


# Global singleton
few_shot_retriever = FewShotRetriever()
