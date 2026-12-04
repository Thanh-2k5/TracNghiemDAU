"""Dịch vụ Phòng Đào tạo (3.1 - 3.4): Xét điều kiện dự thi, Lập/Chốt danh sách & Xuất Excel."""
from datetime import datetime
from io import BytesIO
from typing import Any, Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from server.core.constants import (
    DEFAULT_MIN_PROCESS_SCORE,
    STUDY_STATUS_LABELS,
    EligibilityItemStatus,
    EligibilityListStatus,
    RoleCode,
    StudyStatus,
)
from server.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from server.models import (
    CourseEnrollment,
    ExamCandidate,
    ExamEligibilityItem,
    ExamEligibilityList,
    ExamPeriod,
    ExamQuestion,
    ExamSession,
    StudentClass,
    StudentProfile,
    User,
)
from server.schemas.daotao import (
    EligibilityCheckSummary,
    EligibilityItemOut,
    EligibilityItemUpdate,
    EligibilityListCreate,
    EligibilityListDetailOut,
    EligibilityListOut,
    EligibilityListUpdate,
    EnrollmentOut,
    EnrollmentUpdate,
    EnrollmentUpsert,
    ExamPeriodCreate,
    ExamPeriodUpdate,
)


def _get_student_profile_map(db: Session, student_ids: list[int]) -> dict[int, StudentProfile]:
    if not student_ids:
        return {}
    profiles = db.scalars(
        select(StudentProfile).where(StudentProfile.user_id.in_(student_ids))
    ).unique().all()
    return {p.user_id: p for p in profiles}


def _serialize_enrollment(enr: CourseEnrollment, profile: Optional[StudentProfile]) -> EnrollmentOut:
    u = enr.student
    cls = profile.student_class if profile else None
    major = cls.major if cls else None
    study_status = profile.study_status if profile else StudyStatus.DANG_HOC.value
    return EnrollmentOut(
        id=enr.id,
        student_id=enr.student_id,
        student_code=profile.student_code if profile else (u.username if u else ""),
        full_name=u.full_name if u else "",
        class_code=cls.code if cls else "",
        major_code=major.code if major else "",
        study_status=study_status,
        study_status_label=STUDY_STATUS_LABELS.get(study_status, study_status),
        account_active=bool(u.is_active) if u else False,
        semester=enr.semester,
        subject_code=enr.subject_code,
        subject_name=enr.subject_name,
        credits=enr.credits,
        is_registered=enr.is_registered,
        process_score=enr.process_score,
        tuition_paid=enr.tuition_paid,
        is_eligible=enr.is_eligible,
        ineligible_reasons=enr.ineligible_reasons,
        eligibility_checked_at=enr.eligibility_checked_at,
    )


def _evaluate_enrollment_criteria(
    enr: CourseEnrollment,
    profile: Optional[StudentProfile],
    min_process_score: float,
) -> tuple[bool, list[str]]:
    """3.2.1 - Đối chiếu 4 tiêu chí: Trạng thái CTSV, Đăng ký tín chỉ, Điểm quá trình, Học phí."""
    reasons: list[str] = []
    u = enr.student
    study_status = profile.study_status if profile else StudyStatus.DANG_HOC.value

    if not u or not u.is_active:
        reasons.append("Tài khoản sinh viên đang bị khóa")
    if study_status != StudyStatus.DANG_HOC.value:
        label = STUDY_STATUS_LABELS.get(study_status, study_status)
        reasons.append(f"Trạng thái CTSV: {label}")
    if not enr.is_registered:
        reasons.append("Chưa đăng ký tín chỉ học phần")
    if enr.process_score is None:
        reasons.append("Chưa có điểm quá trình")
    elif enr.process_score < min_process_score:
        reasons.append(f"Điểm quá trình {enr.process_score:.1f} < {min_process_score:.1f}")
    if not enr.tuition_paid:
        reasons.append("Chưa hoàn thành học phí")

    return len(reasons) == 0, reasons


# ==================== 3.2 Quản lý học vụ & Kiểm tra điều kiện ====================
def list_subject_options(db: Session) -> list[dict[str, str]]:
    """Lấy danh sách các cặp mã/tên học phần và học kỳ hiện có."""
    seen: dict[str, str] = {}
    for code, name in db.execute(
        select(CourseEnrollment.subject_code, CourseEnrollment.subject_name).distinct()
    ):
        seen[code] = name
    for code, name in db.execute(
        select(ExamSession.subject_code, ExamSession.subject_name).distinct()
    ):
        seen.setdefault(code, name)
    return [{"subject_code": k, "subject_name": v} for k, v in sorted(seen.items())]


