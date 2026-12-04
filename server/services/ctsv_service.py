"""Dịch vụ Phòng CTSV (2.1): Quản lý Khóa/Ngành/Lớp, Hồ sơ & Trạng thái SV, Nhập Excel."""
from io import BytesIO
import re
from typing import Optional

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from server.core.config import settings
from server.core.constants import STUDY_STATUS_LABELS, RoleCode, StudyStatus
from server.core.exceptions import BadRequestError, ConflictError, NotFoundError
from server.core.security import hash_password
from server.models import Cohort, Major, Role, StudentClass, StudentProfile, User
from server.schemas.ctsv import (
    CohortCreate,
    CohortUpdate,
    MajorCreate,
    MajorUpdate,
    StudentClassCreate,
    StudentClassOut,
    StudentClassUpdate,
    StudentCreate,
    StudentImportError,
    StudentImportReport,
    StudentOut,
    StudentUpdate,
)
from server.schemas.validators import validate_email, validate_full_name, validate_phone, validate_username
from server.services import session_service, user_service

STUDY_STATUS_INPUT_MAP = {
    "DANG_HOC": StudyStatus.DANG_HOC.value,
    "ĐANG HỌC": StudyStatus.DANG_HOC.value,
    "DANG HOC": StudyStatus.DANG_HOC.value,
    "ACTIVE": StudyStatus.DANG_HOC.value,
    "BAO_LUU": StudyStatus.BAO_LUU.value,
    "BẢO LƯU": StudyStatus.BAO_LUU.value,
    "BAO LUU": StudyStatus.BAO_LUU.value,
    "DINH_CHI_THI": StudyStatus.DINH_CHI_THI.value,
    "ĐÌNH CHỈ THI": StudyStatus.DINH_CHI_THI.value,
    "DINH CHI THI": StudyStatus.DINH_CHI_THI.value,
    "SUSPENDED": StudyStatus.DINH_CHI_THI.value,
}


def _clean_code(code: str, label: str = "Mã") -> str:
    cleaned = re.sub(r"\s+", "", code.strip().upper())
    if not re.match(r"^[A-Z0-9_.\-]{2,30}$", cleaned):
        raise BadRequestError(f"{label} '{code}' không hợp lệ (chỉ gồm chữ, số, _, -, .)")
    return cleaned


def _serialize_student(sp: StudentProfile) -> StudentOut:
    u = sp.user
    cls = sp.student_class
    cohort = cls.cohort if cls else None
    major = cls.major if cls else None
    return StudentOut(
        id=sp.id,
        user_id=sp.user_id,
        student_code=sp.student_code,
        full_name=u.full_name if u else "",
        email=u.email if u else None,
        phone=u.phone if u else None,
        is_active=bool(u.is_active) if u else False,
        must_change_password=bool(u.must_change_password) if u else False,
        class_id=sp.class_id,
        class_code=cls.code if cls else "",
        class_name=cls.name if cls else "",
        cohort_id=cohort.id if cohort else None,
        cohort_code=cohort.code if cohort else "",
        cohort_name=cohort.name if cohort else "",
        major_id=major.id if major else None,
        major_code=major.code if major else "",
        major_name=major.name if major else "",
        date_of_birth=sp.date_of_birth,
        gender=sp.gender,
        study_status=sp.study_status,
        study_status_label=STUDY_STATUS_LABELS.get(sp.study_status, sp.study_status),
        note=sp.note,
        created_at=sp.created_at,
        updated_at=sp.updated_at,
    )


def _serialize_class(db: Session, cls: StudentClass) -> StudentClassOut:
    count = db.scalar(
        select(func.count(StudentProfile.id)).where(StudentProfile.class_id == cls.id)
    ) or 0
    return StudentClassOut(
        id=cls.id,
        code=cls.code,
        name=cls.name,
        cohort_id=cls.cohort_id,
        cohort_code=cls.cohort.code if cls.cohort else "",
        cohort_name=cls.cohort.name if cls.cohort else "",
        major_id=cls.major_id,
        major_code=cls.major.code if cls.major else "",
        major_name=cls.major.name if cls.major else "",
        advisor_name=cls.advisor_name,
        is_active=cls.is_active,
        student_count=int(count),
        created_at=cls.created_at,
    )


