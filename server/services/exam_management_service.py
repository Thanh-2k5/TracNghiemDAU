"""Nghiệp vụ tổ chức ca thi, phòng thi, kỳ thi và sinh đề tự động."""
from datetime import datetime
import json
import random
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.core.constants import RoleCode
from server.core.exceptions import BadRequestError, NotFoundError
from server.models import (
    ExamCandidate,
    ExamCandidatePaper,
    ExamEligibility,
    ExamEligibilityItem,
    ExamEligibilityList,
    ExamMatrixRule,
    ExamPaperQuestion,
    ExamPeriod,
    ExamPeriodSession,
    ExamQuestion,
    ExamRoom,
    ExamRoomSession,
    ExamSession,
    Question,
    QuestionBank,
    Role,
    StudentAnswer,
    Subject,
    User,
)
from server.services.exam_service import _serialize_candidate, _serialize_exam_session


def _sync_eligibility_from_daotao(db: Session, subject_code: str) -> None:
    """Đồng bộ tự động danh sách đủ điều kiện dự thi đã duyệt/chốt từ Phòng Đào tạo (3.3.1 -> 5.3.1)."""
    if not subject_code:
        return
    approved_student_ids = set(
        db.scalars(
            select(ExamEligibilityItem.student_id)
            .join(ExamEligibilityList, ExamEligibilityList.id == ExamEligibilityItem.eligibility_list_id)
            .where(
                ExamEligibilityList.subject_code == subject_code,
                ExamEligibilityList.status.in_(("CONFIRMED", "LOCKED")),
                ExamEligibilityItem.eligibility_status == "ELIGIBLE",
            )
        ).all()
    )
    if not approved_student_ids:
        return
    existing_ids = set(
        db.scalars(select(ExamEligibility.student_id).where(ExamEligibility.subject_code == subject_code)).all()
    )
    added = False
    for sid in approved_student_ids - existing_ids:
        db.add(ExamEligibility(student_id=sid, subject_code=subject_code, is_eligible=True))
        added = True
    if added:
        db.flush()


_KHOA_TYPE_MAP = {
    "Single Choice": "SINGLE_CHOICE",
    "True/False": "TRUE_FALSE",
    "Multiple Choice": "MULTIPLE_CHOICE",
    "Matching": "MATCHING",
    "Drag & Drop": "DRAG_DROP",
    "List": "LIST",
    "Fill in the Blank": "FILL_IN_BLANK",
}


def _sync_question_bank_from_khoa(db: Session, subject_code: str | None = None) -> None:
    """Đồng bộ tự động câu hỏi đang hoạt động từ Ngân hàng câu hỏi của Khoa (4.3 -> 5.5)."""
    stmt = select(Question, Subject.code).join(Subject, Subject.id == Question.subject_id).where(
        Question.is_active.is_(True), Subject.is_active.is_(True)
    )
    if subject_code:
        stmt = stmt.where(Subject.code == subject_code)
    rows = db.execute(stmt).all()
    if not rows:
        return
    existing_pairs = {
        (qb.subject_code, qb.content)
        for qb in db.scalars(select(QuestionBank)).all()
    }
    added = False
    for q, sub_code in rows:
        if (sub_code, q.content) in existing_pairs:
            continue
        norm_type = _KHOA_TYPE_MAP.get(q.question_type, q.question_type)
        db.add(
            QuestionBank(
                subject_code=sub_code,
                question_type=norm_type,
                difficulty=q.difficulty,
                content=q.content,
                options_json=json.dumps(q.options, ensure_ascii=False) if q.options is not None else None,
                correct_answer_json=json.dumps(q.answer, ensure_ascii=False),
                points=1.0,
                is_active=True,
            )
        )
        existing_pairs.add((sub_code, q.content))
        added = True
    if added:
        db.flush()


def _period_or_404(db: Session, period_id: int) -> ExamPeriod:
    period = db.get(ExamPeriod, period_id)
    if period is None:
        raise NotFoundError("Không tìm thấy kỳ thi")
    return period


def _room_or_404(db: Session, room_id: int) -> ExamRoom:
    room = db.get(ExamRoom, room_id)
    if room is None:
        raise NotFoundError("Không tìm thấy phòng thi")
    return room


