"""Controller Phòng Đào tạo (3.1 - 3.4): Xét điều kiện, Lập/Chốt danh sách & Xuất Excel."""
from typing import Any, Optional

from sqlalchemy.orm import Session

from server.core.deps import CurrentUser
from server.schemas.ctsv import StudentListResponse
from server.schemas.daotao import (
    EligibilityCheckRequest,
    EligibilityCheckSummary,
    EligibilityItemUpdate,
    EligibilityListAddStudents,
    EligibilityListCreate,
    EligibilityListDetailOut,
    EligibilityListOut,
    EligibilityListUpdate,
    EnrollmentOut,
    EnrollmentUpdate,
    EnrollmentUpsert,
    ExamPeriodCreate,
    ExamPeriodOut,
    ExamPeriodUpdate,
)
from server.services import ctsv_service, daotao_service


# -------------------- 3.1 Tái sử dụng 2.1.4 --------------------
def list_students(
    db: Session,
    keyword: Optional[str],
    cohort_id: Optional[int],
    major_id: Optional[int],
    class_id: Optional[int],
    study_status: Optional[str],
    is_active: Optional[bool],
    page: int,
    page_size: int,
) -> StudentListResponse:
    items, total = ctsv_service.list_students(
        db, keyword, cohort_id, major_id, class_id, study_status, is_active, page, page_size
    )
    return StudentListResponse(items=items, total=total, page=page, page_size=page_size)


# -------------------- 3.2 Kiểm tra điều kiện dự thi --------------------
def list_subject_options(db: Session) -> list[dict[str, str]]:
    return daotao_service.list_subject_options(db)


def list_semesters(db: Session) -> list[str]:
    return daotao_service.list_semesters(db)


def list_enrollments(
    db: Session,
    semester: Optional[str],
    subject_code: Optional[str],
    keyword: Optional[str],
    class_id: Optional[int],
    major_id: Optional[int],
    eligible_only: Optional[bool],
) -> list[EnrollmentOut]:
    return daotao_service.list_enrollments(
        db, semester, subject_code, keyword, class_id, major_id, eligible_only
    )


def upsert_enrollment(db: Session, data: EnrollmentUpsert) -> EnrollmentOut:
    return daotao_service.upsert_enrollment(db, data)


def update_enrollment(db: Session, enrollment_id: int, data: EnrollmentUpdate) -> EnrollmentOut:
    return daotao_service.update_enrollment(db, enrollment_id, data)


def check_eligibility(db: Session, req: EligibilityCheckRequest) -> EligibilityCheckSummary:
    return daotao_service.check_eligibility(
        db,
        semester=req.semester,
        subject_code=req.subject_code,
        min_process_score=req.min_process_score,
        student_ids=req.student_ids,
    )


# -------------------- 3.3 Kỳ thi & Danh sách dự thi --------------------
def list_exam_periods(db: Session) -> list[ExamPeriodOut]:
    return [ExamPeriodOut.model_validate(p) for p in daotao_service.list_exam_periods(db)]


def create_exam_period(db: Session, data: ExamPeriodCreate) -> ExamPeriodOut:
    return ExamPeriodOut.model_validate(daotao_service.create_exam_period(db, data))


def update_exam_period(db: Session, period_id: int, data: ExamPeriodUpdate) -> ExamPeriodOut:
    return ExamPeriodOut.model_validate(daotao_service.update_exam_period(db, period_id, data))


def list_exam_sessions(db: Session) -> list[dict[str, Any]]:
    return daotao_service.list_exam_sessions_for_assignment(db)


def list_eligibility_lists(
    db: Session,
    exam_period_id: Optional[int],
    subject_code: Optional[str],
    status: Optional[str],
) -> list[EligibilityListOut]:
    return daotao_service.list_eligibility_lists(db, exam_period_id, subject_code, status)


def get_eligibility_list(db: Session, list_id: int) -> EligibilityListDetailOut:
    return daotao_service.get_eligibility_list_detail(db, list_id)


def create_eligibility_list(
    db: Session, current: CurrentUser, data: EligibilityListCreate
) -> EligibilityListDetailOut:
    return daotao_service.create_eligibility_list(db, current.user, data)


def update_eligibility_list(
    db: Session, list_id: int, data: EligibilityListUpdate
) -> EligibilityListDetailOut:
    return daotao_service.update_eligibility_list(db, list_id, data)


def delete_eligibility_list(db: Session, list_id: int) -> None:
    daotao_service.delete_eligibility_list(db, list_id)


def add_students(
    db: Session,
    current: CurrentUser,
    list_id: int,
    data: EligibilityListAddStudents,
) -> dict[str, Any]:
    detail, added = daotao_service.add_students_to_list(
        db, current.user, list_id, data.student_ids, data.exam_session_id, data.note
    )
    return {"added_count": added, "list": detail.model_dump()}


def populate_eligible(
    db: Session,
    current: CurrentUser,
    list_id: int,
    min_process_score: float,
) -> dict[str, Any]:
    detail, added = daotao_service.populate_eligible_students(
        db, current.user, list_id, min_process_score=min_process_score
    )
    return {"added_count": added, "list": detail.model_dump()}


def update_item(
    db: Session,
    list_id: int,
    item_id: int,
    data: EligibilityItemUpdate,
) -> EligibilityListDetailOut:
    return daotao_service.update_eligibility_item(db, list_id, item_id, data)


def remove_item(db: Session, list_id: int, item_id: int) -> EligibilityListDetailOut:
    return daotao_service.remove_eligibility_item(db, list_id, item_id)


def confirm_list(db: Session, current: CurrentUser, list_id: int) -> EligibilityListDetailOut:
    return daotao_service.confirm_eligibility_list(db, current.user, list_id)


def lock_list(db: Session, current: CurrentUser, list_id: int) -> EligibilityListDetailOut:
    return daotao_service.lock_eligibility_list(db, current.user, list_id)


# -------------------- 3.4 Tra cứu & Xuất Excel --------------------
def query_candidates(
    db: Session,
    exam_period_id: Optional[int],
    subject_code: Optional[str],
    list_id: Optional[int],
    list_status: Optional[str],
    eligible_only: bool,
    keyword: Optional[str],
) -> list[dict[str, Any]]:
    return daotao_service.query_approved_candidates(
        db, exam_period_id, subject_code, list_id, list_status, eligible_only, keyword
    )
