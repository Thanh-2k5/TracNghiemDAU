"""Pydantic schemas cho Coi thi (6.3-6.5), Sinh viên (7.1-7.5) & Khảo thí (5.6)."""
from typing import Any, Optional
from pydantic import BaseModel, Field


class ProctorControlRequest(BaseModel):
    action: str = Field(..., description="START_EXAM | RELEASE_EXAM | ADD_TIME | FORCE_SUBMIT")
    extra_minutes: int = Field(default=0, ge=0, le=180)
    student_id: Optional[int] = Field(default=None, description="Nếu null thì áp dụng toàn phòng")


class BroadcastNoticeRequest(BaseModel):
    title: str = Field(default="Thông báo từ Cán bộ coi thi", min_length=1, max_length=120)
    message: str = Field(..., min_length=1, max_length=1000)


class ReviewReconnectRequest(BaseModel):
    approve: bool
    note: Optional[str] = Field(default=None, max_length=255)


class CreateViolationRequest(BaseModel):
    student_id: int
    violation_type: str = Field(..., min_length=2, max_length=100)
    description: str = Field(..., min_length=3, max_length=2000)
    action_taken: str = Field(default="WARNING", description="WARNING | DEDUCT_25 | DEDUCT_50 | SUSPEND_EXAM")


class AutoSaveAnswerRequest(BaseModel):
    question_id: int
    selected_answer: Any = None
    is_flagged: bool = False
    action_type: str = Field(default="AUTOSAVE", description="AUTOSAVE | FLAG")


class RequestReconnectBody(BaseModel):
    reason: str = Field(default="Mất kết nối mạng đột ngột", min_length=2, max_length=255)
