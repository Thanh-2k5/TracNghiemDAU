"""Các bảng CSDL cho Phòng Đào tạo (3.2 - 3.4): Đăng ký tín chỉ, Kỳ thi & Danh sách dự thi."""
from datetime import datetime
from typing import Optional
import uuid

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym

from server.core.constants import EligibilityItemStatus, EligibilityListStatus, ExamPeriodType
from server.database.db import Base
from server.models.exam import ExamSession
from server.models.user import User


class CourseEnrollment(Base):
    """Dữ liệu đăng ký tín chỉ, điểm quá trình & học phí phục vụ kiểm tra điều kiện dự thi (3.2.1)."""
    __tablename__ = "course_enrollments"
    __table_args__ = (
        UniqueConstraint("student_id", "semester", "subject_code", name="uq_enrollment_student_sem_sub"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    semester: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    subject_code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    subject_name: Mapped[str] = mapped_column(String(150), nullable=False)
    credits: Mapped[int] = mapped_column(Integer, nullable=False, default=3)

    is_registered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    process_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tuition_paid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    is_eligible: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    ineligible_reasons: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    eligibility_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")


class ExamPeriod(Base):
    """Đợt thi / Kỳ thi (Giữa kỳ / Cuối kỳ) dùng chung cho Phòng Đào tạo (3.3) & Phòng Khảo thí (5.4)."""
    __tablename__ = "exam_periods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    period_code: Mapped[str] = mapped_column(
        String(40),
        unique=True,
        nullable=False,
        index=True,
        default=lambda: f"KT-{uuid.uuid4().hex[:8].upper()}",
    )
    period_name: Mapped[str] = mapped_column(String(150), nullable=False)
    name = synonym("period_name")
    semester: Mapped[str] = mapped_column(String(30), nullable=False, default="HK1-2026-2027")
    exam_type: Mapped[str] = mapped_column(String(30), nullable=False, default=ExamPeriodType.GIUA_KY.value)
    start_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    end_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="OPEN")  # OPEN | CLOSED
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)


class ExamEligibilityList(Base):
    """Danh sách dự thi chính thức theo Kỳ thi và Môn học (3.3.1 & 3.4.1)."""
    __tablename__ = "exam_eligibility_lists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    list_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    exam_period_id: Mapped[int] = mapped_column(
        ForeignKey("exam_periods.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    subject_name: Mapped[str] = mapped_column(String(150), nullable=False)
    exam_session_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("exam_sessions.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # DRAFT | CONFIRMED | LOCKED
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=EligibilityListStatus.DRAFT.value, index=True
    )
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    confirmed_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    locked_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    locked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    exam_period: Mapped[ExamPeriod] = relationship(foreign_keys=[exam_period_id], lazy="joined")
    exam_session: Mapped[Optional[ExamSession]] = relationship(foreign_keys=[exam_session_id], lazy="joined")
    items: Mapped[list["ExamEligibilityItem"]] = relationship(
        back_populates="eligibility_list", cascade="all, delete-orphan", order_by="ExamEligibilityItem.id"
    )


class ExamEligibilityItem(Base):
    """Sinh viên trong danh sách dự thi (3.3.1)."""
    __tablename__ = "exam_eligibility_items"
    __table_args__ = (
        UniqueConstraint("eligibility_list_id", "student_id", name="uq_eligibility_list_student"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    eligibility_list_id: Mapped[int] = mapped_column(
        ForeignKey("exam_eligibility_lists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exam_session_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("exam_sessions.id", ondelete="SET NULL"), nullable=True
    )
    enrollment_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("course_enrollments.id", ondelete="SET NULL"), nullable=True
    )
    eligibility_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=EligibilityItemStatus.ELIGIBLE.value
    )
    study_status_snapshot: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    process_score_snapshot: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tuition_paid_snapshot: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    is_registered_snapshot: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    added_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    eligibility_list: Mapped[ExamEligibilityList] = relationship(back_populates="items")
    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")
    exam_session: Mapped[Optional[ExamSession]] = relationship(foreign_keys=[exam_session_id], lazy="joined")
