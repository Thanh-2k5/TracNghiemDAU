"""Hằng số dùng chung toàn hệ thống: mã vai trò (7 nhóm tác nhân), khóa cấu hình."""
from enum import Enum


class RoleCode(str, Enum):
    ADMIN = "ADMIN"
    CTSV = "CTSV"
    DAOTAO = "DAOTAO"
    KHOA = "KHOA"
    KHAOTHI = "KHAOTHI"
    COITHI = "COITHI"
    SINHVIEN = "SINHVIEN"


ROLE_DEFINITIONS = [
    (RoleCode.ADMIN, "Quản trị hệ thống", "Quản lý tài khoản, phân quyền, mạng và dữ liệu hệ thống"),
    (RoleCode.CTSV, "Phòng Công tác Sinh viên", "Quản lý hồ sơ và trạng thái học tập sinh viên"),
    (RoleCode.DAOTAO, "Phòng Đào tạo", "Xét điều kiện và lập danh sách dự thi"),
    (RoleCode.KHOA, "Khoa", "Quản lý học phần, chương kiến thức và ngân hàng câu hỏi"),
    (RoleCode.KHAOTHI, "Phòng Khảo thí", "Tổ chức kỳ thi, ca thi, phòng thi, sinh đề và kết quả"),
    (RoleCode.COITHI, "Cán bộ coi thi", "Điều khiển và giám sát phòng thi thời gian thực"),
    (RoleCode.SINHVIEN, "Sinh viên", "Tham gia thi trắc nghiệm trực tuyến"),
]

ROLE_NAMES = {code.value: name for code, name, _ in ROLE_DEFINITIONS}


class ConfigKey(str, Enum):
    """Khóa lưu trong bảng system_configs."""
    SOCKET_HOST = "network.socket_host"
    SOCKET_PORT = "network.socket_port"
    API_HOST = "network.api_host"
    API_PORT = "network.api_port"


class StudyStatus(str, Enum):
    """Trạng thái học tập của sinh viên (Phòng CTSV - 2.1.1)."""
    DANG_HOC = "DANG_HOC"
    BAO_LUU = "BAO_LUU"
    DINH_CHI_THI = "DINH_CHI_THI"


STUDY_STATUS_LABELS = {
    StudyStatus.DANG_HOC.value: "Đang học",
    StudyStatus.BAO_LUU.value: "Bảo lưu",
    StudyStatus.DINH_CHI_THI.value: "Đình chỉ thi",
}


class ExamPeriodType(str, Enum):
    """Loại đợt thi (Phòng Đào tạo - 3.3)."""
    GIUA_KY = "GIUA_KY"
    CUOI_KY = "CUOI_KY"


class EligibilityListStatus(str, Enum):
    """Trạng thái danh sách dự thi chính thức (Phòng Đào tạo - 3.3.1)."""
    DRAFT = "DRAFT"
    CONFIRMED = "CONFIRMED"
    LOCKED = "LOCKED"


class EligibilityItemStatus(str, Enum):
    """Trạng thái tư cách dự thi của thí sinh trong danh sách (3.3.1)."""
    ELIGIBLE = "ELIGIBLE"
    INELIGIBLE = "INELIGIBLE"
    SPECIAL_APPROVED = "SPECIAL_APPROVED"


DEFAULT_MIN_PROCESS_SCORE = 4.0