def list_semesters(db: Session) -> list[str]:
    sems = set(db.scalars(select(CourseEnrollment.semester).distinct()).all())
    sems.update(db.scalars(select(ExamPeriod.semester).distinct()).all())
    if not sems:
        sems.add("HK2-2025-2026")
    return sorted(sems, reverse=True)


def list_enrollments(
    db: Session,
    semester: Optional[str] = None,
    subject_code: Optional[str] = None,
    keyword: Optional[str] = None,
    class_id: Optional[int] = None,
    major_id: Optional[int] = None,
    eligible_only: Optional[bool] = None,
) -> list[EnrollmentOut]:
    stmt = (
        select(CourseEnrollment)
        .join(CourseEnrollment.student)
        .outerjoin(StudentProfile, StudentProfile.user_id == User.id)
        .outerjoin(StudentClass, StudentClass.id == StudentProfile.class_id)
    )
    if semester:
        stmt = stmt.where(CourseEnrollment.semester == semester)
    if subject_code:
        stmt = stmt.where(CourseEnrollment.subject_code == subject_code)
    if class_id is not None:
        stmt = stmt.where(StudentProfile.class_id == class_id)
    if major_id is not None:
        stmt = stmt.where(StudentClass.major_id == major_id)
    if eligible_only is not None:
        stmt = stmt.where(CourseEnrollment.is_eligible == eligible_only)
    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                User.username.ilike(like),
                User.full_name.ilike(like),
                CourseEnrollment.subject_code.ilike(like),
                CourseEnrollment.subject_name.ilike(like),
            )
        )
    rows = db.scalars(stmt.order_by(CourseEnrollment.subject_code, User.username)).unique().all()
    p_map = _get_student_profile_map(db, [r.student_id for r in rows])
    return [_serialize_enrollment(r, p_map.get(r.student_id)) for r in rows]


def upsert_enrollment(db: Session, data: EnrollmentUpsert) -> EnrollmentOut:
    student = db.get(User, data.student_id)
    if student is None or student.role_code != RoleCode.SINHVIEN.value:
        raise NotFoundError("Không tìm thấy sinh viên")

    sub_code = data.subject_code.strip().upper()
    sem = data.semester.strip()
    existing = db.scalar(
        select(CourseEnrollment).where(
            CourseEnrollment.student_id == data.student_id,
            CourseEnrollment.semester == sem,
            CourseEnrollment.subject_code == sub_code,
        )
    )
    if existing is None:
        existing = CourseEnrollment(
            student_id=data.student_id,
            semester=sem,
            subject_code=sub_code,
            subject_name=data.subject_name.strip(),
            credits=data.credits,
            is_registered=data.is_registered,
            process_score=data.process_score,
            tuition_paid=data.tuition_paid,
        )
        db.add(existing)
    else:
        existing.subject_name = data.subject_name.strip()
        existing.credits = data.credits
        existing.is_registered = data.is_registered
        existing.process_score = data.process_score
        existing.tuition_paid = data.tuition_paid

    db.flush()
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == existing.student_id))
    ok, reasons = _evaluate_enrollment_criteria(existing, profile, DEFAULT_MIN_PROCESS_SCORE)
    existing.is_eligible = ok
    existing.ineligible_reasons = "; ".join(reasons) if reasons else None
    existing.eligibility_checked_at = datetime.now()
    db.commit()
    db.refresh(existing)
    return _serialize_enrollment(existing, profile)


def update_enrollment(db: Session, enrollment_id: int, data: EnrollmentUpdate) -> EnrollmentOut:
    enr = db.get(CourseEnrollment, enrollment_id)
    if enr is None:
        raise NotFoundError("Không tìm thấy dữ liệu đăng ký học phần")
    enr.is_registered = data.is_registered
    enr.process_score = data.process_score
    enr.tuition_paid = data.tuition_paid
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == enr.student_id))
    ok, reasons = _evaluate_enrollment_criteria(enr, profile, DEFAULT_MIN_PROCESS_SCORE)
    enr.is_eligible = ok
    enr.ineligible_reasons = "; ".join(reasons) if reasons else None
    enr.eligibility_checked_at = datetime.now()
    db.commit()
    db.refresh(enr)
    return _serialize_enrollment(enr, profile)