def _session_or_404(db: Session, session_id: int) -> ExamSession:
    session = db.get(ExamSession, session_id)
    if session is None:
        raise NotFoundError("Không tìm thấy ca thi")
    return session


def _serialize_period(period: ExamPeriod) -> dict[str, Any]:
    return {
        "id": period.id,
        "name": period.name,
        "exam_type": period.exam_type,
        "status": period.status,
        "start_date": period.start_date,
        "end_date": period.end_date,
    }


def _validate_period_dates(payload: dict[str, Any]) -> None:
    start = payload.get("start_date")
    end = payload.get("end_date")
    for value in (start, end):
        if value:
            try:
                datetime.strptime(value, "%Y-%m-%d")
            except ValueError as exc:
                raise BadRequestError("Ngày kỳ thi không đúng định dạng YYYY-MM-DD") from exc
    if start and end:
        if datetime.strptime(start, "%Y-%m-%d") > datetime.strptime(end, "%Y-%m-%d"):
            raise BadRequestError("Ngày kết thúc kỳ thi phải sau hoặc bằng ngày bắt đầu")


def _validate_period_window(period: ExamPeriod, exam_date: str) -> None:
    if period.start_date and exam_date < period.start_date:
        raise BadRequestError("Ngày thi nằm trước thời gian của kỳ thi")
    if period.end_date and exam_date > period.end_date:
        raise BadRequestError("Ngày thi nằm sau thời gian của kỳ thi")


def _serialize_room(db: Session, room: ExamRoom) -> dict[str, Any]:
    assignments = db.scalars(
        select(ExamRoomSession).where(ExamRoomSession.room_id == room.id)
    ).all()
    return {
        "id": room.id,
        "room_code": room.room_code,
        "room_name": room.room_name,
        "capacity": room.capacity,
        "is_online": room.is_online,
        "status": room.status,
        "exam_session_ids": [link.exam_session_id for link in assignments],
    }


def list_periods(db: Session) -> list[dict[str, Any]]:
    return [_serialize_period(p) for p in db.scalars(select(ExamPeriod).order_by(ExamPeriod.id.desc())).all()]


