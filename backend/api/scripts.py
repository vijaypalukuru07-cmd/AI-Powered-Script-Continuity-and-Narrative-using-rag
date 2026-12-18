"""Script upload, extraction, scene segmentation, and Qdrant indexing endpoints."""

import json
import logging
import uuid
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database.db import get_db
from backend.dependencies import get_vector_store
from backend.models.entities import Episode, Scene, Script
from backend.schemas.schemas import ScriptOut
from backend.services.document_processor import DocumentProcessingError, process_document
from backend.services.scene_extractor import extract_scenes
from backend.services.vector_store import VectorStoreError, VectorStoreService
from backend.utils.security import FileValidationError, validate_upload_file

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Scripts"])


def _to_script_out(db: Session, script: Script) -> ScriptOut:
    scene_count = db.query(Scene).filter(Scene.script_id == script.id).count()
    return ScriptOut(
        id=script.id,
        episode_id=script.episode_id,
        filename=script.filename,
        file_type=script.file_type,
        processing_status=script.processing_status,
        error_message=script.error_message,
        page_count=script.page_count,
        created_at=script.created_at,
        scene_count=scene_count,
    )


@router.post("/api/episodes/{episode_id}/upload", response_model=ScriptOut, status_code=status.HTTP_201_CREATED)
async def upload_script(
    episode_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    vector_store: VectorStoreService = Depends(get_vector_store),
):
    episode = db.query(Episode).filter(Episode.id == episode_id).first()
    if not episode:
        raise HTTPException(status_code=404, detail=f"Episode {episode_id} not found.")

    settings = get_settings()
    raw_bytes = await file.read()

    try:
        safe_name, file_type = validate_upload_file(
            filename=file.filename or "",
            content=raw_bytes,
            max_bytes=settings.max_upload_bytes,
        )
    except FileValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Save into project/episode isolated folder
    target_dir = settings.uploads_dir / f"project_{episode.project_id}" / f"episode_{episode.id}"
    target_dir.mkdir(parents=True, exist_ok=True)
    stored_path = target_dir / f"{uuid.uuid4().hex[:8]}_{safe_name}"
    stored_path.write_bytes(raw_bytes)

    script = Script(
        episode_id=episode.id,
        filename=safe_name,
        file_type=file_type,
        file_path=str(stored_path),
        processing_status="processing",
    )
    db.add(script)
    db.commit()
    db.refresh(script)

    try:
        extracted_doc = process_document(Path(stored_path), file_type)
        script.page_count = extracted_doc.page_count

        extracted_scenes = extract_scenes(extracted_doc)
        if not extracted_scenes:
            raise DocumentProcessingError("No readable scenes or narrative segments could be extracted.")

        scene_rows: List[Scene] = []
        for s in extracted_scenes:
            row = Scene(
                script_id=script.id,
                project_id=episode.project_id,
                season_number=episode.season_number,
                episode_number=episode.episode_number,
                scene_number=s.scene_number,
                scene_heading=s.scene_heading,
                location=s.location,
                int_ext=s.int_ext,
                time_of_day=s.time_of_day,
                scene_text=s.scene_text,
                dialogue_text=s.dialogue_text,
                description_text=s.description_text,
                characters_json=json.dumps(s.characters),
                objects_json=json.dumps(s.objects),
                metadata_json=json.dumps(s.metadata),
                page_number=s.page_number,
            )
            db.add(row)
            scene_rows.append(row)

        db.flush()
        # Index scenes in Qdrant with Hugging Face embeddings
        vector_store.index_scenes(episode.project_id, scene_rows)

        script.processing_status = "completed"
        db.commit()
        db.refresh(script)
        return _to_script_out(db, script)

    except (DocumentProcessingError, VectorStoreError, Exception) as exc:
        logger.exception("Failed processing script %s", script.id)
        db.rollback()
        script = db.query(Script).filter(Script.id == script.id).first()
        if script:
            script.processing_status = "failed"
            script.error_message = str(exc)
            db.commit()
        raise HTTPException(status_code=422, detail=f"Script processing failed: {exc}") from exc


@router.get("/api/episodes/{episode_id}/scripts", response_model=List[ScriptOut])
def list_episode_scripts(episode_id: int, db: Session = Depends(get_db)):
    episode = db.query(Episode).filter(Episode.id == episode_id).first()
    if not episode:
        raise HTTPException(status_code=404, detail=f"Episode {episode_id} not found.")
    scripts = db.query(Script).filter(Script.episode_id == episode_id).order_by(Script.created_at.desc()).all()
    return [_to_script_out(db, s) for s in scripts]
