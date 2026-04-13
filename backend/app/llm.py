from langchain_google_genai import ChatGoogleGenerativeAI

from app.config import get_settings


def get_chat_model(temperature: float = 0.4) -> ChatGoogleGenerativeAI:
    settings = get_settings()
    if not settings.google_api_key:
        raise ValueError("GOOGLE_API_KEY is required for the LLM (Gemini via AI Studio).")
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.google_api_key,
        temperature=temperature,
    )
