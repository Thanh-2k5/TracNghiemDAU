"""Khởi tạo CSDL MySQL, tạo bảng ORM và nạp dữ liệu mặc định cho toàn bộ 7 phân hệ."""
import logging

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from server.core.config import settings
from server.core.constants import ROLE_DEFINITIONS, ConfigKey, RoleCode
from server.core.security import hash_password
from server.database.db import Base, engine, session_scope
from server.models import (
    ExamPeriod,
    ExamPeriodSession,
    ExamRoom,
    ExamRoomSession,
    ExamSession,
    KnowledgeChapter,
    Question,
    Role,
    Subject,
    SystemConfig,
    User,
)

logger = logging.getLogger("database")

SEED_ACCOUNTS = [
    ("admin", "Admin@123", "Nguyễn Văn Thạnh (Admin)", "admin@dau.edu.vn", "0905111222", RoleCode.ADMIN),
    ("ctsv01", "Dau@123456", "Chuyên viên Phòng CTSV", "ctsv@dau.edu.vn", "0905111223", RoleCode.CTSV),
    ("daotao01", "Dau@123456", "Chuyên viên Phòng Đào tạo", "daotao@dau.edu.vn", "0905111224", RoleCode.DAOTAO),
    ("khoa_cntt", "Dau@123456", "Giảng viên Khoa CNTT", "khoacntt@dau.edu.vn", "0905111225", RoleCode.KHOA),
    ("khaothi01", "Dau@123456", "Chuyên viên Phòng Khảo thí", "khaothi@dau.edu.vn", "0905111226", RoleCode.KHAOTHI),
    ("coithi01", "Dau@123456", "Cán bộ Coi thi 01", "coithi01@dau.edu.vn", "0905111227", RoleCode.COITHI),
    ("sv221001", "Dau@123456", "Trần Minh Khoa (SV)", "sv221001@dau.edu.vn", "0905111228", RoleCode.SINHVIEN),
]


def ensure_mysql_database() -> None:
    """Tự động tạo database trên MySQL Server nếu chưa tồn tại."""
    if not settings.DATABASE_URL.startswith("mysql"):
        return
    server_engine = create_engine(settings.SERVER_DATABASE_URL, isolation_level="AUTOCOMMIT")
    try:
        with server_engine.connect() as conn:
            conn.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{settings.DB_NAME}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
    finally:
        server_engine.dispose()


