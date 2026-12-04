"""Dịch vụ nghiệp vụ cho Cán bộ coi thi (6.3-6.5) & Sinh viên thi trực tuyến (7.1-7.5)."""
from datetime import datetime
import json
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from server.models import (
    AnswerHistory,
    ExamCandidate,
    ExamCandidatePaper,
    ExamNotification,
    ExamPaperQuestion,
    ExamPeriod,
    ExamPeriodSession,
    ExamQuestion,
    ExamRoom,
    ExamRoomSession,
    ExamSession,
    ExamViolation,
    ReconnectRequest,
    StudentAnswer,
)
from server.services.grading_service import compute_remaining_seconds, grade_candidate


def _serialize_exam_session(exam: ExamSession) -> dict[str, Any]:
    return {
        "id": exam.id,
        "exam_code": exam.exam_code,
        "exam_name": exam.exam_name,
        "subject_code": exam.subject_code,
        "subject_name": exam.subject_name,
        "exam_date": exam.exam_date,
        "start_time_str": exam.start_time_str,
        "end_time_str": exam.end_time_str,
        "duration_minutes": exam.duration_minutes,
        "extra_minutes": exam.extra_minutes,
        "room_name": exam.room_name,
        "proctor_id": exam.proctor_id,
        "proctor_name": exam.proctor.full_name if exam.proctor else None,
        "status": exam.status,
        "exam_released": exam.exam_released,
        "started_at": exam.started_at.isoformat() if exam.started_at else None,
        "ended_at": exam.ended_at.isoformat() if exam.ended_at else None,
        "remaining_seconds": compute_remaining_seconds(exam),
    }


def _serialize_candidate(cand: ExamCandidate) -> dict[str, Any]:
    return {
        "id": cand.id,
        "exam_session_id": cand.exam_session_id,
        "student_id": cand.student_id,
        "username": cand.student.username if cand.student else "",
        "full_name": cand.student.full_name if cand.student else "",
        "status": cand.status,
        "attendance": cand.attendance,
        "is_online": cand.is_online,
        "answered_count": cand.answered_count,
        "total_questions": cand.total_questions,
        "extra_minutes": cand.extra_minutes,
        "score": cand.score,
        "max_score": cand.max_score,
        "correct_count": cand.correct_count,
        "started_at": cand.started_at.isoformat() if cand.started_at else None,
        "submitted_at": cand.submitted_at.isoformat() if cand.submitted_at else None,
        "last_heartbeat_at": cand.last_heartbeat_at.isoformat() if cand.last_heartbeat_at else None,
    }


def _get_exam_or_404(db: Session, exam_session_id: int) -> ExamSession:
    exam = db.get(ExamSession, exam_session_id)
    if exam is None:
        raise NotFoundError("Không tìm thấy ca thi")
    return exam


def _get_candidate_or_404(db: Session, exam_session_id: int, student_id: int) -> ExamCandidate:
    cand = db.scalar(
        select(ExamCandidate).where(
            ExamCandidate.exam_session_id == exam_session_id,
            ExamCandidate.student_id == student_id,
        )
    )
    if cand is None:
        raise ForbiddenError("Bạn không có tên trong danh sách dự thi của ca thi này")
    return cand


def ensure_proctor_assignment(
    db: Session,
    exam_session_id: int,
    proctor_id: int,
    include_all: bool = False,
) -> ExamSession:
    exam = _get_exam_or_404(db, exam_session_id)
    if not include_all and exam.proctor_id != proctor_id:
        raise ForbiddenError("Bạn không được phân công phụ trách ca thi này")
    return exam


def _period_open_for_session(db: Session, exam_session_id: int) -> bool:
    link = db.scalar(
        select(ExamPeriodSession).where(ExamPeriodSession.exam_session_id == exam_session_id)
    )
    if link is None:
        return True
    period = db.get(ExamPeriod, link.period_id)
    return period is not None and period.status == "OPEN"


def _room_online_for_session(db: Session, exam_session_id: int) -> bool:
    link = db.scalar(
        select(ExamRoomSession).where(ExamRoomSession.exam_session_id == exam_session_id)
    )
    if link is None:
        return True
    room = db.get(ExamRoom, link.room_id)
    return room is not None and room.status == "ACTIVE" and room.is_online


