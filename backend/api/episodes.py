"""Episodes REST API endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.dependencies import get_vector_store
from backend.models.entities import Episode, Project, Scene
from backend.schemas.schemas import EpisodeCreate, EpisodeOut
from backend.services.vector_store import VectorStoreService

router = APIRouter(tags=["Episodes"])


def _to_episode_out(db: Session, ep: Episode) -> EpisodeOut:
    scene_count = (
        db.query(Scene)
        .filter(
            Scene.project_id == ep.project_id,
            Scene.season_number == ep.season_number,
            Scene.episode_number == ep.episode_number,
        )
        .count()
    )
    latest_status = ep.scripts[-1].processing_status if ep.scripts else None
    return EpisodeOut(
        id=ep.id,
        project_id=ep.project_id,
        season_number=ep.season_number,
        episode_number=ep.episode_number,
        title=ep.title,
        uploaded_at=ep.uploaded_at,
        script_count=len(ep.scripts),
        scene_count=scene_count,
        latest_status=latest_status,
    )


@router.post("/api/projects/{project_id}/episodes", response_model=EpisodeOut, status_code=status.HTTP_201_CREATED)
def create_episode(project_id: int, payload: EpisodeCreate, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")

    existing = (
        db.query(Episode)
        .filter(
            Episode.project_id == project_id,
            Episode.season_number == payload.season_number,
            Episode.episode_number == payload.episode_number,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Season {payload.season_number}, Episode {payload.episode_number} already exists in this project.",
        )

    ep = Episode(
        project_id=project_id,
        season_number=payload.season_number,
        episode_number=payload.episode_number,
        title=payload.title.strip(),
    )
    db.add(ep)
    db.commit()
    db.refresh(ep)
    return _to_episode_out(db, ep)


@router.get("/api/projects/{project_id}/episodes", response_model=List[EpisodeOut])
def list_episodes(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")
    episodes = (
        db.query(Episode)
        .filter(Episode.project_id == project_id)
        .order_by(Episode.season_number.asc(), Episode.episode_number.asc())
        .all()
    )
    return [_to_episode_out(db, ep) for ep in episodes]


@router.delete("/api/episodes/{episode_id}", status_code=status.HTTP_200_OK)
def delete_episode(
    episode_id: int,
    db: Session = Depends(get_db),
    vector_store: VectorStoreService = Depends(get_vector_store),
):
    ep = db.query(Episode).filter(Episode.id == episode_id).first()
    if not ep:
        raise HTTPException(status_code=404, detail=f"Episode {episode_id} not found.")

    scene_ids = [
        row[0]
        for row in db.query(Scene.id)
        .filter(
            Scene.project_id == ep.project_id,
            Scene.season_number == ep.season_number,
            Scene.episode_number == ep.episode_number,
        )
        .all()
    ]
    vector_store.delete_scene_points(ep.project_id, scene_ids)
    db.delete(ep)
    db.commit()
    return {"deleted": True, "episode_id": episode_id}
