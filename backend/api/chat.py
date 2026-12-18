"""RAG Chat Assistant REST API endpoint."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.dependencies import get_llm_client, get_vector_store
from backend.models.entities import Project
from backend.schemas.schemas import ChatQueryRequest, ChatQueryResponse
from backend.services.gemini_client import GeminiUnavailableError, LLMClientProtocol
from backend.services.rag_engine import RAGEngine
from backend.services.vector_store import VectorStoreService

router = APIRouter(prefix="/api/chat", tags=["RAG Chat"])


@router.post("/query", response_model=ChatQueryResponse)
def chat_query(
    payload: ChatQueryRequest,
    db: Session = Depends(get_db),
    vector_store: VectorStoreService = Depends(get_vector_store),
    llm_client: LLMClientProtocol = Depends(get_llm_client),
):
    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {payload.project_id} not found.")

    rag = RAGEngine(vector_store=vector_store, llm_client=llm_client)
    try:
        return rag.answer_question(
            db=db,
            project_id=payload.project_id,
            question=payload.question,
            top_k=payload.top_k,
            season_number=payload.season_number,
            episode_number=payload.episode_number,
        )
    except GeminiUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