# ============================ Khóa đào tạo ============================
def list_cohorts(db: Session) -> list[Cohort]:
    return list(db.scalars(select(Cohort).order_by(Cohort.start_year.desc(), Cohort.code)))


def create_cohort(db: Session, data: CohortCreate) -> Cohort:
    code = _clean_code(data.code, "Mã khóa")
    if data.end_year < data.start_year:
        raise BadRequestError("Năm kết thúc phải lớn hơn hoặc bằng năm bắt đầu")
    if db.scalar(select(Cohort).where(Cohort.code == code)) is not None:
        raise ConflictError(f"Mã khóa '{code}' đã tồn tại")
    cohort = Cohort(
        code=code,
        name=data.name.strip(),
        start_year=data.start_year,
        end_year=data.end_year,
        is_active=data.is_active,
    )
    db.add(cohort)
    db.commit()
    db.refresh(cohort)
    return cohort


def update_cohort(db: Session, cohort_id: int, data: CohortUpdate) -> Cohort:
    cohort = db.get(Cohort, cohort_id)
    if cohort is None:
        raise NotFoundError("Không tìm thấy khóa đào tạo")
    if data.end_year < data.start_year:
        raise BadRequestError("Năm kết thúc phải lớn hơn hoặc bằng năm bắt đầu")
    cohort.name = data.name.strip()
    cohort.start_year = data.start_year
    cohort.end_year = data.end_year
    cohort.is_active = data.is_active
    db.commit()
    db.refresh(cohort)
    return cohort


def delete_cohort(db: Session, cohort_id: int) -> None:
    cohort = db.get(Cohort, cohort_id)
    if cohort is None:
        raise NotFoundError("Không tìm thấy khóa đào tạo")
    used = db.scalar(select(StudentClass.id).where(StudentClass.cohort_id == cohort_id).limit(1))
    if used is not None:
        raise BadRequestError("Không thể xóa khóa đang có lớp sinh hoạt trực thuộc")
    db.delete(cohort)
    db.commit()


# ============================ Ngành đào tạo ============================
def list_majors(db: Session) -> list[Major]:
    return list(db.scalars(select(Major).order_by(Major.code)))


def create_major(db: Session, data: MajorCreate) -> Major:
    code = _clean_code(data.code, "Mã ngành")
    if db.scalar(select(Major).where(Major.code == code)) is not None:
        raise ConflictError(f"Mã ngành '{code}' đã tồn tại")
    major = Major(
        code=code,
        name=data.name.strip(),
        faculty_name=data.faculty_name.strip() if data.faculty_name else None,
        is_active=data.is_active,
    )
    db.add(major)
    db.commit()
    db.refresh(major)
    return major


def update_major(db: Session, major_id: int, data: MajorUpdate) -> Major:
    major = db.get(Major, major_id)
    if major is None:
        raise NotFoundError("Không tìm thấy ngành đào tạo")
    major.name = data.name.strip()
    major.faculty_name = data.faculty_name.strip() if data.faculty_name else None
    major.is_active = data.is_active
    db.commit()
    db.refresh(major)
    return major


def delete_major(db: Session, major_id: int) -> None:
    major = db.get(Major, major_id)
    if major is None:
        raise NotFoundError("Không tìm thấy ngành đào tạo")
    used = db.scalar(select(StudentClass.id).where(StudentClass.major_id == major_id).limit(1))
    if used is not None:
        raise BadRequestError("Không thể xóa ngành đang có lớp sinh hoạt trực thuộc")
    db.delete(major)
    db.commit()


