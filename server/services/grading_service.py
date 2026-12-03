"""Dịch vụ chấm điểm tự động (7.5.2) & tính thời gian còn lại đồng bộ Server (7.3.1, 7.4.2)."""
from datetime import datetime
import json
from typing import Any

from server.models import ExamCandidate, ExamQuestion, ExamSession, StudentAnswer


def compute_remaining_seconds(exam: ExamSession, candidate: ExamCandidate | None = None) -> int:
    """Tính số giây làm bài còn lại dựa trên đồng hồ Server + giờ cộng bù."""
    extra_min = exam.extra_minutes + (candidate.extra_minutes if candidate else 0)
    total_seconds = max(0, (exam.duration_minutes + extra_min) * 60)
    if exam.status == "FINISHED":
        return 0
    if not exam.exam_released or exam.started_at is None:
        return total_seconds
    elapsed = int((datetime.now() - exam.started_at).total_seconds())
    return max(0, total_seconds - max(0, elapsed))


def _normalize_scalar(val: Any) -> str:
    if val is None:
        return ""
    return str(val).strip().casefold()


def check_answer_correct(question: ExamQuestion, selected: Any) -> bool:
    """So khớp đáp án theo từng dạng câu hỏi (hỗ trợ đủ 7 dạng)."""
    if selected is None:
        return False
    try:
        correct = json.loads(question.correct_answer_json)
    except (TypeError, ValueError):
        return False

    qtype = (question.question_type or "SINGLE_CHOICE").upper()

    if qtype in ("SINGLE_CHOICE", "TRUE_FALSE", "FILL_IN_BLANK"):
        return _normalize_scalar(selected) == _normalize_scalar(correct)

    if qtype == "MULTIPLE_CHOICE":
        if not isinstance(selected, list) or not isinstance(correct, list):
            return False
        s_set = {_normalize_scalar(x) for x in selected if _normalize_scalar(x)}
        c_set = {_normalize_scalar(x) for x in correct if _normalize_scalar(x)}
        return bool(c_set) and s_set == c_set

    if qtype in ("LIST", "DRAG_DROP"):
        if not isinstance(selected, list) or not isinstance(correct, list):
            return False
        return [_normalize_scalar(x) for x in selected] == [_normalize_scalar(x) for x in correct]

    if qtype == "MATCHING":
        if not isinstance(selected, dict) or not isinstance(correct, dict):
            return False
        if len(selected) != len(correct):
            return False
        return all(
            _normalize_scalar(selected.get(k)) == _normalize_scalar(v)
            for k, v in correct.items()
        )

    return selected == correct


def grade_candidate(
    questions: list[ExamQuestion],
    answers: list[StudentAnswer],
) -> tuple[float, float, int]:
    """Chấm điểm toàn bộ bài làm của thí sinh. Trả về (score, max_score, correct_count)."""
    ans_map = {a.question_id: a for a in answers}
    total_score = 0.0
    max_score = 0.0
    correct_count = 0

    for q in questions:
        max_score += float(q.points)
        ans = ans_map.get(q.id)
        if ans is None or ans.selected_answer_json is None:
            continue
        try:
            selected = json.loads(ans.selected_answer_json)
        except (TypeError, ValueError):
            selected = None

        is_ok = check_answer_correct(q, selected)
        ans.is_correct = is_ok
        ans.earned_points = float(q.points) if is_ok else 0.0
        if is_ok:
            total_score += float(q.points)
            correct_count += 1

    return round(total_score, 2), round(max_score, 2), correct_count