# =====================================================================
# CÁN BỘ COI THI (6.3, 6.4, 6.5)
# =====================================================================
def list_proctor_sessions(db: Session, proctor_id: int, include_all: bool = False) -> list[dict[str, Any]]:
    session_query = select(ExamSession)
    if not include_all:
        session_query = session_query.where(ExamSession.proctor_id == proctor_id)
    exams = db.scalars(
        session_query
        .order_by(ExamSession.exam_date.desc(), ExamSession.id.desc())
    ).all()
    return [_serialize_exam_session(e) for e in exams]


def _questions_for_candidate(db: Session, candidate: ExamCandidate) -> list[ExamQuestion]:
    paper = db.scalar(
        select(ExamCandidatePaper).where(ExamCandidatePaper.candidate_id == candidate.id)
    )
    if paper is None:
        return db.scalars(
            select(ExamQuestion)
            .where(ExamQuestion.exam_session_id == candidate.exam_session_id)
            .order_by(ExamQuestion.order_index)
        ).all()
    paper_questions = db.scalars(
        select(ExamPaperQuestion)
        .where(ExamPaperQuestion.paper_id == paper.id)
        .order_by(ExamPaperQuestion.order_index)
    ).all()
    return [pq.question for pq in paper_questions]


def get_proctor_room_detail(
    db: Session,
    exam_session_id: int,
    proctor_id: int | None = None,
    include_all: bool = False,
) -> dict[str, Any]:
    exam = ensure_proctor_assignment(db, exam_session_id, proctor_id or 0, include_all)
    cands = db.scalars(
        select(ExamCandidate).where(ExamCandidate.exam_session_id == exam_session_id)
    ).all()
    reqs = db.scalars(
        select(ReconnectRequest)
        .where(ReconnectRequest.exam_session_id == exam_session_id)
        .order_by(ReconnectRequest.created_at.desc())
    ).all()
    violations = db.scalars(
        select(ExamViolation)
        .where(ExamViolation.exam_session_id == exam_session_id)
        .order_by(ExamViolation.created_at.desc())
    ).all()
    notices = db.scalars(
        select(ExamNotification)
        .where(ExamNotification.exam_session_id == exam_session_id)
        .order_by(ExamNotification.created_at.desc())
        .limit(20)
    ).all()
    total = len(cands)
    present = sum(1 for c in cands if c.attendance == "PRESENT")
    absent = total - present

    return {
        "session": _serialize_exam_session(exam),
        "candidates": [_serialize_candidate(c) for c in cands],
        "attendance_summary": {
            "total": total,
            "present": present,
            "absent": absent,
            "online": sum(1 for c in cands if c.is_online),
            "ready": sum(1 for c in cands if c.is_online and c.attendance == "PRESENT"),
        },
        "reconnect_requests": [
            {
                "id": r.id,
                "candidate_id": r.candidate_id,
                "student_id": r.student_id,
                "username": r.student.username if r.student else "",
                "full_name": r.student.full_name if r.student else "",
                "reason": r.reason,
                "status": r.status,
                "review_note": r.review_note,
                "created_at": r.created_at.isoformat(),
            }
            for r in reqs
        ],
        "violations": [
            {
                "id": v.id,
                "student_id": v.student_id,
                "username": v.student.username if v.student else "",
                "full_name": v.student.full_name if v.student else "",
                "proctor_name": v.proctor.full_name if v.proctor else "",
                "violation_type": v.violation_type,
                "description": v.description,
                "action_taken": v.action_taken,
                "created_at": v.created_at.isoformat(),
            }
            for v in violations
        ],
        "notifications": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "created_at": n.created_at.isoformat(),
            }
            for n in notices
        ],
    }


