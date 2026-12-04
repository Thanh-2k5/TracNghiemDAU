"""REST API cho Sinh viên thi trực tuyến (7.1 Lịch thi, 7.2 Phòng chờ, 7.3-7.5 Làm bài & Nộp bài)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from server.core.constants import RoleCode
from server.core.deps import CurrentUser, require_roles
from server.database.db import get_db
from server.schemas.exam import AutoSaveAnswerRequest, RequestReconnectBody
from server.services import exam_service
from server.socket_server.exam_handlers import push_to_proctor_threadsafe

router = APIRouter(prefix="/api/student/exams", tags=["Sinh viên dự thi (7.1 - 7.5)"])
require_student = require_roles(RoleCode.SINHVIEN, RoleCode.ADMIN)


@router.get("/schedule")
def get_my_schedule(
    current: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    return {"items": exam_service.list_student_schedule(db, current.user.id)}


@router.post("/{exam_session_id}/join-waiting")
def join_waiting_room(
    exam_session_id: int,
    current: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    result = exam_service.join_waiting_room(db, exam_session_id, current.user.id)
    db.commit()
    push_to_proctor_threadsafe(
        result["session"].get("proctor_id"),
        "proctor.candidate_update",
        {"exam_session_id": exam_session_id, "candidate": result["candidate"]},
    )
    return result


@router.get("/{exam_session_id}/paper")
def get_exam_paper(
    exam_session_id: int,
    current: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    result = exam_service.get_exam_paper(db, exam_session_id, current.user.id)
    db.commit()
    return result


@router.post("/{exam_session_id}/autosave")
def autosave_answer(
    exam_session_id: int,
    payload: AutoSaveAnswerRequest,
    current: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    result = exam_service.autosave_answer(
        db,
        exam_session_id=exam_session_id,
        student_id=current.user.id,
        question_id=payload.question_id,
        selected_answer=payload.selected_answer,
        is_flagged=payload.is_flagged,
        action_type=payload.action_type,
    )
    db.commit()
    push_to_proctor_threadsafe(
        result.get("proctor_id"),
        "proctor.candidate_update",
        {"exam_session_id": exam_session_id, "candidate": result["candidate"]},
    )
    return result


@router.post("/{exam_session_id}/reconnect-request")
def request_reconnect(
    exam_session_id: int,
    payload: RequestReconnectBody,
    current: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    result = exam_service.request_reconnect(db, exam_session_id, current.user.id, payload.reason)
    db.commit()
    push_to_proctor_threadsafe(
        result.get("proctor_id"),
        "proctor.reconnect_requested",
        result,
    )
    return result


@router.post("/{exam_session_id}/submit")
def submit_exam(
    exam_session_id: int,
    current: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    result = exam_service.submit_exam(db, exam_session_id, current.user.id, force=False)
    db.commit()
    push_to_proctor_threadsafe(
        result["session"].get("proctor_id"),
        "proctor.candidate_update",
        {"exam_session_id": exam_session_id, "candidate": result["candidate"]},
    )
    return result


@router.get("/{exam_session_id}/result")
def get_result(
    exam_session_id: int,
    current: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    return exam_service.get_student_result(db, exam_session_id, current.user.id)
