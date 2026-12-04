"""Giao diện Phòng Đào tạo (3.2.1): Tự động kiểm tra điều kiện dự thi."""
from typing import Any, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from client.api.http_client import APIError
from client.controllers.ctsv_controller import ctsv_controller
from client.controllers.daotao_controller import daotao_controller


class EnrollmentAddDialog(QDialog):
    """Thêm hoặc cập nhật đăng ký học phần cho sinh viên."""

    def __init__(
        self,
        students: list[dict[str, Any]],
        semesters: list[str],
        subjects: list[dict[str, str]],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Thêm dữ liệu đăng ký học phần & học phí")
        self.setModal(True)
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self.student_combo = QComboBox()
        for s in students:
            self.student_combo.addItem(
                f"{s['student_code']} — {s['full_name']} ({s.get('class_code') or '--'})",
                s["user_id"],
            )

        self.semester_combo = QComboBox()
        self.semester_combo.setEditable(True)
        for sem in semesters:
            self.semester_combo.addItem(sem)

        self.subject_combo = QComboBox()
        for sub in subjects:
            self.subject_combo.addItem(
                f"{sub['subject_code']} — {sub['subject_name']}",
                sub,
            )
        self.subject_combo.currentIndexChanged.connect(self._on_subject_pick)

        self.sub_code_edit = QLineEdit()
        self.sub_name_edit = QLineEdit()
        if subjects:
            self.sub_code_edit.setText(subjects[0]["subject_code"])
            self.sub_name_edit.setText(subjects[0]["subject_name"])

        self.score_spin = QDoubleSpinBox()
        self.score_spin.setRange(0.0, 10.0)
        self.score_spin.setSingleStep(0.5)
        self.score_spin.setValue(7.0)

        self.reg_cb = QCheckBox("Đã đăng ký tín chỉ")
        self.reg_cb.setChecked(True)

        self.paid_cb = QCheckBox("Đã hoàn thành học phí")
        self.paid_cb.setChecked(True)

        form.addRow("Sinh viên (*):", self.student_combo)
        form.addRow("Học kỳ (*):", self.semester_combo)
        form.addRow("Chọn học phần có sẵn:", self.subject_combo)
        form.addRow("Mã học phần (*):", self.sub_code_edit)
        form.addRow("Tên học phần (*):", self.sub_name_edit)
        form.addRow("Điểm quá trình:", self.score_spin)
        form.addRow("Tín chỉ:", self.reg_cb)
        form.addRow("Học phí:", self.paid_cb)
        layout.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel = QPushButton("Hủy")
        save = QPushButton("Lưu dữ liệu")
        save.setObjectName("PrimaryBtn")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._submit)
        btns.addWidget(cancel)
        btns.addWidget(save)
        layout.addLayout(btns)

    def _on_subject_pick(self) -> None:
        data = self.subject_combo.currentData()
        if isinstance(data, dict):
            self.sub_code_edit.setText(data.get("subject_code", ""))
            self.sub_name_edit.setText(data.get("subject_name", ""))

    def _submit(self) -> None:
        if self.student_combo.currentData() is None:
            QMessageBox.warning(self, "Thiếu thông tin", "Chưa có sinh viên để chọn.")
            return
        try:
            daotao_controller.upsert_enrollment(
                {
                    "student_id": int(self.student_combo.currentData()),
                    "semester": self.semester_combo.currentText().strip(),
                    "subject_code": self.sub_code_edit.text().strip().upper(),
                    "subject_name": self.sub_name_edit.text().strip(),
                    "credits": 3,
                    "is_registered": self.reg_cb.isChecked(),
                    "process_score": round(self.score_spin.value(), 2),
                    "tuition_paid": self.paid_cb.isChecked(),
                }
            )
            self.accept()
        except APIError as err:
            QMessageBox.critical(self, "Không thể lưu dữ liệu", err.message)


