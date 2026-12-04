"""Router 3.1 - 3.4 - Nghiệp vụ Phòng Đào tạo."""
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from server.controllers import daotao_controller
from server.core.constants import DEFAULT_MIN_PROCESS_SCORE, RoleCode, StudyStatus
from server.core.deps import CurrentUser, require_roles
from server.database.db import get_db
from server.schemas.common import MessageResponse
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
from server.services import daotao_service

router = APIRouter(prefix="/api/daotao", tags=["Phòng Đào tạo - Điều kiện & Danh sách dự thi (3.1 - 3.4)"])

require_daotao_write = require_roles(RoleCode.DAOTAO, RoleCode.ADMIN)
require_daotao_read = require_roles(RoleCode.DAOTAO, RoleCode.KHAOTHI, RoleCode.ADMIN)


# ============================ 3.1 Danh sách sinh viên ============================
@router.get("/students", response_model=StudentListResponse, summary="3.1.1 - Xem, tìm kiếm, lọc SV (tái sử dụng 2.1.4)")
def list_students(
    keyword: Optional[str] = Query(None, max_length=100),
    cohort_id: Optional[int] = None,
    major_id: Optional[int] = None,
    class_id: Optional[int] = None,
    study_status: Optional[StudyStatus] = None,
    is_active: Optional[bool] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=500),
    _: CurrentUser = Depends(require_daotao_read),
    db: Session = Depends(get_db),
):
    return daotao_controller.list_students(
        db,
        keyword,
        cohort_id,
        major_id,
        class_id,
        study_status.value if study_status else None,
        is_active,
        page,
        page_size,
    )


# ==================== 3.2 Kiểm tra điều kiện dự thi ====================
@router.get("/meta/options", summary="Danh sách học kỳ & học phần")
def get_academic_options(_: CurrentUser = Depends(require_daotao_read), db: Session = Depends(get_db)):
    return {
        "semesters": daotao_controller.list_semesters(db),
        "subjects": daotao_controller.list_subject_options(db),
        "exam_sessions": daotao_controller.list_exam_sessions(db),
    }


@router.get("/enrollments", response_model=list[EnrollmentOut], summary="Danh sách đăng ký học phần & điều kiện thi")
def list_enrollments(
    semester: Optional[str] = None,
    subject_code: Optional[str] = None,
    keyword: Optional[str] = Query(None, max_length=100),
    class_id: Optional[int] = None,
    major_id: Optional[int] = None,
    eligible_only: Optional[bool] = None,
    _: CurrentUser = Depends(require_daotao_read),
    db: Session = Depends(get_db),
):
    return daotao_controller.list_enrollments(
        db, semester, subject_code, keyword, class_id, major_id, eligible_only
    )


@router.post("/enrollments", response_model=EnrollmentOut, status_code=201, summary="Thêm / cập nhật đăng ký học phần")
def upsert_enrollment(
    data: EnrollmentUpsert,
    _: CurrentUser = Depends(require_daotao_write),
    db: Session = Depends(get_db),
):
    return daotao_controller.upsert_enrollment(db, data)


@router.put("/enrollments/{enrollment_id}", response_model=EnrollmentOut, summary="Cập nhật điểm QT / học phí / ĐKTC")
def update_enrollment(
    enrollment_id: int,
    data: EnrollmentUpdate,
    _: CurrentUser = Depends(require_daotao_write),
    db: Session = Depends(get_db),
):
    return daotao_controller.update_enrollment(db, enrollment_id, data)


@router.post("/eligibility/check", response_model=EligibilityCheckSummary, summary="3.2.1 - Kiểm tra điều kiện dự thi tự động")
def check_eligibility(
    req: EligibilityCheckRequest,
    _: CurrentUser = Depends(require_daotao_write),
    db: Session = Depends(get_db),
):
    return daotao_controller.check_eligibility(db, req)


# ==================== 3.3 Lập & phê duyệt danh sách dự thi ====================
@router.get("/exam-periods", response_model=list[ExamPeriodOut], summary="Danh sách đợt / kỳ thi")
def list_exam_periods(_: CurrentUser = Depends(require_daotao_read), db: Session = Depends(get_db)):
    return daotao_controller.list_exam_periods(db)


@router.post("/exam-periods", response_model=ExamPeriodOut, status_code=201, summary="Tạo đợt / kỳ thi")
def create_exam_period(
    data: ExamPeriodCreate,
    _: CurrentUser = Depends(require_daotao_write),
    db: Session = Depends(get_db),
):
    return daotao_controller.create_exam_period(db, data)


@router.put("/exam-periods/{period_id}", response_model=ExamPeriodOut, summary="Sửa thông tin đợt / kỳ thi")
def update_exam_period(
    period_id: int,
    data: ExamPeriodUpdate,
    _: CurrentUser = Depends(require_daotao_write),
    db: Session = Depends(get_db),
):
    return daotao_controller.update_exam_period(db, period_id, data)


@router.get("/eligibility-lists", response_model=list[EligibilityListOut], summary="3.3.1 - Danh sách các đợt/môn dự thi")
def list_eligibility_lists(
    exam_period_id: Optional[int] = None,
    subject_code: Optional[str] = None,
    status: Optional[str] = None,
    _: CurrentUser = Depends(require_daotao_read),
    db: Session = Depends(get_db),
):
    return daotao_controller.list_eligibility_lists(db, exam_period_id, subject_code, status)


