"""Widget dùng chung Tìm kiếm & Lọc danh sách sinh viên (tái sử dụng cho 2.1.4 CTSV & 3.1.1 Đào tạo)."""
from typing import Any, Callable, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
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

STUDY_STATUS_COLORS = {
    "DANG_HOC": "#15803d",
    "BAO_LUU": "#d97706",
    "DINH_CHI_THI": "#dc2626",
}


class StudentDirectoryWidget(QWidget):
    """Bảng danh sách sinh viên kèm bộ lọc đa tiêu chí (Mã SV, tên, lớp, ngành, khóa, trạng thái)."""

    student_double_clicked = Signal(dict)

    def __init__(
        self,
        fetch_fn: Optional[Callable[..., tuple[list[dict[str, Any]], int]]] = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._fetch_fn = fetch_fn or ctsv_controller.list_students
        self._students: list[dict[str, Any]] = []
        self._cohorts: list[dict[str, Any]] = []
        self._majors: list[dict[str, Any]] = []
        self._classes: list[dict[str, Any]] = []
        self._page = 1
        self._page_size = 25
        self._total = 0

        self._build_ui()
        self.reload_all()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        # --- Bộ lọc tìm kiếm ---
        filter_card = QFrame()
        filter_card.setObjectName("Card")
        fl_wrap = QVBoxLayout(filter_card)
        fl_wrap.setContentsMargins(14, 12, 14, 12)
        fl_wrap.setSpacing(8)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Tìm theo Mã SV, họ tên, lớp, email, SĐT...")
        self.search_edit.returnPressed.connect(self._search_from_first_page)

        self.cohort_filter = QComboBox()
        self.cohort_filter.addItem("Tất cả khóa", None)
        self.cohort_filter.currentIndexChanged.connect(self._on_cohort_or_major_changed)

        self.major_filter = QComboBox()
        self.major_filter.addItem("Tất cả ngành", None)
        self.major_filter.currentIndexChanged.connect(self._on_cohort_or_major_changed)

        self.class_filter = QComboBox()
        self.class_filter.addItem("Tất cả lớp", None)
        self.class_filter.currentIndexChanged.connect(self._search_from_first_page)

        row1.addWidget(self.search_edit, 3)
        row1.addWidget(self.cohort_filter, 1)
        row1.addWidget(self.major_filter, 2)
        row1.addWidget(self.class_filter, 1)

        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.study_status_filter = QComboBox()
        self.study_status_filter.addItem("Tất cả trạng thái học tập", "")
        self.study_status_filter.addItem("Đang học", "DANG_HOC")
        self.study_status_filter.addItem("Bảo lưu", "BAO_LUU")
        self.study_status_filter.addItem("Đình chỉ thi", "DINH_CHI_THI")
        self.study_status_filter.currentIndexChanged.connect(self._search_from_first_page)

        self.account_status_filter = QComboBox()
        self.account_status_filter.addItem("Tất cả tài khoản", None)
        self.account_status_filter.addItem("Đang hoạt động", True)
        self.account_status_filter.addItem("Đã khóa", False)
        self.account_status_filter.currentIndexChanged.connect(self._search_from_first_page)

        search_btn = QPushButton("Tìm kiếm")
        search_btn.setObjectName("PrimaryBtn")
        search_btn.clicked.connect(self._search_from_first_page)

        reset_btn = QPushButton("Xóa lọc")
        reset_btn.clicked.connect(self._reset_filters)

        row2.addWidget(self.study_status_filter, 1)
        row2.addWidget(self.account_status_filter, 1)
        row2.addStretch()
        row2.addWidget(reset_btn)
        row2.addWidget(search_btn)

        fl_wrap.addLayout(row1)
        fl_wrap.addLayout(row2)
        root.addWidget(filter_card)

        # --- Khu vực chèn nút thao tác tùy chọn ---
        self.action_bar = QHBoxLayout()
        self.summary_lbl = QLabel("Tổng số: 0 sinh viên")
        self.summary_lbl.setStyleSheet("font-weight: 700; color: #334155;")
        self.action_bar.addWidget(self.summary_lbl)
        self.action_bar.addStretch()
        root.addLayout(self.action_bar)

        # --- Bảng danh sách sinh viên ---
        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels(
            [
                "Mã SV",
                "Họ và tên",
                "Ngày sinh",
                "Giới tính",
                "Lớp",
                "Ngành",
                "Khóa",
                "Trạng thái học tập",
                "Tài khoản",
            ]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(35)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.Stretch)
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(8, QHeaderView.ResizeToContents)
        self.table.doubleClicked.connect(self._on_double_click)
        root.addWidget(self.table, 1)

        # --- Phân trang ---
        pager = QHBoxLayout()
        self.prev_btn = QPushButton("← Trang trước")
        self.next_btn = QPushButton("Trang sau →")
        self.page_lbl = QLabel("Trang 1 / 1")
        self.prev_btn.clicked.connect(self._prev_page)
        self.next_btn.clicked.connect(self._next_page)
        pager.addStretch()
        pager.addWidget(self.prev_btn)
        pager.addWidget(self.page_lbl)
        pager.addWidget(self.next_btn)
        root.addLayout(pager)

    def add_action_button(self, button: QPushButton) -> None:
        self.action_bar.addWidget(button)

    def get_filter_options(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
        return self._cohorts, self._majors, self._classes

    def reload_filters(self) -> None:
        try:
            self._cohorts = ctsv_controller.list_cohorts()
            self._majors = ctsv_controller.list_majors()
            self._classes = ctsv_controller.list_classes()
        except APIError:
            return

        cur_cohort = self.cohort_filter.currentData()
        cur_major = self.major_filter.currentData()
        cur_class = self.class_filter.currentData()

        self.cohort_filter.blockSignals(True)
        self.cohort_filter.clear()
        self.cohort_filter.addItem("Tất cả khóa", None)
        for c in self._cohorts:
            self.cohort_filter.addItem(f"{c['code']} - {c['name']}", c["id"])
        idx = self.cohort_filter.findData(cur_cohort)
        if idx >= 0:
            self.cohort_filter.setCurrentIndex(idx)
        self.cohort_filter.blockSignals(False)

        self.major_filter.blockSignals(True)
        self.major_filter.clear()
        self.major_filter.addItem("Tất cả ngành", None)
        for m in self._majors:
            self.major_filter.addItem(f"{m['code']} - {m['name']}", m["id"])
        idx = self.major_filter.findData(cur_major)
        if idx >= 0:
            self.major_filter.setCurrentIndex(idx)
        self.major_filter.blockSignals(False)

        self._refresh_class_combo(cur_class)

    def _refresh_class_combo(self, selected_class_id: Optional[int] = None) -> None:
        cohort_id = self.cohort_filter.currentData()
        major_id = self.major_filter.currentData()
        self.class_filter.blockSignals(True)
        self.class_filter.clear()
        self.class_filter.addItem("Tất cả lớp", None)
        for cl in self._classes:
            if cohort_id is not None and cl["cohort_id"] != cohort_id:
                continue
            if major_id is not None and cl["major_id"] != major_id:
                continue
            self.class_filter.addItem(f"{cl['code']} ({cl['major_code']})", cl["id"])
        idx = self.class_filter.findData(selected_class_id)
        if idx >= 0:
            self.class_filter.setCurrentIndex(idx)
        self.class_filter.blockSignals(False)

    def _on_cohort_or_major_changed(self) -> None:
        self._refresh_class_combo(None)
        self._search_from_first_page()

    def _reset_filters(self) -> None:
        self.search_edit.clear()
        self.cohort_filter.blockSignals(True)
        self.major_filter.blockSignals(True)
        self.class_filter.blockSignals(True)
        self.study_status_filter.blockSignals(True)
        self.account_status_filter.blockSignals(True)

        self.cohort_filter.setCurrentIndex(0)
        self.major_filter.setCurrentIndex(0)
        self._refresh_class_combo(None)
        self.study_status_filter.setCurrentIndex(0)
        self.account_status_filter.setCurrentIndex(0)

        self.cohort_filter.blockSignals(False)
        self.major_filter.blockSignals(False)
        self.class_filter.blockSignals(False)
        self.study_status_filter.blockSignals(False)
        self.account_status_filter.blockSignals(False)
        self._search_from_first_page()

    def reload_all(self) -> None:
        self.reload_filters()
        self.load_students()

    def _search_from_first_page(self) -> None:
        self._page = 1
        self.load_students()

    def load_students(self) -> None:
        try:
            items, total = self._fetch_fn(
                keyword=self.search_edit.text(),
                cohort_id=self.cohort_filter.currentData(),
                major_id=self.major_filter.currentData(),
                class_id=self.class_filter.currentData(),
                study_status=self.study_status_filter.currentData() or None,
                is_active=self.account_status_filter.currentData(),
                page=self._page,
                page_size=self._page_size,
            )
            self._students = items
            self._total = total
            self._render_table()
        except APIError as err:
            QMessageBox.warning(self, "Không thể tải danh sách sinh viên", err.message)

    def _render_table(self) -> None:
        self.table.setRowCount(len(self._students))
        for row, s in enumerate(self._students):
            acc_txt = "Hoạt động" if s.get("is_active") else "Đã khóa"
            cells = [
                s.get("student_code", ""),
                s.get("full_name", ""),
                s.get("date_of_birth") or "",
                s.get("gender") or "",
                s.get("class_code") or "--",
                s.get("major_name") or "--",
                s.get("cohort_code") or "--",
                s.get("study_status_label") or s.get("study_status", ""),
                acc_txt,
            ]
            for col, val in enumerate(cells):
                item = QTableWidgetItem(str(val))
                if col in (0, 2, 3, 4, 6, 7, 8):
                    item.setTextAlignment(Qt.AlignCenter)
                if col == 7:
                    color = STUDY_STATUS_COLORS.get(s.get("study_status", ""), "#0f172a")
                    item.setForeground(QColor(color))
                elif col == 8:
                    item.setForeground(QColor("#15803d" if s.get("is_active") else "#dc2626"))
                else:
                    item.setForeground(QColor("#0f172a"))
                self.table.setItem(row, col, item)

        max_page = max(1, (self._total + self._page_size - 1) // self._page_size)
        self.summary_lbl.setText(f"Tổng số: {self._total} sinh viên")
        self.page_lbl.setText(f"Trang {self._page} / {max_page}")
        self.prev_btn.setEnabled(self._page > 1)
        self.next_btn.setEnabled(self._page < max_page)

    def selected_student(self, warn: bool = True) -> Optional[dict[str, Any]]:
        row = self.table.currentRow()
        if 0 <= row < len(self._students):
            return self._students[row]
        if warn:
            QMessageBox.information(self, "Chưa chọn sinh viên", "Vui lòng chọn một sinh viên trong bảng.")
        return None

    def _on_double_click(self) -> None:
        s = self.selected_student(warn=False)
        if s:
            self.student_double_clicked.emit(s)

    def _prev_page(self) -> None:
        if self._page > 1:
            self._page -= 1
            self.load_students()

    def _next_page(self) -> None:
        self._page += 1
        self.load_students()