class EnrollmentEditDialog(QDialog):
    """Cập nhật đăng ký tín chỉ, điểm quá trình, học phí của một bản ghi."""

    def __init__(self, row: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.row_data = row
        self.setWindowTitle(f"Cập nhật học vụ — {row['student_code']} ({row['subject_code']})")
        self.setModal(True)
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)
        info = QLabel(
            f"Sinh viên: <b>{row['full_name']}</b> ({row['student_code']})<br>"
            f"Học phần: <b>{row['subject_code']} — {row['subject_name']}</b>"
        )
        layout.addWidget(info)

        form = QFormLayout()
        self.reg_cb = QCheckBox("Đã đăng ký tín chỉ")
        self.reg_cb.setChecked(bool(row.get("is_registered")))

        self.score_spin = QDoubleSpinBox()
        self.score_spin.setRange(0.0, 10.0)
        self.score_spin.setSingleStep(0.5)
        self.score_spin.setValue(float(row["process_score"]) if row.get("process_score") is not None else 0.0)

        self.paid_cb = QCheckBox("Đã đóng học phí")
        self.paid_cb.setChecked(bool(row.get("tuition_paid")))

        form.addRow("Đăng ký tín chỉ:", self.reg_cb)
        form.addRow("Điểm quá trình:", self.score_spin)
        form.addRow("Học phí:", self.paid_cb)
        layout.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel = QPushButton("Hủy")
        save = QPushButton("Cập nhật & Kiểm tra lại")
        save.setObjectName("PrimaryBtn")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._submit)
        btns.addWidget(cancel)
        btns.addWidget(save)
        layout.addLayout(btns)

    def _submit(self) -> None:
        try:
            daotao_controller.update_enrollment(
                self.row_data["id"],
                self.reg_cb.isChecked(),
                round(self.score_spin.value(), 2),
                self.paid_cb.isChecked(),
            )
            self.accept()
        except APIError as err:
            QMessageBox.critical(self, "Cập nhật thất bại", err.message)


