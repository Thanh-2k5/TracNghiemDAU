"""Khởi tạo dữ liệu mẫu cho phân hệ Thi trực tuyến, Coi thi & Thống kê kết quả (Nguyễn Ngọc Tín)."""
from datetime import datetime, timedelta
import json
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.core.constants import RoleCode
from server.core.security import hash_password
from server.models import (
    AnswerHistory,
    ExamCandidate,
    ExamQuestion,
    ExamSession,
    Role,
    StudentAnswer,
    User,
)

logger = logging.getLogger("database")

EXTRA_STUDENT_SEEDS = [
    ("sv221002", "Dau@123456", "Lê Thị Hồng Nhung (SV)", "sv221002@dau.edu.vn", "0905111229"),
    ("sv221003", "Dau@123456", "Phạm Quốc Bảo (SV)", "sv221003@dau.edu.vn", "0905111230"),
    ("sv221004", "Dau@123456", "Nguyễn Hoàng Nam (SV)", "sv221004@dau.edu.vn", "0905111231"),
]


def _ensure_extra_students(db: Session) -> dict[str, User]:
    sv_role = db.scalar(select(Role).where(Role.code == RoleCode.SINHVIEN.value))
    if not sv_role:
        return {}
    for username, raw_pwd, full_name, email, phone in EXTRA_STUDENT_SEEDS:
        if db.scalar(select(User).where(User.username == username)) is None:
            db.add(
                User(
                    username=username,
                    password_hash=hash_password(raw_pwd),
                    full_name=full_name,
                    email=email,
                    phone=phone,
                    role_id=sv_role.id,
                    is_active=True,
                    must_change_password=False,
                )
            )
    db.flush()
    students = db.scalars(select(User).where(User.role_id == sv_role.id)).all()
    return {s.username: s for s in students}


def _sample_network_questions() -> list[dict]:
    return [
        {
            "question_type": "SINGLE_CHOICE",
            "difficulty": "Dễ",
            "content": "Giao thức nào hoạt động ở tầng Giao vận (Transport Layer) đảm bảo truyền dữ liệu tin cậy theo thứ tự?",
            "options": ["UDP", "TCP", "ICMP", "ARP"],
            "correct": "TCP",
            "points": 2.0,
        },
        {
            "question_type": "TRUE_FALSE",
            "difficulty": "Dễ",
            "content": "Trong mô hình TCP/IP, địa chỉ IPv4 có độ dài 32 bit.",
            "options": ["Đúng", "Sai"],
            "correct": "Đúng",
            "points": 1.0,
        },
        {
            "question_type": "MULTIPLE_CHOICE",
            "difficulty": "TB",
            "content": "Những giao thức nào sau đây hoạt động ở tầng Ứng dụng (Application Layer)? (Chọn nhiều đáp án)",
            "options": ["HTTP", "DNS", "IP", "SMTP", "Ethernet"],
            "correct": ["HTTP", "DNS", "SMTP"],
            "points": 2.0,
        },
        {
            "question_type": "FILL_IN_BLANK",
            "difficulty": "TB",
            "content": "Cổng (Port) mặc định của giao thức HTTPS là bao nhiêu?",
            "options": None,
            "correct": "443",
            "points": 1.5,
        },
        {
            "question_type": "SINGLE_CHOICE",
            "difficulty": "TB",
            "content": "Bắt tay 3 bước (Three-way Handshake) của TCP sử dụng các cờ theo thứ tự nào?",
            "options": ["SYN -> ACK -> FIN", "SYN -> SYN-ACK -> ACK", "ACK -> SYN -> RST", "FIN -> ACK -> FIN"],
            "correct": "SYN -> SYN-ACK -> ACK",
            "points": 1.5,
        },
        {
            "question_type": "MATCHING",
            "difficulty": "Khó",
            "content": "Ghép giao thức với số Port mặc định tương ứng:",
            "options": {
                "left": ["HTTP", "SSH", "FTP (Control)", "MySQL"],
                "right": ["21", "22", "80", "3306"],
            },
            "correct": {"HTTP": "80", "SSH": "22", "FTP (Control)": "21", "MySQL": "3306"},
            "points": 2.0,
        },
    ]