def _seed_faculty_and_exam_rooms(db: Session) -> None:
    """Khởi tạo dữ liệu mẫu cho Khoa (Môn học, Chương, Câu hỏi) và Phòng thi trực tuyến (Khảo thí)."""
    khoa_user = db.scalar(select(User).where(User.username == "khoa_cntt"))
    creator_id = khoa_user.id if khoa_user else None

    if db.scalar(select(Subject.id).limit(1)) is None:
        sub_net = Subject(
            code="IT401",
            name="Lập trình Mạng",
            credits=3,
            exam_duration_minutes=45,
            description="Học phần Lập trình mạng TCP/IP & Socket trong Python",
            is_active=True,
        )
        sub_db = Subject(
            code="IT205",
            name="Hệ quản trị Cơ sở dữ liệu",
            credits=3,
            exam_duration_minutes=45,
            description="Học phần Thiết kế CSDL quan hệ, SQL & Giao dịch ACID",
            is_active=True,
        )
        db.add_all([sub_net, sub_db])
        db.flush()

        ch1 = KnowledgeChapter(subject_id=sub_net.id, name="Chương 1: Tổng quan mô hình TCP/IP", sort_order=1)
        ch2 = KnowledgeChapter(subject_id=sub_net.id, name="Chương 2: Lập trình Socket TCP & UDP", sort_order=2)
        ch3 = KnowledgeChapter(subject_id=sub_db.id, name="Chương 1: Ngôn ngữ truy vấn SQL", sort_order=1)
        ch4 = KnowledgeChapter(subject_id=sub_db.id, name="Chương 2: Quản lý giao dịch (Transaction)", sort_order=2)
        db.add_all([ch1, ch2, ch3, ch4])
        db.flush()

        sample_questions = [
            Question(
                subject_id=sub_net.id,
                chapter_id=ch1.id,
                question_type="Single Choice",
                difficulty="Dễ",
                content="Giao thức nào ở tầng Giao vận đảm bảo truyền dữ liệu tin cậy theo thứ tự?",
                options=["UDP", "TCP", "ICMP", "ARP"],
                answer="TCP",
                explanation="TCP thiết lập kết nối và đảm bảo thứ tự gói tin.",
                is_active=True,
                created_by=creator_id,
            ),
            Question(
                subject_id=sub_net.id,
                chapter_id=ch1.id,
                question_type="True/False",
                difficulty="Dễ",
                content="Địa chỉ IPv4 có độ dài 32 bit.",
                options=["Đúng", "Sai"],
                answer="Đúng",
                is_active=True,
                created_by=creator_id,
            ),
            Question(
                subject_id=sub_net.id,
                chapter_id=ch2.id,
                question_type="Multiple Choice",
                difficulty="TB",
                content="Những giao thức nào hoạt động ở tầng Ứng dụng?",
                options=["HTTP", "DNS", "IP", "SMTP"],
                answer=["HTTP", "DNS", "SMTP"],
                is_active=True,
                created_by=creator_id,
            ),
            Question(
                subject_id=sub_db.id,
                chapter_id=ch3.id,
                question_type="Single Choice",
                difficulty="Dễ",
                content="Câu lệnh SQL nào dùng để truy vấn dữ liệu từ bảng?",
                options=["INSERT", "UPDATE", "SELECT", "DELETE"],
                answer="SELECT",
                is_active=True,
                created_by=creator_id,
            ),
        ]
        db.add_all(sample_questions)
        db.flush()

    if db.scalar(select(ExamRoom.id).limit(1)) is None:
        rooms = [
            ExamRoom(room_code="PM-A101", room_name="PM-A101", capacity=40, is_online=True, status="ACTIVE"),
            ExamRoom(room_code="PM-A102", room_name="PM-A102", capacity=40, is_online=True, status="ACTIVE"),
            ExamRoom(room_code="PM-B203", room_name="PM-B203", capacity=35, is_online=True, status="ACTIVE"),
        ]
        db.add_all(rooms)
        db.flush()
        room_by_name = {r.room_name: r for r in rooms}
        first_period = db.scalar(select(ExamPeriod).order_by(ExamPeriod.id))
        for sess in db.scalars(select(ExamSession)).all():
            rm = room_by_name.get(sess.room_name)
            if rm and db.scalar(select(ExamRoomSession.id).where(ExamRoomSession.exam_session_id == sess.id)) is None:
                db.add(ExamRoomSession(room_id=rm.id, exam_session_id=sess.id))
            if first_period and db.scalar(
                select(ExamPeriodSession.id).where(ExamPeriodSession.exam_session_id == sess.id)
            ) is None:
                db.add(ExamPeriodSession(period_id=first_period.id, exam_session_id=sess.id))


def seed_defaults() -> None:
    """Nạp 7 vai trò, cấu hình mạng mặc định và dữ liệu mẫu cho cả 7 phân hệ."""
    with session_scope() as db:
        role_map: dict[str, Role] = {r.code: r for r in db.scalars(select(Role))}
        for code, name, desc in ROLE_DEFINITIONS:
            if code.value not in role_map:
                role = Role(code=code.value, name=name, description=desc)
                db.add(role)
                db.flush()
                role_map[code.value] = role

        default_configs = {
            ConfigKey.SOCKET_HOST.value: settings.SOCKET_HOST,
            ConfigKey.SOCKET_PORT.value: str(settings.SOCKET_PORT),
            ConfigKey.API_HOST.value: settings.API_HOST,
            ConfigKey.API_PORT.value: str(settings.API_PORT),
        }
        for key, val in default_configs.items():
            if db.get(SystemConfig, key) is None:
                db.add(SystemConfig(key=key, value=val))

        existing_users = db.scalar(select(User.id).limit(1))
        if existing_users is None:
            for username, raw_pwd, full_name, email, phone, role_code in SEED_ACCOUNTS:
                db.add(
                    User(
                        username=username,
                        password_hash=hash_password(raw_pwd),
                        full_name=full_name,
                        email=email,
                        phone=phone,
                        role_id=role_map[role_code.value].id,
                        is_active=True,
                        must_change_password=False,
                    )
                )
            logger.info("Đã khởi tạo 7 vai trò và %d tài khoản mẫu mặc định.", len(SEED_ACCOUNTS))

        from server.database.seed_exam import seed_exam_data
        seed_exam_data(db)

        from server.database.seed_student_academic import seed_student_academic_data
        seed_student_academic_data(db)

        _seed_faculty_and_exam_rooms(db)


def init_database() -> None:
    ensure_mysql_database()
    Base.metadata.create_all(bind=engine)
    seed_defaults()
