"""Giao diện Phòng Đào tạo (3.3.1): Lập, phê duyệt & chốt khóa danh sách dự thi."""
from typing import Any, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from client.api.http_client import APIError
from client.controllers.daotao_controller import daotao_controller


class ExamPeriodDialog(QDialog):
    def __init__(self, period: Optional[dict[str, Any]] = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.editing = period
        self.setWindowTitle("Sửa kỳ thi" if period else "Tạo đợt / kỳ thi mới")
        self.setModal(True)
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.code_edit = QLineEdit(period["period_code"] if period else "")
        self.code_edit.setPlaceholderText("VD: CK-HK2-2026")
        if period:
            self.code_edit.setReadOnly(True)
        self.name_edit = QLineEdit(period["period_name"] if period else "")
        self.sem_edit = QLineEdit(period["semester"] if period else "HK2-2025-2026")
        self.type_combo = QComboBox()
        self.type_combo.addItem("Giữa kỳ", "GIUA_KY")
        self.type_combo.addItem("Cuối kỳ", "CUOI_KY")
        if period:
            idx = self.type_combo.findData(period.get("exam_type"))
            if idx >= 0:
                self.type_combo.setCurrentIndex(idx)
        self.start_edit = QLineEdit(period.get("start_date") or "" if period else "2026-05-15")
        self.end_edit = QLineEdit(period.get("end_date") or "" if period else "2026-05-30")
        self.status_combo = QComboBox()
        self.status_combo.addItem("Đang mở (OPEN)", "OPEN")
        self.status_combo.addItem("Đã đóng (CLOSED)", "CLOSED")
        if period:
            idx = self.status_combo.findData(period.get("status"))
            if idx >= 0:
                self.status_combo.setCurrentIndex(idx)

        form.addRow("Mã kỳ thi (*):", self.code_edit)
        form.addRow("Tên kỳ thi (*):", self.name_edit)
        form.addRow("Học kỳ (*):", self.sem_edit)
        form.addRow("Loại kỳ thi:", self.type_combo)
        form.addRow("Từ ngày:", self.start_edit)
        form.addRow("Đến ngày:", self.end_edit)
        form.addRow("Trạng thái:", self.status_combo)
        layout.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel = QPushButton("Hủy")
        save = QPushButton("Lưu kỳ thi")
        save.setObjectName("PrimaryBtn")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._submit)
        btns.addWidget(cancel)
        btns.addWidget(save)
        layout.addLayout(btns)

    def _submit(self) -> None:
        try:
            payload = {
                "period_name": self.name_edit.text().strip(),
                "semester": self.sem_edit.text().strip(),
                "exam_type": self.type_combo.currentData(),
                "start_date": self.start_edit.text().strip() or None,
                "end_date": self.end_edit.text().strip() or None,
                "status": self.status_combo.currentData(),
            }
            if self.editing:
                daotao_controller.update_exam_period(self.editing["id"], payload)
            else:
                payload["period_code"] = self.code_edit.text().strip()
                daotao_controller.create_exam_period(payload)
            self.accept()
        except APIError as err:
            QMessageBox.critical(self, "Không thể lưu kỳ thi", err.message)


