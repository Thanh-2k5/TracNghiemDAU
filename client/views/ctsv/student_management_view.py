"""Giao diện Phòng CTSV: 2.1.1 Hồ sơ & Trạng thái SV, 2.1.2 Nhập Excel, 2.1.4 Tìm kiếm & Lọc."""
from pathlib import Path
from typing import Any, Optional

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QHeaderView,
)

from client.api.http_client import APIError
from client.controllers.ctsv_controller import ctsv_controller
from client.views.common.student_directory_widget import StudentDirectoryWidget


class StudentFormDialog(QDialog):
    """Hộp thoại Thêm mới / Chỉnh sửa hồ sơ sinh viên (2.1.1)."""

    def __init__(
        self,
        classes: list[dict[str, Any]],
        student: Optional[dict[str, Any]] = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.editing = student
        self.setWindowTitle("Sửa hồ sơ sinh viên" if student else "Thêm sinh viên mới")
        self.setModal(True)
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self.code_edit = QLineEdit(student["student_code"] if student else "")
        self.code_edit.setPlaceholderText("VD: sv221009 (dùng làm tên đăng nhập)")
        if student:
            self.code_edit.setReadOnly(True)

        self.name_edit = QLineEdit(student["full_name"] if student else "")
        self.dob_edit = QLineEdit(student.get("date_of_birth") or "" if student else "")
        self.dob_edit.setPlaceholderText("YYYY-MM-DD (VD: 2004-05-15)")

        self.gender_combo = QComboBox()
        self.gender_combo.addItem("-- Chưa chọn --", "")
        for g in ("Nam", "Nữ", "Khác"):
            self.gender_combo.addItem(g, g)
        if student and student.get("gender"):
            idx = self.gender_combo.findData(student["gender"])
            if idx >= 0:
                self.gender_combo.setCurrentIndex(idx)

        self.class_combo = QComboBox()
        self.class_combo.addItem("-- Chưa xếp lớp --", None)
        for cl in classes:
            self.class_combo.addItem(f"{cl['code']} — {cl['major_name']} ({cl['cohort_code']})", cl["id"])
        if student and student.get("class_id"):
            idx = self.class_combo.findData(student["class_id"])
            if idx >= 0:
                self.class_combo.setCurrentIndex(idx)

        self.email_edit = QLineEdit(student.get("email") or "" if student else "")
        self.phone_edit = QLineEdit(student.get("phone") or "" if student else "")

        self.status_combo = QComboBox()
        self.status_combo.addItem("Đang học", "DANG_HOC")
        self.status_combo.addItem("Bảo lưu", "BAO_LUU")
        self.status_combo.addItem("Đình chỉ thi", "DINH_CHI_THI")
        if student:
            idx = self.status_combo.findData(student.get("study_status"))
            if idx >= 0:
                self.status_combo.setCurrentIndex(idx)

        self.note_edit = QLineEdit(student.get("note") or "" if student else "")

        form.addRow("Mã sinh viên (*):", self.code_edit)
        form.addRow("Họ và tên (*):", self.name_edit)
        form.addRow("Ngày sinh:", self.dob_edit)
        form.addRow("Giới tính:", self.gender_combo)
        form.addRow("Lớp sinh hoạt:", self.class_combo)
        form.addRow("Email:", self.email_edit)
        form.addRow("Số điện thoại:", self.phone_edit)
        form.addRow("Trạng thái học tập:", self.status_combo)
        form.addRow("Ghi chú:", self.note_edit)

        if not student:
            self.pwd_edit = QLineEdit()
            self.pwd_edit.setEchoMode(QLineEdit.Password)
            self.pwd_edit.setPlaceholderText("Để trống => dùng mật khẩu mặc định hệ thống")
            self.active_cb = QCheckBox("Kích hoạt tài khoản ngay")
            self.active_cb.setChecked(True)
            form.addRow("Mật khẩu khởi tạo:", self.pwd_edit)
            form.addRow("Tài khoản:", self.active_cb)

        layout.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton("Hủy")
        save_btn = QPushButton("Lưu hồ sơ")
        save_btn.setObjectName("PrimaryBtn")
        cancel_btn.clicked.connect(self.reject)
        save_btn.clicked.connect(self._submit)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        layout.addLayout(btns)

    def _submit(self) -> None:
        try:
            payload: dict[str, Any] = {
                "full_name": self.name_edit.text().strip(),
                "email": self.email_edit.text().strip() or None,
                "phone": self.phone_edit.text().strip() or None,
                "class_id": self.class_combo.currentData(),
                "date_of_birth": self.dob_edit.text().strip() or None,
                "gender": self.gender_combo.currentData() or None,
                "study_status": self.status_combo.currentData(),
                "note": self.note_edit.text().strip() or None,
            }
            if self.editing:
                ctsv_controller.update_student(self.editing["id"], payload)
            else:
                payload["student_code"] = self.code_edit.text().strip()
                payload["password"] = self.pwd_edit.text() or None
                payload["is_active"] = self.active_cb.isChecked()
                ctsv_controller.create_student(payload)
            self.accept()
        except APIError as err:
            QMessageBox.critical(self, "Không thể lưu hồ sơ sinh viên", err.message)


class StudyStatusDialog(QDialog):
    """Hộp thoại cập nhật nhanh trạng thái học tập sinh viên (2.1.1)."""

    def __init__(self, student: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.student = student
        self.setWindowTitle(f"Cập nhật trạng thái học tập — {student['student_code']}")
        self.setModal(True)
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        info = QLabel(f"Sinh viên: <b>{student['full_name']}</b> ({student['student_code']})")
        layout.addWidget(info)

        form = QFormLayout()
        self.status_combo = QComboBox()
        self.status_combo.addItem("Đang học", "DANG_HOC")
        self.status_combo.addItem("Bảo lưu", "BAO_LUU")
        self.status_combo.addItem("Đình chỉ thi", "DINH_CHI_THI")
        idx = self.status_combo.findData(student.get("study_status"))
        if idx >= 0:
            self.status_combo.setCurrentIndex(idx)

        self.note_edit = QLineEdit(student.get("note") or "")
        self.note_edit.setPlaceholderText("Lý do thay đổi trạng thái (nếu có)")
        form.addRow("Trạng thái học tập:", self.status_combo)
        form.addRow("Ghi chú:", self.note_edit)
        layout.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel = QPushButton("Hủy")
        save = QPushButton("Cập nhật")
        save.setObjectName("PrimaryBtn")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._submit)
        btns.addWidget(cancel)
        btns.addWidget(save)
        layout.addLayout(btns)

    def _submit(self) -> None:
        try:
            ctsv_controller.update_study_status(
                self.student["id"],
                str(self.status_combo.currentData()),
                self.note_edit.text().strip() or None,
            )
            self.accept()
        except APIError as err:
            QMessageBox.critical(self, "Cập nhật thất bại", err.message)


class ImportResultDialog(QDialog):
    """Hiển thị báo cáo kết quả nhập danh sách sinh viên từ Excel (2.1.2)."""

    def __init__(self, report: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Kết quả nhập danh sách sinh viên từ Excel")
        self.resize(640, 400)

        layout = QVBoxLayout(self)
        summary = QLabel(
            f"Tổng số dòng xử lý: <b>{report['total_rows']}</b> &nbsp;|&nbsp; "
            f"Thêm mới: <b style='color:#15803d'>{report['created_count']}</b> &nbsp;|&nbsp; "
            f"Cập nhật: <b style='color:#1d4ed8'>{report['updated_count']}</b> &nbsp;|&nbsp; "
            f"Bỏ qua: <b>{report['skipped_count']}</b> &nbsp;|&nbsp; "
            f"Lỗi: <b style='color:#dc2626'>{len(report.get('errors', []))}</b>"
        )
        layout.addWidget(summary)

        errors = report.get("errors", [])
        if errors:
            tbl = QTableWidget(len(errors), 3)
            tbl.setHorizontalHeaderLabels(["Dòng", "Mã SV", "Chi tiết lỗi"])
            tbl.setEditTriggers(QTableWidget.NoEditTriggers)
            tbl.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
            for r, e in enumerate(errors):
                tbl.setItem(r, 0, QTableWidgetItem(str(e["row"])))
                tbl.setItem(r, 1, QTableWidgetItem(e.get("student_code") or ""))
                tbl.setItem(r, 2, QTableWidgetItem(e["message"]))
            layout.addWidget(tbl)
        else:
            ok_lbl = QLabel("Tất cả dòng dữ liệu hợp lệ đã được nhập thành công!")
            ok_lbl.setStyleSheet("color: #15803d; font-weight: 700; padding: 12px 0;")
            layout.addWidget(ok_lbl)
            layout.addStretch()

        close_btn = QPushButton("Đóng")
        close_btn.setObjectName("PrimaryBtn")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)


class StudentManagementView(QWidget):
    """Màn hình chính Phòng CTSV: Quản lý hồ sơ, trạng thái SV & Nhập Excel."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(10)

        self.directory = StudentDirectoryWidget(ctsv_controller.list_students, parent=self)
        self.directory.student_double_clicked.connect(lambda _: self._edit_student())

        add_btn = QPushButton("+ Thêm SV")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._create_student)

        edit_btn = QPushButton("Sửa hồ sơ")
        edit_btn.clicked.connect(self._edit_student)

        status_btn = QPushButton("Trạng thái học tập")
        status_btn.setObjectName("WarningBtn")
        status_btn.clicked.connect(self._update_study_status)

        lock_btn = QPushButton("Khóa / Mở khóa TK")
        lock_btn.setObjectName("DangerBtn")
        lock_btn.clicked.connect(self._toggle_account_lock)

        tpl_btn = QPushButton("Biểu mẫu Excel")
        tpl_btn.clicked.connect(self._download_template)

        import_btn = QPushButton("Nhập Excel (.xlsx)")
        import_btn.setObjectName("SuccessBtn")
        import_btn.clicked.connect(self._import_excel)

        for btn in (add_btn, edit_btn, status_btn, lock_btn, tpl_btn, import_btn):
            self.directory.add_action_button(btn)

        root.addWidget(self.directory)

    def reload_all(self) -> None:
        self.directory.reload_all()

    def _create_student(self) -> None:
        self.directory.reload_filters()
        _, _, classes = self.directory.get_filter_options()
        dlg = StudentFormDialog(classes, student=None, parent=self)
        if dlg.exec() == QDialog.Accepted:
            self.directory.load_students()

    def _edit_student(self) -> None:
        student = self.directory.selected_student()
        if not student:
            return
        self.directory.reload_filters()
        _, _, classes = self.directory.get_filter_options()
        dlg = StudentFormDialog(classes, student=student, parent=self)
        if dlg.exec() == QDialog.Accepted:
            self.directory.load_students()

    def _update_study_status(self) -> None:
        student = self.directory.selected_student()
        if not student:
            return
        dlg = StudyStatusDialog(student, parent=self)
        if dlg.exec() == QDialog.Accepted:
            self.directory.load_students()

    def _toggle_account_lock(self) -> None:
        student = self.directory.selected_student()
        if not student:
            return
        target = not bool(student.get("is_active"))
        verb = "MỞ KHÓA" if target else "KHÓA"
        ans = QMessageBox.question(
            self,
            f"Xác nhận {verb} tài khoản sinh viên",
            f"Bạn có chắc muốn {verb} tài khoản '{student['student_code']}' ({student['full_name']})?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if ans != QMessageBox.Yes:
            return
        try:
            ctsv_controller.set_account_status(student["id"], target)
            self.directory.load_students()
        except APIError as err:
            QMessageBox.critical(self, "Thao tác thất bại", err.message)

    def _download_template(self) -> None:
        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Lưu biểu mẫu Excel nhập sinh viên",
            "BieuMau_NhapSinhVien_DAU.xlsx",
            "Excel Files (*.xlsx)",
        )
        if not save_path:
            return
        try:
            ctsv_controller.download_excel_template(Path(save_path))
            QMessageBox.information(self, "Thành công", f"Đã lưu biểu mẫu tại:\n{save_path}")
        except APIError as err:
            QMessageBox.critical(self, "Không thể tải biểu mẫu", err.message)

    def _import_excel(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Chọn tệp Excel danh sách sinh viên",
            "",
            "Excel Files (*.xlsx)",
        )
        if not file_path:
            return
        try:
            report = ctsv_controller.import_students_excel(Path(file_path), update_existing=True)
            ImportResultDialog(report, parent=self).exec()
            self.directory.reload_all()
        except APIError as err:
            QMessageBox.critical(self, "Nhập Excel thất bại", err.message)
