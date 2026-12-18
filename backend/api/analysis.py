"""Continuity analysis REST API endpoints (synchronous & background execution)."""

import logging
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database.db import SessionLocal, get_db
from backend.dependencies import get_llm_client, get_vector_store
from backend.models.entities import AnalysisRun, Episode, Project
from backend.schemas.schemas import AnalysisRequest, AnalysisRunOut
from backend.services.continuity_analyzer import ContinuityAnalyzerService
from backend.services.gemini_client import GeminiUnavailableError, LLMClientProtocol
from backend.services.vector_store import VectorStoreService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Analysis"])


def _run_episode_bg(
    run_id: int,
    episode_id: int,
    req: AnalysisRequest,
    vector_store: VectorStoreService,
    llm_client: LLMClientProtocol,
) -> None:
    db = SessionLocal()
    try:
        analyzer = ContinuityAnalyzerService(vector_store=vector_store, llm_client=llm_client)
        analyzer.analyze_episode(
            db=db,
            episode_id=episode_id,
            top_k=req.top_k,
            include_character_extraction=req.include_character_extraction,
            categories=req.categories,
            existing_run_id=run_id,
        )
    except Exception:
        logger.exception("Background episode analysis %s failed", run_id)
    finally:
        db.close()


def _run_project_bg(
    run_id: int,
    project_id: int,
    req: AnalysisRequest,
    vector_store: VectorStoreService,
    llm_client: LLMClientProtocol,
) -> None:
    db = SessionLocal()
    try:
        analyzer = ContinuityAnalyzerService(vector_store=vector_store, llm_client=llm_client)
        analyzer.analyze_project(
            db=db,
            project_id=project_id,
            top_k=req.top_k,
            include_character_extraction=req.include_character_extraction,
            categories=req.categories,
            existing_run_id=run_id,
        )
    except Exception:
        logger.exception("Background project analysis %s failed", run_id)
    finally:
        db.close()


@router.post("/api/analysis/episode/{episode_id}", response_model=AnalysisRunOut, status_code=status.HTTP_200_OK)
def analyze_episode(
    episode_id: int,
    background_tasks: BackgroundTasks,
    payload: Optional[AnalysisRequest] = None,
    db: Session = Depends(get_db),
    vector_store: VectorStoreService = Depends(get_vector_store),
    llm_client: LLMClientProtocol = Depends(get_llm_client),
):
    req = payload or AnalysisRequest()
    episode = db.query(Episode).filter(Episode.id == episode_id).first()
    if not episode:
        raise HTTPException(status_code=404, detail=f"Episode {episode_id} not found.")

    if req.background:
        run = AnalysisRun(
            project_id=episode.project_id,
            episode_id=episode.id,
            scope="episode",
            status="pending",
            provider=llm_client.model_name,
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        background_tasks.add_task(_run_episode_bg, run.id, episode_id, req, vector_store, llm_client)
        return AnalysisRunOut.model_validate(run)

    analyzer = ContinuityAnalyzerService(vector_store=vector_store, llm_client=llm_client)
    try:
        run = analyzer.analyze_episode(
            db=db,
            episode_id=episode_id,
            top_k=req.top_k,
            include_character_extraction=req.include_character_extraction,
            categories=req.categories,
        )
        return AnalysisRunOut.model_validate(run)
    except GeminiUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/analysis/project/{project_id}", response_model=AnalysisRunOut, status_code=status.HTTP_200_OK)
def analyze_project(
    project_id: int,
    background_tasks: BackgroundTasks,
    payload: Optional[AnalysisRequest] = None,
    db: Session = Depends(get_db),
    vector_store: VectorStoreService = Depends(get_vector_store),
    llm_client: LLMClientProtocol = Depends(get_llm_client),
):
    req = payload or AnalysisRequest()
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")

    if req.background:
        run = AnalysisRun(
            project_id=project_id,
            episode_id=None,
            scope="project",
            status="pending",
            provider=llm_client.model_name,
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        background_tasks.add_task(_run_project_bg, run.id, project_id, req, vector_store, llm_client)
        return AnalysisRunOut.model_validate(run)

    analyzer = ContinuityAnalyzerService(vector_store=vector_store, llm_client=llm_client)
    try:
        run = analyzer.analyze_project(
            db=db,
            project_id=project_id,
            top_k=req.top_k,
            include_character_extraction=req.include_character_extraction,
            categories=req.categories,
        )
        return AnalysisRunOut.model_validate(run)
    except GeminiUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/api/analysis/{analysis_id}", response_model=AnalysisRunOut)
def get_analysis_run(analysis_id: int, db: Session = Depends(get_db)):
    run = db.query(AnalysisRun).filter(AnalysisRun.id == analysis_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"Analysis run {analysis_id} not found.")
    return AnalysisRunOut.model_validate(run)


@router.get("/api/projects/{project_id}/analyses", response_model=List[AnalysisRunOut])
def list_project_analyses(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")
    runs = (
        db.query(AnalysisRun)
        .filter(AnalysisRun.project_id == project_id)
        .order_by(AnalysisRun.created_at.desc())
        .all()
    )
    return [AnalysisRunOut.model_validate(r) for r in runs]