def check_eligibility(
    db: Session,
    semester: Optional[str] = None,
    subject_code: Optional[str] = None,
    min_process_score: float = DEFAULT_MIN_PROCESS_SCORE,
    student_ids: Optional[list[int]] = None,
) -> EligibilityCheckSummary:
    """3.2.1 - Tự động đối chiếu trạng thái học tập, đăng ký tín chỉ, điểm quá trình, học phí."""
    stmt = select(CourseEnrollment).join(CourseEnrollment.student)
    if semester:
        stmt = stmt.where(CourseEnrollment.semester == semester)
    if subject_code:
        stmt = stmt.where(CourseEnrollment.subject_code == subject_code)
    if student_ids:
        stmt = stmt.where(CourseEnrollment.student_id.in_(student_ids))

    rows = db.scalars(stmt.order_by(CourseEnrollment.subject_code, User.username)).unique().all()
    p_map = _get_student_profile_map(db, [r.student_id for r in rows])

    now = datetime.now()
    eligible_count = 0
    ineligible_count = 0
    serialized: list[EnrollmentOut] = []

    for enr in rows:
        profile = p_map.get(enr.student_id)
        ok, reasons = _evaluate_enrollment_criteria(enr, profile, min_process_score)
        enr.is_eligible = ok
        enr.ineligible_reasons = "; ".join(reasons) if reasons else None
        enr.eligibility_checked_at = now
        if ok:
            eligible_count += 1
        else:
            ineligible_count += 1
        serialized.append(_serialize_enrollment(enr, profile))

    db.commit()
    return EligibilityCheckSummary(
        checked_count=len(rows),
        eligible_count=eligible_count,
        ineligible_count=ineligible_count,
        min_process_score=min_process_score,
        items=serialized,
    )


# ==================== 3.3 Kỳ thi & Danh sách dự thi ====================
def list_exam_periods(db: Session) -> list[ExamPeriod]:
    return list(db.scalars(select(ExamPeriod).order_by(ExamPeriod.id.desc())))


def create_exam_period(db: Session, data: ExamPeriodCreate) -> ExamPeriod:
    code = data.period_code.strip().upper()
    if db.scalar(select(ExamPeriod).where(ExamPeriod.period_code == code)) is not None:
        raise ConflictError(f"Mã kỳ thi '{code}' đã tồn tại")
    period = ExamPeriod(
        period_code=code,
        period_name=data.period_name.strip(),
        semester=data.semester.strip(),
        exam_type=data.exam_type.value,
        start_date=data.start_date.strip() if data.start_date else None,
        end_date=data.end_date.strip() if data.end_date else None,
        status=data.status.strip().upper(),
        description=data.description.strip() if data.description else None,
    )
    db.add(period)
    db.commit()
    db.refresh(period)
    return period


def update_exam_period(db: Session, period_id: int, data: ExamPeriodUpdate) -> ExamPeriod:
    period = db.get(ExamPeriod, period_id)
    if period is None:
        raise NotFoundError("Không tìm thấy kỳ thi")
    period.period_name = data.period_name.strip()
    period.semester = data.semester.strip()
    period.exam_type = data.exam_type.value
    period.start_date = data.start_date.strip() if data.start_date else None
    period.end_date = data.end_date.strip() if data.end_date else None
    period.status = data.status.strip().upper()
    period.description = data.description.strip() if data.description else None
    db.commit()
    db.refresh(period)
    return period


def list_exam_sessions_for_assignment(db: Session) -> list[dict[str, Any]]:
    sessions = db.scalars(select(ExamSession).order_by(ExamSession.exam_date.desc(), ExamSession.id.desc())).all()
    return [
        {
            "id": s.id,
            "exam_code": s.exam_code,
            "exam_name": s.exam_name,
            "subject_code": s.subject_code,
            "subject_name": s.subject_name,
            "exam_date": s.exam_date,
            "room_name": s.room_name,
            "status": s.status,
        }
        for s in sessions
    ]