def control_exam_session(
    db: Session,
    exam_session_id: int,
    action: str,
    extra_minutes: int = 0,
    student_id: Optional[int] = None,
) -> dict[str, Any]:
    """6.3.1 - Điều khiển trạng thái ca thi: START_EXAM | RELEASE_EXAM | ADD_TIME | FORCE_SUBMIT."""
    exam = _get_exam_or_404(db, exam_session_id)
    act = action.strip().upper()
    cands = db.scalars(
        select(ExamCandidate).where(ExamCandidate.exam_session_id == exam_session_id)
    ).all()
    now = datetime.now()
    affected_student_ids: list[int] = []

    if act == "START_EXAM":
        if exam.status == "FINISHED":
            raise BadRequestError("Ca thi đã kết thúc, không thể bắt đầu lại")
        if not _period_open_for_session(db, exam_session_id):
            raise BadRequestError("Kỳ thi đã đóng")
        if not _room_online_for_session(db, exam_session_id):
            raise BadRequestError("Phòng thi đang ngoại tuyến hoặc đã hủy")
        exam.status = "IN_PROGRESS"
        if exam.started_at is None:
            exam.started_at = now
        affected_student_ids = [c.student_id for c in cands]

    elif act == "RELEASE_EXAM":
        if exam.status == "FINISHED":
            raise BadRequestError("Ca thi đã kết thúc")
        if not _period_open_for_session(db, exam_session_id):
            raise BadRequestError("Kỳ thi đã đóng")
        if not _room_online_for_session(db, exam_session_id):
            raise BadRequestError("Phòng thi đang ngoại tuyến hoặc đã hủy")
        exam.status = "IN_PROGRESS"
        exam.exam_released = True
        if exam.started_at is None:
            exam.started_at = now
        for c in cands:
            if c.attendance != "PRESENT":
                continue
            if c.status in ("WAITING", "DISCONNECTED"):
                c.status = "IN_EXAM"
                if c.started_at is None:
                    c.started_at = now
            affected_student_ids.append(c.student_id)

    elif act == "ADD_TIME":
        if extra_minutes <= 0:
            raise BadRequestError("Số phút cộng bù phải lớn hơn 0")
        if student_id is not None:
            target = next((c for c in cands if c.student_id == student_id), None)
            if target is None:
                raise NotFoundError("Không tìm thấy thí sinh trong ca thi")
            target.extra_minutes += extra_minutes
            affected_student_ids = [target.student_id]
        else:
            exam.extra_minutes += extra_minutes
            affected_student_ids = [c.student_id for c in cands]

    elif act == "FORCE_SUBMIT":
        targets = (
            [c for c in cands if c.student_id == student_id]
            if student_id is not None
            else cands
        )
        for c in targets:
            if c.status not in ("SUBMITTED", "FORCE_SUBMITTED"):
                ans_list = db.scalars(
                    select(StudentAnswer).where(StudentAnswer.candidate_id == c.id)
                ).all()
                score, max_score, correct_cnt = grade_candidate(_questions_for_candidate(db, c), ans_list)
                c.score = score
                c.max_score = max_score
                c.correct_count = correct_cnt
                c.status = "FORCE_SUBMITTED"
                c.submitted_at = now
            affected_student_ids.append(c.student_id)
        if student_id is None:
            exam.status = "FINISHED"
            exam.ended_at = now

    else:
        raise BadRequestError(f"Hành động điều khiển không hợp lệ: {action}")

    db.flush()
    return {
        "action": act,
        "session": _serialize_exam_session(exam),
        "affected_student_ids": affected_student_ids,
        "extra_minutes": extra_minutes,
    }


def broadcast_notice(
    db: Session, exam_session_id: int, sender_id: int, title: str, message: str
) -> dict[str, Any]:
    """6.3.2 - Gửi thông báo popup nhắc nhở đến màn hình sinh viên."""
    _get_exam_or_404(db, exam_session_id)
    notice = ExamNotification(
        exam_session_id=exam_session_id,
        sender_id=sender_id,
        title=title.strip(),
        message=message.strip(),
    )
    db.add(notice)
    db.flush()
    cands = db.scalars(
        select(ExamCandidate).where(ExamCandidate.exam_session_id == exam_session_id)
    ).all()
    return {
        "id": notice.id,
        "exam_session_id": exam_session_id,
        "title": notice.title,
        "message": notice.message,
        "created_at": notice.created_at.isoformat(),
        "student_ids": [c.student_id for c in cands],
    }


