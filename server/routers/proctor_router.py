"""REST API cho Cán bộ coi thi (6.3 Điều khiển kỳ thi, 6.4 Giám sát, 6.5 Xử lý sự cố)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from server.core.constants import RoleCode
from server.core.deps import CurrentUser, require_roles
from server.database.db import get_db
from server.models import ReconnectRequest
from server.schemas.exam import (
    BroadcastNoticeRequest,
    CreateViolationRequest,
    ProctorControlRequest,
    ReviewReconnectRequest,
)
from server.schemas.exam_management import AttendanceRequest
from server.services import exam_management_service, exam_service
from server.socket_server.exam_handlers import push_to_users_threadsafe

router = APIRouter(prefix="/api/proctor", tags=["Cán bộ coi thi (6.3 - 6.5)"])
require_proctor = require_roles(RoleCode.COITHI, RoleCode.ADMIN)


@router.get("/sessions")
def list_sessions(
    current: CurrentUser = Depends(require_proctor),
    db: Session = Depends(get_db),
):
    return {
        "items": exam_service.list_proctor_sessions(
            db, current.user.id, include_all=current.user.role_code == RoleCode.ADMIN.value
        )
    }


@router.get("/sessions/{exam_session_id}")
def get_room_detail(
    exam_session_id: int,
    current: CurrentUser = Depends(require_proctor),
    db: Session = Depends(get_db),
):
    return exam_service.get_proctor_room_detail(
        db,
        exam_session_id,
        proctor_id=current.user.id,
        include_all=current.user.role_code == RoleCode.ADMIN.value,
    )


@router.put("/sessions/{exam_session_id}/candidates/{student_id}/attendance")
def update_attendance(
    exam_session_id: int,
    student_id: int,
    payload: AttendanceRequest,
    current: CurrentUser = Depends(require_proctor),
    db: Session = Depends(get_db),
):
    exam_service.get_proctor_room_detail(
        db,
        exam_session_id,
        proctor_id=current.user.id,
        include_all=current.user.role_code == RoleCode.ADMIN.value,
    )
    result = exam_management_service.update_attendance(
        db, exam_session_id, student_id, payload.attendance
    )
    db.commit()
    return result


@router.post("/sessions/{exam_session_id}/control")
def control_exam(
    exam_session_id: int,
    payload: ProctorControlRequest,
    current: CurrentUser = Depends(require_proctor),
    db: Session = Depends(get_db),
):
    exam_service.ensure_proctor_assignment(
        db,
        exam_session_id,
        current.user.id,
        include_all=current.user.role_code == RoleCode.ADMIN.value,
    )
    result = exam_service.control_exam_session(
        db,
        exam_session_id=exam_session_id,
        action=payload.action,
        extra_minutes=payload.extra_minutes,
        student_id=payload.student_id,
    )
    db.commit()
    act = result["action"]
    student_ids = result["affected_student_ids"]
    sess = result["session"]

    if act == "START_EXAM":
        push_to_users_threadsafe(student_ids, "exam.state_changed", {"exam_session_id": exam_session_id, "session": sess})
    elif act == "RELEASE_EXAM":
        push_to_users_threadsafe(student_ids, "exam.paper_released", {"exam_session_id": exam_session_id, "session": sess})
    elif act == "ADD_TIME":
        push_to_users_threadsafe(
            student_ids,
            "exam.time_added",
            {"exam_session_id": exam_session_id, "extra_minutes": payload.extra_minutes, "session": sess},
        )
    elif act == "FORCE_SUBMIT":
        push_to_users_threadsafe(student_ids, "exam.force_submit", {"exam_session_id": exam_session_id, "session": sess})

    return result


@router.post("/sessions/{exam_session_id}/notice")
def send_notice(
    exam_session_id: int,
    payload: BroadcastNoticeRequest,
    current: CurrentUser = Depends(require_proctor),
    db: Session = Depends(get_db),
):
    exam_service.ensure_proctor_assignment(
        db,
        exam_session_id,
        current.user.id,
        include_all=current.user.role_code == RoleCode.ADMIN.value,
    )
    result = exam_service.broadcast_notice(
        db,
        exam_session_id=exam_session_id,
        sender_id=current.user.id,
        title=payload.title,
        message=payload.message,
    )
    db.commit()
    push_to_users_threadsafe(
        result["student_ids"],
        "exam.notice",
        {
            "exam_session_id": exam_session_id,
            "title": result["title"],
            "message": result["message"],
            "created_at": result["created_at"],
        },
    )
    return result


@router.post("/reconnect-requests/{request_id}/review")
def review_reconnect(
    request_id: int,
    payload: ReviewReconnectRequest,
    current: CurrentUser = Depends(require_proctor),
    db: Session = Depends(get_db),
):
    reconnect_request = db.get(ReconnectRequest, request_id)
    if reconnect_request is not None:
        exam_service.ensure_proctor_assignment(
            db,
            reconnect_request.exam_session_id,
            current.user.id,
            include_all=current.user.role_code == RoleCode.ADMIN.value,
        )
    result = exam_service.review_reconnect_request(
        db,
        request_id=request_id,
        reviewer_id=current.user.id,
        approve=payload.approve,
        note=payload.note,
    )
    db.commit()
    push_to_users_threadsafe(
        [result["student_id"]],
        "exam.reconnect_result",
        result,
    )
    return result


@router.post("/sessions/{exam_session_id}/violations")
def record_violation(
    exam_session_id: int,
    payload: CreateViolationRequest,
    current: CurrentUser = Depends(require_proctor),
    db: Session = Depends(get_db),
):
    exam_service.ensure_proctor_assignment(
        db,
        exam_session_id,
        current.user.id,
        include_all=current.user.role_code == RoleCode.ADMIN.value,
    )
    result = exam_service.create_violation(
        db,
        exam_session_id=exam_session_id,
        proctor_id=current.user.id,
        student_id=payload.student_id,
        violation_type=payload.violation_type,
        description=payload.description,
        action_taken=payload.action_taken,
    )
    db.commit()
    push_to_users_threadsafe(
        [payload.student_id],
        "exam.violation_recorded",
        result,
    )
    return result
