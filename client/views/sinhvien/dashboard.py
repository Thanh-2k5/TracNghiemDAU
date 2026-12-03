"""Khung làm việc của Sinh viên dự thi."""
from PySide6.QtWidgets import QWidget

from client.views.common.role_shell import ModulePlaceholderCard, RoleWorkspaceShell


class SinhVienDashboardView(RoleWorkspaceShell):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("SINHVIEN", "Sinh viên dự thi", parent)
        self.add_page(
            "Lịch thi & Phòng chờ",
            "Tra cứu lịch thi cá nhân & Phòng chờ trực tuyến",
            ModulePlaceholderCard(
                "Lịch thi cá nhân & Kết nối phòng chờ",
                "Xem ca thi, phòng thi; vào phòng chờ kiểm tra kết nối Server và nhận thông báo.",
                "Thành viên 5 (client/views/sinhvien/)",
            ),
        )
        self.add_page(
            "Làm bài & Kết quả",
            "Làm bài thi trực tuyến, Auto-save & Xem kết quả",
            ModulePlaceholderCard(
                "Làm bài trắc nghiệm, tự động lưu & chấm điểm",
                "Nhận đề JSON, đồng hồ đếm ngược đồng bộ Server, Auto-save & khôi phục khi rớt mạng, "
                "nộp bài và xem điểm ngay trên nền `realtime_socket`.",
                "Thành viên 5 (client/views/sinhvien/)",
            ),
        )
        self.add_shared_profile_page()