def review_reconnect_request(
    db: Session, request_id: int, reviewer_id: int, approve: bool, note: Optional[str] = None
) -> dict[str, Any]:
    """6.5.1 - Duyệt hoặc từ chối yêu cầu xin kết nối lại của thí sinh."""
    req = db.get(ReconnectRequest, request_id)
    if req is None:
        raise NotFoundError("Không tìm thấy yêu cầu kết nối lại")
    if req.status != "PENDING":
        raise BadRequestError("Yêu cầu này đã được xử lý trước đó")

    req.status = "APPROVED" if approve else "REJECTED"
    req.review_note = note
    req.reviewed_by = reviewer_id
    req.reviewed_at = datetime.now()

    cand = db.get(ExamCandidate, req.candidate_id)
    if cand:
        if approve and cand.status not in ("SUBMITTED", "FORCE_SUBMITTED"):
            cand.status = "IN_EXAM"
            cand.is_online = True
        elif not approve and cand.status == "RECONNECT_REQUESTED":
            cand.status = "DISCONNECTED"

    db.flush()
    return {
        "id": req.id,
        "exam_session_id": req.exam_session_id,
        "student_id": req.student_id,
        "status": req.status,
        "approve": approve,
        "review_note": req.review_note,
    }


def create_violation(
    db: Session,
    exam_session_id: int,
    proctor_id: int,
    student_id: int,
    violation_type: str,
    description: str,
    action_taken: str,
) -> dict[str, Any]:
    """6.5.2 - Ghi nhận và lập biên bản vi phạm quy chế thi."""
    _get_exam_or_404(db, exam_session_id)
    cand = _get_candidate_or_404(db, exam_session_id, student_id)
    act = action_taken.strip().upper()
    if act not in ("WARNING", "DEDUCT_25", "DEDUCT_50", "SUSPEND_EXAM"):
        raise BadRequestError("Hình thức xử lý vi phạm không hợp lệ")

    viol = ExamViolation(
        exam_session_id=exam_session_id,
        student_id=student_id,
        proctor_id=proctor_id,
        violation_type=violation_type.strip(),
        description=description.strip(),
        action_taken=act,
    )
    db.add(viol)

    if act == "SUSPEND_EXAM":
        cand.status = "VIOLATION_LOCKED"
        cand.score = 0.0
        cand.submitted_at = datetime.now()

    db.flush()
    return {
        "id": viol.id,
        "exam_session_id": exam_session_id,
        "student_id": student_id,
        "username": cand.student.username if cand.student else "",
        "full_name": cand.student.full_name if cand.student else "",
        "violation_type": viol.violation_type,
        "description": viol.description,
        "action_taken": viol.action_taken,
        "created_at": viol.created_at.isoformat(),
    }


# =====================================================================
# SINH VIÊN (7.1, 7.2, 7.3, 7.4, 7.5)
# =====================================================================
def list_student_schedule(db: Session, student_id: int) -> list[dict[str, Any]]:
    """7.1.1 - Tra cứu lịch thi cá nhân."""
    cands = db.scalars(
        select(ExamCandidate)
        .where(ExamCandidate.student_id == student_id)
        .order_by(ExamCandidate.id.desc())
    ).all()
    result = []
    for cand in cands:
        exam = db.get(ExamSession, cand.exam_session_id)
        if not exam:
            continue
        item = _serialize_exam_session(exam)
        item["candidate_status"] = cand.status
        item["attendance"] = cand.attendance
        paper = db.scalar(
            select(ExamCandidatePaper).where(ExamCandidatePaper.candidate_id == cand.id)
        )
        item["paper_code"] = paper.exam_code if paper else None
        item["score"] = cand.score
        item["max_score"] = cand.max_score
        item["answered_count"] = cand.answered_count
        item["total_questions"] = cand.total_questions
        result.append(item)
    return result


