"""Khung làm việc của Phòng Đào tạo."""
from PySide6.QtWidgets import QWidget

from client.views.common.role_shell import ModulePlaceholderCard, RoleWorkspaceShell


class DaoTaoDashboardView(RoleWorkspaceShell):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("DAOTAO", "Phòng Đào tạo", parent)
        self.add_page(
            "Danh sách sinh viên",
            "Quản lý danh sách sinh viên",
            ModulePlaceholderCard(
                "Xem, tìm kiếm và lọc danh sách sinh viên",
                "Phục vụ xét duyệt điều kiện dự thi.",
                "Thành viên 2 (client/views/daotao/)",
            ),
        )
        self.add_page(
            "Kiểm tra điều kiện thi",
            "Kiểm tra điều kiện dự thi",
            ModulePlaceholderCard(
                "Đối chiếu tự động điều kiện dự thi",
                "Đối chiếu trạng thái học tập, đăng ký tín chỉ, điểm quá trình, học phí.",
                "Thành viên 2 (client/views/daotao/)",
            ),
        )
        self.add_page(
            "Danh sách dự thi",
            "Lập & phê duyệt danh sách dự thi",
            ModulePlaceholderCard(
                "Lập, chốt danh sách dự thi & Xuất báo cáo Excel",
                "Gán sinh viên vào kỳ thi, chốt khóa danh sách chính thức và xuất tệp .xlsx.",
                "Thành viên 2 (client/views/daotao/)",
            ),
        )
        self.add_shared_profile_page()
