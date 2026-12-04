"""Khung làm việc của Phòng Đào tạo (3.1 - 3.4)."""
from PySide6.QtWidgets import QWidget

from client.views.common.role_shell import RoleWorkspaceShell
from client.views.daotao.eligibility_check_view import EligibilityCheckView
from client.views.daotao.eligibility_export_view import EligibilityExportView
from client.views.daotao.exam_list_approval_view import ExamListApprovalView
from client.views.daotao.student_lookup_view import DaoTaoStudentLookupView


class DaoTaoDashboardView(RoleWorkspaceShell):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("DAOTAO", "Phòng Đào tạo", parent)
        self.student_lookup_view = DaoTaoStudentLookupView()
        self.eligibility_check_view = EligibilityCheckView()
        self.exam_list_view = ExamListApprovalView()
        self.export_view = EligibilityExportView()

        self.add_page(
            "Danh sách sinh viên",
            "Xem, tìm kiếm và lọc danh sách sinh viên",
            self.student_lookup_view,
        )
        self.add_page(
            "Kiểm tra điều kiện thi",
            "Đối chiếu tự động điều kiện dự thi sinh viên",
            self.eligibility_check_view,
        )
        self.add_page(
            "Lập & Phê duyệt DS",
            "Lập, phê duyệt & chốt khóa danh sách dự thi",
            self.exam_list_view,
        )
        self.add_page(
            "Tra cứu & Xuất Excel",
            "Tra cứu danh sách đủ điều kiện dự thi & Xuất Excel (.xlsx)",
            self.export_view,
        )
        self.add_shared_profile_page()

        self.stack.currentChanged.connect(self._on_page_changed)

    def _on_page_changed(self, index: int) -> None:
        widget = self.stack.widget(index)
        if widget is self.student_lookup_view:
            self.student_lookup_view.reload_all()
        elif widget is self.eligibility_check_view:
            self.eligibility_check_view.reload_all()
        elif widget is self.exam_list_view:
            self.exam_list_view.reload_all()
        elif widget is self.export_view:
            self.export_view.reload_all()