def join_waiting_room(db: Session, exam_session_id: int, student_id: int) -> dict[str, Any]:
    """7.2.1 - Tham gia phòng chờ trực tuyến."""
    exam = _get_exam_or_404(db, exam_session_id)
    cand = _get_candidate_or_404(db, exam_session_id, student_id)
    if cand.attendance != "PRESENT":
        raise ForbiddenError("Bạn chưa được Cán bộ coi thi điểm danh có mặt")
    if exam.status == "WAITING" and not _period_open_for_session(db, exam_session_id):
        raise BadRequestError("Kỳ thi đã đóng")
    if exam.status == "WAITING" and not _room_online_for_session(db, exam_session_id):
        raise BadRequestError("Phòng thi đang ngoại tuyến hoặc đã hủy")
    cand.is_online = True
    cand.last_heartbeat_at = datetime.now()
    if exam.exam_released and cand.status == "WAITING":
        cand.status = "IN_EXAM"
        if cand.started_at is None:
            cand.started_at = datetime.now()

    notices = db.scalars(
        select(ExamNotification)
        .where(ExamNotification.exam_session_id == exam_session_id)
        .order_by(ExamNotification.created_at.desc())
        .limit(10)
    ).all()
    db.flush()
    return {
        "session": _serialize_exam_session(exam),
        "candidate": _serialize_candidate(cand),
        "remaining_seconds": compute_remaining_seconds(exam, cand),
        "notifications": [
            {"id": n.id, "title": n.title, "message": n.message, "created_at": n.created_at.isoformat()}
            for n in notices
        ],
    }


def get_exam_paper(db: Session, exam_session_id: int, student_id: int) -> dict[str, Any]:
    """7.3.1 & 7.4.2 - Nhận gói đề thi JSON, đồng hồ Server & khôi phục đáp án đã lưu."""
    exam = _get_exam_or_404(db, exam_session_id)
    cand = _get_candidate_or_404(db, exam_session_id, student_id)
    if cand.attendance != "PRESENT":
        raise ForbiddenError("Bạn chưa được Cán bộ coi thi điểm danh có mặt")
    if not exam.exam_released:
        raise BadRequestError("Cán bộ coi thi chưa phát đề thi cho ca thi này")
    if cand.status == "VIOLATION_LOCKED":
        raise ForbiddenError("Bạn đã bị đình chỉ thi do vi phạm quy chế")
    if cand.status == "RECONNECT_REQUESTED":
        raise ForbiddenError("Đang chờ Cán bộ coi thi duyệt yêu cầu kết nối lại")

    cand.is_online = True
    cand.last_heartbeat_at = datetime.now()
    if cand.status in ("WAITING", "DISCONNECTED"):
        cand.status = "IN_EXAM"
    if cand.started_at is None:
        cand.started_at = datetime.now()

    paper = db.scalar(
        select(ExamCandidatePaper).where(ExamCandidatePaper.candidate_id == cand.id)
    )
    if paper:
        paper_questions = db.scalars(
            select(ExamPaperQuestion)
            .where(ExamPaperQuestion.paper_id == paper.id)
            .order_by(ExamPaperQuestion.order_index)
        ).all()
        questions = [pq.question for pq in paper_questions]
        question_options = {pq.question_id: json.loads(pq.options_json) if pq.options_json else None for pq in paper_questions}
        question_order = {pq.question_id: pq.order_index for pq in paper_questions}
    else:
        questions = db.scalars(
            select(ExamQuestion)
            .where(ExamQuestion.exam_session_id == exam_session_id)
            .order_by(ExamQuestion.order_index)
        ).all()
        question_options = {}
        question_order = {}
    saved_answers = db.scalars(
        select(StudentAnswer).where(StudentAnswer.candidate_id == cand.id)
    ).all()
    ans_map = {a.question_id: a for a in saved_answers}

    q_payload = []
    for q in questions:
        saved = ans_map.get(q.id)
        q_payload.append({
            "id": q.id,
            "order_index": question_order.get(q.id, q.order_index),
            "question_type": q.question_type,
            "difficulty": q.difficulty,
            "content": q.content,
            "options": question_options.get(q.id, json.loads(q.options_json) if q.options_json else None),
            "points": q.points,
            "selected_answer": json.loads(saved.selected_answer_json)
            if saved and saved.selected_answer_json is not None
            else None,
            "is_flagged": saved.is_flagged if saved else False,
        })

    db.flush()
    return {
        "session": _serialize_exam_session(exam),
        "candidate": _serialize_candidate(cand),
        "paper_code": paper.exam_code if paper else exam.exam_code,
        "remaining_seconds": compute_remaining_seconds(exam, cand),
        "questions": q_payload,
    }


