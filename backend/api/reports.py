"""Continuity report retrieval and PDF/CSV/JSON export endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.schemas.schemas import ProjectReportOut
from backend.services.report_generator import (
    export_report_csv,
    export_report_json,
    export_report_pdf,
    generate_project_report,
)

router = APIRouter(prefix="/api/reports", tags=["Reports"])


def _load_report(db: Session, project_id: int) -> ProjectReportOut:
    try:
        return generate_project_report(db, project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{project_id}", response_model=ProjectReportOut)
def get_project_report(project_id: int, db: Session = Depends(get_db)):
    return _load_report(db, project_id)


@router.get("/{project_id}/export/pdf")
def export_pdf(project_id: int, db: Session = Depends(get_db)):
    report = _load_report(db, project_id)
    pdf_bytes = export_report_pdf(report)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="continuity_report_project_{project_id}.pdf"'},
    )


@router.get("/{project_id}/export/csv")
def export_csv(project_id: int, db: Session = Depends(get_db)):
    report = _load_report(db, project_id)
    csv_bytes = export_report_csv(report)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="continuity_report_project_{project_id}.csv"'},
    )


@router.get("/{project_id}/export/json")
def export_json(project_id: int, db: Session = Depends(get_db)):
    report = _load_report(db, project_id)
    json_bytes = export_report_json(report)
    return Response(
        content=json_bytes,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="continuity_report_project_{project_id}.json"'},
    )
