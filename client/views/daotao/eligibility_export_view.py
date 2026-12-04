"""Giao diện Phòng Đào tạo (3.4.1): Tra cứu danh sách đủ điều kiện dự thi & Xuất Excel (.xlsx)."""
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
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
from client.controllers.daotao_controller import daotao_controller


class EligibilityExportView(QWidget):
    """Màn hình 3.4.1 - Tra cứu danh sách dự thi theo kỳ thi, môn học và xuất Excel."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rows: list[dict[str, Any]] = []
        self._build_ui()
        self.reload_all()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        filter_card = QFrame()
        filter_card.setObjectName("Card")
        fl = QVBoxLayout(filter_card)
        fl.setContentsMargins(14, 12, 14, 12)
        fl.setSpacing(8)

        r1 = QHBoxLayout()
        self.period_combo = QComboBox()
        self.period_combo.addItem("Tất cả kỳ thi", None)
        self.period_combo.currentIndexChanged.connect(self.query_data)

        self.subject_combo = QComboBox()
        self.subject_combo.addItem("Tất cả môn học", "")
        self.subject_combo.currentIndexChanged.connect(self.query_data)

        self.list_status_combo = QComboBox()
        self.list_status_combo.addItem("Tất cả trạng thái DS", "")
        self.list_status_combo.addItem("Đã chốt khóa", "LOCKED")
        self.list_status_combo.addItem("Đã xác nhận", "CONFIRMED")
        self.list_status_combo.addItem("Bản nháp", "DRAFT")
        self.list_status_combo.currentIndexChanged.connect(self.query_data)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Tìm theo Mã SV hoặc Họ tên...")
        self.search_edit.returnPressed.connect(self.query_data)

        r1.addWidget(QLabel("Kỳ thi:"))
        r1.addWidget(self.period_combo, 2)
        r1.addWidget(QLabel("Môn học:"))
        r1.addWidget(self.subject_combo, 2)
        r1.addWidget(self.list_status_combo, 1)
        r1.addWidget(self.search_edit, 2)

        r2 = QHBoxLayout()
        self.eligible_only_cb = QCheckBox("Chỉ hiển thị sinh viên đủ điều kiện dự thi")
        self.eligible_only_cb.setChecked(True)
        self.eligible_only_cb.stateChanged.connect(self.query_data)

        self.summary_lbl = QLabel("Tổng số: 0 sinh viên")
        self.summary_lbl.setStyleSheet("font-weight: 700; color: #334155;")

        btn_query = QPushButton("Tra cứu")
        btn_query.setObjectName("PrimaryBtn")
        btn_query.clicked.connect(self.query_data)

        btn_export = QPushButton("Xuất báo cáo Excel (.xlsx)")
        btn_export.setObjectName("SuccessBtn")
        btn_export.clicked.connect(self._export_excel)

        r2.addWidget(self.eligible_only_cb)
        r2.addSpacing(16)
        r2.addWidget(self.summary_lbl)
        r2.addStretch()
        r2.addWidget(btn_query)
        r2.addWidget(btn_export)

        fl.addLayout(r1)
        fl.addLayout(r2)
        root.addWidget(filter_card)

        self.table = QTableWidget(0, 10)
        self.table.setHorizontalHeaderLabels(
            [
                "STT",
                "Mã SV",
                "Họ và tên",
                "Lớp",
                "Ngành",
                "Kỳ thi",
                "Môn học",
                "Điểm QT",
                "Tư cách dự thi",
                "Trạng thái DS",
            ]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(35)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        h.setSectionResizeMode(4, QHeaderView.Stretch)
        h.setSectionResizeMode(6, QHeaderView.Stretch)
        root.addWidget(self.table, 1)

    def reload_all(self) -> None:
        try:
            periods = daotao_controller.list_exam_periods()
            opts = daotao_controller.get_academic_options()
            subjects = opts.get("subjects", [])

            cur_p = self.period_combo.currentData()
            cur_s = self.subject_combo.currentData()

            self.period_combo.blockSignals(True)
            self.period_combo.clear()
            self.period_combo.addItem("Tất cả kỳ thi", None)
            for p in periods:
                self.period_combo.addItem(f"{p['period_code']} — {p['period_name']}", p["id"])
            idx = self.period_combo.findData(cur_p)
            if idx >= 0:
                self.period_combo.setCurrentIndex(idx)
            self.period_combo.blockSignals(False)

            self.subject_combo.blockSignals(True)
            self.subject_combo.clear()
            self.subject_combo.addItem("Tất cả môn học", "")
            for s in subjects:
                self.subject_combo.addItem(f"{s['subject_code']} — {s['subject_name']}", s["subject_code"])
            idx = self.subject_combo.findData(cur_s)
            if idx >= 0:
                self.subject_combo.setCurrentIndex(idx)
            self.subject_combo.blockSignals(False)
        except APIError:
            pass
        self.query_data()

    def query_data(self) -> None:
        try:
            self._rows = daotao_controller.query_candidates(
                exam_period_id=self.period_combo.currentData(),
                subject_code=self.subject_combo.currentData() or None,
                list_status=self.list_status_combo.currentData() or None,
                eligible_only=self.eligible_only_cb.isChecked(),
                keyword=self.search_edit.text(),
            )
            self._render_table()
        except APIError as err:
            QMessageBox.warning(self, "Không thể tra cứu", err.message)

    def _render_table(self) -> None:
        self.table.setRowCount(len(self._rows))
        elig_vi = {
            "ELIGIBLE": ("Đủ điều kiện", "#15803d"),
            "INELIGIBLE": ("Không đủ ĐK", "#dc2626"),
            "SPECIAL_APPROVED": ("Duyệt đặc cách", "#1d4ed8"),
        }
        list_vi = {
            "DRAFT": "Nháp",
            "CONFIRMED": "Đã xác nhận",
            "LOCKED": "Đã chốt khóa",
        }
        for r, item in enumerate(self._rows):
            e_txt, e_col = elig_vi.get(item["eligibility_status"], (item["eligibility_status"], "#0f172a"))
            vals = [
                str(r + 1),
                item["student_code"],
                item["full_name"],
                item.get("class_code") or "--",
                item.get("major_name") or "--",
                item.get("period_code") or "",
                f"{item['subject_code']} — {item['subject_name']}",
                f"{item['process_score']:.1f}" if item.get("process_score") is not None else "--",
                e_txt,
                list_vi.get(item["list_status"], item["list_status"]),
            ]
            for c, val in enumerate(vals):
                cell = QTableWidgetItem(str(val))
                if c in (0, 1, 3, 5, 7, 8, 9):
                    cell.setTextAlignment(Qt.AlignCenter)
                if c == 8:
                    cell.setForeground(QColor(e_col))
                self.table.setItem(r, c, cell)
        self.summary_lbl.setText(f"Tổng số: {len(self._rows)} sinh viên")

    def _export_excel(self) -> None:
        sub = self.subject_combo.currentData() or "TongHop"
        default_name = f"DanhSachDuThi_{sub}.xlsx"
        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Xuất danh sách dự thi ra Excel",
            default_name,
            "Excel Files (*.xlsx)",
        )
        if not save_path:
            return
        try:
            daotao_controller.export_candidates_excel(
                destination=Path(save_path),
                exam_period_id=self.period_combo.currentData(),
                subject_code=self.subject_combo.currentData() or None,
                list_status=self.list_status_combo.currentData() or None,
                eligible_only=self.eligible_only_cb.isChecked(),
                keyword=self.search_edit.text(),
            )
            QMessageBox.information(self, "Xuất Excel thành công", f"Đã lưu tệp báo cáo tại:\n{save_path}")
        except APIError as err:
            QMessageBox.critical(self, "Xuất Excel thất bại", err.message)
