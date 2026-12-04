"""Khung làm việc của Sinh viên dự thi."""
from PySide6.QtWidgets import QWidget

from client.views.common.role_shell import RoleWorkspaceShell
from client.views.sinhvien.exam_taking_view import ExamTakingView
from client.views.sinhvien.schedule_waiting_view import ScheduleWaitingView


class SinhVienDashboardView(RoleWorkspaceShell):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("SINHVIEN", "Sinh viên dự thi", parent)
        self.schedule_view = ScheduleWaitingView()
        self.exam_view = ExamTakingView()

        self.schedule_view.enter_exam_requested.connect(self._open_exam)
        self.schedule_view.view_result_requested.connect(self._open_result)
        self.exam_view.back_to_schedule.connect(self._back_to_schedule)

        self.add_page(
            "Lịch thi & Phòng chờ",
            "Tra cứu lịch thi cá nhân & Phòng chờ trực tuyến",
            self.schedule_view,
        )
        self.add_page(
            "Làm bài & Kết quả",
            "Làm bài thi trực tuyến, Auto-save & Xem kết quả",
            self.exam_view,
        )
        self.add_shared_profile_page()

    def _open_exam(self, exam_session_id: int) -> None:
        self.exam_view.start_exam(exam_session_id)
        self.switch_to_page(1)

    def _open_result(self, exam_session_id: int) -> None:
        self.exam_view.show_result(exam_session_id)
        self.switch_to_page(1)

    def _back_to_schedule(self) -> None:
        self.schedule_view.load_schedule()
        self.switch_to_page(0)
