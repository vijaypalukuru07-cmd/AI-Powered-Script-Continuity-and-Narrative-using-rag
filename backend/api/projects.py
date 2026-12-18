"""Projects REST API endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.dependencies import get_vector_store
from backend.models.entities import ContinuityIssue, Episode, Project, Scene
from backend.schemas.schemas import ProjectCreate, ProjectOut
from backend.services.vector_store import VectorStoreService

router = APIRouter(prefix="/api/projects", tags=["Projects"])


def _to_project_out(db: Session, project: Project) -> ProjectOut:
    ep_count = db.query(Episode).filter(Episode.project_id == project.id).count()
    scene_count = db.query(Scene).filter(Scene.project_id == project.id).count()
    issue_count = db.query(ContinuityIssue).filter(ContinuityIssue.project_id == project.id).count()
    return ProjectOut(
        id=project.id,
        name=project.name,
        description=project.description,
        genre=project.genre,
        created_at=project.created_at,
        episode_count=ep_count,
        scene_count=scene_count,
        issue_count=issue_count,
    )


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)):
    project = Project(
        name=payload.name.strip(),
        description=payload.description.strip(),
        genre=payload.genre.strip() or "Drama",
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return _to_project_out(db, project)


@router.get("", response_model=List[ProjectOut])
def list_projects(db: Session = Depends(get_db)):
    projects = db.query(Project).order_by(Project.created_at.desc()).all()
    return [_to_project_out(db, p) for p in projects]


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")
    return _to_project_out(db, project)


@router.delete("/{project_id}", status_code=status.HTTP_200_OK)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    vector_store: VectorStoreService = Depends(get_vector_store),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")

    # Delete isolated Qdrant collection before removing SQLite records
    vector_store.delete_project_collection(project_id)
    db.delete(project)
    db.commit()
    return {"deleted": True, "project_id": project_id}
