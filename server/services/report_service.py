"""Dịch vụ quản lý & thống kê kết quả thi, xuất báo cáo Excel/PDF (Phòng Khảo thí - 5.6.1)."""
from io import BytesIO
import json
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.core.exceptions import NotFoundError
from server.models import (
    AnswerHistory,
    ExamCandidate,
    ExamCandidatePaper,
    ExamPaperQuestion,
    ExamQuestion,
    ExamSession,
    ExamViolation,
    StudentAnswer,
)

_PDF_FONT_REGISTERED = False
_PDF_FONT_NAME = "Helvetica"


def _ensure_pdf_font() -> str:
    """Đăng ký font Unicode (Arial trên Windows) để xuất PDF tiếng Việt không lỗi dấu."""
    global _PDF_FONT_REGISTERED, _PDF_FONT_NAME
    if _PDF_FONT_REGISTERED:
        return _PDF_FONT_NAME
    for candidate_path in (
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ):
        if candidate_path.is_file():
            try:
                pdfmetrics.registerFont(TTFont("DAU_Unicode", str(candidate_path)))
                _PDF_FONT_NAME = "DAU_Unicode"
                break
            except Exception:  # noqa: BLE001
                pass
    _PDF_FONT_REGISTERED = True
    return _PDF_FONT_NAME


def list_exam_sessions_for_report(db: Session) -> list[dict[str, Any]]:
    exams = db.scalars(
        select(ExamSession).order_by(ExamSession.exam_date.desc(), ExamSession.id.desc())
    ).all()
    items = []
    for e in exams:
        cands = db.scalars(
            select(ExamCandidate).where(ExamCandidate.exam_session_id == e.id)
        ).all()
        submitted = [c for c in cands if c.score is not None]
        items.append({
            "id": e.id,
            "exam_code": e.exam_code,
            "exam_name": e.exam_name,
            "subject_code": e.subject_code,
            "subject_name": e.subject_name,
            "exam_date": e.exam_date,
            "room_name": e.room_name,
            "status": e.status,
            "total_candidates": len(cands),
            "submitted_count": len(submitted),
        })
    return items


def get_exam_statistics(db: Session, exam_session_id: int) -> dict[str, Any]:
    """5.6.1 - Thống kê phổ điểm (Trung bình, Cao nhất, Thấp nhất) & danh sách bảng điểm."""
    exam = db.get(ExamSession, exam_session_id)
    if exam is None:
        raise NotFoundError("Không tìm thấy ca thi")

    cands = db.scalars(
        select(ExamCandidate).where(ExamCandidate.exam_session_id == exam_session_id)
    ).all()
    violations_cnt = len(
        db.scalars(select(ExamViolation).where(ExamViolation.exam_session_id == exam_session_id)).all()
    )

    scores = [float(c.score) for c in cands if c.score is not None]
    avg_score = round(sum(scores) / len(scores), 2) if scores else 0.0
    max_score_val = round(max(scores), 2) if scores else 0.0
    min_score_val = round(min(scores), 2) if scores else 0.0
    passed = sum(1 for c in cands if c.score is not None and c.max_score > 0 and (c.score / c.max_score) >= 0.5)
    pass_rate = round((passed / len(scores)) * 100.0, 1) if scores else 0.0

    # Phổ điểm chuẩn thang 10
    buckets = {
        "0.0 - 2.0": 0,
        "2.1 - 4.0": 0,
        "4.1 - 5.0": 0,
        "5.1 - 6.5": 0,
        "6.6 - 8.0": 0,
        "8.1 - 10.0": 0,
    }
    for c in cands:
        if c.score is None or c.max_score <= 0:
            continue
        scaled = (float(c.score) / float(c.max_score)) * 10.0
        if scaled <= 2.0:
            buckets["0.0 - 2.0"] += 1
        elif scaled <= 4.0:
            buckets["2.1 - 4.0"] += 1
        elif scaled <= 5.0:
            buckets["4.1 - 5.0"] += 1
        elif scaled <= 6.5:
            buckets["5.1 - 6.5"] += 1
        elif scaled <= 8.0:
            buckets["6.6 - 8.0"] += 1
        else:
            buckets["8.1 - 10.0"] += 1

    results = [
        {
            "candidate_id": c.id,
            "student_id": c.student_id,
            "username": c.student.username if c.student else "",
            "full_name": c.student.full_name if c.student else "",
            "status": c.status,
            "correct_count": c.correct_count,
            "total_questions": c.total_questions or len(
                db.scalars(select(ExamQuestion).where(ExamQuestion.exam_session_id == c.exam_session_id)).all()
            ),
            "score": c.score,
            "max_score": c.max_score,
            "submitted_at": c.submitted_at.isoformat() if c.submitted_at else None,
        }
        for c in sorted(cands, key=lambda x: (x.score if x.score is not None else -1.0), reverse=True)
    ]

    return {
        "session": {
            "id": exam.id,
            "exam_code": exam.exam_code,
            "exam_name": exam.exam_name,
            "subject_code": exam.subject_code,
            "subject_name": exam.subject_name,
            "exam_date": exam.exam_date,
            "room_name": exam.room_name,
            "status": exam.status,
        },
        "summary": {
            "total_candidates": len(cands),
            "graded_count": len(scores),
            "average_score": avg_score,
            "highest_score": max_score_val,
            "lowest_score": min_score_val,
            "pass_rate": pass_rate,
            "violations_count": violations_cnt,
        },
        "distribution": [{"range": k, "count": v} for k, v in buckets.items()],
        "results": results,
    }


