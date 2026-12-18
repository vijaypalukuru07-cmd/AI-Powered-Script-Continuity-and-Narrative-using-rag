"""Character profiles extraction and listing endpoints."""

import json
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.dependencies import get_llm_client
from backend.models.entities import Character, Project, Scene
from backend.schemas.schemas import CharacterOut
from backend.services.character_extractor import CharacterExtractorService
from backend.services.gemini_client import GeminiUnavailableError, LLMClientProtocol

router = APIRouter(tags=["Characters"])


def _to_char_out(char: Character) -> CharacterOut:
    return CharacterOut(
        id=char.id,
        project_id=char.project_id,
        character_name=char.character_name,
        profile=json.loads(char.character_profile or "{}"),
        evidence=json.loads(char.evidence_json or "[]"),
        updated_at=char.updated_at,
    )


@router.get("/api/projects/{project_id}/characters", response_model=List[CharacterOut])
def list_project_characters(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")
    chars = (
        db.query(Character)
        .filter(Character.project_id == project_id)
        .order_by(Character.character_name.asc())
        .all()
    )
    return [_to_char_out(c) for c in chars]


@router.post("/api/projects/{project_id}/characters/extract", response_model=List[CharacterOut])
def extract_project_characters(
    project_id: int,
    db: Session = Depends(get_db),
    llm_client: LLMClientProtocol = Depends(get_llm_client),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")

    scenes = (
        db.query(Scene)
        .filter(Scene.project_id == project_id)
        .order_by(Scene.season_number.asc(), Scene.episode_number.asc(), Scene.scene_number.asc())
        .all()
    )
    if not scenes:
        raise HTTPException(status_code=400, detail="No extracted scenes found in this project.")

    extractor = CharacterExtractorService(llm_client=llm_client)
    try:
        for scene in scenes:
            extractor.extract_for_scene(db, scene)
    except GeminiUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    chars = (
        db.query(Character)
        .filter(Character.project_id == project_id)
        .order_by(Character.character_name.asc())
        .all()
    )
    return [_to_char_out(c) for c in chars]
