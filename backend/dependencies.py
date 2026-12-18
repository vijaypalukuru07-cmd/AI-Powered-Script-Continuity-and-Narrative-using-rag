"""FastAPI dependency providers for vector store, LLM, and background task services."""

from fastapi import Request

from backend.config import get_settings
from backend.services.embedding_service import EmbeddingService
from backend.services.gemini_client import GeminiClient, LLMClientProtocol
from backend.services.local_llm import LocalOfflineLLMClient, OllamaLLMClient
from backend.services.vector_store import VectorStoreService


def get_embedding_service(request: Request) -> EmbeddingService:
    svc = getattr(request.app.state, "embedding_service", None)
    if svc is None:
        svc = EmbeddingService()
        request.app.state.embedding_service = svc
    return svc


def get_vector_store(request: Request) -> VectorStoreService:
    vs = getattr(request.app.state, "vector_store", None)
    if vs is None:
        vs = VectorStoreService(embedding_service=get_embedding_service(request))
        request.app.state.vector_store = vs
    return vs


def get_llm_client(request: Request) -> LLMClientProtocol:
    llm = getattr(request.app.state, "llm_client", None)
    if llm is None:
        settings = get_settings()
        provider = (settings.llm_provider or "gemini").strip().lower()
        if provider == "local":
            llm = LocalOfflineLLMClient()
        elif provider == "ollama":
            llm = OllamaLLMClient()
        else:
            llm = GeminiClient()
        request.app.state.llm_client = llm
    return llm
