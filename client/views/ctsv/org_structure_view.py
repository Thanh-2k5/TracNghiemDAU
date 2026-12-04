"""Giao diện Phòng CTSV: Quản lý Khóa / Ngành / Lớp."""
from typing import Any, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from client.api.http_client import APIError
from client.controllers.ctsv_controller import ctsv_controller


class CohortDialog(QDialog):
    def __init__(self, cohort: Optional[dict[str, Any]] = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.editing = cohort
        self.setWindowTitle("Sửa khóa đào tạo" if cohort else "Thêm khóa đào tạo")
        self.setModal(True)
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.code_edit = QLineEdit(cohort["code"] if cohort else "")
        self.code_edit.setPlaceholderText("VD: K22, K23, K24")
        if cohort:
            self.code_edit.setReadOnly(True)
        self.name_edit = QLineEdit(cohort["name"] if cohort else "")
        self.name_edit.setPlaceholderText("VD: Khóa 2024")
        self.start_spin = QSpinBox()
        self.start_spin.setRange(2000, 2100)
        self.start_spin.setValue(int(cohort["start_year"]) if cohort else 2024)
        self.end_spin = QSpinBox()
        self.end_spin.setRange(2000, 2100)
        self.end_spin.setValue(int(cohort["end_year"]) if cohort else 2028)
        self.active_cb = QCheckBox("Đang hoạt động")
        self.active_cb.setChecked(bool(cohort["is_active"]) if cohort else True)

        form.addRow("Mã khóa (*):", self.code_edit)
        form.addRow("Tên khóa (*):", self.name_edit)
        form.addRow("Năm bắt đầu:", self.start_spin)
        form.addRow("Năm kết thúc:", self.end_spin)
        form.addRow("Trạng thái:", self.active_cb)
        layout.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel = QPushButton("Hủy")
        save = QPushButton("Lưu khóa")
        save.setObjectName("PrimaryBtn")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._submit)
        btns.addWidget(cancel)
        btns.addWidget(save)
        layout.addLayout(btns)

    def _submit(self) -> None:
        try:
            if self.editing:
                ctsv_controller.update_cohort(
                    self.editing["id"],
                    self.name_edit.text(),
                    self.start_spin.value(),
                    self.end_spin.value(),
                    self.active_cb.isChecked(),
                )
            else:
                ctsv_controller.create_cohort(
                    self.code_edit.text(),
                    self.name_edit.text(),
                    self.start_spin.value(),
                    self.end_spin.value(),
                    self.active_cb.isChecked(),
                )
            self.accept()
        except APIError as err:
            QMessageBox.critical(self, "Không thể lưu khóa", err.message)


class MajorDialog(QDialog):
    def __init__(self, major: Optional[dict[str, Any]] = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.editing = major
        self.setWindowTitle("Sửa ngành đào tạo" if major else "Thêm ngành đào tạo")
        self.setModal(True)
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.code_edit = QLineEdit(major["code"] if major else "")
        self.code_edit.setPlaceholderText("VD: CNTT, KTPM, KT")
        if major:
            self.code_edit.setReadOnly(True)
        self.name_edit = QLineEdit(major["name"] if major else "")
        self.faculty_edit = QLineEdit(major.get("faculty_name") or "" if major else "")
        self.faculty_edit.setPlaceholderText("VD: Khoa Công nghệ Thông tin")
        self.active_cb = QCheckBox("Đang đào tạo")
        self.active_cb.setChecked(bool(major["is_active"]) if major else True)

        form.addRow("Mã ngành (*):", self.code_edit)
        form.addRow("Tên ngành (*):", self.name_edit)
        form.addRow("Khoa quản lý:", self.faculty_edit)
        form.addRow("Trạng thái:", self.active_cb)
        layout.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel = QPushButton("Hủy")
        save = QPushButton("Lưu ngành")
        save.setObjectName("PrimaryBtn")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._submit)
        btns.addWidget(cancel)
        btns.addWidget(save)
        layout.addLayout(btns)

    def _submit(self) -> None:
        try:
            if self.editing:
                ctsv_controller.update_major(
                    self.editing["id"],
                    self.name_edit.text(),
                    self.faculty_edit.text(),
                    self.active_cb.isChecked(),
                )
            else:
                ctsv_controller.create_major(
                    self.code_edit.text(),
                    self.name_edit.text(),
                    self.faculty_edit.text(),
                    self.active_cb.isChecked(),
                )
            self.accept()
        except APIError as err:
            QMessageBox.critical(self, "Không thể lưu ngành", err.message)