# ============================ Lớp sinh hoạt ============================
def list_classes(
    db: Session,
    cohort_id: Optional[int] = None,
    major_id: Optional[int] = None,
) -> list[StudentClassOut]:
    stmt = select(StudentClass).order_by(StudentClass.code)
    if cohort_id:
        stmt = stmt.where(StudentClass.cohort_id == cohort_id)
    if major_id:
        stmt = stmt.where(StudentClass.major_id == major_id)
    classes = db.scalars(stmt).unique().all()
    return [_serialize_class(db, c) for c in classes]


def create_class(db: Session, data: StudentClassCreate) -> StudentClassOut:
    code = _clean_code(data.code, "Mã lớp")
    if db.scalar(select(StudentClass).where(StudentClass.code == code)) is not None:
        raise ConflictError(f"Mã lớp '{code}' đã tồn tại")
    if db.get(Cohort, data.cohort_id) is None:
        raise NotFoundError("Khóa đào tạo không tồn tại")
    if db.get(Major, data.major_id) is None:
        raise NotFoundError("Ngành đào tạo không tồn tại")
    cls = StudentClass(
        code=code,
        name=data.name.strip(),
        cohort_id=data.cohort_id,
        major_id=data.major_id,
        advisor_name=data.advisor_name.strip() if data.advisor_name else None,
        is_active=data.is_active,
    )
    db.add(cls)
    db.commit()
    db.refresh(cls)
    return _serialize_class(db, cls)


def update_class(db: Session, class_id: int, data: StudentClassUpdate) -> StudentClassOut:
    cls = db.get(StudentClass, class_id)
    if cls is None:
        raise NotFoundError("Không tìm thấy lớp sinh hoạt")
    if db.get(Cohort, data.cohort_id) is None:
        raise NotFoundError("Khóa đào tạo không tồn tại")
    if db.get(Major, data.major_id) is None:
        raise NotFoundError("Ngành đào tạo không tồn tại")
    cls.name = data.name.strip()
    cls.cohort_id = data.cohort_id
    cls.major_id = data.major_id
    cls.advisor_name = data.advisor_name.strip() if data.advisor_name else None
    cls.is_active = data.is_active
    db.commit()
    db.refresh(cls)
    return _serialize_class(db, cls)


def delete_class(db: Session, class_id: int) -> None:
    cls = db.get(StudentClass, class_id)
    if cls is None:
        raise NotFoundError("Không tìm thấy lớp sinh hoạt")
    used = db.scalar(select(StudentProfile.id).where(StudentProfile.class_id == class_id).limit(1))
    if used is not None:
        raise BadRequestError("Không thể xóa lớp đang có sinh viên theo học")
    db.delete(cls)
    db.commit()


