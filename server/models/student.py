"""Các bảng CSDL cho Phòng CTSV (2.1): Khóa, Ngành, Lớp và Hồ sơ sinh viên."""
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.core.constants import StudyStatus
from server.database.db import Base
from server.models.user import User


class Cohort(Base):
    """Khóa đào tạo (VD: K22, K23, K24)."""
    __tablename__ = "cohorts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    start_year: Mapped[int] = mapped_column(Integer, nullable=False, default=2022)
    end_year: Mapped[int] = mapped_column(Integer, nullable=False, default=2026)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)


class Major(Base):
    """Ngành đào tạo (VD: CNTT, KTPM, KT, QTKD)."""
    __tablename__ = "majors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    faculty_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)


class StudentClass(Base):
    """Lớp sinh hoạt (VD: 22CT1, 22CT2, 23KT1)."""
    __tablename__ = "student_classes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    cohort_id: Mapped[int] = mapped_column(ForeignKey("cohorts.id"), nullable=False, index=True)
    major_id: Mapped[int] = mapped_column(ForeignKey("majors.id"), nullable=False, index=True)
    advisor_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    cohort: Mapped[Cohort] = relationship(lazy="joined")
    major: Mapped[Major] = relationship(lazy="joined")


class StudentProfile(Base):
    """Hồ sơ & trạng thái học tập sinh viên (gắn 1-1 với tài khoản User vai trò SINHVIEN)."""
    __tablename__ = "student_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    student_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    class_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("student_classes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    date_of_birth: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # YYYY-MM-DD
    gender: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)          # Nam | Nữ | Khác
    study_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=StudyStatus.DANG_HOC.value, index=True
    )
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    user: Mapped[User] = relationship(foreign_keys=[user_id], lazy="joined")
    student_class: Mapped[Optional[StudentClass]] = relationship(foreign_keys=[class_id], lazy="joined")
