from langchain_google_genai import GoogleGenerativeAIEmbeddings
from autolytica.config import settings

# Single shared instance — loaded once, reused by both cache and vector store.
embeddings = GoogleGenerativeAIEmbeddings(
    model=settings.embedding_model,
    google_api_key=settings.gemini_api_key,
)
