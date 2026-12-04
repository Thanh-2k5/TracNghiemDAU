"""Khung làm việc của Phòng Khảo thí."""
from PySide6.QtWidgets import QWidget

from client.views.common.role_shell import RoleWorkspaceShell
from client.views.khaothi.exam_management_view import ExamManagementView
from client.views.khaothi.result_statistics_view import ResultStatisticsView


class KhaoThiDashboardView(RoleWorkspaceShell):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("KHAOTHI", "Phòng Khảo thí", parent)
        self.add_page(
            "Tổ chức thi",
            "Quản lý kỳ thi, ca thi, phòng thi & xếp lịch",
            ExamManagementView(),
        )
        self.add_page(
            "Sinh đề tự động",
            "Thiết lập ma trận & Sinh đề tự động",
            ExamManagementView(initial_tab=2),
        )
        self.result_stats_view = ResultStatisticsView()
        self.add_page(
            "Thống kê kết quả",
            "Quản lý & thống kê kết quả thi",
            self.result_stats_view,
        )
        self.add_shared_profile_page()
