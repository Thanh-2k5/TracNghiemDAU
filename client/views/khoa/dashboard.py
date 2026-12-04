"""Khung làm việc của Khoa."""
from PySide6.QtWidgets import QWidget

from client.views.common.role_shell import ModulePlaceholderCard, RoleWorkspaceShell


class KhoaDashboardView(RoleWorkspaceShell):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("KHOA", "Khoa chuyên môn", parent)
        self.add_page(
            "Môn học / Học phần",
            "Quản lý môn học / học phần",
            ModulePlaceholderCard(
                "Quản lý thông số học phần",
                "Thêm, sửa, xóa mã môn, tên môn, số tín chỉ, thời gian thi và tìm kiếm môn học.",
                "Thành viên 3 (client/views/khoa/)",
            ),
        )
        self.add_page(
            "Chương kiến thức",
            "Quản lý chương kiến thức",
            ModulePlaceholderCard(
                "Cấu trúc chương kiến thức",
                "Thêm, sửa, xóa và sắp xếp thứ tự chương thuộc từng học phần.",
                "Thành viên 3 (client/views/khoa/)",
            ),
        )
        self.add_page(
            "Ngân hàng câu hỏi",
            "Quản lý ngân hàng câu hỏi 7 dạng",
            ModulePlaceholderCard(
                "Ngân hàng câu hỏi trắc nghiệm & Ma trận đề",
                "Quản lý 7 dạng câu hỏi, import Excel/Word, lập ma trận và lọc theo độ khó.",
                "Thành viên 3 (client/views/khoa/)",
            ),
        )
        self.add_shared_profile_page()
