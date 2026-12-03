"""Khung làm việc của Phòng Công tác Sinh viên."""
from PySide6.QtWidgets import QWidget

from client.views.common.role_shell import ModulePlaceholderCard, RoleWorkspaceShell


class CTSVDashboardView(RoleWorkspaceShell):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("CTSV", "Phòng Công tác Sinh viên", parent)
        self.add_page(
            "Hồ sơ & Trạng thái SV",
            "Quản lý hồ sơ và trạng thái học tập sinh viên",
            ModulePlaceholderCard(
                "Quản lý hồ sơ và trạng thái sinh viên",
                "Quản lý khóa/ngành/lớp; thêm, sửa, khóa tài khoản, cập nhật trạng thái học tập "
                "(Đang học / Bảo lưu / Đình chỉ thi); nhập Excel; tìm kiếm & lọc SV.",
                "Thành viên 2 (client/views/ctsv/)",
            ),
        )
        self.add_shared_profile_page()