class EligibilityCheckView(QWidget):
    """Màn hình 3.2.1: Đối chiếu trạng thái CTSV, ĐK tín chỉ, điểm quá trình, học phí."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rows: list[dict[str, Any]] = []
        self._semesters: list[str] = []
        self._subjects: list[dict[str, str]] = []
        self._build_ui()
        self.reload_all()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # --- Thẻ lọc & nút chạy đối chiếu tự động ---
        top_card = QFrame()
        top_card.setObjectName("Card")
        tl = QVBoxLayout(top_card)
        tl.setContentsMargins(14, 12, 14, 12)
        tl.setSpacing(8)

        r1 = QHBoxLayout()
        self.sem_combo = QComboBox()
        self.sem_combo.addItem("Tất cả học kỳ", "")
        self.sem_combo.currentIndexChanged.connect(self.load_enrollments)

        self.sub_combo = QComboBox()
        self.sub_combo.addItem("Tất cả học phần", "")
        self.sub_combo.currentIndexChanged.connect(self.load_enrollments)

        self.eligible_filter = QComboBox()
        self.eligible_filter.addItem("Tất cả trạng thái", None)
        self.eligible_filter.addItem("Đủ điều kiện", True)
        self.eligible_filter.addItem("Không đủ điều kiện", False)
        self.eligible_filter.currentIndexChanged.connect(self.load_enrollments)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Tìm Mã SV, họ tên, mã môn...")
        self.search_edit.returnPressed.connect(self.load_enrollments)

        r1.addWidget(QLabel("Học kỳ:"))
        r1.addWidget(self.sem_combo, 1)
        r1.addWidget(QLabel("Học phần:"))
        r1.addWidget(self.sub_combo, 2)
        r1.addWidget(self.eligible_filter, 1)
        r1.addWidget(self.search_edit, 2)

        r2 = QHBoxLayout()
        r2.addWidget(QLabel("Điểm QT tối thiểu:"))
        self.min_score_spin = QDoubleSpinBox()
        self.min_score_spin.setRange(0.0, 10.0)
        self.min_score_spin.setSingleStep(0.5)
        self.min_score_spin.setValue(4.0)
        self.min_score_spin.setFixedWidth(80)
        r2.addWidget(self.min_score_spin)

        check_btn = QPushButton("Chạy kiểm tra điều kiện tự động")
        check_btn.setObjectName("PrimaryBtn")
        check_btn.clicked.connect(self._run_auto_check)

        add_btn = QPushButton("+ Thêm ĐK học phần")
        add_btn.setObjectName("SuccessBtn")
        add_btn.clicked.connect(self._open_add_dialog)

        edit_btn = QPushButton("Cập nhật ĐK / Điểm / Học phí")
        edit_btn.clicked.connect(self._open_edit_dialog)

        refresh_btn = QPushButton("Làm mới")
        refresh_btn.clicked.connect(self.reload_all)

        r2.addWidget(check_btn)
        r2.addStretch()
        r2.addWidget(add_btn)
        r2.addWidget(edit_btn)
        r2.addWidget(refresh_btn)

        tl.addLayout(r1)
        tl.addLayout(r2)
        root.addWidget(top_card)

        # --- Thẻ thống kê nhanh ---
        stats_row = QHBoxLayout()
        self.lbl_total = self._make_stat(stats_row, "Tổng hồ sơ xét duyệt", "0", "#1e293b")
        self.lbl_ok = self._make_stat(stats_row, "Đủ điều kiện dự thi", "0", "#15803d")
        self.lbl_fail = self._make_stat(stats_row, "Không đủ điều kiện", "0", "#dc2626")
        self.lbl_pending = self._make_stat(stats_row, "Chưa kiểm tra", "0", "#d97706")
        root.addLayout(stats_row)

        # --- Bảng đối chiếu 4 tiêu chí ---
        self.table = QTableWidget(0, 10)
        self.table.setHorizontalHeaderLabels(
            [
                "Mã SV",
                "Họ và tên",
                "Lớp",
                "Học phần",
                "Trạng thái CTSV",
                "ĐK tín chỉ",
                "Điểm QT",
                "Học phí",
                "Kết luận",
                "Chi tiết lý do",
            ]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(35)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        h.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.Stretch)
        h.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(7, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(8, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(9, QHeaderView.Stretch)
        self.table.doubleClicked.connect(lambda _: self._open_edit_dialog())
        root.addWidget(self.table, 1)

    def _make_stat(self, parent_layout: QHBoxLayout, title: str, val: str, color: str) -> QLabel:
        card = QFrame()
        card.setObjectName("StatCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 10, 14, 10)
        t = QLabel(title)
        t.setObjectName("MutedText")
        v = QLabel(val)
        v.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {color};")
        lay.addWidget(t)
        lay.addWidget(v)
        parent_layout.addWidget(card)
        return v

    def reload_all(self) -> None:
        try:
            opts = daotao_controller.get_academic_options()
            self._semesters = opts.get("semesters", [])
            self._subjects = opts.get("subjects", [])

            cur_sem = self.sem_combo.currentData()
            cur_sub = self.sub_combo.currentData()

            self.sem_combo.blockSignals(True)
            self.sem_combo.clear()
            self.sem_combo.addItem("Tất cả học kỳ", "")
            for s in self._semesters:
                self.sem_combo.addItem(s, s)
            idx = self.sem_combo.findData(cur_sem)
            if idx >= 0:
                self.sem_combo.setCurrentIndex(idx)
            self.sem_combo.blockSignals(False)

            self.sub_combo.blockSignals(True)
            self.sub_combo.clear()
            self.sub_combo.addItem("Tất cả học phần", "")
            for sub in self._subjects:
                self.sub_combo.addItem(f"{sub['subject_code']} — {sub['subject_name']}", sub["subject_code"])
            idx = self.sub_combo.findData(cur_sub)
            if idx >= 0:
                self.sub_combo.setCurrentIndex(idx)
            self.sub_combo.blockSignals(False)
        except APIError:
            pass
        self.load_enrollments()

    def load_enrollments(self) -> None:
        try:
            self._rows = daotao_controller.list_enrollments(
                semester=self.sem_combo.currentData() or None,
                subject_code=self.sub_combo.currentData() or None,
                keyword=self.search_edit.text(),
                eligible_only=self.eligible_filter.currentData(),
            )
            self._render_table()
        except APIError as err:
            QMessageBox.warning(self, "Không thể tải dữ liệu", err.message)

    def _render_table(self) -> None:
        self.table.setRowCount(len(self._rows))
        ok_cnt = 0
        fail_cnt = 0
        pending_cnt = 0

        for r, item in enumerate(self._rows):
            elig = item.get("is_eligible")
            if elig is True:
                ok_cnt += 1
                res_txt, res_color = "Đủ điều kiện", "#15803d"
            elif elig is False:
                fail_cnt += 1
                res_txt, res_color = "Không đủ ĐK", "#dc2626"
            else:
                pending_cnt += 1
                res_txt, res_color = "Chưa xét", "#d97706"

            ctsv_lbl = item.get("study_status_label", "")
            if not item.get("account_active", True):
                ctsv_lbl += " (TK khóa)"

            cells = [
                item.get("student_code", ""),
                item.get("full_name", ""),
                item.get("class_code") or "--",
                f"{item.get('subject_code', '')} — {item.get('subject_name', '')}",
                ctsv_lbl,
                "Đã ĐK" if item.get("is_registered") else "Chưa ĐK",
                f"{item['process_score']:.1f}" if item.get("process_score") is not None else "--",
                "Đã đóng" if item.get("tuition_paid") else "Chưa đóng",
                res_txt,
                item.get("ineligible_reasons") or ("Đạt đủ 4 tiêu chí" if elig is True else "--"),
            ]
            for c, val in enumerate(cells):
                cell = QTableWidgetItem(str(val))
                if c in (0, 2, 4, 5, 6, 7, 8):
                    cell.setTextAlignment(Qt.AlignCenter)
                if c == 4:
                    st = item.get("study_status")
                    cell.setForeground(QColor("#15803d" if st == "DANG_HOC" and item.get("account_active") else "#dc2626"))
                elif c == 5:
                    cell.setForeground(QColor("#15803d" if item.get("is_registered") else "#dc2626"))
                elif c == 7:
                    cell.setForeground(QColor("#15803d" if item.get("tuition_paid") else "#dc2626"))
                elif c == 8:
                    cell.setForeground(QColor(res_color))
                else:
                    cell.setForeground(QColor("#0f172a"))
                self.table.setItem(r, c, cell)

        self.lbl_total.setText(str(len(self._rows)))
        self.lbl_ok.setText(str(ok_cnt))
        self.lbl_fail.setText(str(fail_cnt))
        self.lbl_pending.setText(str(pending_cnt))

    def _run_auto_check(self) -> None:
        try:
            summary = daotao_controller.check_eligibility(
                semester=self.sem_combo.currentData() or None,
                subject_code=self.sub_combo.currentData() or None,
                min_process_score=self.min_score_spin.value(),
            )
            self.load_enrollments()
            QMessageBox.information(
                self,
                "Hoàn tất kiểm tra điều kiện dự thi",
                f"Đã đối chiếu tự động {summary['checked_count']} hồ sơ "
                f"(Điểm QT tối thiểu >= {summary['min_process_score']:.1f}):\n\n"
                f"• Đủ điều kiện dự thi: {summary['eligible_count']} sinh viên\n"
                f"• Không đủ điều kiện: {summary['ineligible_count']} sinh viên",
            )
        except APIError as err:
            QMessageBox.critical(self, "Kiểm tra thất bại", err.message)

    def _open_add_dialog(self) -> None:
        try:
            students, _ = ctsv_controller.list_students(page=1, page_size=500)
        except APIError as err:
            QMessageBox.critical(self, "Lỗi", err.message)
            return
        dlg = EnrollmentAddDialog(students, self._semesters or ["HK2-2025-2026"], self._subjects, parent=self)
        if dlg.exec() == QDialog.Accepted:
            self.reload_all()

    def _open_edit_dialog(self) -> None:
        row_idx = self.table.currentRow()
        if not (0 <= row_idx < len(self._rows)):
            QMessageBox.information(self, "Chưa chọn", "Vui lòng chọn một dòng trong bảng.")
            return
        dlg = EnrollmentEditDialog(self._rows[row_idx], parent=self)
        if dlg.exec() == QDialog.Accepted:
            self.load_enrollments()