class EligibilityListFormDialog(QDialog):
    def __init__(
        self,
        periods: list[dict[str, Any]],
        subjects: list[dict[str, str]],
        exam_sessions: list[dict[str, Any]],
        existing: Optional[dict[str, Any]] = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.editing = existing
        self.setWindowTitle("Sửa danh sách dự thi" if existing else "Lập danh sách dự thi mới")
        self.setModal(True)
        self.setMinimumWidth(480)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self.code_edit = QLineEdit(existing["list_code"] if existing else "")
        self.code_edit.setPlaceholderText("VD: DSDT-GK2026-IT302")
        if existing:
            self.code_edit.setReadOnly(True)

        self.title_edit = QLineEdit(existing["title"] if existing else "")
        self.title_edit.setPlaceholderText("VD: Danh sách dự thi Mạng máy tính")

        self.period_combo = QComboBox()
        for p in periods:
            self.period_combo.addItem(f"{p['period_code']} — {p['period_name']}", p["id"])
        if existing:
            idx = self.period_combo.findData(existing["exam_period_id"])
            if idx >= 0:
                self.period_combo.setCurrentIndex(idx)

        self.sub_combo = QComboBox()
        for sub in subjects:
            self.sub_combo.addItem(f"{sub['subject_code']} — {sub['subject_name']}", sub)
        self.sub_combo.currentIndexChanged.connect(self._on_sub_changed)

        self.sub_code_edit = QLineEdit(existing["subject_code"] if existing else "")
        self.sub_name_edit = QLineEdit(existing["subject_name"] if existing else "")
        if not existing and subjects:
            self.sub_code_edit.setText(subjects[0]["subject_code"])
            self.sub_name_edit.setText(subjects[0]["subject_name"])

        self.session_combo = QComboBox()
        self.session_combo.addItem("-- Chưa gán ca thi cụ thể --", None)
        for s in exam_sessions:
            self.session_combo.addItem(
                f"{s['exam_code']} ({s['subject_code']} - {s['exam_date']} {s['room_name']})",
                s["id"],
            )
        if existing and existing.get("exam_session_id"):
            idx = self.session_combo.findData(existing["exam_session_id"])
            if idx >= 0:
                self.session_combo.setCurrentIndex(idx)

        self.note_edit = QLineEdit(existing.get("note") or "" if existing else "")

        form.addRow("Mã danh sách (*):", self.code_edit)
        form.addRow("Tiêu đề danh sách (*):", self.title_edit)
        form.addRow("Gán vào kỳ thi (*):", self.period_combo)
        form.addRow("Chọn học phần:", self.sub_combo)
        form.addRow("Mã học phần (*):", self.sub_code_edit)
        form.addRow("Tên học phần (*):", self.sub_name_edit)
        form.addRow("Gán ca thi (tùy chọn):", self.session_combo)
        form.addRow("Ghi chú:", self.note_edit)
        layout.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel = QPushButton("Hủy")
        save = QPushButton("Lưu danh sách")
        save.setObjectName("PrimaryBtn")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._submit)
        btns.addWidget(cancel)
        btns.addWidget(save)
        layout.addLayout(btns)

    def _on_sub_changed(self) -> None:
        d = self.sub_combo.currentData()
        if isinstance(d, dict) and not self.editing:
            self.sub_code_edit.setText(d.get("subject_code", ""))
            self.sub_name_edit.setText(d.get("subject_name", ""))

    def _submit(self) -> None:
        if self.period_combo.currentData() is None:
            QMessageBox.warning(self, "Thiếu kỳ thi", "Vui lòng tạo kỳ thi trước.")
            return
        try:
            payload: dict[str, Any] = {
                "title": self.title_edit.text().strip(),
                "exam_period_id": int(self.period_combo.currentData()),
                "subject_code": self.sub_code_edit.text().strip().upper(),
                "subject_name": self.sub_name_edit.text().strip(),
                "exam_session_id": self.session_combo.currentData(),
                "note": self.note_edit.text().strip() or None,
            }
            if self.editing:
                daotao_controller.update_eligibility_list(self.editing["id"], payload)
            else:
                payload["list_code"] = self.code_edit.text().strip()
                daotao_controller.create_eligibility_list(payload)
            self.accept()
        except APIError as err:
            QMessageBox.critical(self, "Không thể lưu danh sách", err.message)