def _sample_db_questions() -> list[dict]:
    return [
        {
            "question_type": "SINGLE_CHOICE",
            "difficulty": "Dễ",
            "content": "Câu lệnh SQL nào dùng để truy xuất dữ liệu từ bảng?",
            "options": ["INSERT", "UPDATE", "SELECT", "DELETE"],
            "correct": "SELECT",
            "points": 2.5,
        },
        {
            "question_type": "TRUE_FALSE",
            "difficulty": "Dễ",
            "content": "Khóa chính (PRIMARY KEY) cho phép chứa giá trị NULL.",
            "options": ["Đúng", "Sai"],
            "correct": "Sai",
            "points": 2.5,
        },
        {
            "question_type": "MULTIPLE_CHOICE",
            "difficulty": "TB",
            "content": "Các tính chất ACID của giao dịch (Transaction) gồm những yếu tố nào?",
            "options": ["Atomicity", "Consistency", "Isolation", "Durability", "Scalability"],
            "correct": ["Atomicity", "Consistency", "Isolation", "Durability"],
            "points": 2.5,
        },
        {
            "question_type": "FILL_IN_BLANK",
            "difficulty": "TB",
            "content": "Từ khóa SQL dùng để lọc kết quả sau khi gom nhóm GROUP BY là gì?",
            "options": None,
            "correct": "HAVING",
            "points": 2.5,
        },
    ]


def seed_exam_data(db: Session) -> None:
    """Nạp dữ liệu mẫu ca thi, câu hỏi, thí sinh và kết quả thi (nếu bảng exam_sessions còn trống)."""
    students = _ensure_extra_students(db)
    if db.scalar(select(ExamSession.id).limit(1)) is not None:
        return

    proctor = db.scalar(select(User).where(User.username == "coithi01"))
    today_str = datetime.now().strftime("%Y-%m-%d")
    yesterday_str = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    # 1. Ca thi đang chờ để SV và CBCT thực hành trực tiếp
    active_exam = ExamSession(
        exam_code="LTM-GK-2026-01",
        exam_name="Thi Giữa kỳ Lập trình Mạng (Kỳ 2026)",
        subject_code="IT401",
        subject_name="Lập trình Mạng",
        exam_date=today_str,
        start_time_str="08:00",
        end_time_str="09:00",
        duration_minutes=45,
        room_name="PM-A301",
        proctor_id=proctor.id if proctor else None,
        status="WAITING",
        exam_released=False,
    )
    db.add(active_exam)
    db.flush()

    q_list = _sample_network_questions()
    for idx, q in enumerate(q_list, start=1):
        db.add(
            ExamQuestion(
                exam_session_id=active_exam.id,
                order_index=idx,
                question_type=q["question_type"],
                difficulty=q["difficulty"],
                content=q["content"],
                options_json=json.dumps(q["options"], ensure_ascii=False) if q["options"] is not None else None,
                correct_answer_json=json.dumps(q["correct"], ensure_ascii=False),
                points=q["points"],
            )
        )

    for uname in ("sv221001", "sv221002", "sv221003", "sv221004"):
        stu = students.get(uname)
        if stu:
            db.add(
                ExamCandidate(
                    exam_session_id=active_exam.id,
                    student_id=stu.id,
                    status="WAITING",
                    attendance="PRESENT",
                    total_questions=len(q_list),
                    max_score=sum(q["points"] for q in q_list),
                )
            )

    # 2. Ca thi thứ 2 (sắp tới)
    upcoming_exam = ExamSession(
        exam_code="MMT-CK-2026-02",
        exam_name="Thi Cuối kỳ Mạng máy tính",
        subject_code="IT302",
        subject_name="Mạng máy tính",
        exam_date=today_str,
        start_time_str="14:00",
        end_time_str="15:00",
        duration_minutes=60,
        room_name="PM-B202",
        proctor_id=proctor.id if proctor else None,
        status="WAITING",
        exam_released=False,
    )
    db.add(upcoming_exam)
    db.flush()
    for idx, q in enumerate(q_list[:4], start=1):
        db.add(
            ExamQuestion(
                exam_session_id=upcoming_exam.id,
                order_index=idx,
                question_type=q["question_type"],
                difficulty=q["difficulty"],
                content=q["content"],
                options_json=json.dumps(q["options"], ensure_ascii=False) if q["options"] is not None else None,
                correct_answer_json=json.dumps(q["correct"], ensure_ascii=False),
                points=2.5,
            )
        )
    if "sv221001" in students:
        db.add(
            ExamCandidate(
                exam_session_id=upcoming_exam.id,
                student_id=students["sv221001"].id,
                status="WAITING",
                attendance="PRESENT",
                total_questions=4,
                max_score=10.0,
            )
        )

    # 3. Ca thi đã kết thúc có sẵn kết quả để Phòng Khảo thí thống kê & xuất báo cáo (5.6.1)
    finished_exam = ExamSession(
        exam_code="CSDL-GK-2026-00",
        exam_name="Thi Giữa kỳ Hệ quản trị CSDL",
        subject_code="IT205",
        subject_name="Hệ quản trị Cơ sở dữ liệu",
        exam_date=yesterday_str,
        start_time_str="09:00",
        end_time_str="09:45",
        duration_minutes=30,
        room_name="PM-A102",
        proctor_id=proctor.id if proctor else None,
        status="FINISHED",
        exam_released=True,
        started_at=datetime.now() - timedelta(days=1, hours=2),
        ended_at=datetime.now() - timedelta(days=1, hours=1, minutes=30),
    )
    db.add(finished_exam)
    db.flush()

    db_qs: list[ExamQuestion] = []
    for idx, q in enumerate(_sample_db_questions(), start=1):
        eq = ExamQuestion(
            exam_session_id=finished_exam.id,
            order_index=idx,
            question_type=q["question_type"],
            difficulty=q["difficulty"],
            content=q["content"],
            options_json=json.dumps(q["options"], ensure_ascii=False) if q["options"] is not None else None,
            correct_answer_json=json.dumps(q["correct"], ensure_ascii=False),
            points=q["points"],
        )
        db.add(eq)
        db_qs.append(eq)
    db.flush()

    sample_results = [
        ("sv221001", ["SELECT", "Sai", ["Atomicity", "Consistency", "Isolation", "Durability"], "HAVING"], 10.0, 4),
        ("sv221002", ["SELECT", "Sai", ["Atomicity", "Consistency", "Isolation"], "HAVING"], 7.5, 3),
        ("sv221003", ["SELECT", "Đúng", ["Atomicity", "Consistency"], "WHERE"], 2.5, 1),
        ("sv221004", ["SELECT", "Sai", ["Atomicity", "Consistency", "Isolation", "Durability"], "WHERE"], 7.5, 3),
    ]
    for uname, chosen_list, score_val, correct_cnt in sample_results:
        stu = students.get(uname)
        if not stu:
            continue
        cand = ExamCandidate(
            exam_session_id=finished_exam.id,
            student_id=stu.id,
            status="SUBMITTED",
            attendance="PRESENT",
            is_online=False,
            answered_count=len(db_qs),
            total_questions=len(db_qs),
            started_at=finished_exam.started_at,
            submitted_at=finished_exam.ended_at,
            score=score_val,
            max_score=10.0,
            correct_count=correct_cnt,
        )
        db.add(cand)
        db.flush()
        for q_obj, chosen in zip(db_qs, chosen_list):
            correct_val = json.loads(q_obj.correct_answer_json)
            is_ok = chosen == correct_val
            ans_json = json.dumps(chosen, ensure_ascii=False)
            db.add(
                StudentAnswer(
                    candidate_id=cand.id,
                    question_id=q_obj.id,
                    selected_answer_json=ans_json,
                    is_flagged=False,
                    is_correct=is_ok,
                    earned_points=q_obj.points if is_ok else 0.0,
                )
            )
            db.add(
                AnswerHistory(
                    candidate_id=cand.id,
                    question_id=q_obj.id,
                    selected_answer_json=ans_json,
                    is_flagged=False,
                    action_type="AUTOSAVE",
                    created_at=finished_exam.started_at or datetime.now(),
                )
            )
    logger.info("Đã khởi tạo dữ liệu mẫu ca thi, câu hỏi và kết quả thi.")