def autosave_answer(
    db: Session,
    exam_session_id: int,
    student_id: int,
    question_id: int,
    selected_answer: Any,
    is_flagged: bool = False,
    action_type: str = "AUTOSAVE",
) -> dict[str, Any]:
    """7.4.1 - Tự động lưu đáp án & gắn cờ câu hỏi về Server."""
    exam = _get_exam_or_404(db, exam_session_id)
    cand = _get_candidate_or_404(db, exam_session_id, student_id)
    if cand.attendance != "PRESENT":
        raise ForbiddenError("Bạn chưa được Cán bộ coi thi điểm danh có mặt")
    if cand.status in ("SUBMITTED", "FORCE_SUBMITTED", "VIOLATION_LOCKED"):
        raise BadRequestError("Bài thi đã được nộp hoặc khóa, không thể sửa đáp án")
    if not exam.exam_released:
        raise BadRequestError("Đề thi chưa được phát")

    question = db.get(ExamQuestion, question_id)
    if question is None or question.exam_session_id != exam_session_id:
        raise NotFoundError("Câu hỏi không thuộc ca thi này")

    ans = db.scalar(
        select(StudentAnswer).where(
            StudentAnswer.candidate_id == cand.id,
            StudentAnswer.question_id == question_id,
        )
    )
    serialized = json.dumps(selected_answer, ensure_ascii=False) if selected_answer is not None else None
    if ans is None:
        ans = StudentAnswer(
            candidate_id=cand.id,
            question_id=question_id,
            selected_answer_json=serialized,
            is_flagged=is_flagged,
        )
        db.add(ans)
    else:
        ans.selected_answer_json = serialized
        ans.is_flagged = is_flagged
        ans.updated_at = datetime.now()

    db.add(
        AnswerHistory(
            candidate_id=cand.id,
            question_id=question_id,
            selected_answer_json=serialized,
            is_flagged=is_flagged,
            action_type=action_type.upper()[:20],
        )
    )
    db.flush()

    all_answers = db.scalars(
        select(StudentAnswer).where(StudentAnswer.candidate_id == cand.id)
    ).all()
    answered_cnt = sum(
        1 for a in all_answers
        if a.selected_answer_json not in (None, "null", '""', "[]", "{}")
    )
    cand.answered_count = answered_cnt
    cand.last_heartbeat_at = datetime.now()
    cand.is_online = True
    if cand.status == "WAITING":
        cand.status = "IN_EXAM"
    db.flush()

    return {
        "question_id": question_id,
        "answered_count": cand.answered_count,
        "total_questions": cand.total_questions,
        "saved_at": datetime.now().isoformat(),
        "proctor_id": exam.proctor_id,
        "candidate": _serialize_candidate(cand),
    }


def request_reconnect(
    db: Session, exam_session_id: int, student_id: int, reason: str
) -> dict[str, Any]:
    """7.4.2 / 6.5.1 - Sinh viên gửi yêu cầu xin kết nối lại sau khi rớt mạng."""
    exam = _get_exam_or_404(db, exam_session_id)
    cand = _get_candidate_or_404(db, exam_session_id, student_id)
    if cand.status in ("SUBMITTED", "FORCE_SUBMITTED"):
        raise BadRequestError("Bài thi của bạn đã được nộp trước đó")

    existing = db.scalar(
        select(ReconnectRequest).where(
            ReconnectRequest.candidate_id == cand.id,
            ReconnectRequest.status == "PENDING",
        )
    )
    if existing is None:
        existing = ReconnectRequest(
            candidate_id=cand.id,
            exam_session_id=exam_session_id,
            student_id=student_id,
            reason=reason.strip(),
            status="PENDING",
        )
        db.add(existing)
    cand.status = "RECONNECT_REQUESTED"
    db.flush()

    return {
        "id": existing.id,
        "exam_session_id": exam_session_id,
        "proctor_id": exam.proctor_id,
        "student_id": student_id,
        "username": cand.student.username if cand.student else "",
        "full_name": cand.student.full_name if cand.student else "",
        "reason": existing.reason,
        "status": existing.status,
        "created_at": existing.created_at.isoformat(),
    }


