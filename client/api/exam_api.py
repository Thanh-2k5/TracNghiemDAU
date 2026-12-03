"""Lớp gọi REST API cho Coi thi (6.3-6.5), Sinh viên (7.1-7.5) & Phòng Khảo thí (5.6)."""
from pathlib import Path
from typing import Any, Optional

from client.api.http_client import api_client


class ExamAPI:
    # -------------------- Cán bộ coi thi (6.3 - 6.5) --------------------
    @staticmethod
    def list_proctor_sessions() -> list[dict[str, Any]]:
        return api_client.get("/api/proctor/sessions").get("items", [])

    @staticmethod
    def get_proctor_room(exam_session_id: int) -> dict[str, Any]:
        return api_client.get(f"/api/proctor/sessions/{exam_session_id}")

    @staticmethod
    def control_exam(
        exam_session_id: int,
        action: str,
        extra_minutes: int = 0,
        student_id: Optional[int] = None,
    ) -> dict[str, Any]:
        return api_client.post(
            f"/api/proctor/sessions/{exam_session_id}/control",
            {"action": action, "extra_minutes": extra_minutes, "student_id": student_id},
        )

    @staticmethod
    def broadcast_notice(exam_session_id: int, title: str, message: str) -> dict[str, Any]:
        return api_client.post(
            f"/api/proctor/sessions/{exam_session_id}/notice",
            {"title": title, "message": message},
        )

    @staticmethod
    def review_reconnect(request_id: int, approve: bool, note: Optional[str] = None) -> dict[str, Any]:
        return api_client.post(
            f"/api/proctor/reconnect-requests/{request_id}/review",
            {"approve": approve, "note": note},
        )

    @staticmethod
    def create_violation(
        exam_session_id: int,
        student_id: int,
        violation_type: str,
        description: str,
        action_taken: str,
    ) -> dict[str, Any]:
        return api_client.post(
            f"/api/proctor/sessions/{exam_session_id}/violations",
            {
                "student_id": student_id,
                "violation_type": violation_type,
                "description": description,
                "action_taken": action_taken,
            },
        )

    # -------------------- Sinh viên (7.1 - 7.5) --------------------
    @staticmethod
    def get_student_schedule() -> list[dict[str, Any]]:
        return api_client.get("/api/student/exams/schedule").get("items", [])

    @staticmethod
    def join_waiting_room(exam_session_id: int) -> dict[str, Any]:
        return api_client.post(f"/api/student/exams/{exam_session_id}/join-waiting", {})

    @staticmethod
    def get_exam_paper(exam_session_id: int) -> dict[str, Any]:
        return api_client.get(f"/api/student/exams/{exam_session_id}/paper")

    @staticmethod
    def autosave_answer(
        exam_session_id: int,
        question_id: int,
        selected_answer: Any,
        is_flagged: bool,
        action_type: str = "AUTOSAVE",
    ) -> dict[str, Any]:
        return api_client.post(
            f"/api/student/exams/{exam_session_id}/autosave",
            {
                "question_id": question_id,
                "selected_answer": selected_answer,
                "is_flagged": is_flagged,
                "action_type": action_type,
            },
        )

    @staticmethod
    def request_reconnect(exam_session_id: int, reason: str) -> dict[str, Any]:
        return api_client.post(
            f"/api/student/exams/{exam_session_id}/reconnect-request",
            {"reason": reason},
        )

    @staticmethod
    def submit_exam(exam_session_id: int) -> dict[str, Any]:
        return api_client.post(f"/api/student/exams/{exam_session_id}/submit", {})

    @staticmethod
    def get_student_result(exam_session_id: int) -> dict[str, Any]:
        return api_client.get(f"/api/student/exams/{exam_session_id}/result")

    # -------------------- Phòng Khảo thí (5.6) --------------------
    @staticmethod
    def list_report_sessions() -> list[dict[str, Any]]:
        return api_client.get("/api/reports/sessions").get("items", [])

    @staticmethod
    def get_exam_statistics(exam_session_id: int) -> dict[str, Any]:
        return api_client.get(f"/api/reports/sessions/{exam_session_id}/statistics")

    @staticmethod
    def get_candidate_history(exam_session_id: int, student_id: int) -> dict[str, Any]:
        return api_client.get(f"/api/reports/sessions/{exam_session_id}/candidates/{student_id}/history")

    @staticmethod
    def download_excel(exam_session_id: int, destination: Path) -> Path:
        return api_client.download_file(f"/api/reports/sessions/{exam_session_id}/export/excel", destination)

    @staticmethod
    def download_pdf(exam_session_id: int, destination: Path) -> Path:
        return api_client.download_file(f"/api/reports/sessions/{exam_session_id}/export/pdf", destination)


exam_api = ExamAPI()