def get_candidate_answer_history(db: Session, exam_session_id: int, student_id: int) -> dict[str, Any]:
    """5.6.1 - Tra cứu lịch sử chọn đáp án của thí sinh."""
    cand = db.scalar(
        select(ExamCandidate).where(
            ExamCandidate.exam_session_id == exam_session_id,
            ExamCandidate.student_id == student_id,
        )
    )
    if cand is None:
        raise NotFoundError("Không tìm thấy thí sinh trong ca thi")

    paper = db.scalar(
        select(ExamCandidatePaper).where(ExamCandidatePaper.candidate_id == cand.id)
    )
    if paper:
        paper_questions = db.scalars(
            select(ExamPaperQuestion)
            .where(ExamPaperQuestion.paper_id == paper.id)
            .order_by(ExamPaperQuestion.order_index)
        ).all()
        questions = [row.question for row in paper_questions]
        paper_order = {row.question_id: row.order_index for row in paper_questions}
    else:
        questions = db.scalars(
            select(ExamQuestion)
            .where(ExamQuestion.exam_session_id == exam_session_id)
            .order_by(ExamQuestion.order_index)
        ).all()
        paper_order = {}
    q_map = {q.id: q for q in questions}

    current_answers = db.scalars(
        select(StudentAnswer).where(StudentAnswer.candidate_id == cand.id)
    ).all()
    cur_map = {a.question_id: a for a in current_answers}

    histories = db.scalars(
        select(AnswerHistory)
        .where(AnswerHistory.candidate_id == cand.id)
        .order_by(AnswerHistory.created_at.asc(), AnswerHistory.id.asc())
    ).all()

    return {
        "student": {
            "student_id": cand.student_id,
            "username": cand.student.username if cand.student else "",
            "full_name": cand.student.full_name if cand.student else "",
            "score": cand.score,
            "max_score": cand.max_score,
            "status": cand.status,
        },
        "final_answers": [
            {
                "order_index": paper_order.get(q.id, q.order_index),
                "content": q.content,
                "selected_answer": json.loads(cur_map[q.id].selected_answer_json)
                if q.id in cur_map and cur_map[q.id].selected_answer_json is not None
                else None,
                "correct_answer": json.loads(q.correct_answer_json),
                "is_correct": cur_map[q.id].is_correct if q.id in cur_map else False,
                "earned_points": cur_map[q.id].earned_points if q.id in cur_map else 0.0,
                "max_points": q.points,
            }
            for q in questions
        ],
        "history_logs": [
            {
                "order_index": q_map[h.question_id].order_index if h.question_id in q_map else 0,
                "action_type": h.action_type,
                "selected_answer": json.loads(h.selected_answer_json)
                if h.selected_answer_json is not None
                else None,
                "is_flagged": h.is_flagged,
                "created_at": h.created_at.isoformat(),
            }
            for h in histories
        ],
    }