class StudentClassDialog(QDialog):
    def __init__(
        self,
        cohorts: list[dict[str, Any]],
        majors: list[dict[str, Any]],
        cls: Optional[dict[str, Any]] = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.editing = cls
        self.setWindowTitle("Sửa lớp sinh hoạt" if cls else "Thêm lớp sinh hoạt")
        self.setModal(True)
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.code_edit = QLineEdit(cls["code"] if cls else "")
        self.code_edit.setPlaceholderText("VD: 22CT1, 23KT1")
        if cls:
            self.code_edit.setReadOnly(True)
        self.name_edit = QLineEdit(cls["name"] if cls else "")
        self.name_edit.setPlaceholderText("VD: Lớp 22CT1")

        self.cohort_combo = QComboBox()
        for c in cohorts:
            self.cohort_combo.addItem(f"{c['code']} - {c['name']}", c["id"])
        if cls:
            idx = self.cohort_combo.findData(cls["cohort_id"])
            if idx >= 0:
                self.cohort_combo.setCurrentIndex(idx)

        self.major_combo = QComboBox()
        for m in majors:
            self.major_combo.addItem(f"{m['code']} - {m['name']}", m["id"])
        if cls:
            idx = self.major_combo.findData(cls["major_id"])
            if idx >= 0:
                self.major_combo.setCurrentIndex(idx)

        self.advisor_edit = QLineEdit(cls.get("advisor_name") or "" if cls else "")
        self.active_cb = QCheckBox("Đang hoạt động")
        self.active_cb.setChecked(bool(cls["is_active"]) if cls else True)

        form.addRow("Mã lớp (*):", self.code_edit)
        form.addRow("Tên lớp (*):", self.name_edit)
        form.addRow("Khóa (*):", self.cohort_combo)
        form.addRow("Ngành (*):", self.major_combo)
        form.addRow("Cố vấn học tập:", self.advisor_edit)
        form.addRow("Trạng thái:", self.active_cb)
        layout.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel = QPushButton("Hủy")
        save = QPushButton("Lưu lớp")
        save.setObjectName("PrimaryBtn")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._submit)
        btns.addWidget(cancel)
        btns.addWidget(save)
        layout.addLayout(btns)

    def _submit(self) -> None:
        if self.cohort_combo.currentData() is None or self.major_combo.currentData() is None:
            QMessageBox.warning(self, "Thiếu dữ liệu", "Vui lòng tạo Khóa và Ngành trước khi thêm Lớp.")
            return
        try:
            if self.editing:
                ctsv_controller.update_class(
                    self.editing["id"],
                    self.name_edit.text(),
                    int(self.cohort_combo.currentData()),
                    int(self.major_combo.currentData()),
                    self.advisor_edit.text(),
                    self.active_cb.isChecked(),
                )
            else:
                ctsv_controller.create_class(
                    self.code_edit.text(),
                    self.name_edit.text(),
                    int(self.cohort_combo.currentData()),
                    int(self.major_combo.currentData()),
                    self.advisor_edit.text(),
                    self.active_cb.isChecked(),
                )
            self.accept()
        except APIError as err:
            QMessageBox.critical(self, "Không thể lưu lớp", err.message)