# ======================= 2.1.4 & 3.1.1 Tìm kiếm & lọc SV =======================
def list_students(
    db: Session,
    keyword: Optional[str] = None,
    cohort_id: Optional[int] = None,
    major_id: Optional[int] = None,
    class_id: Optional[int] = None,
    study_status: Optional[str] = None,
    is_active: Optional[bool] = None,
    page: int = 1,
    page_size: int = 30,
) -> tuple[list[StudentOut], int]:
    """2.1.4 / 3.1.1 - Tìm kiếm và lọc sinh viên theo mã, tên, lớp, ngành, khóa, trạng thái."""
    stmt = (
        select(StudentProfile)
        .join(StudentProfile.user)
        .outerjoin(StudentProfile.student_class)
    )
    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                StudentProfile.student_code.ilike(like),
                User.username.ilike(like),
                User.full_name.ilike(like),
                User.email.ilike(like),
                User.phone.ilike(like),
                StudentClass.code.ilike(like),
                StudentClass.name.ilike(like),
            )
        )
    if class_id is not None:
        stmt = stmt.where(StudentProfile.class_id == class_id)
    if cohort_id is not None:
        stmt = stmt.where(StudentClass.cohort_id == cohort_id)
    if major_id is not None:
        stmt = stmt.where(StudentClass.major_id == major_id)
    if study_status:
        stmt = stmt.where(StudentProfile.study_status == study_status)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)

    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    page = max(page, 1)
    page_size = min(max(page_size, 1), 500)
    profiles = (
        db.scalars(
            stmt.order_by(StudentProfile.student_code.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .all()
    )
    return [_serialize_student(sp) for sp in profiles], int(total)


def get_student(db: Session, student_profile_id: int) -> StudentProfile:
    sp = db.get(StudentProfile, student_profile_id)
    if sp is None:
        raise NotFoundError("Không tìm thấy hồ sơ sinh viên")
    return sp


def get_student_out(db: Session, student_profile_id: int) -> StudentOut:
    return _serialize_student(get_student(db, student_profile_id))


# ======================= 2.1.1 Thêm, sửa, khóa & trạng thái =======================
def _ensure_class_exists(db: Session, class_id: Optional[int]) -> Optional[StudentClass]:
    if class_id is None:
        return None
    cls = db.get(StudentClass, class_id)
    if cls is None:
        raise NotFoundError("Lớp sinh hoạt không tồn tại")
    return cls


def create_student(db: Session, data: StudentCreate) -> StudentOut:
    """2.1.1 - Thêm mới hồ sơ sinh viên (đồng bộ tạo tài khoản User vai trò SINHVIEN)."""
    code = data.student_code.strip()
    if (
        db.scalar(select(StudentProfile.id).where(StudentProfile.student_code == code)) is not None
        or db.scalar(select(User.id).where(User.username == code)) is not None
    ):
        raise ConflictError(f"Mã sinh viên '{code}' đã tồn tại trong hệ thống", "STUDENT_EXISTS")

    user_service._ensure_email_unique(db, data.email)
    _ensure_class_exists(db, data.class_id)
    sv_role = db.scalar(select(Role).where(Role.code == RoleCode.SINHVIEN.value))
    if sv_role is None:
        raise BadRequestError("Chưa khởi tạo vai trò SINHVIEN")

    use_default_pwd = data.password is None
    user = User(
        username=code,
        password_hash=hash_password(settings.DEFAULT_PASSWORD if use_default_pwd else data.password),
        full_name=data.full_name,
        email=data.email,
        phone=data.phone,
        role_id=sv_role.id,
        is_active=data.is_active,
        must_change_password=use_default_pwd,
    )
    db.add(user)
    db.flush()

    profile = StudentProfile(
        user_id=user.id,
        student_code=code,
        class_id=data.class_id,
        date_of_birth=data.date_of_birth.strip() if data.date_of_birth else None,
        gender=data.gender.strip() if data.gender else None,
        study_status=data.study_status.value,
        note=data.note.strip() if data.note else None,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return _serialize_student(profile)


def update_student(db: Session, student_profile_id: int, data: StudentUpdate) -> StudentOut:
    """2.1.1 - Sửa thông tin hồ sơ sinh viên và trạng thái học tập."""
    profile = get_student(db, student_profile_id)
    user = profile.user
    user_service._ensure_email_unique(db, data.email, user.id)
    _ensure_class_exists(db, data.class_id)

    user.full_name = data.full_name
    user.email = data.email
    user.phone = data.phone
    profile.class_id = data.class_id
    profile.date_of_birth = data.date_of_birth.strip() if data.date_of_birth else None
    profile.gender = data.gender.strip() if data.gender else None
    profile.study_status = data.study_status.value
    profile.note = data.note.strip() if data.note else None

    db.commit()
    db.refresh(profile)
    return _serialize_student(profile)


def update_student_study_status(
    db: Session,
    student_profile_id: int,
    study_status: StudyStatus,
    note: Optional[str] = None,
) -> StudentOut:
    """2.1.1 - Cập nhật nhanh trạng thái học tập (Đang học / Bảo lưu / Đình chỉ thi)."""
    profile = get_student(db, student_profile_id)
    profile.study_status = study_status.value
    if note is not None:
        profile.note = note.strip() or None
    db.commit()
    db.refresh(profile)
    return _serialize_student(profile)


def set_student_account_status(
    db: Session,
    actor: User,
    student_profile_id: int,
    is_active: bool,
) -> StudentOut:
    """2.1.1 - Khóa / mở khóa tài khoản sinh viên (đóng phiên & ngắt Socket nếu khóa)."""
    profile = get_student(db, student_profile_id)
    user_service.set_account_status(db, actor, profile.user_id, is_active)
    db.refresh(profile)
    return _serialize_student(profile)


# ============================ 2.1.2 Nhập Excel ============================
def generate_student_excel_template() -> tuple[bytes, str]:
    """2.1.2 - Tạo file Excel biểu mẫu nhập danh sách sinh viên."""
    wb = Workbook()
    ws = wb.active
    ws.title = "DanhSachSinhVien"

    headers = [
        "Mã SV (*)",
        "Họ và tên (*)",
        "Ngày sinh (YYYY-MM-DD)",
        "Giới tính",
        "Email",
        "Số điện thoại",
        "Mã khóa",
        "Mã ngành",
        "Mã lớp",
        "Trạng thái học tập",
        "Ghi chú",
    ]
    ws.append(headers)
    fill = PatternFill(start_color="1D4ED8", end_color="1D4ED8", fill_type="solid")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center")

    ws.append([
        "sv221099", "Nguyễn Văn An", "2004-05-10", "Nam",
        "sv221099@dau.edu.vn", "0905123456", "K22", "CNTT", "22CT1", "Đang học", "Nhập từ Excel",
    ])
    ws.append([
        "sv221100", "Trần Thị Bích", "2004-08-21", "Nữ",
        "sv221100@dau.edu.vn", "0905123457", "K22", "KTPM", "22CT2", "Bảo lưu", "",
    ])

    widths = [15, 26, 22, 12, 26, 16, 12, 12, 14, 20, 24]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[chr(64 + i)].width = w

    guide = wb.create_sheet("HuongDan")
    guide.append(["Cột", "Mô tả", "Bắt buộc"])
    guide_rows = [
        ("Mã SV (*)", "Tên đăng nhập & mã sinh viên (3-50 ký tự chữ, số, _, .)", "Có"),
        ("Họ và tên (*)", "Họ tên đầy đủ của sinh viên", "Có"),
        ("Ngày sinh", "Định dạng YYYY-MM-DD (VD: 2004-05-10)", "Không"),
        ("Giới tính", "Nam / Nữ / Khác", "Không"),
        ("Email", "Email duy nhất trong hệ thống", "Không"),
        ("Số điện thoại", "10-11 số (VD: 0905123456)", "Không"),
        ("Mã khóa", "VD: K22, K23, K24", "Không"),
        ("Mã ngành", "VD: CNTT, KTPM, KT, QTKD", "Không"),
        ("Mã lớp", "VD: 22CT1, 22CT2 (tự tạo nếu có cả Mã khóa & Mã ngành)", "Không"),
        ("Trạng thái học tập", "Đang học / Bảo lưu / Đình chỉ thi", "Không (mặc định Đang học)"),
    ]
    for r in guide_rows:
        guide.append(list(r))
    guide.column_dimensions["A"].width = 22
    guide.column_dimensions["B"].width = 58
    guide.column_dimensions["C"].width = 24

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue(), "BieuMau_NhapSinhVien_DAU.xlsx"


def _normalize_header(val: object) -> str:
    txt = str(val or "").strip().lower()
    txt = txt.replace("(*)", "").strip()
    return txt


def _map_excel_columns(header_row: tuple[object, ...]) -> dict[str, int]:
    aliases = {
        "student_code": {"mã sv", "ma sv", "student_code", "mssv", "username"},
        "full_name": {"họ và tên", "ho va ten", "họ tên", "ho ten", "full_name"},
        "date_of_birth": {"ngày sinh", "ngay sinh", "ngày sinh (yyyy-mm-dd)", "date_of_birth", "dob"},
        "gender": {"giới tính", "gioi tinh", "gender"},
        "email": {"email"},
        "phone": {"số điện thoại", "so dien thoai", "sđt", "sdt", "phone"},
        "cohort_code": {"mã khóa", "ma khoa", "khóa", "khoa", "cohort_code"},
        "major_code": {"mã ngành", "ma nganh", "ngành", "nganh", "major_code"},
        "class_code": {"mã lớp", "ma lop", "lớp", "lop", "class_code"},
        "study_status": {"trạng thái học tập", "trang thai hoc tap", "trạng thái", "study_status"},
        "note": {"ghi chú", "ghi chu", "note"},
    }
    col_map: dict[str, int] = {}
    for idx, cell in enumerate(header_row):
        norm = _normalize_header(cell)
        for key, keys in aliases.items():
            if norm in keys and key not in col_map:
                col_map[key] = idx
                break
    return col_map


def _cell_str(row: tuple[object, ...], idx: Optional[int]) -> str:
    if idx is None or idx >= len(row) or row[idx] is None:
        return ""
    val = row[idx]
    if hasattr(val, "strftime"):
        return val.strftime("%Y-%m-%d")
    return str(val).strip()


def _parse_study_status(raw: str) -> str:
    if not raw:
        return StudyStatus.DANG_HOC.value
    key = raw.strip().upper()
    if key in STUDY_STATUS_INPUT_MAP:
        return STUDY_STATUS_INPUT_MAP[key]
    raise BadRequestError(
        f"Trạng thái học tập '{raw}' không hợp lệ (dùng: Đang học / Bảo lưu / Đình chỉ thi)"
    )


def _resolve_class_for_import(
    db: Session,
    class_code_raw: str,
    cohort_code_raw: str,
    major_code_raw: str,
) -> Optional[int]:
    if not class_code_raw:
        return None
    class_code = _clean_code(class_code_raw, "Mã lớp")
    existing = db.scalar(select(StudentClass).where(StudentClass.code == class_code))
    if existing is not None:
        return existing.id

    if not cohort_code_raw or not major_code_raw:
        raise BadRequestError(
            f"Lớp '{class_code}' chưa tồn tại; cần cung cấp thêm Mã khóa và Mã ngành để tạo tự động"
        )
    cohort_code = _clean_code(cohort_code_raw, "Mã khóa")
    major_code = _clean_code(major_code_raw, "Mã ngành")

    cohort = db.scalar(select(Cohort).where(Cohort.code == cohort_code))
    if cohort is None:
        cohort = Cohort(code=cohort_code, name=f"Khóa {cohort_code}", start_year=2024, end_year=2028)
        db.add(cohort)
        db.flush()

    major = db.scalar(select(Major).where(Major.code == major_code))
    if major is None:
        major = Major(code=major_code, name=f"Ngành {major_code}")
        db.add(major)
        db.flush()

    new_cls = StudentClass(
        code=class_code,
        name=f"Lớp {class_code}",
        cohort_id=cohort.id,
        major_id=major.id,
    )
    db.add(new_cls)
    db.flush()
    return new_cls.id


def import_students_excel(
    db: Session,
    file_bytes: bytes,
    update_existing: bool = True,
) -> StudentImportReport:
    """2.1.2 - Nhập danh sách sinh viên hàng loạt từ tệp Excel (.xlsx)."""
    try:
        wb = load_workbook(BytesIO(file_bytes), data_only=True)
    except Exception as exc:  # noqa: BLE001
        raise BadRequestError(f"Không thể đọc tệp Excel (.xlsx): {exc}") from exc

    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise BadRequestError("Tệp Excel trống")

    col_map = _map_excel_columns(rows[0])
    if "student_code" not in col_map or "full_name" not in col_map:
        raise BadRequestError(
            "Thiếu cột bắt buộc 'Mã SV (*)' hoặc 'Họ và tên (*)'. Vui lòng dùng đúng biểu mẫu Excel."
        )

    sv_role = db.scalar(select(Role).where(Role.code == RoleCode.SINHVIEN.value))
    if sv_role is None:
        raise BadRequestError("Chưa khởi tạo vai trò SINHVIEN")

    total_rows = 0
    created_count = 0
    updated_count = 0
    skipped_count = 0
    errors: list[StudentImportError] = []

    for row_num, row in enumerate(rows[1:], start=2):
        if all(cell is None or str(cell).strip() == "" for cell in row):
            continue
        total_rows += 1
        raw_code = _cell_str(row, col_map.get("student_code"))
        raw_name = _cell_str(row, col_map.get("full_name"))

        try:
            student_code = validate_username(raw_code)
            full_name = validate_full_name(raw_name)
            email = validate_email(_cell_str(row, col_map.get("email")))
            phone = validate_phone(_cell_str(row, col_map.get("phone")))
            dob = _cell_str(row, col_map.get("date_of_birth")) or None
            gender = _cell_str(row, col_map.get("gender")) or None
            study_status = _parse_study_status(_cell_str(row, col_map.get("study_status")))
            note = _cell_str(row, col_map.get("note")) or None
            class_id = _resolve_class_for_import(
                db,
                _cell_str(row, col_map.get("class_code")),
                _cell_str(row, col_map.get("cohort_code")),
                _cell_str(row, col_map.get("major_code")),
            )

            existing_profile = db.scalar(
                select(StudentProfile).where(StudentProfile.student_code == student_code)
            )
            existing_user = db.scalar(select(User).where(User.username == student_code))

            if existing_user is not None and existing_user.role_code != RoleCode.SINHVIEN.value:
                raise BadRequestError(
                    f"Tên đăng nhập '{student_code}' thuộc vai trò {existing_user.role_code}, không phải Sinh viên"
                )

            if existing_profile is not None or existing_user is not None:
                if not update_existing:
                    skipped_count += 1
                    continue
                target_user = existing_user or existing_profile.user
                user_service._ensure_email_unique(db, email, target_user.id)
                target_user.full_name = full_name
                if email is not None:
                    target_user.email = email
                if phone is not None:
                    target_user.phone = phone

                if existing_profile is None:
                    existing_profile = StudentProfile(
                        user_id=target_user.id,
                        student_code=student_code,
                    )
                    db.add(existing_profile)
                if class_id is not None:
                    existing_profile.class_id = class_id
                if dob is not None:
                    existing_profile.date_of_birth = dob
                if gender is not None:
                    existing_profile.gender = gender
                existing_profile.study_status = study_status
                if note is not None:
                    existing_profile.note = note
                db.flush()
                updated_count += 1
            else:
                user_service._ensure_email_unique(db, email)
                new_user = User(
                    username=student_code,
                    password_hash=hash_password(settings.DEFAULT_PASSWORD),
                    full_name=full_name,
                    email=email,
                    phone=phone,
                    role_id=sv_role.id,
                    is_active=True,
                    must_change_password=True,
                )
                db.add(new_user)
                db.flush()
                db.add(
                    StudentProfile(
                        user_id=new_user.id,
                        student_code=student_code,
                        class_id=class_id,
                        date_of_birth=dob,
                        gender=gender,
                        study_status=study_status,
                        note=note,
                    )
                )
                db.flush()
                created_count += 1
        except (ValueError, BadRequestError, ConflictError) as exc:
            msg = exc.message if hasattr(exc, "message") else str(exc)
            errors.append(StudentImportError(row=row_num, student_code=raw_code, message=msg))

    db.commit()
    return StudentImportReport(
        total_rows=total_rows,
        created_count=created_count,
        updated_count=updated_count,
        skipped_count=skipped_count,
        errors=errors,
    )
