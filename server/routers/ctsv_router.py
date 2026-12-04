"""Router 2.1 - Quản lý hồ sơ và trạng thái sinh viên (Phòng CTSV)."""
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from server.controllers import ctsv_controller
from server.core.constants import RoleCode, StudyStatus
from server.core.deps import CurrentUser, require_roles
from server.database.db import get_db
from server.schemas.common import MessageResponse
from server.schemas.ctsv import (
    CohortCreate,
    CohortOut,
    CohortUpdate,
    MajorCreate,
    MajorOut,
    MajorUpdate,
    StudentAccountStatusUpdate,
    StudentClassCreate,
    StudentClassOut,
    StudentClassUpdate,
    StudentCreate,
    StudentImportReport,
    StudentListResponse,
    StudentOut,
    StudentStudyStatusUpdate,
    StudentUpdate,
)
from server.services import ctsv_service

router = APIRouter(prefix="/api/ctsv", tags=["Phòng CTSV - Hồ sơ & Trạng thái SV (2.1)"])

require_ctsv_write = require_roles(RoleCode.CTSV, RoleCode.ADMIN)
require_student_read = require_roles(RoleCode.CTSV, RoleCode.DAOTAO, RoleCode.KHAOTHI, RoleCode.ADMIN)


# ============================ Khóa / Ngành / Lớp ============================
@router.get("/cohorts", response_model=list[CohortOut], summary="Danh sách khóa đào tạo")
def list_cohorts(_: CurrentUser = Depends(require_student_read), db: Session = Depends(get_db)):
    return ctsv_controller.list_cohorts(db)


@router.post("/cohorts", response_model=CohortOut, status_code=201, summary="Thêm khóa đào tạo")
def create_cohort(
    data: CohortCreate,
    _: CurrentUser = Depends(require_ctsv_write),
    db: Session = Depends(get_db),
):
    return ctsv_controller.create_cohort(db, data)


@router.put("/cohorts/{cohort_id}", response_model=CohortOut, summary="Sửa khóa đào tạo")
def update_cohort(
    cohort_id: int,
    data: CohortUpdate,
    _: CurrentUser = Depends(require_ctsv_write),
    db: Session = Depends(get_db),
):
    return ctsv_controller.update_cohort(db, cohort_id, data)


@router.delete("/cohorts/{cohort_id}", response_model=MessageResponse, summary="Xóa khóa đào tạo")
def delete_cohort(
    cohort_id: int,
    _: CurrentUser = Depends(require_ctsv_write),
    db: Session = Depends(get_db),
):
    ctsv_controller.delete_cohort(db, cohort_id)
    return MessageResponse(message="Đã xóa khóa đào tạo")


@router.get("/majors", response_model=list[MajorOut], summary="Danh sách ngành đào tạo")
def list_majors(_: CurrentUser = Depends(require_student_read), db: Session = Depends(get_db)):
    return ctsv_controller.list_majors(db)


@router.post("/majors", response_model=MajorOut, status_code=201, summary="Thêm ngành đào tạo")
def create_major(
    data: MajorCreate,
    _: CurrentUser = Depends(require_ctsv_write),
    db: Session = Depends(get_db),
):
    return ctsv_controller.create_major(db, data)


@router.put("/majors/{major_id}", response_model=MajorOut, summary="Sửa ngành đào tạo")
def update_major(
    major_id: int,
    data: MajorUpdate,
    _: CurrentUser = Depends(require_ctsv_write),
    db: Session = Depends(get_db),
):
    return ctsv_controller.update_major(db, major_id, data)


@router.delete("/majors/{major_id}", response_model=MessageResponse, summary="Xóa ngành đào tạo")
def delete_major(
    major_id: int,
    _: CurrentUser = Depends(require_ctsv_write),
    db: Session = Depends(get_db),
):
    ctsv_controller.delete_major(db, major_id)
    return MessageResponse(message="Đã xóa ngành đào tạo")


@router.get("/classes", response_model=list[StudentClassOut], summary="Danh sách lớp sinh hoạt")
def list_classes(
    cohort_id: Optional[int] = None,
    major_id: Optional[int] = None,
    _: CurrentUser = Depends(require_student_read),
    db: Session = Depends(get_db),
):
    return ctsv_controller.list_classes(db, cohort_id, major_id)


