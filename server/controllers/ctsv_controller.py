"""Controller Phòng CTSV (2.1): Khóa/Ngành/Lớp, Hồ sơ & Trạng thái SV, Nhập Excel."""
from typing import Optional

from sqlalchemy.orm import Session

from server.core.constants import StudyStatus
from server.core.deps import CurrentUser
from server.schemas.ctsv import (
    CohortCreate,
    CohortOut,
    CohortUpdate,
    MajorCreate,
    MajorOut,
    MajorUpdate,
    StudentClassCreate,
    StudentClassOut,
    StudentClassUpdate,
    StudentCreate,
    StudentImportReport,
    StudentListResponse,
    StudentOut,
    StudentUpdate,
)
from server.services import ctsv_service


def list_cohorts(db: Session) -> list[CohortOut]:
    return [CohortOut.model_validate(c) for c in ctsv_service.list_cohorts(db)]


def create_cohort(db: Session, data: CohortCreate) -> CohortOut:
    return CohortOut.model_validate(ctsv_service.create_cohort(db, data))


def update_cohort(db: Session, cohort_id: int, data: CohortUpdate) -> CohortOut:
    return CohortOut.model_validate(ctsv_service.update_cohort(db, cohort_id, data))


def delete_cohort(db: Session, cohort_id: int) -> None:
    ctsv_service.delete_cohort(db, cohort_id)


def list_majors(db: Session) -> list[MajorOut]:
    return [MajorOut.model_validate(m) for m in ctsv_service.list_majors(db)]


def create_major(db: Session, data: MajorCreate) -> MajorOut:
    return MajorOut.model_validate(ctsv_service.create_major(db, data))


def update_major(db: Session, major_id: int, data: MajorUpdate) -> MajorOut:
    return MajorOut.model_validate(ctsv_service.update_major(db, major_id, data))


def delete_major(db: Session, major_id: int) -> None:
    ctsv_service.delete_major(db, major_id)


def list_classes(
    db: Session,
    cohort_id: Optional[int],
    major_id: Optional[int],
) -> list[StudentClassOut]:
    return ctsv_service.list_classes(db, cohort_id, major_id)


def create_class(db: Session, data: StudentClassCreate) -> StudentClassOut:
    return ctsv_service.create_class(db, data)


def update_class(db: Session, class_id: int, data: StudentClassUpdate) -> StudentClassOut:
    return ctsv_service.update_class(db, class_id, data)


def delete_class(db: Session, class_id: int) -> None:
    ctsv_service.delete_class(db, class_id)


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


def get_student(db: Session, student_profile_id: int) -> StudentOut:
    return ctsv_service.get_student_out(db, student_profile_id)


def create_student(db: Session, data: StudentCreate) -> StudentOut:
    return ctsv_service.create_student(db, data)


def update_student(db: Session, student_profile_id: int, data: StudentUpdate) -> StudentOut:
    return ctsv_service.update_student(db, student_profile_id, data)


def update_study_status(
    db: Session,
    student_profile_id: int,
    study_status: StudyStatus,
    note: Optional[str],
) -> StudentOut:
    return ctsv_service.update_student_study_status(db, student_profile_id, study_status, note)


def set_account_status(
    db: Session,
    current: CurrentUser,
    student_profile_id: int,
    is_active: bool,
) -> StudentOut:
    return ctsv_service.set_student_account_status(db, current.user, student_profile_id, is_active)


def import_students_excel(
    db: Session,
    file_bytes: bytes,
    update_existing: bool,
) -> StudentImportReport:
    return ctsv_service.import_students_excel(db, file_bytes, update_existing=update_existing)
