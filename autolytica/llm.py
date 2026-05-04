from langchain_openai import ChatOpenAI
from autolytica.config import settings


def get_llm(temperature: float | None = None) -> ChatOpenAI:
    """Standard model — DeepSeek-V3 via OpenAI-compatible API."""
    return ChatOpenAI(
        model=settings.deepseek_model,
        temperature=temperature if temperature is not None else settings.deepseek_temperature,
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
    )


def get_fast_llm(temperature: float | None = None) -> ChatOpenAI:
    """Fast/cheap model for lightweight tasks like schema selection."""
    return ChatOpenAI(
        model=settings.deepseek_model_fast,
        temperature=temperature if temperature is not None else settings.deepseek_temperature,
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
    )