def export_results_excel(db: Session, exam_session_id: int) -> tuple[bytes, str]:
    """5.6.1 - Xuất báo cáo bảng điểm ra tệp Excel (.xlsx)."""
    stats = get_exam_statistics(db, exam_session_id)
    sess = stats["session"]
    summary = stats["summary"]

    wb = Workbook()
    ws = wb.active
    ws.title = "BangDiem"

    ws.merge_cells("A1:G1")
    ws["A1"] = f"BẢNG ĐIỂM THI TRẮC NGHIỆM DAU - {sess['exam_name']}"
    ws["A1"].font = Font(size=14, bold=True, color="0F172A")
    ws["A1"].alignment = Alignment(horizontal="center")

    ws.merge_cells("A2:G2")
    ws["A2"] = (
        f"Mã ca thi: {sess['exam_code']} | Môn: {sess['subject_name']} ({sess['subject_code']}) "
        f"| Phòng: {sess['room_name']} | Ngày: {sess['exam_date']}"
    )
    ws["A2"].alignment = Alignment(horizontal="center")

    ws["A4"] = f"Điểm trung bình: {summary['average_score']}"
    ws["C4"] = f"Cao nhất: {summary['highest_score']}"
    ws["E4"] = f"Thấp nhất: {summary['lowest_score']}"
    ws["G4"] = f"Đạt (>=50%): {summary['pass_rate']}%"

    headers = ["STT", "Mã SV", "Họ và tên", "Trạng thái", "Số câu đúng", "Điểm số", "Thời gian nộp"]
    ws.append([])
    ws.append(headers)
    header_row = 6
    fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=header_row, column=col_idx)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center")

    for idx, r in enumerate(stats["results"], start=1):
        ws.append([
            idx,
            r["username"],
            r["full_name"],
            r["status"],
            f"{r['correct_count']}/{r['total_questions']}",
            r["score"] if r["score"] is not None else "Chưa chấm",
            r["submitted_at"] or "",
        ])

    widths = [8, 16, 28, 18, 15, 12, 24]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[chr(64 + i)].width = w

    buf = BytesIO()
    wb.save(buf)
    filename = f"BangDiem_{sess['exam_code']}.xlsx"
    return buf.getvalue(), filename


def export_results_pdf(db: Session, exam_session_id: int) -> tuple[bytes, str]:
    """5.6.1 - Xuất báo cáo bảng điểm ra tệp PDF (.pdf)."""
    stats = get_exam_statistics(db, exam_session_id)
    sess = stats["session"]
    summary = stats["summary"]
    font_name = _ensure_pdf_font()

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=f"Bang diem {sess['exam_code']}")
    styles = getSampleStyleSheet()
    title_style = styles["Title"].clone("DAUTitle")
    title_style.fontName = font_name
    title_style.fontSize = 14

    normal_style = styles["Normal"].clone("DAUNormal")
    normal_style.fontName = font_name
    normal_style.fontSize = 10

    elements = [
        Paragraph(f"BẢNG ĐIỂM THI TRẮC NGHIỆM DAU - {sess['exam_name']}", title_style),
        Spacer(1, 6),
        Paragraph(
            f"Mã ca thi: {sess['exam_code']} | Môn: {sess['subject_name']} | Phòng: {sess['room_name']} | Ngày: {sess['exam_date']}",
            normal_style,
        ),
        Paragraph(
            f"Trung bình: {summary['average_score']} | Cao nhất: {summary['highest_score']} | "
            f"Thấp nhất: {summary['lowest_score']} | Tỷ lệ đạt: {summary['pass_rate']}%",
            normal_style,
        ),
        Spacer(1, 12),
    ]

    table_data = [["STT", "Mã SV", "Họ và tên", "Trạng thái", "Đúng", "Điểm"]]
    for idx, r in enumerate(stats["results"], start=1):
        table_data.append([
            str(idx),
            r["username"],
            r["full_name"],
            r["status"],
            f"{r['correct_count']}/{r['total_questions']}",
            str(r["score"] if r["score"] is not None else "-"),
        ])

    tbl = Table(table_data, colWidths=[35, 75, 165, 95, 55, 55])
    tbl.setStyle(
        TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), font_name),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ])
    )
    elements.append(tbl)
    doc.build(elements)

    filename = f"BangDiem_{sess['exam_code']}.pdf"
    return buf.getvalue(), filename