def _serialize_item(item: ExamEligibilityItem, profile: Optional[StudentProfile]) -> EligibilityItemOut:
    u = item.student
    cls = profile.student_class if profile else None
    major = cls.major if cls else None
    cohort = cls.cohort if cls else None
    return EligibilityItemOut(
        id=item.id,
        eligibility_list_id=item.eligibility_list_id,
        student_id=item.student_id,
        student_code=profile.student_code if profile else (u.username if u else ""),
        full_name=u.full_name if u else "",
        date_of_birth=profile.date_of_birth if profile else None,
        gender=profile.gender if profile else None,
        class_code=cls.code if cls else "",
        major_code=major.code if major else "",
        major_name=major.name if major else "",
        cohort_code=cohort.code if cohort else "",
        exam_session_id=item.exam_session_id,
        exam_session_code=item.exam_session.exam_code if item.exam_session else None,
        enrollment_id=item.enrollment_id,
        eligibility_status=item.eligibility_status,
        study_status_snapshot=item.study_status_snapshot,
        process_score_snapshot=item.process_score_snapshot,
        tuition_paid_snapshot=item.tuition_paid_snapshot,
        is_registered_snapshot=item.is_registered_snapshot,
        note=item.note,
        created_at=item.created_at,
    )


def _serialize_list(el: ExamEligibilityList) -> EligibilityListOut:
    total = len(el.items)
    eligible = sum(
        1
        for i in el.items
        if i.eligibility_status in (EligibilityItemStatus.ELIGIBLE.value, EligibilityItemStatus.SPECIAL_APPROVED.value)
    )
    return EligibilityListOut(
        id=el.id,
        list_code=el.list_code,
        title=el.title,
        exam_period_id=el.exam_period_id,
        period_code=el.exam_period.period_code if el.exam_period else "",
        period_name=el.exam_period.period_name if el.exam_period else "",
        semester=el.exam_period.semester if el.exam_period else "",
        subject_code=el.subject_code,
        subject_name=el.subject_name,
        exam_session_id=el.exam_session_id,
        exam_session_code=el.exam_session.exam_code if el.exam_session else None,
        status=el.status,
        note=el.note,
        total_items=total,
        eligible_items=eligible,
        confirmed_at=el.confirmed_at,
        locked_at=el.locked_at,
        created_at=el.created_at,
    )


def _get_list_or_404(db: Session, list_id: int) -> ExamEligibilityList:
    el = db.get(ExamEligibilityList, list_id)
    if el is None:
        raise NotFoundError("Không tìm thấy danh sách dự thi")
    return el


def _ensure_list_editable(el: ExamEligibilityList) -> None:
    if el.status == EligibilityListStatus.LOCKED.value:
        raise ForbiddenError("Danh sách dự thi đã chốt khóa chính thức, không thể chỉnh sửa")


def list_eligibility_lists(
    db: Session,
    exam_period_id: Optional[int] = None,
    subject_code: Optional[str] = None,
    status: Optional[str] = None,
) -> list[EligibilityListOut]:
    stmt = select(ExamEligibilityList).order_by(ExamEligibilityList.id.desc())
    if exam_period_id:
        stmt = stmt.where(ExamEligibilityList.exam_period_id == exam_period_id)
    if subject_code:
        stmt = stmt.where(ExamEligibilityList.subject_code == subject_code)
    if status:
        stmt = stmt.where(ExamEligibilityList.status == status)
    lists = db.scalars(stmt).unique().all()
    return [_serialize_list(el) for el in lists]


def get_eligibility_list_detail(db: Session, list_id: int) -> EligibilityListDetailOut:
    el = _get_list_or_404(db, list_id)
    p_map = _get_student_profile_map(db, [i.student_id for i in el.items])
    base = _serialize_list(el)
    return EligibilityListDetailOut(
        **base.model_dump(),
        items=[_serialize_item(i, p_map.get(i.student_id)) for i in el.items],
    )


def create_eligibility_list(db: Session, actor: User, data: EligibilityListCreate) -> EligibilityListDetailOut:
    code = data.list_code.strip().upper()
    if db.scalar(select(ExamEligibilityList).where(ExamEligibilityList.list_code == code)) is not None:
        raise ConflictError(f"Mã danh sách '{code}' đã tồn tại")
    if db.get(ExamPeriod, data.exam_period_id) is None:
        raise NotFoundError("Không tìm thấy kỳ thi")
    if data.exam_session_id is not None and db.get(ExamSession, data.exam_session_id) is None:
        raise NotFoundError("Không tìm thấy ca thi được gán")

    el = ExamEligibilityList(
        list_code=code,
        title=data.title.strip(),
        exam_period_id=data.exam_period_id,
        subject_code=data.subject_code.strip().upper(),
        subject_name=data.subject_name.strip(),
        exam_session_id=data.exam_session_id,
        status=EligibilityListStatus.DRAFT.value,
        note=data.note.strip() if data.note else None,
        created_by=actor.id,
    )
    db.add(el)
    db.commit()
    db.refresh(el)
    return get_eligibility_list_detail(db, el.id)


