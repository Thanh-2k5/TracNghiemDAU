"""API dành cho Phòng Khảo thí: tổ chức ca thi, phòng thi và sinh đề."""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from server.core.constants import RoleCode
from server.core.deps import CurrentUser, require_roles
from server.database.db import get_db
from server.schemas.exam_management import (
    AssignCandidatesRequest,
    ExamMatrixRequest,
    ExamEligibilityRequest,
    ExamPeriodCreate,
    ExamPeriodUpdate,
    ExamRoomCreate,
    ExamRoomUpdate,
    ExamSessionCreate,
    ExamSessionUpdate,
    QuestionBankCreate,
)
from server.services import exam_management_service

router = APIRouter(prefix="/api/exam-management", tags=["Phòng Khảo thí (5.1 - 5.5)"])
require_exam_management = require_roles(RoleCode.KHAOTHI, RoleCode.ADMIN)


@router.get("/periods")
def get_periods(_: CurrentUser = Depends(require_exam_management), db: Session = Depends(get_db)):
    return {"items": exam_management_service.list_periods(db)}


@router.post("/periods", status_code=status.HTTP_201_CREATED)
def add_period(
    payload: ExamPeriodCreate,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    result = exam_management_service.create_period(db, payload.model_dump())
    db.commit()
    return result


@router.put("/periods/{period_id}")
def edit_period(
    period_id: int,
    payload: ExamPeriodUpdate,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    result = exam_management_service.update_period(
        db, period_id, payload.model_dump(exclude_unset=True)
    )
    db.commit()
    return result


@router.delete("/periods/{period_id}")
def remove_period(
    period_id: int,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    exam_management_service.delete_period(db, period_id)
    db.commit()
    return {"deleted": True}


@router.get("/rooms")
def get_rooms(_: CurrentUser = Depends(require_exam_management), db: Session = Depends(get_db)):
    return {"items": exam_management_service.list_rooms(db)}


@router.post("/rooms", status_code=status.HTTP_201_CREATED)
def add_room(
    payload: ExamRoomCreate,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    result = exam_management_service.create_room(db, payload.model_dump())
    db.commit()
    return result


@router.put("/rooms/{room_id}")
def edit_room(
    room_id: int,
    payload: ExamRoomUpdate,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    result = exam_management_service.update_room(
        db, room_id, payload.model_dump(exclude_unset=True)
    )
    db.commit()
    return result


@router.delete("/rooms/{room_id}")
def remove_room(
    room_id: int,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    exam_management_service.delete_room(db, room_id)
    db.commit()
    return {"deleted": True}


@router.get("/sessions")
def get_exam_sessions(
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    return {"items": exam_management_service.list_exam_sessions(db)}


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def add_exam_session(
    payload: ExamSessionCreate,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    result = exam_management_service.create_exam_session(db, payload.model_dump())
    db.commit()
    return result


@router.put("/sessions/{session_id}")
def edit_exam_session(
    session_id: int,
    payload: ExamSessionUpdate,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    result = exam_management_service.update_exam_session(
        db, session_id, payload.model_dump(exclude_unset=True)
    )
    db.commit()
    return result


@router.delete("/sessions/{session_id}")
def remove_exam_session(
    session_id: int,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    exam_management_service.delete_exam_session(db, session_id)
    db.commit()
    return {"deleted": True}


@router.get("/proctors")
def get_proctors(_: CurrentUser = Depends(require_exam_management), db: Session = Depends(get_db)):
    return {"items": exam_management_service.list_proctors(db)}


@router.get("/sessions/{session_id}/candidates")
def get_session_candidates(
    session_id: int,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    return exam_management_service.list_students_for_session(db, session_id)


@router.get("/eligibility")
def get_exam_eligibility(
    subject_code: str,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    return {"items": exam_management_service.list_eligibility(db, subject_code)}


@router.put("/eligibility")
def set_exam_eligibility(
    payload: ExamEligibilityRequest,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    items = exam_management_service.set_eligibility(
        db, payload.subject_code, payload.student_ids
    )
    db.commit()
    return {"items": items}


@router.put("/sessions/{session_id}/candidates")
def set_session_candidates(
    session_id: int,
    payload: AssignCandidatesRequest,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    result = exam_management_service.assign_students(db, session_id, payload.student_ids)
    db.commit()
    return result


@router.get("/question-bank")
def get_question_bank(
    subject_code: str | None = None,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    return {"items": exam_management_service.list_question_bank(db, subject_code)}


@router.post("/question-bank", status_code=status.HTTP_201_CREATED)
def add_question_bank_item(
    payload: QuestionBankCreate,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    result = exam_management_service.create_bank_question(db, payload.model_dump())
    db.commit()
    return result


@router.get("/sessions/{session_id}/matrix")
def get_matrix(
    session_id: int,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    return {"items": exam_management_service.get_matrix(db, session_id)}


@router.put("/sessions/{session_id}/matrix")
def set_matrix(
    session_id: int,
    payload: ExamMatrixRequest,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    rules = [item.model_dump() for item in payload.rules]
    result = exam_management_service.save_matrix(db, session_id, rules)
    db.commit()
    return {"items": result}


@router.post("/sessions/{session_id}/generate-papers")
def generate_papers(
    session_id: int,
    _: CurrentUser = Depends(require_exam_management),
    db: Session = Depends(get_db),
):
    result = exam_management_service.generate_papers(db, session_id)
    db.commit()
    return result
