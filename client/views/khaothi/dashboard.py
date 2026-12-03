"""Khung làm việc của Phòng Khảo thí."""
from PySide6.QtWidgets import QWidget

from client.views.common.role_shell import ModulePlaceholderCard, RoleWorkspaceShell


class KhaoThiDashboardView(RoleWorkspaceShell):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("KHAOTHI", "Phòng Khảo thí", parent)
        self.add_page(
            "Tổ chức thi",
            "Quản lý kỳ thi, ca thi, phòng thi & xếp lịch",
            ModulePlaceholderCard(
                "Quản lý kỳ thi, ca thi, phòng thi & phân công coi thi",
                "Thiết lập đợt thi, ca thi, phòng thi trực tuyến, gán thí sinh và phân công cán bộ coi thi.",
                "Thành viên 4 (client/views/khaothi/)",
            ),
        )
        self.add_page(
            "Sinh đề tự động",
            "Thiết lập ma trận & Sinh đề tự động",
            ModulePlaceholderCard(
                "Sinh mã đề tự động theo ma trận",
                "Bốc ngẫu nhiên câu hỏi theo ma trận, trộn câu hỏi và đáp án cho từng mã đề.",
                "Thành viên 4 (client/views/khaothi/)",
            ),
        )
        self.add_page(
            "Thống kê kết quả",
            "Quản lý & thống kê kết quả thi",
            ModulePlaceholderCard(
                "Tra cứu điểm thi, phổ điểm & Xuất báo cáo Excel/PDF",
                "Xem lịch sử chọn đáp án, thống kê phổ điểm và xuất bảng điểm chính thức.",
                "Thành viên 5 (client/views/khaothi/)",
            ),
        )
        self.add_shared_profile_page()
