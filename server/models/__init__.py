"""Import toàn bộ model của cả 7 phân hệ để SQLAlchemy đăng ký metadata (create_all / quan hệ)."""
from server.models.academic import (
    CourseEnrollment,
    ExamEligibilityItem,
    ExamEligibilityList,
    ExamPeriod,
)
from server.models.exam import (
    AnswerHistory,
    ExamCandidate,
    ExamCandidatePaper,
    ExamEligibility,
    ExamMatrixRule,
    ExamNotification,
    ExamPaperQuestion,
    ExamPeriodSession,
    ExamQuestion,
    ExamRoom,
    ExamRoomSession,
    ExamSession,
    ExamViolation,
    QuestionBank,
    ReconnectRequest,
    StudentAnswer,
)
from server.models.knowledge_chapter import KnowledgeChapter
from server.models.question import Question
from server.models.question_matrix import QuestionMatrix
from server.models.role import Role
from server.models.student import Cohort, Major, StudentClass, StudentProfile
from server.models.subject import Subject
from server.models.system_config import SystemConfig
from server.models.user import User
from server.models.user_session import UserSession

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
    "Subject",
    "KnowledgeChapter",
    "Question",
    "QuestionMatrix",
    "ExamSession",
    "ExamRoom",
    "ExamPeriodSession",
    "ExamRoomSession",
    "QuestionBank",
    "ExamMatrixRule",
    "ExamEligibility",
    "ExamQuestion",
    "ExamCandidate",
    "ExamCandidatePaper",
    "ExamPaperQuestion",
    "StudentAnswer",
    "AnswerHistory",
    "ReconnectRequest",
    "ExamViolation",
    "ExamNotification",
]
