"""Controller điều phối nghiệp vụ Coi thi, Sinh viên thi & Phòng Khảo thí (MVC Controller)."""
from pathlib import Path
from typing import Any, Optional

from client.api.exam_api import exam_api
from client.socket_client.tcp_client import realtime_socket


class ExamController:
    # -------------------- Coi thi (6.3 - 6.5) --------------------
    def list_proctor_sessions(self) -> list[dict[str, Any]]:
        return exam_api.list_proctor_sessions()

    def get_proctor_room(self, exam_session_id: int) -> dict[str, Any]:
        return exam_api.get_proctor_room(exam_session_id)

    def control_exam(
        self,
        exam_session_id: int,
        action: str,
        extra_minutes: int = 0,
        student_id: Optional[int] = None,
    ) -> dict[str, Any]:
        return exam_api.control_exam(exam_session_id, action, extra_minutes, student_id)

    def broadcast_notice(self, exam_session_id: int, title: str, message: str) -> dict[str, Any]:
        return exam_api.broadcast_notice(exam_session_id, title, message)

    def review_reconnect(self, request_id: int, approve: bool, note: Optional[str] = None) -> dict[str, Any]:
        return exam_api.review_reconnect(request_id, approve, note)

    def create_violation(
        self,
        exam_session_id: int,
        student_id: int,
        violation_type: str,
        description: str,
        action_taken: str,
    ) -> dict[str, Any]:
        return exam_api.create_violation(exam_session_id, student_id, violation_type, description, action_taken)

    # -------------------- Sinh viên (7.1 - 7.5) --------------------
    def get_student_schedule(self) -> list[dict[str, Any]]:
        return exam_api.get_student_schedule()

    def join_waiting_room(self, exam_session_id: int) -> dict[str, Any]:
        if realtime_socket.is_connected:
            realtime_socket.send_packet("exam.join_room", {"exam_session_id": exam_session_id})
        return exam_api.join_waiting_room(exam_session_id)

    def get_exam_paper(self, exam_session_id: int) -> dict[str, Any]:
        return exam_api.get_exam_paper(exam_session_id)

    def autosave_answer(
        self,
        exam_session_id: int,
        question_id: int,
        selected_answer: Any,
        is_flagged: bool,
        action_type: str = "AUTOSAVE",
    ) -> bool:
        """Ưu tiên gửi gói tin Auto-save ngầm qua Socket; dự phòng REST API nếu Socket chưa sẵn sàng."""
        if realtime_socket.is_connected:
            ok = realtime_socket.send_packet(
                "exam.autosave",
                {
                    "exam_session_id": exam_session_id,
                    "question_id": question_id,
                    "selected_answer": selected_answer,
                    "is_flagged": is_flagged,
                    "action_type": action_type,
                },
            )
            if ok:
                return True
        exam_api.autosave_answer(exam_session_id, question_id, selected_answer, is_flagged, action_type)
        return True

    def request_reconnect(self, exam_session_id: int, reason: str) -> dict[str, Any]:
        return exam_api.request_reconnect(exam_session_id, reason)

    def submit_exam(self, exam_session_id: int) -> dict[str, Any]:
        return exam_api.submit_exam(exam_session_id)

    def get_student_result(self, exam_session_id: int) -> dict[str, Any]:
        return exam_api.get_student_result(exam_session_id)

    # -------------------- Phòng Khảo thí (5.6) --------------------
    def list_report_sessions(self) -> list[dict[str, Any]]:
        return exam_api.list_report_sessions()

    def get_exam_statistics(self, exam_session_id: int) -> dict[str, Any]:
        return exam_api.get_exam_statistics(exam_session_id)

    def get_candidate_history(self, exam_session_id: int, student_id: int) -> dict[str, Any]:
        return exam_api.get_candidate_history(exam_session_id, student_id)

    def download_excel(self, exam_session_id: int, destination: Path) -> Path:
        return exam_api.download_excel(exam_session_id, destination)

    def download_pdf(self, exam_session_id: int, destination: Path) -> Path:
        return exam_api.download_pdf(exam_session_id, destination)


exam_controller = ExamController()