def update_eligibility_list(db: Session, list_id: int, data: EligibilityListUpdate) -> EligibilityListDetailOut:
    el = _get_list_or_404(db, list_id)
    _ensure_list_editable(el)
    if db.get(ExamPeriod, data.exam_period_id) is None:
        raise NotFoundError("Không tìm thấy kỳ thi")
    if data.exam_session_id is not None and db.get(ExamSession, data.exam_session_id) is None:
        raise NotFoundError("Không tìm thấy ca thi được gán")

    el.title = data.title.strip()
    el.exam_period_id = data.exam_period_id
    el.subject_code = data.subject_code.strip().upper()
    el.subject_name = data.subject_name.strip()
    el.exam_session_id = data.exam_session_id
    el.note = data.note.strip() if data.note else None
    db.commit()
    db.refresh(el)
    return get_eligibility_list_detail(db, el.id)


def delete_eligibility_list(db: Session, list_id: int) -> None:
    el = _get_list_or_404(db, list_id)
    _ensure_list_editable(el)
    db.delete(el)
    db.commit()


def _create_or_skip_item(
    db: Session,
    el: ExamEligibilityList,
    student: User,
    profile: Optional[StudentProfile],
    enr: Optional[CourseEnrollment],
    actor: User,
    exam_session_id: Optional[int],
    note: Optional[str],
    min_process_score: float = DEFAULT_MIN_PROCESS_SCORE,
) -> bool:
    exists = db.scalar(
        select(ExamEligibilityItem.id).where(
            ExamEligibilityItem.eligibility_list_id == el.id,
            ExamEligibilityItem.student_id == student.id,
        )
    )
    if exists is not None:
        return False

    if enr is not None:
        ok, reasons = _evaluate_enrollment_criteria(enr, profile, min_process_score)
        status = EligibilityItemStatus.ELIGIBLE.value if ok else EligibilityItemStatus.INELIGIBLE.value
        auto_note = "Đủ điều kiện dự thi" if ok else "; ".join(reasons)
        study_snap = profile.study_status if profile else StudyStatus.DANG_HOC.value
        score_snap = enr.process_score
        paid_snap = enr.tuition_paid
        reg_snap = enr.is_registered
    else:
        study_snap = profile.study_status if profile else StudyStatus.DANG_HOC.value
        ok = bool(student.is_active and study_snap == StudyStatus.DANG_HOC.value)
        status = EligibilityItemStatus.ELIGIBLE.value if ok else EligibilityItemStatus.INELIGIBLE.value
        auto_note = (
            "Thêm thủ công (chưa có dữ liệu đăng ký tín chỉ)"
            if ok
            else f"Không đủ điều kiện ({STUDY_STATUS_LABELS.get(study_snap, study_snap)})"
        )
        score_snap = None
        paid_snap = None
        reg_snap = None

    db.add(
        ExamEligibilityItem(
            eligibility_list_id=el.id,
            student_id=student.id,
            exam_session_id=exam_session_id if exam_session_id is not None else el.exam_session_id,
            enrollment_id=enr.id if enr else None,
            eligibility_status=status,
            study_status_snapshot=study_snap,
            process_score_snapshot=score_snap,
            tuition_paid_snapshot=paid_snap,
            is_registered_snapshot=reg_snap,
            note=note.strip() if note else auto_note,
            added_by=actor.id,
        )
    )
    return True


