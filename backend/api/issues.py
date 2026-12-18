"""Contradiction issue review workflow (status updates and reviewer comments)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.models.entities import ContinuityIssue, Project, ReviewerComment
from backend.schemas.schemas import (
    ContinuityIssueOut,
    IssueStatusUpdate,
    ReviewerCommentCreate,
    ReviewerCommentOut,
)
from backend.services.report_generator import build_issue_out

router = APIRouter(tags=["Issues & Review"])


@router.get("/api/projects/{project_id}/issues", response_model=List[ContinuityIssueOut])
def list_project_issues(
    project_id: int,
    severity: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    review_status: Optional[str] = Query(default=None),
    episode_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")

    q = db.query(ContinuityIssue).filter(ContinuityIssue.project_id == project_id)
    if severity:
        q = q.filter(ContinuityIssue.severity == severity)
    if category:
        q = q.filter(ContinuityIssue.category == category)
    if review_status:
        q = q.filter(ContinuityIssue.review_status == review_status)
    if episode_id:
        q = q.filter(ContinuityIssue.episode_id == episode_id)

    issues = q.order_by(ContinuityIssue.id.desc()).all()
    return [build_issue_out(db, i) for i in issues]


@router.patch("/api/issues/{issue_id}/status", response_model=ContinuityIssueOut)
def update_issue_status(
    issue_id: int,
    payload: IssueStatusUpdate,
    db: Session = Depends(get_db),
):
    issue = db.query(ContinuityIssue).filter(ContinuityIssue.id == issue_id).first()
    if not issue:
        raise HTTPException(status_code=404, detail=f"Issue {issue_id} not found.")

    issue.review_status = payload.review_status.value
    db.commit()
    db.refresh(issue)
    return build_issue_out(db, issue)


@router.post("/api/issues/{issue_id}/comments", response_model=ReviewerCommentOut, status_code=status.HTTP_201_CREATED)
def add_issue_comment(
    issue_id: int,
    payload: ReviewerCommentCreate,
    db: Session = Depends(get_db),
):
    issue = db.query(ContinuityIssue).filter(ContinuityIssue.id == issue_id).first()
    if not issue:
        raise HTTPException(status_code=404, detail=f"Issue {issue_id} not found.")

    comment = ReviewerComment(issue_id=issue.id, comment=payload.comment.strip())
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return ReviewerCommentOut.model_validate(comment)
