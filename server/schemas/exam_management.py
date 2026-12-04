"""Đầu vào API quản lý kỳ thi, ca thi, phòng thi và sinh đề."""
from typing import Any, Optional

from pydantic import BaseModel, Field


class ExamPeriodCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    exam_type: str = Field(..., pattern=r"^(MIDTERM|FINAL|OTHER)$")
    start_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    end_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class ExamPeriodUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    exam_type: Optional[str] = Field(default=None, pattern=r"^(MIDTERM|FINAL|OTHER)$")
    status: Optional[str] = Field(default=None, pattern=r"^(OPEN|CLOSED)$")
    start_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    end_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class ExamRoomCreate(BaseModel):
    room_code: str = Field(..., min_length=2, max_length=40)
    room_name: str = Field(..., min_length=2, max_length=60)
    capacity: int = Field(..., ge=1, le=1000)
    is_online: bool = True


class ExamRoomUpdate(BaseModel):
    room_code: Optional[str] = Field(default=None, min_length=2, max_length=40)
    room_name: Optional[str] = Field(default=None, min_length=2, max_length=60)
    capacity: Optional[int] = Field(default=None, ge=1, le=1000)
    is_online: Optional[bool] = None
    status: Optional[str] = Field(default=None, pattern=r"^(ACTIVE|CANCELLED)$")


class ExamSessionCreate(BaseModel):
    exam_code: str = Field(..., min_length=2, max_length=40)
    exam_name: str = Field(..., min_length=2, max_length=150)
    subject_code: str = Field(..., min_length=1, max_length=30)
    subject_name: str = Field(..., min_length=1, max_length=150)
    exam_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    start_time_str: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    end_time_str: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    duration_minutes: int = Field(default=45, ge=1, le=300)
    period_id: int = Field(..., ge=1)
    room_id: int = Field(..., ge=1)
    proctor_id: Optional[int] = Field(default=None, ge=1)


class ExamSessionUpdate(BaseModel):
    exam_code: Optional[str] = Field(default=None, min_length=2, max_length=40)
    exam_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    subject_code: Optional[str] = Field(default=None, min_length=1, max_length=30)
    subject_name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    exam_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    start_time_str: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    end_time_str: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    duration_minutes: Optional[int] = Field(default=None, ge=1, le=300)
    period_id: Optional[int] = Field(default=None, ge=1)
    room_id: Optional[int] = Field(default=None, ge=1)
    proctor_id: Optional[int] = Field(default=None, ge=1)


class AssignCandidatesRequest(BaseModel):
    student_ids: list[int] = Field(..., max_length=1000)


class ExamEligibilityRequest(BaseModel):
    subject_code: str = Field(..., min_length=1, max_length=30)
    student_ids: list[int] = Field(..., max_length=1000)


class AttendanceRequest(BaseModel):
    attendance: str = Field(..., pattern=r"^(PRESENT|ABSENT)$")


class QuestionBankCreate(BaseModel):
    subject_code: str = Field(..., min_length=1, max_length=30)
    question_type: str = Field(default="SINGLE_CHOICE", min_length=2, max_length=30)
    difficulty: str = Field(..., min_length=1, max_length=20)
    content: str = Field(..., min_length=3)
    options: Any = None
    correct_answer: Any
    points: float = Field(default=1.0, gt=0, le=100)


class ExamMatrixRuleInput(BaseModel):
    question_type: str = Field(..., min_length=2, max_length=30)
    difficulty: str = Field(..., min_length=1, max_length=20)
    question_count: int = Field(..., ge=0, le=500)


class ExamMatrixRequest(BaseModel):
    rules: list[ExamMatrixRuleInput] = Field(..., max_length=100)