def submit_exam(db: Session, exam_session_id: int, student_id: int, force: bool = False) -> dict[str, Any]:
    """7.5.1 & 7.5.2 - Nộp bài & chấm điểm tự động trên Server."""
    exam = _get_exam_or_404(db, exam_session_id)
    cand = _get_candidate_or_404(db, exam_session_id, student_id)
    if cand.attendance != "PRESENT":
        raise ForbiddenError("Bạn chưa được Cán bộ coi thi điểm danh có mặt")

    if cand.status in ("SUBMITTED", "FORCE_SUBMITTED"):
        return get_student_result(db, exam_session_id, student_id)

    questions = _questions_for_candidate(db, cand)
    answers = db.scalars(
        select(StudentAnswer).where(StudentAnswer.candidate_id == cand.id)
    ).all()

    score, max_score, correct_cnt = grade_candidate(questions, answers)
    cand.score = score
    cand.max_score = max_score
    cand.correct_count = correct_cnt
    cand.status = "FORCE_SUBMITTED" if force else "SUBMITTED"
    cand.submitted_at = datetime.now()
    db.flush()

    return get_student_result(db, exam_session_id, student_id)


def get_student_result(db: Session, exam_session_id: int, student_id: int) -> dict[str, Any]:
    """7.5.2 - Trả về kết quả & chi tiết chấm điểm sau khi nộp bài."""
    exam = _get_exam_or_404(db, exam_session_id)
    cand = _get_candidate_or_404(db, exam_session_id, student_id)
    if cand.status not in ("SUBMITTED", "FORCE_SUBMITTED", "VIOLATION_LOCKED"):
        raise BadRequestError("Bạn chưa nộp bài thi này")

    questions = _questions_for_candidate(db, cand)
    paper = db.scalar(
        select(ExamCandidatePaper).where(ExamCandidatePaper.candidate_id == cand.id)
    )
    paper_order = {}
    if paper:
        paper_order = {
            pq.question_id: pq.order_index
            for pq in db.scalars(
                select(ExamPaperQuestion).where(ExamPaperQuestion.paper_id == paper.id)
            ).all()
        }
    answers = db.scalars(
        select(StudentAnswer).where(StudentAnswer.candidate_id == cand.id)
    ).all()
    ans_map = {a.question_id: a for a in answers}

    details = []
    for q in questions:
        a = ans_map.get(q.id)
        details.append({
            "question_id": q.id,
            "order_index": paper_order.get(q.id, q.order_index),
            "content": q.content,
            "question_type": q.question_type,
            "selected_answer": json.loads(a.selected_answer_json)
            if a and a.selected_answer_json is not None
            else None,
            "correct_answer": json.loads(q.correct_answer_json),
            "is_correct": bool(a.is_correct) if a and a.is_correct is not None else False,
            "earned_points": a.earned_points if a else 0.0,
            "max_points": q.points,
        })

    return {
        "session": _serialize_exam_session(exam),
        "candidate": _serialize_candidate(cand),
        "score": cand.score or 0.0,
        "max_score": cand.max_score,
        "correct_count": cand.correct_count,
        "total_questions": len(questions),
        "details": details,
    }


def mark_student_disconnected(db: Session, student_id: int) -> list[dict[str, Any]]:
    """Cập nhật trạng thái mất kết nối khi Socket rớt mạng và trả về thông tin cảnh báo cho CBCT."""
    cands = db.scalars(
        select(ExamCandidate).where(
            ExamCandidate.student_id == student_id,
            ExamCandidate.is_online.is_(True),
        )
    ).all()
    alerts: list[dict[str, Any]] = []
    for cand in cands:
        cand.is_online = False
        if cand.status == "IN_EXAM":
            cand.status = "DISCONNECTED"
        exam = db.get(ExamSession, cand.exam_session_id)
        if exam and exam.proctor_id:
            alerts.append({
                "exam_session_id": exam.id,
                "proctor_id": exam.proctor_id,
                "candidate": _serialize_candidate(cand),
            })
    db.flush()
    return alerts
