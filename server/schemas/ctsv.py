"""Schema cho phân hệ Phòng CTSV (2.1): Khóa, Ngành, Lớp, Hồ sơ & Nhập Excel sinh viên."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from server.core.constants import StudyStatus
from server.schemas.validators import FullName, OptEmail, OptPassword, OptPhone, Username


# ============================ Khóa / Ngành / Lớp ============================
class CohortCreate(BaseModel):
    code: str = Field(min_length=2, max_length=20)
    name: str = Field(min_length=2, max_length=100)
    start_year: int = Field(ge=2000, le=2100)
    end_year: int = Field(ge=2000, le=2100)
    is_active: bool = True


class CohortUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    start_year: int = Field(ge=2000, le=2100)
    end_year: int = Field(ge=2000, le=2100)
    is_active: bool = True


class CohortOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    start_year: int
    end_year: int
    is_active: bool
    created_at: Optional[datetime] = None


class MajorCreate(BaseModel):
    code: str = Field(min_length=2, max_length=20)
    name: str = Field(min_length=2, max_length=120)
    faculty_name: Optional[str] = Field(default=None, max_length=120)
    is_active: bool = True


class MajorUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    faculty_name: Optional[str] = Field(default=None, max_length=120)
    is_active: bool = True


class MajorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    faculty_name: Optional[str] = None
    is_active: bool
    created_at: Optional[datetime] = None


class StudentClassCreate(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=2, max_length=120)
    cohort_id: int
    major_id: int
    advisor_name: Optional[str] = Field(default=None, max_length=100)
    is_active: bool = True


class StudentClassUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    cohort_id: int
    major_id: int
    advisor_name: Optional[str] = Field(default=None, max_length=100)
    is_active: bool = True


class StudentClassOut(BaseModel):
    id: int
    code: str
    name: str
    cohort_id: int
    cohort_code: str = ""
    cohort_name: str = ""
    major_id: int
    major_code: str = ""
    major_name: str = ""
    advisor_name: Optional[str] = None
    is_active: bool
    student_count: int = 0
    created_at: Optional[datetime] = None


# ============================ Hồ sơ sinh viên ============================
class StudentCreate(BaseModel):
    student_code: Username
    full_name: FullName
    password: OptPassword = None
    email: OptEmail = None
    phone: OptPhone = None
    class_id: Optional[int] = None
    date_of_birth: Optional[str] = Field(default=None, max_length=20)
    gender: Optional[str] = Field(default=None, max_length=10)
    study_status: StudyStatus = StudyStatus.DANG_HOC
    is_active: bool = True
    note: Optional[str] = Field(default=None, max_length=500)


class StudentUpdate(BaseModel):
    full_name: FullName
    email: OptEmail = None
    phone: OptPhone = None
    class_id: Optional[int] = None
    date_of_birth: Optional[str] = Field(default=None, max_length=20)
    gender: Optional[str] = Field(default=None, max_length=10)
    study_status: StudyStatus = StudyStatus.DANG_HOC
    note: Optional[str] = Field(default=None, max_length=500)


class StudentStudyStatusUpdate(BaseModel):
    study_status: StudyStatus
    note: Optional[str] = Field(default=None, max_length=500)


class StudentAccountStatusUpdate(BaseModel):
    is_active: bool


class StudentOut(BaseModel):
    id: int
    user_id: int
    student_code: str
    full_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    is_active: bool
    must_change_password: bool = False
    class_id: Optional[int] = None
    class_code: str = ""
    class_name: str = ""
    cohort_id: Optional[int] = None
    cohort_code: str = ""
    cohort_name: str = ""
    major_id: Optional[int] = None
    major_code: str = ""
    major_name: str = ""
    date_of_birth: Optional[str] = None
    gender: Optional[str] = None
    study_status: str
    study_status_label: str
    note: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class StudentListResponse(BaseModel):
    items: list[StudentOut]
    total: int
    page: int
    page_size: int


class StudentImportError(BaseModel):
    row: int
    student_code: str = ""
    message: str


class StudentImportReport(BaseModel):
    total_rows: int
    created_count: int
    updated_count: int
    skipped_count: int
    errors: list[StudentImportError] = Field(default_factory=list)