def add_students_to_list(
    db: Session,
    actor: User,
    list_id: int,
    student_ids: list[int],
    exam_session_id: Optional[int] = None,
    note: Optional[str] = None,
) -> tuple[EligibilityListDetailOut, int]:
    el = _get_list_or_404(db, list_id)
    _ensure_list_editable(el)
    if exam_session_id is not None and db.get(ExamSession, exam_session_id) is None:
        raise NotFoundError("Không tìm thấy ca thi được gán")

    semester = el.exam_period.semester if el.exam_period else None
    p_map = _get_student_profile_map(db, student_ids)
    added = 0
    for sid in student_ids:
        stu = db.get(User, sid)
        if stu is None or stu.role_code != RoleCode.SINHVIEN.value:
            continue
        enr_stmt = select(CourseEnrollment).where(
            CourseEnrollment.student_id == sid,
            CourseEnrollment.subject_code == el.subject_code,
        )
        if semester:
            enr_stmt = enr_stmt.where(CourseEnrollment.semester == semester)
        enr = db.scalar(enr_stmt)
        if _create_or_skip_item(db, el, stu, p_map.get(sid), enr, actor, exam_session_id, note):
            added += 1

    db.commit()
    return get_eligibility_list_detail(db, el.id), added


def populate_eligible_students(
    db: Session,
    actor: User,
    list_id: int,
    min_process_score: float = DEFAULT_MIN_PROCESS_SCORE,
) -> tuple[EligibilityListDetailOut, int]:
    """3.3.1 - Tự động nạp tất cả sinh viên đủ điều kiện (theo 3.2.1) vào danh sách dự thi."""
    el = _get_list_or_404(db, list_id)
    _ensure_list_editable(el)

    semester = el.exam_period.semester if el.exam_period else None
    stmt = select(CourseEnrollment).where(CourseEnrollment.subject_code == el.subject_code)
    if semester:
        stmt = stmt.where(CourseEnrollment.semester == semester)
    enrollments = db.scalars(stmt).unique().all()
    p_map = _get_student_profile_map(db, [e.student_id for e in enrollments])

    added = 0
    now = datetime.now()
    for enr in enrollments:
        profile = p_map.get(enr.student_id)
        ok, reasons = _evaluate_enrollment_criteria(enr, profile, min_process_score)
        enr.is_eligible = ok
        enr.ineligible_reasons = "; ".join(reasons) if reasons else None
        enr.eligibility_checked_at = now
        if not ok:
            continue
        if _create_or_skip_item(
            db, el, enr.student, profile, enr, actor, el.exam_session_id, "Đủ điều kiện dự thi", min_process_score
        ):
            added += 1

    db.commit()
    return get_eligibility_list_detail(db, el.id), added


def update_eligibility_item(
    db: Session,
    list_id: int,
    item_id: int,
    data: EligibilityItemUpdate,
) -> EligibilityListDetailOut:
    el = _get_list_or_404(db, list_id)
    _ensure_list_editable(el)
    item = db.get(ExamEligibilityItem, item_id)
    if item is None or item.eligibility_list_id != list_id:
        raise NotFoundError("Không tìm thấy sinh viên trong danh sách dự thi")
    if data.exam_session_id is not None and db.get(ExamSession, data.exam_session_id) is None:
        raise NotFoundError("Không tìm thấy ca thi được gán")

    item.eligibility_status = data.eligibility_status.value
    item.exam_session_id = data.exam_session_id
    item.note = data.note.strip() if data.note else None
    db.commit()
    return get_eligibility_list_detail(db, list_id)


def remove_eligibility_item(db: Session, list_id: int, item_id: int) -> EligibilityListDetailOut:
    el = _get_list_or_404(db, list_id)
    _ensure_list_editable(el)
    item = db.get(ExamEligibilityItem, item_id)
    if item is None or item.eligibility_list_id != list_id:
        raise NotFoundError("Không tìm thấy sinh viên trong danh sách dự thi")
    db.delete(item)
    db.commit()
    return get_eligibility_list_detail(db, list_id)


def _sync_eligible_to_exam_sessions(db: Session, el: ExamEligibilityList) -> int:
    """Đồng bộ sinh viên đủ điều kiện sang bảng exam_candidates nếu có gán ca thi."""
    synced = 0
    for item in el.items:
        if item.eligibility_status not in (
            EligibilityItemStatus.ELIGIBLE.value,
            EligibilityItemStatus.SPECIAL_APPROVED.value,
        ):
            continue
        target_session_id = item.exam_session_id or el.exam_session_id
        if not target_session_id:
            continue
        exists = db.scalar(
            select(ExamCandidate.id).where(
                ExamCandidate.exam_session_id == target_session_id,
                ExamCandidate.student_id == item.student_id,
            )
        )
        if exists is not None:
            continue
        q_count = db.scalar(
            select(func.count(ExamQuestion.id)).where(ExamQuestion.exam_session_id == target_session_id)
        ) or 0
        db.add(
            ExamCandidate(
                exam_session_id=target_session_id,
                student_id=item.student_id,
                status="WAITING",
                attendance="PRESENT",
                total_questions=int(q_count),
                max_score=10.0,
            )
        )
        synced += 1
    return synced