class AddStudentsDialog(QDialog):
    """Chọn nhiều sinh viên để thêm vào danh sách dự thi."""

    def __init__(
        self,
        list_id: int,
        existing_student_ids: set[int],
        exam_sessions: list[dict[str, Any]],
        default_session_id: Optional[int],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.list_id = list_id
        self._students: list[dict[str, Any]] = []
        self.setWindowTitle("Chọn sinh viên thêm vào danh sách dự thi")
        self.resize(700, 480)

        layout = QVBoxLayout(self)

        top = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Tìm theo Mã SV, họ tên, lớp...")
        self.search_edit.returnPressed.connect(self._load)
        btn_search = QPushButton("Tìm")
        btn_search.clicked.connect(self._load)
        top.addWidget(self.search_edit, 1)
        top.addWidget(btn_search)
        layout.addLayout(top)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Chọn", "Mã SV", "Họ và tên", "Lớp", "Trạng thái CTSV", "Tình trạng"]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        layout.addWidget(self.table, 1)

        form = QFormLayout()
        self.session_combo = QComboBox()
        self.session_combo.addItem("-- Theo ca thi mặc định của danh sách --", default_session_id)
        for s in exam_sessions:
            self.session_combo.addItem(f"{s['exam_code']} ({s['room_name']})", s["id"])
        self.note_edit = QLineEdit()
        self.note_edit.setPlaceholderText("Ghi chú bổ sung (tùy chọn)")
        form.addRow("Gán ca thi:", self.session_combo)
        form.addRow("Ghi chú:", self.note_edit)
        layout.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel = QPushButton("Hủy")
        add_btn = QPushButton("Thêm sinh viên đã chọn")
        add_btn.setObjectName("PrimaryBtn")
        cancel.clicked.connect(self.reject)
        add_btn.clicked.connect(self._submit)
        btns.addWidget(cancel)
        btns.addWidget(add_btn)
        layout.addLayout(btns)

        self._existing_ids = existing_student_ids
        self._load()

    def _load(self) -> None:
        try:
            items, _ = daotao_controller.list_students(
                keyword=self.search_edit.text(),
                page=1,
                page_size=200,
            )
            self._students = items
            self.table.setRowCount(len(items))
            for r, s in enumerate(items):
                uid = s["user_id"]
                already = uid in self._existing_ids
                chk = QTableWidgetItem("")
                chk.setFlags(Qt.ItemIsUserCheckable | (Qt.ItemIsEnabled if not already else Qt.NoItemFlags))
                chk.setCheckState(Qt.Checked if already else Qt.Unchecked)
                self.table.setItem(r, 0, chk)
                self.table.setItem(r, 1, QTableWidgetItem(s["student_code"]))
                self.table.setItem(r, 2, QTableWidgetItem(s["full_name"]))
                self.table.setItem(r, 3, QTableWidgetItem(s.get("class_code") or "--"))
                self.table.setItem(r, 4, QTableWidgetItem(s.get("study_status_label") or ""))
                self.table.setItem(r, 5, QTableWidgetItem("Đã có trong DS" if already else "Chưa thêm"))
        except APIError as err:
            QMessageBox.warning(self, "Lỗi", err.message)

    def _submit(self) -> None:
        chosen_ids: list[int] = []
        for r, s in enumerate(self._students):
            uid = s["user_id"]
            if uid in self._existing_ids:
                continue
            item = self.table.item(r, 0)
            if item and item.checkState() == Qt.Checked:
                chosen_ids.append(uid)
        if not chosen_ids:
            QMessageBox.information(self, "Chưa chọn", "Vui lòng tích chọn ít nhất 1 sinh viên chưa có trong danh sách.")
            return
        try:
            daotao_controller.add_students_to_list(
                self.list_id,
                chosen_ids,
                exam_session_id=self.session_combo.currentData(),
                note=self.note_edit.text().strip() or None,
            )
            self.accept()
        except APIError as err:
            QMessageBox.critical(self, "Không thể thêm sinh viên", err.message)


class EditItemDialog(QDialog):
    """Chỉnh sửa thông tin một sinh viên trong danh sách dự thi."""

    def __init__(
        self,
        list_id: int,
        item: dict[str, Any],
        exam_sessions: list[dict[str, Any]],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.list_id = list_id
        self.item = item
        self.setWindowTitle(f"Sửa thí sinh — {item['student_code']}")
        self.setModal(True)
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Sinh viên: <b>{item['full_name']}</b> ({item['student_code']})"))

        form = QFormLayout()
        self.status_combo = QComboBox()
        self.status_combo.addItem("Đủ điều kiện (ELIGIBLE)", "ELIGIBLE")
        self.status_combo.addItem("Không đủ điều kiện (INELIGIBLE)", "INELIGIBLE")
        self.status_combo.addItem("Duyệt đặc cách (SPECIAL_APPROVED)", "SPECIAL_APPROVED")
        idx = self.status_combo.findData(item["eligibility_status"])
        if idx >= 0:
            self.status_combo.setCurrentIndex(idx)

        self.session_combo = QComboBox()
        self.session_combo.addItem("-- Chưa gán ca thi --", None)
        for s in exam_sessions:
            self.session_combo.addItem(f"{s['exam_code']} ({s['room_name']})", s["id"])
        if item.get("exam_session_id"):
            idx = self.session_combo.findData(item["exam_session_id"])
            if idx >= 0:
                self.session_combo.setCurrentIndex(idx)

        self.note_edit = QLineEdit(item.get("note") or "")

        form.addRow("Tư cách dự thi:", self.status_combo)
        form.addRow("Gán ca thi:", self.session_combo)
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
            daotao_controller.update_item(
                self.list_id,
                self.item["id"],
                str(self.status_combo.currentData()),
                self.session_combo.currentData(),
                self.note_edit.text().strip() or None,
            )
            self.accept()
        except APIError as err:
            QMessageBox.critical(self, "Không thể cập nhật", err.message)


class ExamListApprovalView(QWidget):
    """Màn hình 3.3.1: Quản lý danh sách dự thi, gán kỳ thi, xác nhận & chốt khóa."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._periods: list[dict[str, Any]] = []
        self._subjects: list[dict[str, str]] = []
        self._sessions: list[dict[str, Any]] = []
        self._lists: list[dict[str, Any]] = []
        self._current_detail: Optional[dict[str, Any]] = None

        self._build_ui()
        self.reload_all()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(10)

        # --- Thanh Kỳ thi ---
        period_card = QFrame()
        period_card.setObjectName("Card")
        pl = QHBoxLayout(period_card)
        pl.setContentsMargins(14, 10, 14, 10)
        pl.addWidget(QLabel("Lọc theo kỳ thi:"))
        self.period_filter = QComboBox()
        self.period_filter.addItem("Tất cả kỳ thi", None)
        self.period_filter.currentIndexChanged.connect(self._load_lists)
        pl.addWidget(self.period_filter, 1)

        btn_new_period = QPushButton("+ Tạo kỳ thi")
        btn_new_period.clicked.connect(self._create_period)
        btn_new_list = QPushButton("+ Lập danh sách dự thi mới")
        btn_new_list.setObjectName("PrimaryBtn")
        btn_new_list.clicked.connect(self._create_list)
        btn_refresh = QPushButton("Làm mới")
        btn_refresh.clicked.connect(self.reload_all)

        pl.addWidget(btn_new_period)
        pl.addWidget(btn_new_list)
        pl.addWidget(btn_refresh)
        root.addWidget(period_card)

        # --- Splitter: Trái = Danh sách đợt/môn | Phải = Chi tiết thí sinh trong DS ---
        splitter = QSplitter(Qt.Horizontal)

        left_box = QFrame()
        left_box.setObjectName("Card")
        ll = QVBoxLayout(left_box)
        ll.setContentsMargins(12, 12, 12, 12)
        lbl_l = QLabel("Danh sách dự thi theo Kỳ thi & Môn học")
        lbl_l.setObjectName("SectionTitle")
        ll.addWidget(lbl_l)

        self.list_table = QTableWidget(0, 5)
        self.list_table.setHorizontalHeaderLabels(["Mã DS", "Môn", "Kỳ thi", "Sĩ số", "Trạng thái"])
        self.list_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.list_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.list_table.verticalHeader().setVisible(False)
        self.list_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.list_table.itemSelectionChanged.connect(self._on_list_selected)
        ll.addWidget(self.list_table, 1)

        left_btns = QHBoxLayout()
        self.btn_edit_list = QPushButton("Sửa DS")
        self.btn_edit_list.clicked.connect(self._edit_list)
        self.btn_del_list = QPushButton("Xóa DS")
        self.btn_del_list.setObjectName("DangerBtn")
        self.btn_del_list.clicked.connect(self._delete_list)
        left_btns.addWidget(self.btn_edit_list)
        left_btns.addWidget(self.btn_del_list)
        ll.addLayout(left_btns)

        right_box = QFrame()
        right_box.setObjectName("Card")
        rl = QVBoxLayout(right_box)
        rl.setContentsMargins(12, 12, 12, 12)
        rl.setSpacing(8)

        head_row = QHBoxLayout()
        self.detail_title_lbl = QLabel("Chọn một danh sách dự thi ở bên trái")
        self.detail_title_lbl.setObjectName("SectionTitle")
        self.detail_status_badge = QLabel("")
        head_row.addWidget(self.detail_title_lbl, 1)
        head_row.addWidget(self.detail_status_badge)
        rl.addLayout(head_row)

        # Thanh nút thao tác thí sinh & chốt khóa
        item_bar = QHBoxLayout()
        self.btn_populate = QPushButton("Nạp SV đủ ĐK")
        self.btn_populate.setObjectName("SuccessBtn")
        self.btn_populate.clicked.connect(self._populate_eligible)

        self.btn_add_stu = QPushButton("+ Chọn & Thêm SV")
        self.btn_add_stu.clicked.connect(self._add_students)

        self.btn_edit_item = QPushButton("Sửa")
        self.btn_edit_item.clicked.connect(self._edit_item)

        self.btn_del_item = QPushButton("Xóa SV")
        self.btn_del_item.setObjectName("DangerBtn")
        self.btn_del_item.clicked.connect(self._remove_item)

        self.btn_confirm = QPushButton("Xác nhận DS")
        self.btn_confirm.setObjectName("PrimaryBtn")
        self.btn_confirm.clicked.connect(self._confirm_list)

        self.btn_lock = QPushButton("Chốt khóa chính thức")
        self.btn_lock.setObjectName("WarningBtn")
        self.btn_lock.clicked.connect(self._lock_list)

        for b in (
            self.btn_populate,
            self.btn_add_stu,
            self.btn_edit_item,
            self.btn_del_item,
            self.btn_confirm,
            self.btn_lock,
        ):
            item_bar.addWidget(b)
        rl.addLayout(item_bar)

        self.item_table = QTableWidget(0, 7)
        self.item_table.setHorizontalHeaderLabels(
            ["Mã SV", "Họ và tên", "Lớp", "Điểm QT", "Ca thi", "Tư cách dự thi", "Ghi chú"]
        )
        self.item_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.item_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.item_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.item_table.setAlternatingRowColors(True)
        self.item_table.verticalHeader().setVisible(False)
        ih = self.item_table.horizontalHeader()
        ih.setSectionResizeMode(1, QHeaderView.Stretch)
        ih.setSectionResizeMode(6, QHeaderView.Stretch)
        self.item_table.doubleClicked.connect(lambda _: self._edit_item())
        rl.addWidget(self.item_table, 1)

        splitter.addWidget(left_box)
        splitter.addWidget(right_box)
        splitter.setSizes([410, 690])
        root.addWidget(splitter, 1)
        self._set_action_buttons_state(None)

    def reload_all(self) -> None:
        try:
            self._periods = daotao_controller.list_exam_periods()
            opts = daotao_controller.get_academic_options()
            self._subjects = opts.get("subjects", [])
            self._sessions = opts.get("exam_sessions", [])

            cur_p = self.period_filter.currentData()
            self.period_filter.blockSignals(True)
            self.period_filter.clear()
            self.period_filter.addItem("Tất cả kỳ thi", None)
            for p in self._periods:
                self.period_filter.addItem(f"{p['period_code']} — {p['period_name']}", p["id"])
            idx = self.period_filter.findData(cur_p)
            if idx >= 0:
                self.period_filter.setCurrentIndex(idx)
            self.period_filter.blockSignals(False)
        except APIError as err:
            QMessageBox.warning(self, "Lỗi", err.message)
            return
        self._load_lists()

    def _load_lists(self) -> None:
        try:
            prev_id = self._current_detail["id"] if self._current_detail else None
            self._lists = daotao_controller.list_eligibility_lists(
                exam_period_id=self.period_filter.currentData()
            )
            self.list_table.setRowCount(len(self._lists))
            status_map = {
                "DRAFT": ("Nháp", "#64748b"),
                "CONFIRMED": ("Đã xác nhận", "#1d4ed8"),
                "LOCKED": ("Đã chốt khóa", "#15803d"),
            }
            select_row = 0 if self._lists else -1
            for r, el in enumerate(self._lists):
                if prev_id and el["id"] == prev_id:
                    select_row = r
                st_txt, st_col = status_map.get(el["status"], (el["status"], "#0f172a"))
                vals = [
                    el["list_code"],
                    el["subject_code"],
                    el["period_code"],
                    f"{el['eligible_items']}/{el['total_items']}",
                    st_txt,
                ]
                for c, v in enumerate(vals):
                    cell = QTableWidgetItem(v)
                    if c in (1, 2, 3, 4):
                        cell.setTextAlignment(Qt.AlignCenter)
                    if c == 4:
                        cell.setForeground(QColor(st_col))
                    self.list_table.setItem(r, c, cell)
            if select_row >= 0:
                self.list_table.selectRow(select_row)
            else:
                self._current_detail = None
                self.item_table.setRowCount(0)
                self.detail_title_lbl.setText("Chưa có danh sách dự thi")
                self._set_action_buttons_state(None)
        except APIError as err:
            QMessageBox.warning(self, "Lỗi", err.message)

    def _on_list_selected(self) -> None:
        row = self.list_table.currentRow()
        if not (0 <= row < len(self._lists)):
            return
        list_id = self._lists[row]["id"]
        try:
            detail = daotao_controller.get_eligibility_list(list_id)
            self._render_detail(detail)
        except APIError as err:
            QMessageBox.warning(self, "Lỗi", err.message)

    def _render_detail(self, detail: dict[str, Any]) -> None:
        self._current_detail = detail
        self.detail_title_lbl.setText(
            f"{detail['list_code']} — {detail['subject_name']} ({detail['period_name']})"
        )
        st = detail["status"]
        if st == "LOCKED":
            self.detail_status_badge.setText("ĐÃ CHỐT KHÓA CHÍNH THỨC")
            self.detail_status_badge.setStyleSheet(
                "background:#dcfce7; color:#15803d; font-weight:700; padding:4px 10px; border-radius:8px;"
            )
        elif st == "CONFIRMED":
            self.detail_status_badge.setText("ĐÃ XÁC NHẬN")
            self.detail_status_badge.setStyleSheet(
                "background:#dbeafe; color:#1d4ed8; font-weight:700; padding:4px 10px; border-radius:8px;"
            )
        else:
            self.detail_status_badge.setText("BẢN NHÁP")
            self.detail_status_badge.setStyleSheet(
                "background:#f1f5f9; color:#475569; font-weight:700; padding:4px 10px; border-radius:8px;"
            )

        items = detail.get("items", [])
        self.item_table.setRowCount(len(items))
        st_vi = {
            "ELIGIBLE": ("Đủ điều kiện", "#15803d"),
            "INELIGIBLE": ("Không đủ ĐK", "#dc2626"),
            "SPECIAL_APPROVED": ("Duyệt đặc cách", "#1d4ed8"),
        }
        for r, it in enumerate(items):
            s_txt, s_col = st_vi.get(it["eligibility_status"], (it["eligibility_status"], "#0f172a"))
            vals = [
                it["student_code"],
                it["full_name"],
                it.get("class_code") or "--",
                f"{it['process_score_snapshot']:.1f}" if it.get("process_score_snapshot") is not None else "--",
                it.get("exam_session_code") or detail.get("exam_session_code") or "--",
                s_txt,
                it.get("note") or "",
            ]
            for c, v in enumerate(vals):
                cell = QTableWidgetItem(str(v))
                if c in (0, 2, 3, 4, 5):
                    cell.setTextAlignment(Qt.AlignCenter)
                if c == 5:
                    cell.setForeground(QColor(s_col))
                self.item_table.setItem(r, c, cell)
        self._set_action_buttons_state(st)

    def _set_action_buttons_state(self, status: Optional[str]) -> None:
        has_list = status is not None
        editable = has_list and status != "LOCKED"
        self.btn_edit_list.setEnabled(editable)
        self.btn_del_list.setEnabled(editable)
        self.btn_populate.setEnabled(editable)
        self.btn_add_stu.setEnabled(editable)
        self.btn_edit_item.setEnabled(editable)
        self.btn_del_item.setEnabled(editable)
        self.btn_confirm.setEnabled(has_list and status == "DRAFT")
        self.btn_lock.setEnabled(editable)

    def _create_period(self) -> None:
        if ExamPeriodDialog(parent=self).exec() == QDialog.Accepted:
            self.reload_all()

    def _create_list(self) -> None:
        dlg = EligibilityListFormDialog(self._periods, self._subjects, self._sessions, parent=self)
        if dlg.exec() == QDialog.Accepted:
            self._load_lists()

    def _edit_list(self) -> None:
        if not self._current_detail:
            return
        dlg = EligibilityListFormDialog(
            self._periods, self._subjects, self._sessions, existing=self._current_detail, parent=self
        )
        if dlg.exec() == QDialog.Accepted:
            self._load_lists()

    def _delete_list(self) -> None:
        if not self._current_detail:
            return
        ans = QMessageBox.question(
            self,
            "Xác nhận xóa",
            f"Xóa danh sách dự thi '{self._current_detail['list_code']}'?",
        )
        if ans != QMessageBox.Yes:
            return
        try:
            daotao_controller.delete_eligibility_list(self._current_detail["id"])
            self._current_detail = None
            self._load_lists()
        except APIError as err:
            QMessageBox.critical(self, "Không thể xóa", err.message)

    def _populate_eligible(self) -> None:
        if not self._current_detail:
            return
        try:
            resp = daotao_controller.populate_eligible(self._current_detail["id"])
            self._render_detail(resp["list"])
            self._load_lists()
            QMessageBox.information(
                self,
                "Đã nạp sinh viên đủ điều kiện",
                f"Đã thêm tự động {resp['added_count']} sinh viên đủ điều kiện vào danh sách.",
            )
        except APIError as err:
            QMessageBox.critical(self, "Không thể nạp tự động", err.message)

    def _add_students(self) -> None:
        if not self._current_detail:
            return
        existing_ids = {i["student_id"] for i in self._current_detail.get("items", [])}
        dlg = AddStudentsDialog(
            self._current_detail["id"],
            existing_ids,
            self._sessions,
            self._current_detail.get("exam_session_id"),
            parent=self,
        )
        if dlg.exec() == QDialog.Accepted:
            self._load_lists()

    def _selected_item(self) -> Optional[dict[str, Any]]:
        if not self._current_detail:
            return None
        row = self.item_table.currentRow()
        items = self._current_detail.get("items", [])
        if 0 <= row < len(items):
            return items[row]
        QMessageBox.information(self, "Chưa chọn", "Vui lòng chọn một sinh viên trong danh sách dự thi.")
        return None

    def _edit_item(self) -> None:
        if not self._current_detail or self._current_detail["status"] == "LOCKED":
            return
        it = self._selected_item()
        if not it:
            return
        dlg = EditItemDialog(self._current_detail["id"], it, self._sessions, parent=self)
        if dlg.exec() == QDialog.Accepted:
            self._load_lists()

    def _remove_item(self) -> None:
        if not self._current_detail:
            return
        it = self._selected_item()
        if not it:
            return
        if QMessageBox.question(self, "Xác nhận", f"Xóa '{it['student_code']}' khỏi danh sách?") != QMessageBox.Yes:
            return
        try:
            detail = daotao_controller.remove_item(self._current_detail["id"], it["id"])
            self._render_detail(detail)
            self._load_lists()
        except APIError as err:
            QMessageBox.critical(self, "Lỗi", err.message)

    def _confirm_list(self) -> None:
        if not self._current_detail:
            return
        try:
            detail = daotao_controller.confirm_list(self._current_detail["id"])
            self._render_detail(detail)
            self._load_lists()
            QMessageBox.information(self, "Thành công", "Đã xác nhận danh sách dự thi.")
        except APIError as err:
            QMessageBox.critical(self, "Không thể xác nhận", err.message)

    def _lock_list(self) -> None:
        if not self._current_detail:
            return
        ans = QMessageBox.question(
            self,
            "Xác nhận chốt khóa chính thức",
            f"Chốt khóa danh sách '{self._current_detail['list_code']}'?\n"
            "Sau khi chốt khóa, danh sách sẽ được cố định phục vụ xếp lịch & coi thi và không thể chỉnh sửa.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if ans != QMessageBox.Yes:
            return
        try:
            detail = daotao_controller.lock_list(self._current_detail["id"])
            self._render_detail(detail)
            self._load_lists()
            QMessageBox.information(self, "Đã chốt khóa", "Danh sách dự thi chính thức đã được chốt khóa.")
        except APIError as err:
            QMessageBox.critical(self, "Không thể chốt khóa", err.message)
