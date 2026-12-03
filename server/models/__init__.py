"""Import toàn bộ model để SQLAlchemy đăng ký metadata (create_all / quan hệ)."""
from server.models.role import Role
from server.models.user import User
from server.models.user_session import UserSession
from server.models.system_config import SystemConfig
from server.models.exam import (
    AnswerHistory,
    ExamCandidate,
    ExamNotification,
    ExamQuestion,
    ExamSession,
    ExamViolation,
    ReconnectRequest,
    StudentAnswer,
)

__all__ = [
    "Role",
    "User",
    "UserSession",
    "SystemConfig",
    "ExamSession",
    "ExamQuestion",
    "ExamCandidate",
    "StudentAnswer",
    "AnswerHistory",
    "ReconnectRequest",
    "ExamViolation",
    "ExamNotification",
]

