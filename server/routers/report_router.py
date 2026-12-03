"""REST API cho Phòng Khảo thí (5.6 Quản lý & thống kê kết quả thi, xuất Excel/PDF)."""
from urllib.parse import quote

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from server.core.constants import RoleCode
from server.core.deps import CurrentUser, require_roles
from server.database.db import get_db
from server.services import report_service

router = APIRouter(prefix="/api/reports", tags=["Phòng Khảo thí - Kết quả thi (5.6)"])
require_khaothi = require_roles(RoleCode.KHAOTHI, RoleCode.ADMIN)


@router.get("/sessions")
def list_sessions(
    _: CurrentUser = Depends(require_khaothi),
    db: Session = Depends(get_db),
):
    return {"items": report_service.list_exam_sessions_for_report(db)}


@router.get("/sessions/{exam_session_id}/statistics")
def get_statistics(
    exam_session_id: int,
    _: CurrentUser = Depends(require_khaothi),
    db: Session = Depends(get_db),
):
    return report_service.get_exam_statistics(db, exam_session_id)


@router.get("/sessions/{exam_session_id}/candidates/{student_id}/history")
def get_answer_history(
    exam_session_id: int,
    student_id: int,
    _: CurrentUser = Depends(require_khaothi),
    db: Session = Depends(get_db),
):
    return report_service.get_candidate_answer_history(db, exam_session_id, student_id)


@router.get("/sessions/{exam_session_id}/export/excel")
def export_excel(
    exam_session_id: int,
    _: CurrentUser = Depends(require_khaothi),
    db: Session = Depends(get_db),
):
    data, filename = report_service.export_results_excel(db, exam_session_id)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


@router.get("/sessions/{exam_session_id}/export/pdf")
def export_pdf(
    exam_session_id: int,
    _: CurrentUser = Depends(require_khaothi),
    db: Session = Depends(get_db),
):
    data, filename = report_service.export_results_pdf(db, exam_session_id)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )
