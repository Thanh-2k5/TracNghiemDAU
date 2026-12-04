"""Khởi tạo dữ liệu mẫu cho Phòng CTSV (2.1) & Phòng Đào tạo (3.1 - 3.4)."""
from datetime import datetime
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.core.constants import (
    EligibilityItemStatus,
    EligibilityListStatus,
    ExamPeriodType,
    RoleCode,
    StudyStatus,
)
from server.core.security import hash_password
from server.models import (
    Cohort,
    CourseEnrollment,
    ExamEligibilityItem,
    ExamEligibilityList,
    ExamPeriod,
    ExamSession,
    Major,
    Role,
    StudentClass,
    StudentProfile,
    User,
)

logger = logging.getLogger("database")

COHORT_SEEDS = [
    ("K22", "Khóa 2022", 2022, 2026),
    ("K23", "Khóa 2023", 2023, 2027),
    ("K24", "Khóa 2024", 2024, 2028),
]

MAJOR_SEEDS = [
    ("CNTT", "Công nghệ thông tin", "Khoa Công nghệ Thông tin"),
    ("KTPM", "Kỹ thuật phần mềm", "Khoa Công nghệ Thông tin"),
    ("KT", "Kiến trúc", "Khoa Kiến trúc"),
    ("QTKD", "Quản trị kinh doanh", "Khoa Kinh tế"),
]

CLASS_SEEDS = [
    ("22CT1", "Lớp 22CT1", "K22", "CNTT", "ThS. Nguyễn Minh Tuấn"),
    ("22CT2", "Lớp 22CT2", "K22", "KTPM", "TS. Trần Thị Lan"),
    ("23CT1", "Lớp 23CT1", "K23", "CNTT", "ThS. Lê Văn Hùng"),
    ("23KT1", "Lớp 23KT1", "K23", "KT", "KTS. Phạm Thu Hà"),
    ("24QT1", "Lớp 24QT1", "K24", "QTKD", "ThS. Võ Hoàng Long"),
]

STUDENT_PROFILE_SEEDS = [
    ("sv221001", "Trần Minh Khoa (SV)", "sv221001@dau.edu.vn", "0905111228", "22CT1", "2004-03-15", "Nam", StudyStatus.DANG_HOC.value, "Sinh viên chính quy"),
    ("sv221002", "Lê Thị Hồng Nhung (SV)", "sv221002@dau.edu.vn", "0905111229", "22CT1", "2004-07-22", "Nữ", StudyStatus.DANG_HOC.value, "Sinh viên chính quy"),
    ("sv221003", "Phạm Quốc Bảo (SV)", "sv221003@dau.edu.vn", "0905111230", "22CT2", "2004-11-05", "Nam", StudyStatus.DANG_HOC.value, "Sinh viên chính quy"),
    ("sv221004", "Nguyễn Hoàng Nam (SV)", "sv221004@dau.edu.vn", "0905111231", "22CT2", "2004-01-19", "Nam", StudyStatus.DANG_HOC.value, "Sinh viên chính quy"),
    ("sv221005", "Võ Thị Mai Anh", "sv221005@dau.edu.vn", "0905111232", "22CT1", "2004-09-12", "Nữ", StudyStatus.DANG_HOC.value, "Sinh viên chính quy"),
    ("sv221006", "Đặng Hữu Phước", "sv221006@dau.edu.vn", "0905111233", "22CT2", "2004-04-30", "Nam", StudyStatus.BAO_LUU.value, "Đang bảo lưu học kỳ 2"),
    ("sv221007", "Hoàng Gia Huy", "sv221007@dau.edu.vn", "0905111234", "23CT1", "2005-06-18", "Nam", StudyStatus.DINH_CHI_THI.value, "Đình chỉ thi do vi phạm quy chế"),
    ("sv221008", "Bùi Ngọc Thảo Vy", "sv221008@dau.edu.vn", "0905111235", "23KT1", "2005-12-03", "Nữ", StudyStatus.DANG_HOC.value, "Cần kiểm tra học phí"),
]