@router.get("/eligibility-lists/{list_id}", response_model=EligibilityListDetailOut, summary="Chi tiết danh sách dự thi")
def get_eligibility_list(
    list_id: int,
    _: CurrentUser = Depends(require_daotao_read),
    db: Session = Depends(get_db),
):
    return daotao_controller.get_eligibility_list(db, list_id)


@router.post("/eligibility-lists", response_model=EligibilityListDetailOut, status_code=201, summary="Tạo danh sách dự thi")
def create_eligibility_list(
    data: EligibilityListCreate,
    current: CurrentUser = Depends(require_daotao_write),
    db: Session = Depends(get_db),
):
    return daotao_controller.create_eligibility_list(db, current, data)


@router.put("/eligibility-lists/{list_id}", response_model=EligibilityListDetailOut, summary="Sửa thông tin danh sách dự thi")
def update_eligibility_list(
    list_id: int,
    data: EligibilityListUpdate,
    _: CurrentUser = Depends(require_daotao_write),
    db: Session = Depends(get_db),
):
    return daotao_controller.update_eligibility_list(db, list_id, data)


@router.delete("/eligibility-lists/{list_id}", response_model=MessageResponse, summary="Xóa danh sách dự thi")
def delete_eligibility_list(
    list_id: int,
    _: CurrentUser = Depends(require_daotao_write),
    db: Session = Depends(get_db),
):
    daotao_controller.delete_eligibility_list(db, list_id)
    return MessageResponse(message="Đã xóa danh sách dự thi")


@router.post("/eligibility-lists/{list_id}/populate-eligible", summary="Nạp tự động SV đủ điều kiện vào danh sách")
def populate_eligible(
    list_id: int,
    min_process_score: float = Query(DEFAULT_MIN_PROCESS_SCORE, ge=0.0, le=10.0),
    current: CurrentUser = Depends(require_daotao_write),
    db: Session = Depends(get_db),
):
    return daotao_controller.populate_eligible(db, current, list_id, min_process_score)


@router.post("/eligibility-lists/{list_id}/items", summary="Chọn & thêm sinh viên vào danh sách dự thi")
def add_students(
    list_id: int,
    data: EligibilityListAddStudents,
    current: CurrentUser = Depends(require_daotao_write),
    db: Session = Depends(get_db),
):
    return daotao_controller.add_students(db, current, list_id, data)


@router.put("/eligibility-lists/{list_id}/items/{item_id}", response_model=EligibilityListDetailOut, summary="Sửa sinh viên trong danh sách dự thi")
def update_item(
    list_id: int,
    item_id: int,
    data: EligibilityItemUpdate,
    _: CurrentUser = Depends(require_daotao_write),
    db: Session = Depends(get_db),
):
    return daotao_controller.update_item(db, list_id, item_id, data)


@router.delete("/eligibility-lists/{list_id}/items/{item_id}", response_model=EligibilityListDetailOut, summary="Xóa sinh viên khỏi danh sách dự thi")
def remove_item(
    list_id: int,
    item_id: int,
    _: CurrentUser = Depends(require_daotao_write),
    db: Session = Depends(get_db),
):
    return daotao_controller.remove_item(db, list_id, item_id)


@router.post("/eligibility-lists/{list_id}/confirm", response_model=EligibilityListDetailOut, summary="Xác nhận danh sách dự thi")
def confirm_list(
    list_id: int,
    current: CurrentUser = Depends(require_daotao_write),
    db: Session = Depends(get_db),
):
    return daotao_controller.confirm_list(db, current, list_id)


@router.post("/eligibility-lists/{list_id}/lock", response_model=EligibilityListDetailOut, summary="Chốt khóa chính thức danh sách dự thi")
def lock_list(
    list_id: int,
    current: CurrentUser = Depends(require_daotao_write),
    db: Session = Depends(get_db),
):
    return daotao_controller.lock_list(db, current, list_id)


# ==================== 3.4 Tra cứu & Xuất Excel ====================
@router.get("/candidates/query", summary="3.4.1 - Tra cứu sinh viên đủ điều kiện dự thi theo kỳ thi, môn học")
def query_candidates(
    exam_period_id: Optional[int] = None,
    subject_code: Optional[str] = None,
    list_id: Optional[int] = None,
    list_status: Optional[str] = None,
    eligible_only: bool = True,
    keyword: Optional[str] = Query(None, max_length=100),
    _: CurrentUser = Depends(require_daotao_read),
    db: Session = Depends(get_db),
):
    return {
        "items": daotao_controller.query_candidates(
            db, exam_period_id, subject_code, list_id, list_status, eligible_only, keyword
        )
    }


@router.get("/candidates/export/excel", summary="3.4.1 - Xuất danh sách dự thi ra tệp Excel (.xlsx)")
def export_candidates_excel(
    exam_period_id: Optional[int] = None,
    subject_code: Optional[str] = None,
    list_id: Optional[int] = None,
    list_status: Optional[str] = None,
    eligible_only: bool = True,
    keyword: Optional[str] = Query(None, max_length=100),
    _: CurrentUser = Depends(require_daotao_read),
    db: Session = Depends(get_db),
):
    data, filename = daotao_service.export_eligibility_excel(
        db, exam_period_id, subject_code, list_id, list_status, eligible_only, keyword
    )
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )
