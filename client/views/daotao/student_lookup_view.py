"""Giao diện Phòng Đào tạo (3.1.1): Xem, tìm kiếm & lọc danh sách sinh viên (tái sử dụng 2.1.4)."""
from typing import Any

from PySide6.QtWidgets import QDialog, QFormLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from client.controllers.daotao_controller import daotao_controller
from client.views.common.student_directory_widget import StudentDirectoryWidget


class StudentQuickDetailDialog(QDialog):
    def __init__(self, student: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Thông tin sinh viên — {student.get('student_code', '')}")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.addRow("Mã SV:", QLabel(f"<b>{student.get('student_code', '')}</b>"))
        form.addRow("Họ và tên:", QLabel(student.get("full_name", "")))
        form.addRow("Ngày sinh:", QLabel(student.get("date_of_birth") or "--"))
        form.addRow("Giới tính:", QLabel(student.get("gender") or "--"))
        form.addRow("Lớp:", QLabel(student.get("class_code") or "--"))
        form.addRow("Ngành:", QLabel(student.get("major_name") or "--"))
        form.addRow("Khóa:", QLabel(student.get("cohort_code") or "--"))
        form.addRow("Email:", QLabel(student.get("email") or "--"))
        form.addRow("Số điện thoại:", QLabel(student.get("phone") or "--"))
        form.addRow("Trạng thái CTSV:", QLabel(f"<b>{student.get('study_status_label', '')}</b>"))
        form.addRow("Tài khoản:", QLabel("Hoạt động" if student.get("is_active") else "Đã khóa"))
        form.addRow("Ghi chú:", QLabel(student.get("note") or "--"))
        layout.addLayout(form)

        close_btn = QPushButton("Đóng")
        close_btn.setObjectName("PrimaryBtn")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)


class DaoTaoStudentLookupView(QWidget):
    """Màn hình 3.1.1 - Tái sử dụng bộ tìm kiếm & lọc SV của Phòng CTSV."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(10)

        self.directory = StudentDirectoryWidget(daotao_controller.list_students, parent=self)
        self.directory.student_double_clicked.connect(self._open_detail)

        detail_btn = QPushButton("Xem chi tiết SV")
        detail_btn.clicked.connect(self._view_selected)
        self.directory.add_action_button(detail_btn)

        root.addWidget(self.directory)

    def reload_all(self) -> None:
        self.directory.reload_all()

    def _view_selected(self) -> None:
        s = self.directory.selected_student()
        if s:
            self._open_detail(s)

    def _open_detail(self, student: dict[str, Any]) -> None:
        StudentQuickDetailDialog(student, parent=self).exec()
