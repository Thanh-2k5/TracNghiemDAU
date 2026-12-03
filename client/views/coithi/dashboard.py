"""Khung làm việc của Cán bộ coi thi."""
from PySide6.QtWidgets import QWidget

from client.views.common.role_shell import ModulePlaceholderCard, RoleWorkspaceShell


class CoiThiDashboardView(RoleWorkspaceShell):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("COITHI", "Cán bộ Coi thi", parent)
        self.add_page(
            "Phòng thi & Điểm danh",
            "Phòng thi phụ trách & Điểm danh phòng chờ",
            ModulePlaceholderCard(
                "Quản lý phòng thi được phân công & Điểm danh thí sinh",
                "Kiểm tra sĩ số Tổng/Có mặt/Vắng và cập nhật điểm danh phòng chờ trực tuyến.",
                "Thành viên 4 (client/views/coithi/)",
            ),
        )
        self.add_page(
            "Điều khiển & Giám sát",
            "Điều khiển kỳ thi & Giám sát thời gian thực qua Socket",
            ModulePlaceholderCard(
                "Điều khiển ca thi, Giám sát Heartbeat & Xử lý sự cố",
                "Phát đề đồng loạt, cộng giờ bù, thu bài; theo dõi tiến độ & rớt mạng; "
                "duyệt Reconnect & lập biên bản vi phạm trên nền `realtime_socket`.",
                "Thành viên 5 (client/views/coithi/)",
            ),
        )
        self.add_shared_profile_page()