@router.post("/classes", response_model=StudentClassOut, status_code=201, summary="Thêm lớp sinh hoạt")
def create_class(
    data: StudentClassCreate,
    _: CurrentUser = Depends(require_ctsv_write),
    db: Session = Depends(get_db),
):
    return ctsv_controller.create_class(db, data)


@router.put("/classes/{class_id}", response_model=StudentClassOut, summary="Sửa lớp sinh hoạt")
def update_class(
    class_id: int,
    data: StudentClassUpdate,
    _: CurrentUser = Depends(require_ctsv_write),
    db: Session = Depends(get_db),
):
    return ctsv_controller.update_class(db, class_id, data)


@router.delete("/classes/{class_id}", response_model=MessageResponse, summary="Xóa lớp sinh hoạt")
def delete_class(
    class_id: int,
    _: CurrentUser = Depends(require_ctsv_write),
    db: Session = Depends(get_db),
):
    ctsv_controller.delete_class(db, class_id)
    return MessageResponse(message="Đã xóa lớp sinh hoạt")


# ============================ Hồ sơ sinh viên ============================
@router.get("/students", response_model=StudentListResponse, summary="2.1.4 - Tìm kiếm và lọc sinh viên")
def list_students(
    keyword: Optional[str] = Query(None, max_length=100),
    cohort_id: Optional[int] = None,
    major_id: Optional[int] = None,
    class_id: Optional[int] = None,
    study_status: Optional[StudyStatus] = None,
    is_active: Optional[bool] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=500),
    _: CurrentUser = Depends(require_student_read),
    db: Session = Depends(get_db),
):
    return ctsv_controller.list_students(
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


@router.get("/students/excel-template", summary="2.1.2 - Tải biểu mẫu Excel nhập sinh viên")
def download_student_excel_template(_: CurrentUser = Depends(require_ctsv_write)):
    data, filename = ctsv_service.generate_student_excel_template()
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


@router.post("/students/import-excel", response_model=StudentImportReport, summary="2.1.2 - Nhập sinh viên từ Excel")
async def import_students_excel(
    update_existing: bool = Query(True),
    file: UploadFile = File(...),
    _: CurrentUser = Depends(require_ctsv_write),
    db: Session = Depends(get_db),
):
    content = await file.read()
    return ctsv_controller.import_students_excel(db, content, update_existing)


@router.get("/students/{student_profile_id}", response_model=StudentOut, summary="Chi tiết hồ sơ sinh viên")
def get_student(
    student_profile_id: int,
    _: CurrentUser = Depends(require_student_read),
    db: Session = Depends(get_db),
):
    return ctsv_controller.get_student(db, student_profile_id)


@router.post("/students", response_model=StudentOut, status_code=201, summary="2.1.1 - Thêm hồ sơ sinh viên")
def create_student(
    data: StudentCreate,
    _: CurrentUser = Depends(require_ctsv_write),
    db: Session = Depends(get_db),
):
    return ctsv_controller.create_student(db, data)


@router.put("/students/{student_profile_id}", response_model=StudentOut, summary="2.1.1 - Sửa hồ sơ sinh viên")
def update_student(
    student_profile_id: int,
    data: StudentUpdate,
    _: CurrentUser = Depends(require_ctsv_write),
    db: Session = Depends(get_db),
):
    return ctsv_controller.update_student(db, student_profile_id, data)


@router.patch(
    "/students/{student_profile_id}/study-status",
    response_model=StudentOut,
    summary="2.1.1 - Cập nhật trạng thái học tập",
)
def update_study_status(
    student_profile_id: int,
    data: StudentStudyStatusUpdate,
    _: CurrentUser = Depends(require_ctsv_write),
    db: Session = Depends(get_db),
):
    return ctsv_controller.update_study_status(db, student_profile_id, data.study_status, data.note)


@router.patch(
    "/students/{student_profile_id}/account-status",
    response_model=StudentOut,
    summary="2.1.1 - Khóa / mở khóa tài khoản sinh viên",
)
def set_account_status(
    student_profile_id: int,
    data: StudentAccountStatusUpdate,
    current: CurrentUser = Depends(require_ctsv_write),
    db: Session = Depends(get_db),
):
    return ctsv_controller.set_account_status(db, current, student_profile_id, data.is_active)