class OrgStructureView(QWidget):
    """Màn hình quản lý Khóa / Ngành / Lớp (Phòng CTSV)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._cohorts: list[dict[str, Any]] = []
        self._majors: list[dict[str, Any]] = []
        self._classes: list[dict[str, Any]] = []

        self._build_ui()
        self.reload_all()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        tabs = QTabWidget()
        tabs.addTab(self._build_class_tab(), "Lớp sinh hoạt")
        tabs.addTab(self._build_cohort_tab(), "Khóa đào tạo")
        tabs.addTab(self._build_major_tab(), "Ngành đào tạo")
        root.addWidget(tabs)

    def _make_table(self, headers: list[str]) -> QTableWidget:
        tbl = QTableWidget(0, len(headers))
        tbl.setHorizontalHeaderLabels(headers)
        tbl.setSelectionBehavior(QAbstractItemView.SelectRows)
        tbl.setSelectionMode(QAbstractItemView.SingleSelection)
        tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tbl.setAlternatingRowColors(True)
        tbl.verticalHeader().setVisible(False)
        tbl.verticalHeader().setDefaultSectionSize(35)
        return tbl

    def _build_cohort_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        bar = QHBoxLayout()
        add_btn = QPushButton("+ Thêm khóa")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._add_cohort)
        edit_btn = QPushButton("Sửa khóa")
        edit_btn.clicked.connect(self._edit_cohort)
        del_btn = QPushButton("Xóa khóa")
        del_btn.setObjectName("DangerBtn")
        del_btn.clicked.connect(self._delete_cohort)
        refresh_btn = QPushButton("Làm mới")
        refresh_btn.clicked.connect(self.reload_all)
        bar.addWidget(add_btn)
        bar.addWidget(edit_btn)
        bar.addWidget(del_btn)
        bar.addStretch()
        bar.addWidget(refresh_btn)
        lay.addLayout(bar)

        self.cohort_table = self._make_table(["Mã khóa", "Tên khóa", "Năm bắt đầu", "Năm kết thúc", "Trạng thái"])
        h = self.cohort_table.horizontalHeader()
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        lay.addWidget(self.cohort_table)
        return w

    def _build_major_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        bar = QHBoxLayout()
        add_btn = QPushButton("+ Thêm ngành")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._add_major)
        edit_btn = QPushButton("Sửa ngành")
        edit_btn.clicked.connect(self._edit_major)
        del_btn = QPushButton("Xóa ngành")
        del_btn.setObjectName("DangerBtn")
        del_btn.clicked.connect(self._delete_major)
        refresh_btn = QPushButton("Làm mới")
        refresh_btn.clicked.connect(self.reload_all)
        bar.addWidget(add_btn)
        bar.addWidget(edit_btn)
        bar.addWidget(del_btn)
        bar.addStretch()
        bar.addWidget(refresh_btn)
        lay.addLayout(bar)

        self.major_table = self._make_table(["Mã ngành", "Tên ngành", "Khoa quản lý", "Trạng thái"])
        h = self.major_table.horizontalHeader()
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        lay.addWidget(self.major_table)
        return w

    def _build_class_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        bar = QHBoxLayout()
        add_btn = QPushButton("+ Thêm lớp")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._add_class)
        edit_btn = QPushButton("Sửa lớp")
        edit_btn.clicked.connect(self._edit_class)
        del_btn = QPushButton("Xóa lớp")
        del_btn.setObjectName("DangerBtn")
        del_btn.clicked.connect(self._delete_class)
        refresh_btn = QPushButton("Làm mới")
        refresh_btn.clicked.connect(self.reload_all)
        bar.addWidget(add_btn)
        bar.addWidget(edit_btn)
        bar.addWidget(del_btn)
        bar.addStretch()
        bar.addWidget(refresh_btn)
        lay.addLayout(bar)

        self.class_table = self._make_table(
            ["Mã lớp", "Tên lớp", "Khóa", "Ngành", "Cố vấn học tập", "Sĩ số SV", "Trạng thái"]
        )
        h = self.class_table.horizontalHeader()
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        h.setSectionResizeMode(3, QHeaderView.Stretch)
        h.setSectionResizeMode(4, QHeaderView.Stretch)
        lay.addWidget(self.class_table)
        return w

    def reload_all(self) -> None:
        try:
            self._cohorts = ctsv_controller.list_cohorts()
            self._majors = ctsv_controller.list_majors()
            self._classes = ctsv_controller.list_classes()
        except APIError as err:
            QMessageBox.warning(self, "Lỗi tải dữ liệu", err.message)
            return

        self.cohort_table.setRowCount(len(self._cohorts))
        for r, c in enumerate(self._cohorts):
            vals = [c["code"], c["name"], str(c["start_year"]), str(c["end_year"]),
                    "Hoạt động" if c["is_active"] else "Ngừng"]
            for col, v in enumerate(vals):
                item = QTableWidgetItem(v)
                if col in (0, 2, 3, 4):
                    item.setTextAlignment(Qt.AlignCenter)
                self.cohort_table.setItem(r, col, item)

        self.major_table.setRowCount(len(self._majors))
        for r, m in enumerate(self._majors):
            vals = [m["code"], m["name"], m.get("faculty_name") or "",
                    "Hoạt động" if m["is_active"] else "Ngừng"]
            for col, v in enumerate(vals):
                item = QTableWidgetItem(v)
                if col in (0, 3):
                    item.setTextAlignment(Qt.AlignCenter)
                self.major_table.setItem(r, col, item)

        self.class_table.setRowCount(len(self._classes))
        for r, cl in enumerate(self._classes):
            vals = [
                cl["code"],
                cl["name"],
                cl["cohort_code"],
                f"{cl['major_code']} - {cl['major_name']}",
                cl.get("advisor_name") or "",
                str(cl.get("student_count", 0)),
                "Hoạt động" if cl["is_active"] else "Ngừng",
            ]
            for col, v in enumerate(vals):
                item = QTableWidgetItem(v)
                if col in (0, 2, 5, 6):
                    item.setTextAlignment(Qt.AlignCenter)
                self.class_table.setItem(r, col, item)

    # ---- Cohort actions ----
    def _add_cohort(self) -> None:
        if CohortDialog(parent=self).exec() == QDialog.Accepted:
            self.reload_all()

    def _edit_cohort(self) -> None:
        row = self.cohort_table.currentRow()
        if not (0 <= row < len(self._cohorts)):
            QMessageBox.information(self, "Chưa chọn", "Vui lòng chọn khóa cần sửa.")
            return
        if CohortDialog(self._cohorts[row], parent=self).exec() == QDialog.Accepted:
            self.reload_all()

    def _delete_cohort(self) -> None:
        row = self.cohort_table.currentRow()
        if not (0 <= row < len(self._cohorts)):
            return
        c = self._cohorts[row]
        if QMessageBox.question(self, "Xác nhận xóa", f"Xóa khóa '{c['code']}'?") != QMessageBox.Yes:
            return
        try:
            ctsv_controller.delete_cohort(c["id"])
            self.reload_all()
        except APIError as err:
            QMessageBox.critical(self, "Không thể xóa", err.message)

    # ---- Major actions ----
    def _add_major(self) -> None:
        if MajorDialog(parent=self).exec() == QDialog.Accepted:
            self.reload_all()

    def _edit_major(self) -> None:
        row = self.major_table.currentRow()
        if not (0 <= row < len(self._majors)):
            QMessageBox.information(self, "Chưa chọn", "Vui lòng chọn ngành cần sửa.")
            return
        if MajorDialog(self._majors[row], parent=self).exec() == QDialog.Accepted:
            self.reload_all()

    def _delete_major(self) -> None:
        row = self.major_table.currentRow()
        if not (0 <= row < len(self._majors)):
            return
        m = self._majors[row]
        if QMessageBox.question(self, "Xác nhận xóa", f"Xóa ngành '{m['code']}'?") != QMessageBox.Yes:
            return
        try:
            ctsv_controller.delete_major(m["id"])
            self.reload_all()
        except APIError as err:
            QMessageBox.critical(self, "Không thể xóa", err.message)

    # ---- Class actions ----
    def _add_class(self) -> None:
        if StudentClassDialog(self._cohorts, self._majors, parent=self).exec() == QDialog.Accepted:
            self.reload_all()

    def _edit_class(self) -> None:
        row = self.class_table.currentRow()
        if not (0 <= row < len(self._classes)):
            QMessageBox.information(self, "Chưa chọn", "Vui lòng chọn lớp cần sửa.")
            return
        if StudentClassDialog(self._cohorts, self._majors, self._classes[row], parent=self).exec() == QDialog.Accepted:
            self.reload_all()

    def _delete_class(self) -> None:
        row = self.class_table.currentRow()
        if not (0 <= row < len(self._classes)):
            return
        cl = self._classes[row]
        if QMessageBox.question(self, "Xác nhận xóa", f"Xóa lớp '{cl['code']}'?") != QMessageBox.Yes:
            return
        try:
            ctsv_controller.delete_class(cl["id"])
            self.reload_all()
        except APIError as err:
            QMessageBox.critical(self, "Không thể xóa", err.message)
