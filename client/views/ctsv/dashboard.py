"""Khung làm việc của Phòng Công tác Sinh viên (2.1)."""
from PySide6.QtWidgets import QWidget

from client.views.common.role_shell import RoleWorkspaceShell
from client.views.ctsv.org_structure_view import OrgStructureView
from client.views.ctsv.student_management_view import StudentManagementView


class CTSVDashboardView(RoleWorkspaceShell):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("CTSV", "Phòng Công tác Sinh viên", parent)
        self.student_view = StudentManagementView()
        self.org_view = OrgStructureView()

        self.add_page(
            "Hồ sơ & Trạng thái SV",
            "Quản lý hồ sơ, trạng thái học tập & nhập Excel sinh viên",
            self.student_view,
        )
        self.add_page(
            "Khóa / Ngành / Lớp",
            "Quản lý Khóa đào tạo, Ngành đào tạo và Lớp sinh hoạt",
            self.org_view,
        )
        self.add_shared_profile_page()

        self.stack.currentChanged.connect(self._on_page_changed)

    def _on_page_changed(self, index: int) -> None:
        widget = self.stack.widget(index)
        if widget is self.student_view:
            self.student_view.reload_all()
        elif widget is self.org_view:
            self.org_view.reload_all()
