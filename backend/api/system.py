"""Dashboard analytics and system health check endpoints."""

from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database.db import get_db
from backend.dependencies import get_embedding_service, get_vector_store
from backend.models.entities import AnalysisRun, ContinuityIssue, Episode, Project, Scene
from backend.schemas.schemas import AnalysisRunOut, DashboardSummaryOut, SeverityLevel
from backend.services.continuity_analyzer import compute_consistency_score
from backend.services.embedding_service import EmbeddingService
from backend.services.vector_store import VectorStoreService

router = APIRouter(tags=["System & Dashboard"])


@router.get("/api/health")
def health_check(
    db: Session = Depends(get_db),
    vector_store: VectorStoreService = Depends(get_vector_store),
    embedding_service: EmbeddingService = Depends(get_embedding_service),
):
    settings = get_settings()
    db_ok = True
    try:
        db.query(Project.id).limit(1).all()
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "database": {
            "connected": db_ok,
            "dialect": "sqlite" if settings.database_url.startswith("sqlite") else "postgresql",
        },
        "qdrant": vector_store.health_check(),
        "embeddings": embedding_service.health_check(),
        "gemini": {
            "configured": settings.has_gemini_key,
            "model": settings.gemini_model,
        },
        "llm": {
            "provider": settings.llm_provider,
            "no_api_key_mode": settings.llm_provider.lower() in {"local", "ollama"},
            "ollama_model": settings.ollama_model if settings.llm_provider.lower() == "ollama" else None,
        },
    }


@router.get("/api/dashboard", response_model=DashboardSummaryOut)
def dashboard_summary(
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    proj_q = db.query(Project)
    ep_q = db.query(Episode)
    scene_q = db.query(Scene)
    issue_q = db.query(ContinuityIssue)
    run_q = db.query(AnalysisRun)

    if project_id is not None:
        proj_q = proj_q.filter(Project.id == project_id)
        ep_q = ep_q.filter(Episode.project_id == project_id)
        scene_q = scene_q.filter(Scene.project_id == project_id)
        issue_q = issue_q.filter(ContinuityIssue.project_id == project_id)
        run_q = run_q.filter(AnalysisRun.project_id == project_id)

    total_projects = proj_q.count()
    episodes = ep_q.order_by(Episode.season_number.asc(), Episode.episode_number.asc()).all()
    total_scenes = scene_q.count()
    issues = issue_q.all()

    by_severity: Dict[str, int] = {
        SeverityLevel.CRITICAL.value: 0,
        SeverityLevel.MAJOR.value: 0,
        SeverityLevel.MINOR.value: 0,
        SeverityLevel.INFORMATIONAL.value: 0,
    }
    by_category: Dict[str, int] = {}
    for issue in issues:
        by_severity[issue.severity] = by_severity.get(issue.severity, 0) + 1
        by_category[issue.category] = by_category.get(issue.category, 0) + 1

    episode_trends: List[dict] = []
    for ep in episodes:
        ep_issues = [i for i in issues if i.episode_id == ep.id]
        ep_scenes = (
            db.query(Scene)
            .filter(
                Scene.project_id == ep.project_id,
                Scene.season_number == ep.season_number,
                Scene.episode_number == ep.episode_number,
            )
            .count()
        )
        episode_trends.append(
            {
                "episode_id": ep.id,
                "label": f"S{ep.season_number:02d}E{ep.episode_number:02d}",
                "title": ep.title,
                "scenes": ep_scenes,
                "issues": len(ep_issues),
                "consistency_score": compute_consistency_score(ep_issues, max(ep_scenes, 1)),
            }
        )

    recent_runs = run_q.order_by(AnalysisRun.created_at.desc()).limit(10).all()

    return DashboardSummaryOut(
        total_projects=total_projects,
        total_episodes=len(episodes),
        total_scenes=total_scenes,
        total_contradictions=len(issues),
        critical_issues=by_severity[SeverityLevel.CRITICAL.value],
        major_issues=by_severity[SeverityLevel.MAJOR.value],
        minor_issues=by_severity[SeverityLevel.MINOR.value],
        informational_issues=by_severity[SeverityLevel.INFORMATIONAL.value],
        overall_consistency_score=compute_consistency_score(issues, total_scenes),
        by_category=by_category,
        by_severity=by_severity,
        episode_trends=episode_trends,
        recent_analyses=[AnalysisRunOut.model_validate(r) for r in recent_runs],
    )
