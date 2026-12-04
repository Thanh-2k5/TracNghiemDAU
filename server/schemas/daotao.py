"""Schema cho phân hệ Phòng Đào tạo (3.1 - 3.4): Điều kiện thi, Kỳ thi & Danh sách dự thi."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from server.core.constants import DEFAULT_MIN_PROCESS_SCORE, EligibilityItemStatus, ExamPeriodType


# ==================== 3.2 Đăng ký tín chỉ & Kiểm tra điều kiện ====================
class EnrollmentUpsert(BaseModel):
    student_id: int
    semester: str = Field(min_length=2, max_length=30)
    subject_code: str = Field(min_length=2, max_length=30)
    subject_name: str = Field(min_length=2, max_length=150)
    credits: int = Field(default=3, ge=1, le=12)
    is_registered: bool = True
    process_score: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    tuition_paid: bool = True


class EnrollmentUpdate(BaseModel):
    is_registered: bool
    process_score: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    tuition_paid: bool


class EligibilityCheckRequest(BaseModel):
    semester: Optional[str] = None
    subject_code: Optional[str] = None
    min_process_score: float = Field(default=DEFAULT_MIN_PROCESS_SCORE, ge=0.0, le=10.0)
    student_ids: Optional[list[int]] = None


class EnrollmentOut(BaseModel):
    id: int
    student_id: int
    student_code: str
    full_name: str
    class_code: str = ""
    major_code: str = ""
    study_status: str
    study_status_label: str
    account_active: bool
    semester: str
    subject_code: str
    subject_name: str
    credits: int
    is_registered: bool
    process_score: Optional[float] = None
    tuition_paid: bool
    is_eligible: Optional[bool] = None
    ineligible_reasons: Optional[str] = None
    eligibility_checked_at: Optional[datetime] = None


class EligibilityCheckSummary(BaseModel):
    checked_count: int
    eligible_count: int
    ineligible_count: int
    min_process_score: float
    items: list[EnrollmentOut]


# ==================== 3.3 Kỳ thi & Danh sách dự thi ====================
class ExamPeriodCreate(BaseModel):
    period_code: str = Field(min_length=2, max_length=40)
    period_name: str = Field(min_length=2, max_length=150)
    semester: str = Field(min_length=2, max_length=30)
    exam_type: ExamPeriodType = ExamPeriodType.GIUA_KY
    start_date: Optional[str] = Field(default=None, max_length=20)
    end_date: Optional[str] = Field(default=None, max_length=20)
    status: str = Field(default="OPEN", max_length=20)
    description: Optional[str] = None


class ExamPeriodUpdate(BaseModel):
    period_name: str = Field(min_length=2, max_length=150)
    semester: str = Field(min_length=2, max_length=30)
    exam_type: ExamPeriodType = ExamPeriodType.GIUA_KY
    start_date: Optional[str] = Field(default=None, max_length=20)
    end_date: Optional[str] = Field(default=None, max_length=20)
    status: str = Field(default="OPEN", max_length=20)
    description: Optional[str] = None


class ExamPeriodOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    period_code: str
    period_name: str
    semester: str
    exam_type: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    status: str
    description: Optional[str] = None
    created_at: Optional[datetime] = None


class EligibilityListCreate(BaseModel):
    list_code: str = Field(min_length=2, max_length=50)
    title: str = Field(min_length=2, max_length=180)
    exam_period_id: int
    subject_code: str = Field(min_length=2, max_length=30)
    subject_name: str = Field(min_length=2, max_length=150)
    exam_session_id: Optional[int] = None
    note: Optional[str] = None


class EligibilityListUpdate(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    exam_period_id: int
    subject_code: str = Field(min_length=2, max_length=30)
    subject_name: str = Field(min_length=2, max_length=150)
    exam_session_id: Optional[int] = None
    note: Optional[str] = None


class EligibilityListAddStudents(BaseModel):
    student_ids: list[int] = Field(min_length=1)
    exam_session_id: Optional[int] = None
    note: Optional[str] = Field(default=None, max_length=255)


class EligibilityItemUpdate(BaseModel):
    eligibility_status: EligibilityItemStatus
    exam_session_id: Optional[int] = None
    note: Optional[str] = Field(default=None, max_length=255)


class EligibilityItemOut(BaseModel):
    id: int
    eligibility_list_id: int
    student_id: int
    student_code: str
    full_name: str
    date_of_birth: Optional[str] = None
    gender: Optional[str] = None
    class_code: str = ""
    major_code: str = ""
    major_name: str = ""
    cohort_code: str = ""
    exam_session_id: Optional[int] = None
    exam_session_code: Optional[str] = None
    enrollment_id: Optional[int] = None
    eligibility_status: str
    study_status_snapshot: Optional[str] = None
    process_score_snapshot: Optional[float] = None
    tuition_paid_snapshot: Optional[bool] = None
    is_registered_snapshot: Optional[bool] = None
    note: Optional[str] = None
    created_at: Optional[datetime] = None


class EligibilityListOut(BaseModel):
    id: int
    list_code: str
    title: str
    exam_period_id: int
    period_code: str = ""
    period_name: str = ""
    semester: str = ""
    subject_code: str
    subject_name: str
    exam_session_id: Optional[int] = None
    exam_session_code: Optional[str] = None
    status: str
    note: Optional[str] = None
    total_items: int = 0
    eligible_items: int = 0
    confirmed_at: Optional[datetime] = None
    locked_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class EligibilityListDetailOut(EligibilityListOut):
    items: list[EligibilityItemOut] = Field(default_factory=list)