def create_period(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    _validate_period_dates(payload)
    period = ExamPeriod(**payload)
    db.add(period)
    db.flush()
    return _serialize_period(period)


def update_period(db: Session, period_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    period = _period_or_404(db, period_id)
    _validate_period_dates({
        "start_date": payload.get("start_date", period.start_date),
        "end_date": payload.get("end_date", period.end_date),
    })
    for key, value in payload.items():
        setattr(period, key, value)
    db.flush()
    return _serialize_period(period)


def delete_period(db: Session, period_id: int) -> None:
    db.delete(_period_or_404(db, period_id))


def list_rooms(db: Session) -> list[dict[str, Any]]:
    return [_serialize_room(db, r) for r in db.scalars(select(ExamRoom).order_by(ExamRoom.room_code)).all()]


def create_room(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    if db.scalar(select(ExamRoom.id).where(ExamRoom.room_code == payload["room_code"])):
        raise BadRequestError("Mã phòng thi đã tồn tại")
    room = ExamRoom(**payload)
    db.add(room)
    db.flush()
    return _serialize_room(db, room)


def update_room(db: Session, room_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    room = _room_or_404(db, room_id)
    if "room_code" in payload:
        duplicate = db.scalar(
            select(ExamRoom.id).where(
                ExamRoom.room_code == payload["room_code"],
                ExamRoom.id != room_id,
            )
        )
        if duplicate:
            raise BadRequestError("Mã phòng thi đã tồn tại")
    if "capacity" in payload:
        links = db.scalars(
            select(ExamRoomSession).where(ExamRoomSession.room_id == room_id)
        ).all()
        for link in links:
            candidate_count = len(
                db.scalars(
                    select(ExamCandidate.id).where(ExamCandidate.exam_session_id == link.exam_session_id)
                ).all()
            )
            if candidate_count > payload["capacity"]:
                raise BadRequestError("Sức chứa mới nhỏ hơn sĩ số của ca thi đã được gán")
    for key, value in payload.items():
        setattr(room, key, value)
    db.flush()
    return _serialize_room(db, room)


def delete_room(db: Session, room_id: int) -> None:
    room = _room_or_404(db, room_id)
    if db.scalar(select(ExamRoomSession.id).where(ExamRoomSession.room_id == room_id)):
        raise BadRequestError("Không thể xóa phòng đã được gán ca thi; hãy hủy trạng thái phòng thay thế")
    db.delete(room)


def list_exam_sessions(db: Session) -> list[dict[str, Any]]:
    result = []
    for exam in db.scalars(select(ExamSession).order_by(ExamSession.exam_date.desc(), ExamSession.id.desc())).all():
        item = _serialize_exam_session(exam)
        period_link = db.scalar(select(ExamPeriodSession).where(ExamPeriodSession.exam_session_id == exam.id))
        room_link = db.scalar(select(ExamRoomSession).where(ExamRoomSession.exam_session_id == exam.id))
        item["period_id"] = period_link.period_id if period_link else None
        item["period_name"] = db.get(ExamPeriod, period_link.period_id).name if period_link else None
        room = db.get(ExamRoom, room_link.room_id) if room_link else None
        item["room_id"] = room.id if room else None
        item["room_capacity"] = room.capacity if room else None
        item["room_status"] = room.status if room else None
        item["candidate_count"] = len(
            db.scalars(select(ExamCandidate.id).where(ExamCandidate.exam_session_id == exam.id)).all()
        )
        result.append(item)
    return result


def _validate_time_values(payload: dict[str, Any], exam: ExamSession | None = None) -> tuple[str, str, str]:
    exam_date = payload.get("exam_date", exam.exam_date if exam else None)
    start = payload.get("start_time_str", exam.start_time_str if exam else None)
    end = payload.get("end_time_str", exam.end_time_str if exam else None)
    try:
        datetime.strptime(str(exam_date), "%Y-%m-%d")
        start_time = datetime.strptime(str(start), "%H:%M")
        end_time = datetime.strptime(str(end), "%H:%M")
    except ValueError as exc:
        raise BadRequestError("Ngày thi hoặc khung giờ không đúng định dạng") from exc
    if end_time <= start_time:
        raise BadRequestError("Giờ kết thúc phải sau giờ bắt đầu")
    return str(exam_date), str(start), str(end)


def _validate_room_schedule(
    db: Session,
    room_id: int,
    exam_date: str,
    start: str,
    end: str,
    session_id: int | None = None,
) -> ExamRoom:
    room = _room_or_404(db, room_id)
    if room.status != "ACTIVE" or not room.is_online:
        raise BadRequestError("Phòng thi đang hủy hoặc ngoại tuyến")
    links = db.scalars(select(ExamRoomSession).where(ExamRoomSession.room_id == room_id)).all()
    for link in links:
        if session_id is not None and link.exam_session_id == session_id:
            continue
        other = db.get(ExamSession, link.exam_session_id)
        if (
            other
            and other.exam_date == exam_date
            and start < other.end_time_str
            and end > other.start_time_str
        ):
            raise BadRequestError("Phòng đã có ca thi trùng khung giờ")
    return room


def create_exam_session(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    exam_date, start, end = _validate_time_values(payload)
    period = _period_or_404(db, payload["period_id"])
    if period.status != "OPEN":
        raise BadRequestError("Không thể thêm ca thi vào kỳ thi đã đóng")
    _validate_period_window(period, exam_date)
    room = _validate_room_schedule(db, payload["room_id"], exam_date, start, end)
    if db.scalar(select(ExamSession.id).where(ExamSession.exam_code == payload["exam_code"])):
        raise BadRequestError("Mã ca thi đã tồn tại")
    if payload.get("proctor_id") is not None:
        _validate_proctor(db, payload["proctor_id"])
    _validate_proctor_schedule(
        db, payload.get("proctor_id"), exam_date, start, end
    )

    exam = ExamSession(
        exam_code=payload["exam_code"],
        exam_name=payload["exam_name"],
        subject_code=payload["subject_code"],
        subject_name=payload["subject_name"],
        exam_date=exam_date,
        start_time_str=start,
        end_time_str=end,
        duration_minutes=payload["duration_minutes"],
        room_name=room.room_name,
        proctor_id=payload.get("proctor_id"),
    )
    db.add(exam)
    db.flush()
    db.add(ExamPeriodSession(period_id=period.id, exam_session_id=exam.id))
    db.add(ExamRoomSession(room_id=room.id, exam_session_id=exam.id))
    db.flush()
    return next(item for item in list_exam_sessions(db) if item["id"] == exam.id)


def update_exam_session(db: Session, session_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    exam = _session_or_404(db, session_id)
    if exam.status != "WAITING":
        raise BadRequestError("Chỉ được sửa ca thi đang chờ")
    exam_date, start, end = _validate_time_values(payload, exam)
    if "period_id" in payload:
        period = _period_or_404(db, payload["period_id"])
        if period.status != "OPEN":
            raise BadRequestError("Không thể xếp ca vào kỳ thi đã đóng")
        _validate_period_window(period, exam_date)
        link = db.scalar(select(ExamPeriodSession).where(ExamPeriodSession.exam_session_id == session_id))
        if link:
            link.period_id = period.id
        else:
            db.add(ExamPeriodSession(period_id=period.id, exam_session_id=session_id))
    else:
        period_link = db.scalar(
            select(ExamPeriodSession).where(ExamPeriodSession.exam_session_id == session_id)
        )
        if period_link:
            period = _period_or_404(db, period_link.period_id)
            _validate_period_window(period, exam_date)
            if (
                period.status != "OPEN"
                and any(key in payload for key in ("exam_date", "start_time_str", "end_time_str"))
            ):
                raise BadRequestError("Không thể đổi lịch ca thi trong kỳ thi đã đóng")
    room_link = db.scalar(select(ExamRoomSession).where(ExamRoomSession.exam_session_id == session_id))
    room_id = payload.get("room_id", room_link.room_id if room_link else None)
    room = None
    if room_id is not None:
        room = _validate_room_schedule(db, room_id, exam_date, start, end, session_id)
    room_link = db.scalar(select(ExamRoomSession).where(ExamRoomSession.exam_session_id == session_id))
    if room is not None:
        if room_link:
            room_link.room_id = room.id
        else:
            db.add(ExamRoomSession(room_id=room.id, exam_session_id=session_id))
        exam.room_name = room.room_name
        candidates = db.scalars(select(ExamCandidate).where(ExamCandidate.exam_session_id == session_id)).all()
        if len(candidates) > room.capacity:
            raise BadRequestError("Số thí sinh hiện tại vượt sức chứa phòng")
    proctor_id = payload.get("proctor_id", exam.proctor_id)
    if proctor_id is not None:
        _validate_proctor(db, proctor_id)
    _validate_proctor_schedule(db, proctor_id, exam_date, start, end, session_id)
    if "exam_code" in payload:
        duplicate = db.scalar(
            select(ExamSession.id).where(
                ExamSession.exam_code == payload["exam_code"],
                ExamSession.id != session_id,
            )
        )
        if duplicate:
            raise BadRequestError("Mã ca thi đã tồn tại")
    if payload.get("subject_code") and payload["subject_code"] != exam.subject_code:
        current_candidates = db.scalars(
            select(ExamCandidate.student_id).where(ExamCandidate.exam_session_id == session_id)
        ).all()
        eligible = set(db.scalars(
            select(ExamEligibility.student_id).where(
                ExamEligibility.subject_code == payload["subject_code"],
                ExamEligibility.is_eligible.is_(True),
                ExamEligibility.student_id.in_(current_candidates),
            )
        ).all()) if current_candidates else set()
        if eligible != set(current_candidates):
            raise BadRequestError("Các thí sinh hiện tại chưa đủ điều kiện cho môn học mới")
    for key in ("exam_code", "exam_name", "subject_code", "subject_name", "duration_minutes", "proctor_id"):
        if key in payload:
            setattr(exam, key, payload[key])
    exam.exam_date, exam.start_time_str, exam.end_time_str = exam_date, start, end
    db.flush()
    return next(item for item in list_exam_sessions(db) if item["id"] == exam.id)


def delete_exam_session(db: Session, session_id: int) -> None:
    exam = _session_or_404(db, session_id)
    if exam.status != "WAITING":
        raise BadRequestError("Chỉ được xóa ca thi đang chờ")
    db.delete(exam)


def _validate_proctor(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if not user or not user.is_active or user.role_code != RoleCode.COITHI.value:
        raise BadRequestError("Tài khoản cán bộ coi thi không hợp lệ hoặc đã khóa")
    return user


def _validate_proctor_schedule(
    db: Session,
    proctor_id: int | None,
    exam_date: str,
    start: str,
    end: str,
    session_id: int | None = None,
) -> None:
    if proctor_id is None:
        return
    assignments = db.scalars(
        select(ExamSession).where(ExamSession.proctor_id == proctor_id)
    ).all()
    for other in assignments:
        if session_id is not None and other.id == session_id:
            continue
        if (
            other.exam_date == exam_date
            and start < other.end_time_str
            and end > other.start_time_str
            and other.status != "FINISHED"
        ):
            raise BadRequestError("Cán bộ coi thi đã được phân công ca trùng khung giờ")


def list_proctors(db: Session) -> list[dict[str, Any]]:
    role = db.scalar(select(Role).where(Role.code == RoleCode.COITHI.value))
    if role is None:
        return []
    return [
        {"id": u.id, "username": u.username, "full_name": u.full_name}
        for u in db.scalars(select(User).where(User.role_id == role.id, User.is_active.is_(True)).order_by(User.full_name)).all()
    ]


def list_students_for_session(db: Session, session_id: int) -> dict[str, Any]:
    exam = _session_or_404(db, session_id)
    _sync_eligibility_from_daotao(db, exam.subject_code)
    role = db.scalar(select(Role).where(Role.code == RoleCode.SINHVIEN.value))
    if role is None:
        return {"students": [], "candidates": [], "capacity": None}
    students = db.scalars(
        select(User).where(User.role_id == role.id, User.is_active.is_(True)).order_by(User.username)
    ).all()
    current = db.scalars(select(ExamCandidate).where(ExamCandidate.exam_session_id == session_id)).all()
    current_ids = {c.student_id for c in current}
    eligible_ids = set(db.scalars(
        select(ExamEligibility.student_id).where(
            ExamEligibility.subject_code == exam.subject_code,
            ExamEligibility.is_eligible.is_(True),
        )
    ).all())
    room_link = db.scalar(select(ExamRoomSession).where(ExamRoomSession.exam_session_id == session_id))
    room = db.get(ExamRoom, room_link.room_id) if room_link else None
    return {
        "students": [
            {
                "id": u.id,
                "username": u.username,
                "full_name": u.full_name,
                "eligible": u.id in eligible_ids,
                "assigned": u.id in current_ids,
            }
            for u in students
        ],
        "candidates": [_serialize_candidate(c) for c in current],
        "capacity": room.capacity if room else None,
    }


def list_eligibility(db: Session, subject_code: str) -> list[dict[str, Any]]:
    _sync_eligibility_from_daotao(db, subject_code)
    role = db.scalar(select(Role).where(Role.code == RoleCode.SINHVIEN.value))
    if role is None:
        return []
    eligible_ids = set(db.scalars(
        select(ExamEligibility.student_id).where(
            ExamEligibility.subject_code == subject_code,
            ExamEligibility.is_eligible.is_(True),
        )
    ).all())
    return [
        {
            "id": student.id,
            "username": student.username,
            "full_name": student.full_name,
            "eligible": student.id in eligible_ids,
        }
        for student in db.scalars(
            select(User).where(User.role_id == role.id, User.is_active.is_(True)).order_by(User.username)
        ).all()
    ]


def set_eligibility(db: Session, subject_code: str, student_ids: list[int]) -> list[dict[str, Any]]:
    role = db.scalar(select(Role).where(Role.code == RoleCode.SINHVIEN.value))
    unique_ids = list(dict.fromkeys(student_ids))
    valid_ids = {
        u.id for u in db.scalars(
            select(User).where(
                User.id.in_(unique_ids),
                User.role_id == role.id,
                User.is_active.is_(True),
            )
        ).all()
    } if role and unique_ids else set()
    if valid_ids != set(unique_ids):
        raise BadRequestError("Danh sách có tài khoản không phải sinh viên đang hoạt động")

    existing = db.scalars(
        select(ExamEligibility).where(ExamEligibility.subject_code == subject_code)
    ).all()
    existing_by_student = {item.student_id: item for item in existing}
    removed = set(existing_by_student) - set(unique_ids)
    if removed:
        assigned = db.scalars(
            select(ExamCandidate)
            .join(ExamSession, ExamSession.id == ExamCandidate.exam_session_id)
            .where(
                ExamSession.subject_code == subject_code,
                ExamCandidate.student_id.in_(removed),
                ExamSession.status != "FINISHED",
            )
        ).first()
        if assigned:
            raise BadRequestError("Gỡ thí sinh khỏi ca thi trước khi xóa tư cách dự thi môn này")
    for student_id in removed:
        db.delete(existing_by_student[student_id])
    for student_id in unique_ids:
        if student_id not in existing_by_student:
            db.add(ExamEligibility(student_id=student_id, subject_code=subject_code, is_eligible=True))
    db.flush()
    return list_eligibility(db, subject_code)


def assign_students(db: Session, session_id: int, student_ids: list[int]) -> dict[str, Any]:
    exam = _session_or_404(db, session_id)
    if exam.status != "WAITING":
        raise BadRequestError("Không thể đổi danh sách thí sinh sau khi ca thi bắt đầu")
    unique_ids = list(dict.fromkeys(student_ids))
    roster = list_students_for_session(db, session_id)
    if roster["capacity"] is None:
        raise BadRequestError("Ca thi chưa được gán phòng có sức chứa")
    if len(unique_ids) > roster["capacity"]:
        raise BadRequestError(f"Số thí sinh vượt sức chứa phòng ({roster['capacity']})")
    valid_ids = set(db.scalars(
        select(ExamEligibility.student_id).where(
            ExamEligibility.subject_code == exam.subject_code,
            ExamEligibility.is_eligible.is_(True),
            ExamEligibility.student_id.in_(unique_ids),
        )
    ).all()) if unique_ids else set()
    if valid_ids != set(unique_ids):
        raise BadRequestError("Chỉ được xếp sinh viên đủ điều kiện dự thi môn học")
    existing = db.scalars(select(ExamCandidate).where(ExamCandidate.exam_session_id == session_id)).all()
    existing_by_student = {c.student_id: c for c in existing}
    for candidate in existing:
        if candidate.student_id not in unique_ids:
            if candidate.started_at or db.scalar(select(StudentAnswer.id).where(StudentAnswer.candidate_id == candidate.id)):
                raise BadRequestError("Không thể gỡ thí sinh đã bắt đầu làm bài")
            db.delete(candidate)
    questions = db.scalars(select(ExamQuestion).where(ExamQuestion.exam_session_id == session_id)).all()
    max_score = sum(float(q.points) for q in questions)
    for student_id in unique_ids:
        if student_id not in existing_by_student:
            db.add(ExamCandidate(
                exam_session_id=session_id,
                student_id=student_id,
                attendance="ABSENT",
                total_questions=len(questions),
                max_score=max_score,
            ))
    db.flush()
    return list_students_for_session(db, session_id)


def update_attendance(db: Session, session_id: int, student_id: int, attendance: str) -> dict[str, Any]:
    _session_or_404(db, session_id)
    value = attendance.strip().upper()
    if value not in ("PRESENT", "ABSENT"):
        raise BadRequestError("Trạng thái điểm danh không hợp lệ")
    candidate = db.scalar(
        select(ExamCandidate).where(
            ExamCandidate.exam_session_id == session_id,
            ExamCandidate.student_id == student_id,
        )
    )
    if candidate is None:
        raise NotFoundError("Không tìm thấy thí sinh trong ca thi")
    if value == "ABSENT" and candidate.status in ("IN_EXAM", "SUBMITTED", "FORCE_SUBMITTED"):
        raise BadRequestError("Thí sinh đã vào thi nên không thể chuyển thành vắng mặt")
    candidate.attendance = value
    db.flush()
    return _serialize_candidate(candidate)


def list_question_bank(db: Session, subject_code: str | None = None) -> list[dict[str, Any]]:
    _sync_question_bank_from_khoa(db, subject_code)
    query = select(QuestionBank).where(QuestionBank.is_active.is_(True))
    if subject_code:
        query = query.where(QuestionBank.subject_code == subject_code)
    return [
        {
            "id": q.id, "subject_code": q.subject_code, "question_type": q.question_type,
            "difficulty": q.difficulty, "content": q.content,
            "options": json.loads(q.options_json) if q.options_json else None,
            "correct_answer": json.loads(q.correct_answer_json), "points": q.points,
        }
        for q in db.scalars(query.order_by(QuestionBank.id.desc())).all()
    ]


def create_bank_question(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    question = QuestionBank(
        subject_code=payload["subject_code"],
        question_type=payload["question_type"],
        difficulty=payload["difficulty"],
        content=payload["content"],
        options_json=json.dumps(payload["options"], ensure_ascii=False) if payload.get("options") is not None else None,
        correct_answer_json=json.dumps(payload["correct_answer"], ensure_ascii=False),
        points=payload["points"],
    )
    db.add(question)
    db.flush()
    return {"id": question.id}


def get_matrix(db: Session, session_id: int) -> list[dict[str, Any]]:
    _session_or_404(db, session_id)
    return [
        {"question_type": r.question_type, "difficulty": r.difficulty, "question_count": r.question_count}
        for r in db.scalars(
            select(ExamMatrixRule).where(ExamMatrixRule.exam_session_id == session_id)
            .order_by(ExamMatrixRule.difficulty, ExamMatrixRule.question_type)
        ).all()
    ]


def save_matrix(db: Session, session_id: int, rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    exam = _session_or_404(db, session_id)
    if exam.status != "WAITING":
        raise BadRequestError("Không thể thay đổi ma trận khi ca thi đã bắt đầu")
    existing_papers = db.scalar(
        select(ExamCandidatePaper.id)
        .join(ExamCandidate, ExamCandidate.id == ExamCandidatePaper.candidate_id)
        .where(ExamCandidate.exam_session_id == session_id)
    )
    if existing_papers:
        raise BadRequestError("Hãy xóa mã đề đã sinh trước khi sửa ma trận")
    keys = [(rule["question_type"], rule["difficulty"]) for rule in rules if rule["question_count"] > 0]
    if len(keys) != len(set(keys)):
        raise BadRequestError("Ma trận không được trùng dạng câu hỏi và mức độ")
    if not keys:
        raise BadRequestError("Ma trận phải có ít nhất một ô số câu lớn hơn 0")
    db.query(ExamMatrixRule).filter(ExamMatrixRule.exam_session_id == session_id).delete(synchronize_session=False)
    for rule in rules:
        if rule["question_count"] < 1:
            continue
        db.add(ExamMatrixRule(exam_session_id=session_id, **rule))
    db.flush()
    return get_matrix(db, session_id)


def _shuffled_options(raw_options: str | None) -> str | None:
    if not raw_options:
        return None
    options = json.loads(raw_options)
    if isinstance(options, list):
        random.shuffle(options)
    elif isinstance(options, dict):
        for key in ("left", "right"):
            if isinstance(options.get(key), list):
                random.shuffle(options[key])
    return json.dumps(options, ensure_ascii=False)


def generate_papers(db: Session, session_id: int) -> dict[str, Any]:
    exam = _session_or_404(db, session_id)
    if exam.status != "WAITING":
        raise BadRequestError("Chỉ được sinh đề trước khi ca thi bắt đầu")
    candidates = db.scalars(select(ExamCandidate).where(ExamCandidate.exam_session_id == session_id)).all()
    if not candidates:
        raise BadRequestError("Hãy xếp thí sinh vào ca thi trước khi sinh đề")
    if any(c.started_at or db.scalar(select(StudentAnswer.id).where(StudentAnswer.candidate_id == c.id)) for c in candidates):
        raise BadRequestError("Không thể sinh lại đề sau khi thí sinh đã bắt đầu làm bài")

    rules = db.scalars(select(ExamMatrixRule).where(ExamMatrixRule.exam_session_id == session_id)).all()
    if not rules:
        raise BadRequestError("Hãy thiết lập ma trận đề thi trước")
    _sync_question_bank_from_khoa(db, exam.subject_code)
    bank_questions = db.scalars(
        select(QuestionBank).where(
            QuestionBank.subject_code == exam.subject_code,
            QuestionBank.is_active.is_(True),
        )
    ).all()
    session_questions = db.scalars(select(ExamQuestion).where(ExamQuestion.exam_session_id == session_id)).all()
    source_pools: dict[tuple[str, str], list[Any]] = {}
    for rule in rules:
        key = (rule.question_type, rule.difficulty)
        source_pools[key] = [
            q for q in bank_questions if q.question_type == key[0] and q.difficulty == key[1]
        ]
    use_bank = all(len(source_pools[(r.question_type, r.difficulty)]) >= r.question_count for r in rules)
    if not use_bank:
        source_pools = {
            (r.question_type, r.difficulty): [
                q for q in session_questions
                if q.question_type == r.question_type and q.difficulty == r.difficulty
            ]
            for r in rules
        }
    sources: dict[tuple[str, str], list[Any]] = {}
    for rule in rules:
        key = (rule.question_type, rule.difficulty)
        pool = source_pools[key]
        if len(pool) < rule.question_count:
            raise BadRequestError(
                f"Ngân hàng {rule.difficulty}/{rule.question_type} chỉ có {len(pool)} câu, "
                f"cần ít nhất {rule.question_count}"
            )
        sources[key] = random.sample(pool, rule.question_count)

    for candidate in candidates:
        old_paper = db.scalar(select(ExamCandidatePaper).where(ExamCandidatePaper.candidate_id == candidate.id))
        if old_paper:
            db.delete(old_paper)

    db.flush()
    if use_bank:
        db.query(ExamQuestion).filter(ExamQuestion.exam_session_id == session_id).delete(synchronize_session=False)
        db.flush()
        session_question_map: dict[int, ExamQuestion] = {}
        selected_bank = {q.id: q for pool in sources.values() for q in pool}
        for idx, bank_question in enumerate(selected_bank.values(), start=1):
            copied = ExamQuestion(
                exam_session_id=session_id,
                order_index=idx,
                question_type=bank_question.question_type,
                difficulty=bank_question.difficulty,
                content=bank_question.content,
                options_json=bank_question.options_json,
                correct_answer_json=bank_question.correct_answer_json,
                points=bank_question.points,
            )
            db.add(copied)
            db.flush()
            session_question_map[bank_question.id] = copied
    else:
        session_question_map = {q.id: q for q in session_questions}

    selected_questions: list[ExamQuestion] = []
    for rule in rules:
        for source in sources[(rule.question_type, rule.difficulty)]:
            selected_questions.append(session_question_map[source.id] if use_bank else source)
    if not selected_questions:
        raise BadRequestError("Ma trận không có câu hỏi để sinh đề")

    variants: list[tuple[list[ExamQuestion], dict[int, str | None]]] = []
    signatures: set[str] = set()
    attempts = 0
    while len(variants) < len(candidates) and attempts < 1000:
        attempts += 1
        shuffled_questions = list(selected_questions)
        random.shuffle(shuffled_questions)
        options_by_question = {
            question.id: _shuffled_options(question.options_json)
            for question in shuffled_questions
        }
        signature = json.dumps(
            [(question.id, options_by_question[question.id]) for question in shuffled_questions],
            ensure_ascii=False,
        )
        if signature not in signatures:
            signatures.add(signature)
            variants.append((shuffled_questions, options_by_question))
    if len(variants) != len(candidates):
        raise BadRequestError(
            "Không đủ phương án xáo trộn khác nhau để cấp mã đề riêng cho tất cả thí sinh"
        )

    paper_summaries = []
    for index, (candidate, variant) in enumerate(zip(candidates, variants), start=1):
        paper_code = f"{exam.exam_code[:42]}-{index:03d}"
        paper = ExamCandidatePaper(candidate_id=candidate.id, exam_code=paper_code)
        db.add(paper)
        db.flush()
        shuffled_questions, options_by_question = variant
        for order, question in enumerate(shuffled_questions, start=1):
            db.add(ExamPaperQuestion(
                paper_id=paper.id,
                question_id=question.id,
                order_index=order,
                options_json=options_by_question[question.id],
            ))
        candidate.total_questions = len(shuffled_questions)
        candidate.max_score = sum(float(q.points) for q in shuffled_questions)
        paper_summaries.append({
            "student_id": candidate.student_id,
            "username": candidate.student.username if candidate.student else "",
            "full_name": candidate.student.full_name if candidate.student else "",
            "exam_code": paper_code,
            "question_count": len(shuffled_questions),
        })
    db.flush()
    return {"exam_session_id": session_id, "papers": paper_summaries}