def seed_student_academic_data(db: Session) -> None:
    """Khởi tạo dữ liệu Khóa/Ngành/Lớp, Hồ sơ SV, Đăng ký tín chỉ và Kỳ thi mẫu."""
    # 1. Khóa đào tạo
    cohort_map: dict[str, Cohort] = {c.code: c for c in db.scalars(select(Cohort)).all()}
    for code, name, sy, ey in COHORT_SEEDS:
        if code not in cohort_map:
            c = Cohort(code=code, name=name, start_year=sy, end_year=ey, is_active=True)
            db.add(c)
            db.flush()
            cohort_map[code] = c

    # 2. Ngành đào tạo
    major_map: dict[str, Major] = {m.code: m for m in db.scalars(select(Major)).all()}
    for code, name, faculty in MAJOR_SEEDS:
        if code not in major_map:
            m = Major(code=code, name=name, faculty_name=faculty, is_active=True)
            db.add(m)
            db.flush()
            major_map[code] = m

    # 3. Lớp sinh hoạt
    class_map: dict[str, StudentClass] = {cl.code: cl for cl in db.scalars(select(StudentClass)).all()}
    for code, name, co_code, mj_code, advisor in CLASS_SEEDS:
        if code not in class_map and co_code in cohort_map and mj_code in major_map:
            cl = StudentClass(
                code=code,
                name=name,
                cohort_id=cohort_map[co_code].id,
                major_id=major_map[mj_code].id,
                advisor_name=advisor,
                is_active=True,
            )
            db.add(cl)
            db.flush()
            class_map[code] = cl

    # 4. Đảm bảo tài khoản User & StudentProfile cho sinh viên mẫu
    sv_role = db.scalar(select(Role).where(Role.code == RoleCode.SINHVIEN.value))
    if not sv_role:
        return

    user_map: dict[str, User] = {}
    for username, full_name, email, phone, class_code, dob, gender, study_status, note in STUDENT_PROFILE_SEEDS:
        user = db.scalar(select(User).where(User.username == username))
        if user is None:
            user = User(
                username=username,
                password_hash=hash_password("Dau@123456"),
                full_name=full_name,
                email=email,
                phone=phone,
                role_id=sv_role.id,
                is_active=True,
                must_change_password=False,
            )
            db.add(user)
            db.flush()
        user_map[username] = user

        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
        if profile is None:
            cls_obj = class_map.get(class_code)
            db.add(
                StudentProfile(
                    user_id=user.id,
                    student_code=username,
                    class_id=cls_obj.id if cls_obj else None,
                    date_of_birth=dob,
                    gender=gender,
                    study_status=study_status,
                    note=note,
                )
            )
    db.flush()

    # Đảm bảo mọi tài khoản SINHVIEN khác (nếu được tạo trước đó) đều có StudentProfile
    all_sv_users = db.scalars(select(User).where(User.role_id == sv_role.id)).all()
    default_class = class_map.get("22CT1")
    for sv in all_sv_users:
        if db.scalar(select(StudentProfile.id).where(StudentProfile.user_id == sv.id)) is None:
            db.add(
                StudentProfile(
                    user_id=sv.id,
                    student_code=sv.username,
                    class_id=default_class.id if default_class else None,
                    study_status=StudyStatus.DANG_HOC.value,
                )
            )
        user_map[sv.username] = sv
    db.flush()

    # 5. Dữ liệu đăng ký tín chỉ, điểm quá trình & học phí (3.2.1)
    if db.scalar(select(CourseEnrollment.id).limit(1)) is None:
        semester = "HK2-2025-2026"
        enrollment_rows = [
            # Môn IT401 - Lập trình Mạng
            ("sv221001", "IT401", "Lập trình Mạng", 3, True, 8.5, True),
            ("sv221002", "IT401", "Lập trình Mạng", 3, True, 7.5, True),
            ("sv221003", "IT401", "Lập trình Mạng", 3, True, 6.5, True),
            ("sv221004", "IT401", "Lập trình Mạng", 3, True, 8.0, True),
            ("sv221005", "IT401", "Lập trình Mạng", 3, True, 3.0, True),    # Điểm quá trình < 4.0
            ("sv221006", "IT401", "Lập trình Mạng", 3, True, 7.0, True),    # CTSV Bảo lưu
            ("sv221007", "IT401", "Lập trình Mạng", 3, True, 8.0, True),    # CTSV Đình chỉ thi
            ("sv221008", "IT401", "Lập trình Mạng", 3, True, 7.5, False),   # Chưa đóng học phí
            # Môn IT302 - Mạng máy tính
            ("sv221001", "IT302", "Mạng máy tính", 3, True, 9.0, True),
            ("sv221002", "IT302", "Mạng máy tính", 3, True, 7.0, True),
            ("sv221003", "IT302", "Mạng máy tính", 3, False, 6.0, True),    # Chưa đăng ký tín chỉ
            ("sv221004", "IT302", "Mạng máy tính", 3, True, 6.5, True),
            ("sv221005", "IT302", "Mạng máy tính", 3, True, 8.0, True),
            # Môn IT205 - Hệ quản trị CSDL
            ("sv221001", "IT205", "Hệ quản trị Cơ sở dữ liệu", 3, True, 9.5, True),
            ("sv221002", "IT205", "Hệ quản trị Cơ sở dữ liệu", 3, True, 8.0, True),
            ("sv221003", "IT205", "Hệ quản trị Cơ sở dữ liệu", 3, True, 2.5, True),
            ("sv221004", "IT205", "Hệ quản trị Cơ sở dữ liệu", 3, True, 7.5, True),
        ]
        for uname, sub_code, sub_name, credits, reg, pscore, paid in enrollment_rows:
            stu = user_map.get(uname)
            if not stu:
                continue
            db.add(
                CourseEnrollment(
                    student_id=stu.id,
                    semester=semester,
                    subject_code=sub_code,
                    subject_name=sub_name,
                    credits=credits,
                    is_registered=reg,
                    process_score=pscore,
                    tuition_paid=paid,
                )
            )
        db.flush()

    # 6. Đợt thi & Danh sách dự thi mẫu (3.3 - 3.4)
    if db.scalar(select(ExamPeriod.id).limit(1)) is None:
        gk = ExamPeriod(
            period_code="GK-HK2-2026",
            period_name="Kỳ thi Giữa kỳ HK2 (2025-2026)",
            semester="HK2-2025-2026",
            exam_type=ExamPeriodType.GIUA_KY.value,
            start_date="2026-04-10",
            end_date="2026-04-25",
            status="OPEN",
            description="Đợt thi giữa kỳ học kỳ 2 năm học 2025-2026",
        )
        ck = ExamPeriod(
            period_code="CK-HK2-2026",
            period_name="Kỳ thi Cuối kỳ HK2 (2025-2026)",
            semester="HK2-2025-2026",
            exam_type=ExamPeriodType.CUOI_KY.value,
            start_date="2026-06-01",
            end_date="2026-06-20",
            status="OPEN",
            description="Đợt thi cuối kỳ học kỳ 2 năm học 2025-2026",
        )
        db.add_all([gk, ck])
        db.flush()

        daotao_user = db.scalar(select(User).where(User.username == "daotao01"))
        ltm_session = db.scalar(select(ExamSession).where(ExamSession.exam_code == "LTM-GK-2026-01"))
        if db.scalar(select(ExamEligibilityList.id).limit(1)) is None:
            sample_list = ExamEligibilityList(
                list_code="DSDT-GK2026-IT401",
                title="Danh sách dự thi Giữa kỳ - Lập trình Mạng (IT401)",
                exam_period_id=gk.id,
                subject_code="IT401",
                subject_name="Lập trình Mạng",
                exam_session_id=ltm_session.id if ltm_session else None,
                status=EligibilityListStatus.CONFIRMED.value,
                note="Danh sách mẫu đã xác nhận điều kiện dự thi",
                created_by=daotao_user.id if daotao_user else None,
                confirmed_by=daotao_user.id if daotao_user else None,
                confirmed_at=datetime.now(),
            )
            db.add(sample_list)
            db.flush()

            for uname in ("sv221001", "sv221002", "sv221003", "sv221004"):
                stu = user_map.get(uname)
                if not stu:
                    continue
                enr = db.scalar(
                    select(CourseEnrollment).where(
                        CourseEnrollment.student_id == stu.id,
                        CourseEnrollment.subject_code == "IT401",
                    )
                )
                db.add(
                    ExamEligibilityItem(
                        eligibility_list_id=sample_list.id,
                        student_id=stu.id,
                        exam_session_id=ltm_session.id if ltm_session else None,
                        enrollment_id=enr.id if enr else None,
                        eligibility_status=EligibilityItemStatus.ELIGIBLE.value,
                        study_status_snapshot=StudyStatus.DANG_HOC.value,
                        process_score_snapshot=enr.process_score if enr else None,
                        tuition_paid_snapshot=enr.tuition_paid if enr else True,
                        is_registered_snapshot=enr.is_registered if enr else True,
                        note="Đủ điều kiện dự thi",
                        added_by=daotao_user.id if daotao_user else None,
                    )
                )
    logger.info("Đã khởi tạo dữ liệu mẫu CTSV & Phòng Đào tạo.")
