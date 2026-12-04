"""Khung làm việc của Cán bộ coi thi."""
from PySide6.QtWidgets import QWidget

from client.views.coithi.assigned_room_view import AssignedRoomView
from client.views.coithi.exam_control_monitor_view import ExamControlMonitorView
from client.views.common.role_shell import RoleWorkspaceShell


class CoiThiDashboardView(RoleWorkspaceShell):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("COITHI", "Cán bộ Coi thi", parent)
        self.add_page(
            "Phòng thi & Điểm danh",
            "Phòng thi phụ trách & Điểm danh phòng chờ",
            AssignedRoomView(),
        )
        self.monitor_view = ExamControlMonitorView()
        self.add_page(
            "Điều khiển & Giám sát",
            "Điều khiển kỳ thi & Giám sát thời gian thực qua Socket",
            self.monitor_view,
        )
        self.add_shared_profile_page()
