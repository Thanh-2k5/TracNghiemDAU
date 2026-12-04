"""Các bảng CSDL cho phân hệ Tổ chức thi, Giám sát coi thi, Làm bài trực tuyến & Thống kê kết quả."""
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.database.db import Base
from server.models.user import User


class ExamSession(Base):
    """Ca thi / Phòng thi trực tuyến."""
    __tablename__ = "exam_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    exam_name: Mapped[str] = mapped_column(String(150), nullable=False)
    subject_code: Mapped[str] = mapped_column(String(30), nullable=False)
    subject_name: Mapped[str] = mapped_column(String(150), nullable=False)
    exam_date: Mapped[str] = mapped_column(String(20), nullable=False)        # YYYY-MM-DD
    start_time_str: Mapped[str] = mapped_column(String(10), nullable=False)   # HH:MM
    end_time_str: Mapped[str] = mapped_column(String(10), nullable=False)     # HH:MM
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=45)
    room_name: Mapped[str] = mapped_column(String(60), nullable=False)
    proctor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)

    # Trạng thái: WAITING | IN_PROGRESS | FINISHED
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="WAITING")
    exam_released: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    extra_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    proctor: Mapped[Optional[User]] = relationship(foreign_keys=[proctor_id], lazy="joined")
    questions: Mapped[list["ExamQuestion"]] = relationship(
        back_populates="exam_session", cascade="all, delete-orphan", order_by="ExamQuestion.order_index"
    )
    candidates: Mapped[list["ExamCandidate"]] = relationship(
        back_populates="exam_session", cascade="all, delete-orphan"
    )


class ExamPeriod(Base):
    """Đợt thi, ví dụ Giữa kỳ hoặc Cuối kỳ."""
    __tablename__ = "exam_periods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    exam_type: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="OPEN")
    start_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    end_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)


class ExamRoom(Base):
    """Phòng thi trực tuyến và sức chứa."""
    __tablename__ = "exam_rooms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    room_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    room_name: Mapped[str] = mapped_column(String(60), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    is_online: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")


