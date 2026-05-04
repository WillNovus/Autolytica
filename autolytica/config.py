from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # DeepSeek — OpenAI-compatible API
    deepseek_api_key: str = Field(..., env="DEEPSEEK_API_KEY")
    deepseek_base_url: str = Field(default="https://api.deepseek.com", env="DEEPSEEK_BASE_URL")
    deepseek_model: str = Field(default="deepseek-chat", env="DEEPSEEK_MODEL")
    deepseek_model_fast: str = Field(default="deepseek-chat", env="DEEPSEEK_MODEL_FAST")
    deepseek_temperature: float = Field(default=0.0, env="DEEPSEEK_TEMPERATURE")

    # Database
    database_uri: str = Field(default="sqlite:///./data/aml.db", env="DATABASE_URI")

    # Google — Gemini embeddings
    gemini_api_key: str = Field(..., env="GEMINI_API_KEY")
    embedding_model: str = Field(default="models/gemini-embedding-001", env="EMBEDDING_MODEL")

    # Vector store (ChromaDB)
    vector_store_path: str = Field(default="./data/vector_store", env="VECTOR_STORE_PATH")
    chroma_collection_name: str = Field(default="aml_sql_examples", env="CHROMA_COLLECTION_NAME")

    # Semantic cache
    enable_semantic_cache: bool = Field(default=True, env="ENABLE_SEMANTIC_CACHE")
    cache_similarity_threshold: float = Field(default=0.95, env="CACHE_SIMILARITY_THRESHOLD")
    cache_dir: str = Field(default="./data/cache", env="CACHE_DIR")

    # SQL agent
    max_iterations: int = Field(default=3, env="MAX_ITERATIONS")
    enable_self_correction: bool = Field(default=True, env="ENABLE_SELF_CORRECTION")
    enable_dynamic_few_shot: bool = Field(default=True, env="ENABLE_DYNAMIC_FEW_SHOT")
    few_shot_examples_count: int = Field(default=3, env="FEW_SHOT_EXAMPLES_COUNT")
    query_timeout_seconds: int = Field(default=30, env="QUERY_TIMEOUT_SECONDS")

    # AML
    high_risk_score_threshold: int = Field(default=65, env="HIGH_RISK_SCORE_THRESHOLD")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        extra = "ignore"


settings = Settings()