def confirm_eligibility_list(db: Session, actor: User, list_id: int) -> EligibilityListDetailOut:
    """3.3.1 - Xác nhận danh sách dự thi (DRAFT -> CONFIRMED)."""
    el = _get_list_or_404(db, list_id)
    _ensure_list_editable(el)
    if not el.items:
        raise BadRequestError("Danh sách dự thi đang trống, vui lòng thêm sinh viên trước khi xác nhận")
    el.status = EligibilityListStatus.CONFIRMED.value
    el.confirmed_by = actor.id
    el.confirmed_at = datetime.now()
    db.commit()
    return get_eligibility_list_detail(db, list_id)


def lock_eligibility_list(db: Session, actor: User, list_id: int) -> EligibilityListDetailOut:
    """3.3.1 - Chốt khóa trạng thái danh sách chính thức (LOCKED) & đồng bộ ca thi."""
    el = _get_list_or_404(db, list_id)
    if el.status == EligibilityListStatus.LOCKED.value:
        raise BadRequestError("Danh sách dự thi đã được chốt khóa trước đó")
    if not el.items:
        raise BadRequestError("Danh sách dự thi đang trống, không thể chốt khóa")

    if el.confirmed_at is None:
        el.confirmed_by = actor.id
        el.confirmed_at = datetime.now()
    el.status = EligibilityListStatus.LOCKED.value
    el.locked_by = actor.id
    el.locked_at = datetime.now()
    _sync_eligible_to_exam_sessions(db, el)
    db.commit()
    return get_eligibility_list_detail(db, list_id)


# ==================== 3.4 Tra cứu & Xuất Excel danh sách ====================
def query_approved_candidates(
    db: Session,
    exam_period_id: Optional[int] = None,
    subject_code: Optional[str] = None,
    list_id: Optional[int] = None,
    list_status: Optional[str] = None,
    eligible_only: bool = True,
    keyword: Optional[str] = None,
) -> list[dict[str, Any]]:
    """3.4.1 - Tra cứu danh sách sinh viên đủ điều kiện dự thi theo kỳ thi, môn học."""
    stmt = (
        select(ExamEligibilityItem)
        .join(ExamEligibilityItem.eligibility_list)
        .join(ExamEligibilityItem.student)
    )
    if list_id:
        stmt = stmt.where(ExamEligibilityItem.eligibility_list_id == list_id)
    if exam_period_id:
        stmt = stmt.where(ExamEligibilityList.exam_period_id == exam_period_id)
    if subject_code:
        stmt = stmt.where(ExamEligibilityList.subject_code == subject_code)
    if list_status:
        stmt = stmt.where(ExamEligibilityList.status == list_status)
    if eligible_only:
        stmt = stmt.where(
            ExamEligibilityItem.eligibility_status.in_(
                [EligibilityItemStatus.ELIGIBLE.value, EligibilityItemStatus.SPECIAL_APPROVED.value]
            )
        )
    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        stmt = stmt.where(or_(User.username.ilike(like), User.full_name.ilike(like)))

    items = db.scalars(stmt.order_by(ExamEligibilityList.subject_code, User.username)).unique().all()
    p_map = _get_student_profile_map(db, [i.student_id for i in items])

    results: list[dict[str, Any]] = []
    for item in items:
        el = item.eligibility_list
        profile = p_map.get(item.student_id)
        cls = profile.student_class if profile else None
        major = cls.major if cls else None
        cohort = cls.cohort if cls else None
        results.append({
            "item_id": item.id,
            "list_id": el.id,
            "list_code": el.list_code,
            "list_title": el.title,
            "list_status": el.status,
            "period_code": el.exam_period.period_code if el.exam_period else "",
            "period_name": el.exam_period.period_name if el.exam_period else "",
            "subject_code": el.subject_code,
            "subject_name": el.subject_name,
            "exam_session_code": item.exam_session.exam_code if item.exam_session else (
                el.exam_session.exam_code if el.exam_session else ""
            ),
            "student_id": item.student_id,
            "student_code": profile.student_code if profile else item.student.username,
            "full_name": item.student.full_name,
            "date_of_birth": profile.date_of_birth if profile else "",
            "gender": profile.gender if profile else "",
            "class_code": cls.code if cls else "",
            "major_name": major.name if major else "",
            "cohort_code": cohort.code if cohort else "",
            "study_status": item.study_status_snapshot or (profile.study_status if profile else ""),
            "process_score": item.process_score_snapshot,
            "tuition_paid": item.tuition_paid_snapshot,
            "eligibility_status": item.eligibility_status,
            "note": item.note or "",
        })
    return results


