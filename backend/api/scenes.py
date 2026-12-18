"""Scenes and semantic search REST API endpoints."""

import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.dependencies import get_vector_store
from backend.models.entities import Episode, Project, Scene
from backend.schemas.schemas import SceneOut, SceneSearchHit, SceneSearchRequest
from backend.services.rag_engine import RAGEngine
from backend.services.vector_store import VectorStoreService

router = APIRouter(tags=["Scenes"])


def scene_to_out(scene: Scene) -> SceneOut:
    return SceneOut(
        id=scene.id,
        script_id=scene.script_id,
        project_id=scene.project_id,
        season_number=scene.season_number,
        episode_number=scene.episode_number,
        scene_number=scene.scene_number,
        scene_heading=scene.scene_heading,
        location=scene.location,
        int_ext=scene.int_ext,
        time_of_day=scene.time_of_day,
        scene_text=scene.scene_text,
        dialogue_text=scene.dialogue_text,
        description_text=scene.description_text,
        characters=json.loads(scene.characters_json or "[]"),
        objects=json.loads(scene.objects_json or "[]"),
        metadata=json.loads(scene.metadata_json or "{}"),
        page_number=scene.page_number,
    )


@router.get("/api/episodes/{episode_id}/scenes", response_model=List[SceneOut])
def list_episode_scenes(episode_id: int, db: Session = Depends(get_db)):
    ep = db.query(Episode).filter(Episode.id == episode_id).first()
    if not ep:
        raise HTTPException(status_code=404, detail=f"Episode {episode_id} not found.")
    scenes = (
        db.query(Scene)
        .filter(
            Scene.project_id == ep.project_id,
            Scene.season_number == ep.season_number,
            Scene.episode_number == ep.episode_number,
        )
        .order_by(Scene.scene_number.asc())
        .all()
    )
    return [scene_to_out(s) for s in scenes]


@router.get("/api/projects/{project_id}/scenes", response_model=List[SceneOut])
def list_project_scenes(
    project_id: int,
    season_number: Optional[int] = Query(default=None),
    episode_number: Optional[int] = Query(default=None),
    location: Optional[str] = Query(default=None),
    character: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")

    query = db.query(Scene).filter(Scene.project_id == project_id)
    if season_number is not None:
        query = query.filter(Scene.season_number == season_number)
    if episode_number is not None:
        query = query.filter(Scene.episode_number == episode_number)
    if location:
        query = query.filter(Scene.location.ilike(f"%{location.strip()}%"))

    scenes = query.order_by(
        Scene.season_number.asc(), Scene.episode_number.asc(), Scene.scene_number.asc()
    ).all()

    if character:
        target = character.strip().lower()
        scenes = [
            s
            for s in scenes
            if any(target in c.lower() for c in json.loads(s.characters_json or "[]"))
            or target in s.scene_text.lower()
        ]
    return [scene_to_out(s) for s in scenes]


@router.get("/api/scenes/{scene_id}", response_model=SceneOut)
def get_scene(scene_id: int, db: Session = Depends(get_db)):
    scene = db.query(Scene).filter(Scene.id == scene_id).first()
    if not scene:
        raise HTTPException(status_code=404, detail=f"Scene {scene_id} not found.")
    return scene_to_out(scene)


@router.post("/api/scenes/search", response_model=List[SceneSearchHit])
def semantic_search_scenes(
    payload: SceneSearchRequest,
    db: Session = Depends(get_db),
    vector_store: VectorStoreService = Depends(get_vector_store),
):
    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {payload.project_id} not found.")

    rag = RAGEngine(vector_store=vector_store)
    hits = rag.retrieve_relevant_scenes(
        db=db,
        project_id=payload.project_id,
        query=payload.query,
        top_k=payload.top_k,
        season_number=payload.season_number,
        episode_number=payload.episode_number,
    )
    return [SceneSearchHit(scene=scene_to_out(scene), score=round(score, 4)) for scene, score in hits]