class ExamPeriodSession(Base):
    """Liên kết ca thi với kỳ thi mà không làm mất dữ liệu ca hiện có."""
    __tablename__ = "exam_period_sessions"
    __table_args__ = (UniqueConstraint("exam_session_id", name="uq_period_session_exam"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    period_id: Mapped[int] = mapped_column(ForeignKey("exam_periods.id", ondelete="CASCADE"), nullable=False)
    exam_session_id: Mapped[int] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"), nullable=False)


class ExamRoomSession(Base):
    """Liên kết một phòng thi với ca thi được xếp lịch."""
    __tablename__ = "exam_room_sessions"
    __table_args__ = (UniqueConstraint("exam_session_id", name="uq_room_session_exam"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("exam_rooms.id", ondelete="CASCADE"), nullable=False)
    exam_session_id: Mapped[int] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"), nullable=False)


class QuestionBank(Base):
    """Nguồn câu hỏi dùng để sinh đề theo ma trận."""
    __tablename__ = "question_bank"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    subject_code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    question_type: Mapped[str] = mapped_column(String(30), nullable=False, default="SINGLE_CHOICE")
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False, default="TB")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    correct_answer_json: Mapped[str] = mapped_column(Text, nullable=False)
    points: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class ExamMatrixRule(Base):
    """Số câu theo dạng và mức độ trong ma trận đề của từng ca."""
    __tablename__ = "exam_matrix_rules"
    __table_args__ = (
        UniqueConstraint("exam_session_id", "question_type", "difficulty", name="uq_exam_matrix_rule"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_session_id: Mapped[int] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    question_type: Mapped[str] = mapped_column(String(30), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False)
    question_count: Mapped[int] = mapped_column(Integer, nullable=False)


class ExamEligibility(Base):
    """Danh sách sinh viên đủ điều kiện dự thi theo môn học."""
    __tablename__ = "exam_eligibility"
    __table_args__ = (
        UniqueConstraint("student_id", "subject_code", name="uq_exam_eligibility_student_subject"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subject_code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    is_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class ExamCandidatePaper(Base):
    """Mã đề riêng của một thí sinh."""
    __tablename__ = "exam_candidate_papers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("exam_candidates.id", ondelete="CASCADE"), unique=True, nullable=False)
    exam_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    questions: Mapped[list["ExamPaperQuestion"]] = relationship(
        back_populates="paper", cascade="all, delete-orphan", order_by="ExamPaperQuestion.order_index"
    )


class ExamPaperQuestion(Base):
    """Thứ tự câu hỏi và thứ tự đáp án đã xáo trộn cho từng mã đề."""
    __tablename__ = "exam_paper_questions"
    __table_args__ = (
        UniqueConstraint("paper_id", "order_index", name="uq_paper_question_order"),
        UniqueConstraint("paper_id", "question_id", name="uq_paper_question"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    paper_id: Mapped[int] = mapped_column(ForeignKey("exam_candidate_papers.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("exam_questions.id", ondelete="CASCADE"), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    options_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    paper: Mapped[ExamCandidatePaper] = relationship(back_populates="questions")
    question: Mapped["ExamQuestion"] = relationship(lazy="joined")


class ExamQuestion(Base):
    """Câu hỏi thuộc đề thi của ca thi (hỗ trợ 7 dạng câu hỏi)."""
    __tablename__ = "exam_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_session_id: Mapped[int] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # SINGLE_CHOICE | TRUE_FALSE | MULTIPLE_CHOICE | FILL_IN_BLANK | MATCHING | LIST | DRAG_DROP
    question_type: Mapped[str] = mapped_column(String(30), nullable=False, default="SINGLE_CHOICE")
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False, default="TB")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)       # JSON list/dict các phương án
    correct_answer_json: Mapped[str] = mapped_column(Text, nullable=False)         # JSON đáp án đúng
    points: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)

    exam_session: Mapped[ExamSession] = relationship(back_populates="questions")


class ExamCandidate(Base):
    """Thí sinh được xếp vào ca thi."""
    __tablename__ = "exam_candidates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_session_id: Mapped[int] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    # WAITING | IN_EXAM | DISCONNECTED | RECONNECT_REQUESTED | SUBMITTED | FORCE_SUBMITTED | VIOLATION_LOCKED
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="WAITING")
    attendance: Mapped[str] = mapped_column(String(20), nullable=False, default="PRESENT")  # PRESENT | ABSENT
    is_online: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    answered_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extra_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_heartbeat_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_score: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    exam_session: Mapped[ExamSession] = relationship(back_populates="candidates")
    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")
    answers: Mapped[list["StudentAnswer"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )


class StudentAnswer(Base):
    """Đáp án hiện tại của thí sinh cho từng câu hỏi (Auto-save & Khôi phục)."""
    __tablename__ = "student_answers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("exam_candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("exam_questions.id", ondelete="CASCADE"), nullable=False, index=True)
    selected_answer_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_flagged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_correct: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    earned_points: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)

    candidate: Mapped[ExamCandidate] = relationship(back_populates="answers")
    question: Mapped[ExamQuestion] = relationship(lazy="joined")


class AnswerHistory(Base):
    """Lịch sử chọn/thay đổi đáp án của thí sinh (Phòng Khảo thí tra cứu ở 5.6.1)."""
    __tablename__ = "answer_histories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("exam_candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("exam_questions.id", ondelete="CASCADE"), nullable=False)
    selected_answer_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_flagged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    action_type: Mapped[str] = mapped_column(String(20), nullable=False, default="AUTOSAVE")  # AUTOSAVE | FLAG | SUBMIT
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)


class ReconnectRequest(Base):
    """Yêu cầu xin kết nối lại của thí sinh bị rớt mạng (6.5.1)."""
    __tablename__ = "reconnect_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("exam_candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    exam_session_id: Mapped[int] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False, default="Mất kết nối mạng đột ngột")
    # PENDING | APPROVED | REJECTED
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    review_note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    reviewed_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")


class ExamViolation(Base):
    """Biên bản vi phạm quy chế thi (6.5.2)."""
    __tablename__ = "exam_violations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_session_id: Mapped[int] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    proctor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    violation_type: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    # WARNING | DEDUCT_25 | DEDUCT_50 | SUSPEND_EXAM
    action_taken: Mapped[str] = mapped_column(String(30), nullable=False, default="WARNING")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")
    proctor: Mapped[User] = relationship(foreign_keys=[proctor_id], lazy="joined")


class ExamNotification(Base):
    """Thông báo nhắc nhở từ Cán bộ coi thi đến phòng thi (6.3.2)."""
    __tablename__ = "exam_notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_session_id: Mapped[int] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False, default="Thông báo từ Cán bộ coi thi")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