def export_eligibility_excel(
    db: Session,
    exam_period_id: Optional[int] = None,
    subject_code: Optional[str] = None,
    list_id: Optional[int] = None,
    list_status: Optional[str] = None,
    eligible_only: bool = True,
    keyword: Optional[str] = None,
) -> tuple[bytes, str]:
    """3.4.1 - Xuất danh sách sinh viên đủ điều kiện dự thi ra tệp Excel (.xlsx)."""
    rows = query_approved_candidates(
        db,
        exam_period_id=exam_period_id,
        subject_code=subject_code,
        list_id=list_id,
        list_status=list_status,
        eligible_only=eligible_only,
        keyword=keyword,
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "DanhSachDuThi"

    ws.merge_cells("A1:K1")
    ws["A1"] = "TRƯỜNG ĐẠI HỌC KIẾN TRÚC ĐÀ NẴNG (DAU) - DANH SÁCH SINH VIÊN DỰ THI"
    ws["A1"].font = Font(size=13, bold=True, color="0F172A")
    ws["A1"].alignment = Alignment(horizontal="center")

    period_label = rows[0]["period_name"] if rows else "Tất cả kỳ thi"
    sub_label = f"{rows[0]['subject_code']} - {rows[0]['subject_name']}" if (rows and subject_code) else (
        subject_code or "Tất cả học phần"
    )
    ws.merge_cells("A2:K2")
    ws["A2"] = f"Kỳ thi: {period_label} | Môn học: {sub_label} | Thời gian xuất: {datetime.now():%d/%m/%Y %H:%M}"
    ws["A2"].alignment = Alignment(horizontal="center")

    headers = [
        "STT",
        "Mã SV",
        "Họ và tên",
        "Ngày sinh",
        "Lớp",
        "Ngành",
        "Môn học",
        "Mã ca thi",
        "Điểm QT",
        "Tư cách dự thi",
        "Trạng thái DS",
    ]
    ws.append([])
    ws.append(headers)
    header_row = 4
    fill = PatternFill(start_color="0F766E", end_color="0F766E", fill_type="solid")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=header_row, column=col_idx)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center")

    status_vi = {
        EligibilityItemStatus.ELIGIBLE.value: "Đủ điều kiện",
        EligibilityItemStatus.INELIGIBLE.value: "Không đủ điều kiện",
        EligibilityItemStatus.SPECIAL_APPROVED.value: "Duyệt đặc cách",
    }
    list_status_vi = {
        EligibilityListStatus.DRAFT.value: "Nháp",
        EligibilityListStatus.CONFIRMED.value: "Đã xác nhận",
        EligibilityListStatus.LOCKED.value: "Đã chốt khóa",
    }

    for idx, r in enumerate(rows, start=1):
        ws.append([
            idx,
            r["student_code"],
            r["full_name"],
            r["date_of_birth"] or "",
            r["class_code"],
            r["major_name"],
            f"{r['subject_code']} - {r['subject_name']}",
            r["exam_session_code"] or "--",
            r["process_score"] if r["process_score"] is not None else "--",
            status_vi.get(r["eligibility_status"], r["eligibility_status"]),
            list_status_vi.get(r["list_status"], r["list_status"]),
        ])

    ws.append([])
    ws.append([f"Tổng số thí sinh trong danh sách: {len(rows)}"])

    widths = [7, 14, 26, 14, 12, 24, 28, 18, 10, 18, 16]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[chr(64 + i)].width = w

    buf = BytesIO()
    wb.save(buf)
    tag = subject_code or "TongHop"
    filename = f"DanhSachDuThi_{tag}_{datetime.now():%Y%m%d}.xlsx"
    return buf.getvalue(), filename
