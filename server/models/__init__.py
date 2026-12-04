"""Import toàn bộ model để SQLAlchemy đăng ký metadata (create_all / quan hệ)."""
from server.models.academic import (
    CourseEnrollment,
    ExamEligibilityItem,
    ExamEligibilityList,
    ExamPeriod,
)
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
from server.models.role import Role
from server.models.student import Cohort, Major, StudentClass, StudentProfile
from server.models.system_config import SystemConfig
from server.models.user import User
from server.models.user_session import UserSession
from server.models.subject import Subject
from server.models.knowledge_chapter import KnowledgeChapter
from server.models.question import Question
from server.models.question_matrix import QuestionMatrix

__all__ = [
    "Role",
    "User",
    "UserSession",
    "SystemConfig",
    "Cohort",
    "Major",
    "StudentClass",
    "StudentProfile",
    "CourseEnrollment",
    "ExamPeriod",
    "ExamEligibilityList",
    "ExamEligibilityItem",
    "ExamSession",
    "ExamQuestion",
    "ExamCandidate",
    "StudentAnswer",
    "AnswerHistory",
    "ReconnectRequest",
    "ExamViolation",
    "ExamNotification",
    "Subject",
    "KnowledgeChapter",
    "Question",
    "QuestionMatrix",
]
