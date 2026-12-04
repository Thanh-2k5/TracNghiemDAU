"""Màn hình 5.1 - 5.5: quản lý kỳ thi, phòng, ca, xếp lịch và sinh mã đề."""
import json
from typing import Any

from PySide6.QtCore import QDate, QTime
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from client.api.http_client import APIError
from client.controllers.exam_controller import exam_controller


class PeriodDialog(QDialog):
    def __init__(self, period: dict[str, Any] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Thông tin kỳ thi")
        form = QFormLayout(self)
        self.name = QLineEdit(period["name"] if period else "")
        self.exam_type = QComboBox()
        self.exam_type.addItem("Giữa kỳ", "MIDTERM")
        self.exam_type.addItem("Cuối kỳ", "FINAL")
        self.exam_type.addItem("Khác", "OTHER")
        self.status = QComboBox()
        self.status.addItem("Mở", "OPEN")
        self.status.addItem("Đóng", "CLOSED")
        self.start_date = QLineEdit(period.get("start_date") or "" if period else "")
        self.start_date.setPlaceholderText("YYYY-MM-DD (không bắt buộc)")
        self.end_date = QLineEdit(period.get("end_date") or "" if period else "")
        self.end_date.setPlaceholderText("YYYY-MM-DD (không bắt buộc)")
        if period:
            self.exam_type.setCurrentIndex(max(0, self.exam_type.findData(period["exam_type"])))
            self.status.setCurrentIndex(max(0, self.status.findData(period["status"])))
        form.addRow("Tên kỳ thi:", self.name)
        form.addRow("Loại kỳ:", self.exam_type)
        form.addRow("Ngày bắt đầu:", self.start_date)
        form.addRow("Ngày kết thúc:", self.end_date)
        if period:
            form.addRow("Trạng thái:", self.status)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self, include_status: bool) -> dict[str, Any]:
        data: dict[str, Any] = {
            "name": self.name.text().strip(),
            "exam_type": str(self.exam_type.currentData()),
            "start_date": self.start_date.text().strip() or None,
            "end_date": self.end_date.text().strip() or None,
        }
        if include_status:
            data["status"] = str(self.status.currentData())
        return data


class RoomDialog(QDialog):
    def __init__(self, room: dict[str, Any] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Thông tin phòng thi trực tuyến")
        form = QFormLayout(self)
        self.code = QLineEdit(room["room_code"] if room else "")
        self.name = QLineEdit(room["room_name"] if room else "")
        self.capacity = QSpinBox()
        self.capacity.setRange(1, 1000)
        self.capacity.setValue(int(room["capacity"]) if room else 30)
        self.online = QCheckBox("Phòng đang trực tuyến")
        self.online.setChecked(bool(room["is_online"]) if room else True)
        self.status = QComboBox()
        self.status.addItem("Đang sử dụng", "ACTIVE")
        self.status.addItem("Đã hủy", "CANCELLED")
        if room:
            self.status.setCurrentIndex(max(0, self.status.findData(room["status"])))
        form.addRow("Mã phòng:", self.code)
        form.addRow("Tên phòng:", self.name)
        form.addRow("Sức chứa:", self.capacity)
        form.addRow("Trạng thái kết nối:", self.online)
        if room:
            form.addRow("Trạng thái phòng:", self.status)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self, include_status: bool) -> dict[str, Any]:
        result = {
            "room_code": self.code.text().strip(),
            "room_name": self.name.text().strip(),
            "capacity": self.capacity.value(),
            "is_online": self.online.isChecked(),
        }
        if include_status:
            result["status"] = str(self.status.currentData())
        return result


class ExamSessionDialog(QDialog):
    def __init__(
        self,
        periods: list[dict[str, Any]],
        rooms: list[dict[str, Any]],
        proctors: list[dict[str, Any]],
        exam: dict[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Thông tin ca thi")
        self.resize(520, 470)
        form = QFormLayout(self)
        self.code = QLineEdit(exam["exam_code"] if exam else "")
        self.title = QLineEdit(exam["exam_name"] if exam else "")
        self.subject_code = QLineEdit(exam["subject_code"] if exam else "")
        self.subject_name = QLineEdit(exam["subject_name"] if exam else "")
        self.exam_date = QDateEdit()
        self.exam_date.setCalendarPopup(True)
        self.exam_date.setDisplayFormat("yyyy-MM-dd")
        date_value = QDate.fromString(exam["exam_date"], "yyyy-MM-dd") if exam else QDate.currentDate()
        self.exam_date.setDate(date_value if date_value.isValid() else QDate.currentDate())
        self.start_time = QTimeEdit()
        self.start_time.setDisplayFormat("HH:mm")
        self.start_time.setTime(QTime.fromString(exam["start_time_str"], "HH:mm") if exam else QTime(8, 0))
        self.end_time = QTimeEdit()
        self.end_time.setDisplayFormat("HH:mm")
        self.end_time.setTime(QTime.fromString(exam["end_time_str"], "HH:mm") if exam else QTime(9, 0))
        self.duration = QSpinBox()
        self.duration.setRange(1, 300)
        self.duration.setSuffix(" phút")
        self.duration.setValue(int(exam["duration_minutes"]) if exam else 45)

        self.period = QComboBox()
        self.periods_by_id = {int(p["id"]): p for p in periods}
        for item in periods:
            self.period.addItem(f"{item['name']} ({item['status']})", item["id"])
        self.room = QComboBox()
        self.rooms_by_id = {int(r["id"]): r for r in rooms}
        for item in rooms:
            if item["status"] == "ACTIVE" and item["is_online"]:
                self.room.addItem(
                    f"{item['room_code']} - {item['room_name']} (sức chứa {item['capacity']})",
                    item["id"],
                )
        self.proctor = QComboBox()
        self.proctor.addItem("Chưa phân công", None)
        for item in proctors:
            self.proctor.addItem(f"{item['full_name']} ({item['username']})", item["id"])
        if exam:
            self.period.setCurrentIndex(max(0, self.period.findData(exam.get("period_id"))))
            self.room.setCurrentIndex(max(0, self.room.findData(exam.get("room_id"))))
            self.proctor.setCurrentIndex(max(0, self.proctor.findData(exam.get("proctor_id"))))

        for label, widget in (
            ("Mã ca thi:", self.code),
            ("Tên ca thi:", self.title),
            ("Mã môn học:", self.subject_code),
            ("Tên môn học:", self.subject_name),
            ("Kỳ thi:", self.period),
            ("Phòng thi:", self.room),
            ("Cán bộ coi thi:", self.proctor),
            ("Ngày thi:", self.exam_date),
            ("Giờ bắt đầu:", self.start_time),
            ("Giờ kết thúc:", self.end_time),
            ("Thời lượng:", self.duration),
        ):
            form.addRow(label, widget)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self) -> dict[str, Any]:
        return {
            "exam_code": self.code.text().strip(),
            "exam_name": self.title.text().strip(),
            "subject_code": self.subject_code.text().strip(),
            "subject_name": self.subject_name.text().strip(),
            "period_id": self.period.currentData(),
            "room_id": self.room.currentData(),
            "proctor_id": self.proctor.currentData(),
            "exam_date": self.exam_date.date().toString("yyyy-MM-dd"),
            "start_time_str": self.start_time.time().toString("HH:mm"),
            "end_time_str": self.end_time.time().toString("HH:mm"),
            "duration_minutes": self.duration.value(),
        }


class CandidateAssignmentDialog(QDialog):
    def __init__(
        self,
        roster: dict[str, Any],
        title: str = "Xếp sinh viên đủ điều kiện vào phòng",
        selection_key: str = "assigned",
        eligibility_mode: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(500, 560)
        layout = QVBoxLayout(self)
        if eligibility_mode:
            layout.addWidget(QLabel("Chọn sinh viên đủ điều kiện dự thi môn học này."))
        else:
            capacity = roster.get("capacity")
            layout.addWidget(QLabel(f"Sức chứa phòng: {capacity if capacity is not None else 'Chưa thiết lập'}"))
        self.table = QTableWidget(len(roster["students"]), 4 if not eligibility_mode else 3)
        self.table.setHorizontalHeaderLabels(
            ["Chọn", "Mã SV", "Họ và tên"]
            if eligibility_mode else ["Chọn", "Mã SV", "Họ và tên", "Đủ điều kiện"]
        )
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.checkboxes: list[tuple[int, QCheckBox]] = []
        for row, student in enumerate(roster["students"]):
            check = QCheckBox()
            check.setChecked(bool(student.get(selection_key)))
            if not eligibility_mode and not student.get("eligible") and not student.get("assigned"):
                check.setEnabled(False)
            self.table.setCellWidget(row, 0, check)
            self.table.setItem(row, 1, QTableWidgetItem(student["username"]))
            self.table.setItem(row, 2, QTableWidgetItem(student["full_name"]))
            if not eligibility_mode:
                self.table.setItem(
                    row, 3,
                    QTableWidgetItem("Đủ điều kiện" if student.get("eligible") else "Chưa đủ điều kiện"),
                )
            self.checkboxes.append((int(student["id"]), check))
        layout.addWidget(self.table, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def student_ids(self) -> list[int]:
        return [student_id for student_id, check in self.checkboxes if check.isChecked()]


class ExamMatrixDialog(QDialog):
    QUESTION_TYPES = ("SINGLE_CHOICE", "TRUE_FALSE", "MULTIPLE_CHOICE", "FILL_IN_BLANK", "MATCHING", "LIST", "DRAG_DROP")
    DIFFICULTIES = ("Dễ", "TB", "Khó")

    def __init__(self, rules: list[dict[str, Any]], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Ma trận đề thi")
        self.resize(620, 420)
        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Dạng câu hỏi", "Mức độ", "Số câu"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        layout.addWidget(self.table, 1)
        for rule in rules:
            self.add_rule(rule)
        buttons_row = QHBoxLayout()
        add_btn = QPushButton("Thêm dòng")
        add_btn.clicked.connect(lambda: self.add_rule())
        remove_btn = QPushButton("Xóa dòng chọn")
        remove_btn.clicked.connect(lambda: self.table.removeRow(self.table.currentRow()) if self.table.currentRow() >= 0 else None)
        buttons_row.addWidget(add_btn)
        buttons_row.addWidget(remove_btn)
        buttons_row.addStretch()
        layout.addLayout(buttons_row)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def add_rule(self, rule: dict[str, Any] | None = None) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        qtype = QComboBox()
        qtype.addItems(self.QUESTION_TYPES)
        difficulty = QComboBox()
        difficulty.addItems(self.DIFFICULTIES)
        count = QSpinBox()
        count.setRange(0, 500)
        if rule:
            qtype.setCurrentIndex(max(0, qtype.findText(rule["question_type"])))
            difficulty.setCurrentIndex(max(0, difficulty.findText(rule["difficulty"])))
            count.setValue(int(rule["question_count"]))
        self.table.setCellWidget(row, 0, qtype)
        self.table.setCellWidget(row, 1, difficulty)
        self.table.setCellWidget(row, 2, count)

    def rules(self) -> list[dict[str, Any]]:
        values = []
        for row in range(self.table.rowCount()):
            qtype = self.table.cellWidget(row, 0)
            difficulty = self.table.cellWidget(row, 1)
            count = self.table.cellWidget(row, 2)
            values.append({
                "question_type": str(qtype.currentText()),
                "difficulty": str(difficulty.currentText()),
                "question_count": count.value(),
            })
        return values


class BankQuestionDialog(QDialog):
    def __init__(self, subject_code: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Thêm câu hỏi vào ngân hàng")
        self.resize(620, 500)
        form = QFormLayout(self)
        self.subject_code = subject_code
        self.question_type = QComboBox()
        self.question_type.addItems(ExamMatrixDialog.QUESTION_TYPES)
        self.difficulty = QComboBox()
        self.difficulty.addItems(ExamMatrixDialog.DIFFICULTIES)
        self.content = QTextEdit()
        self.content.setMinimumHeight(90)
        self.options = QTextEdit()
        self.options.setPlaceholderText('JSON phương án, ví dụ: ["A", "B", "C"] (để trống nếu không có)')
        self.options.setMinimumHeight(70)
        self.correct = QLineEdit()
        self.correct.setPlaceholderText('JSON đáp án đúng, ví dụ: "B" hoặc ["A", "C"]')
        self.points = QSpinBox()
        self.points.setRange(1, 100)
        self.points.setValue(1)
        form.addRow("Mã môn:", QLabel(subject_code))
        form.addRow("Dạng:", self.question_type)
        form.addRow("Mức độ:", self.difficulty)
        form.addRow("Nội dung:", self.content)
        form.addRow("Phương án:", self.options)
        form.addRow("Đáp án đúng:", self.correct)
        form.addRow("Điểm:", self.points)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self) -> dict[str, Any]:
        options_text = self.options.toPlainText().strip()
        return {
            "subject_code": self.subject_code,
            "question_type": self.question_type.currentText(),
            "difficulty": self.difficulty.currentText(),
            "content": self.content.toPlainText().strip(),
            "options": json.loads(options_text) if options_text else None,
            "correct_answer": json.loads(self.correct.text().strip()),
            "points": float(self.points.value()),
        }


class ExamManagementView(QWidget):
    def __init__(self, initial_tab: int = 0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.periods: list[dict[str, Any]] = []
        self.rooms: list[dict[str, Any]] = []
        self.proctors: list[dict[str, Any]] = []
        self.sessions: list[dict[str, Any]] = []
        self._build_ui()
        self.refresh_all()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        tabs = QTabWidget()
        root.addWidget(tabs)

        period_page = QWidget()
        period_layout = QVBoxLayout(period_page)
        period_buttons = QHBoxLayout()
        add_period = QPushButton("Thêm kỳ thi")
        add_period.clicked.connect(self._add_period)
        edit_period = QPushButton("Sửa / Mở-Đóng")
        edit_period.clicked.connect(self._edit_period)
        delete_period = QPushButton("Xóa")
        delete_period.clicked.connect(self._delete_period)
        refresh_period = QPushButton("Làm mới")
        refresh_period.clicked.connect(self.refresh_periods)
        for button in (add_period, edit_period, delete_period, refresh_period):
            period_buttons.addWidget(button)
        period_buttons.addStretch()
        period_layout.addLayout(period_buttons)
        self.period_table = QTableWidget(0, 5)
        self.period_table.setHorizontalHeaderLabels(["Tên kỳ", "Loại kỳ", "Trạng thái", "Bắt đầu", "Kết thúc"])
        self.period_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.period_table.setEditTriggers(QTableWidget.NoEditTriggers)
        period_layout.addWidget(self.period_table)
        tabs.addTab(period_page, "Kỳ thi")

        room_page = QWidget()
        room_layout = QVBoxLayout(room_page)
        room_buttons = QHBoxLayout()
        add_room = QPushButton("Thêm phòng")
        add_room.clicked.connect(self._add_room)
        edit_room = QPushButton("Sửa / Hủy phòng")
        edit_room.clicked.connect(self._edit_room)
        delete_room = QPushButton("Xóa")
        delete_room.clicked.connect(self._delete_room)
        refresh_room = QPushButton("Làm mới")
        refresh_room.clicked.connect(self.refresh_rooms)
        for button in (add_room, edit_room, delete_room, refresh_room):
            room_buttons.addWidget(button)
        room_buttons.addStretch()
        room_layout.addLayout(room_buttons)
        self.room_table = QTableWidget(0, 5)
        self.room_table.setHorizontalHeaderLabels(["Mã phòng", "Tên phòng", "Sức chứa", "Kết nối", "Trạng thái"])
        self.room_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.room_table.setEditTriggers(QTableWidget.NoEditTriggers)
        room_layout.addWidget(self.room_table)
        tabs.addTab(room_page, "Phòng thi")

        session_page = QWidget()
        session_layout = QVBoxLayout(session_page)
        session_buttons = QHBoxLayout()
        for text, callback in (
            ("Thêm ca thi", self._add_session),
            ("Sửa ca thi", self._edit_session),
            ("Xóa ca thi", self._delete_session),
            ("Danh sách đủ điều kiện", self._manage_eligibility),
            ("Xếp thí sinh", self._assign_candidates),
            ("Ma trận đề", self._edit_matrix),
            ("Thêm câu hỏi", self._add_bank_question),
            ("Sinh mã đề", self._generate_papers),
            ("Làm mới", self.refresh_sessions),
        ):
            button = QPushButton(text)
            button.clicked.connect(callback)
            session_buttons.addWidget(button)
        session_layout.addLayout(session_buttons)
        self.session_table = QTableWidget(0, 8)
        self.session_table.setHorizontalHeaderLabels([
            "Mã ca", "Môn học", "Kỳ thi", "Phòng", "Ngày / giờ", "Cán bộ coi thi", "Thí sinh", "Trạng thái"
        ])
        self.session_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.session_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.session_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.session_table.setEditTriggers(QTableWidget.NoEditTriggers)
        session_layout.addWidget(self.session_table)
        tabs.addTab(session_page, "Ca thi, xếp lịch & sinh đề")
        tabs.setCurrentIndex(max(0, min(initial_tab, tabs.count() - 1)))

    def refresh_all(self) -> None:
        self.refresh_periods()
        self.refresh_rooms()
        try:
            self.proctors = exam_controller.list_proctors()
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi tải cán bộ coi thi", exc.message)
        self.refresh_sessions()

    def refresh_periods(self) -> None:
        try:
            self.periods = exam_controller.list_periods()
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi tải kỳ thi", exc.message)
            return
        self.period_table.setRowCount(len(self.periods))
        for row, item in enumerate(self.periods):
            values = [item["name"], item["exam_type"], item["status"], item.get("start_date") or "--", item.get("end_date") or "--"]
            for col, value in enumerate(values):
                self.period_table.setItem(row, col, QTableWidgetItem(str(value)))

    def refresh_rooms(self) -> None:
        try:
            self.rooms = exam_controller.list_rooms()
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi tải phòng thi", exc.message)
            return
        self.room_table.setRowCount(len(self.rooms))
        for row, item in enumerate(self.rooms):
            values = [
                item["room_code"], item["room_name"], str(item["capacity"]),
                "Trực tuyến" if item["is_online"] else "Ngoại tuyến", item["status"],
            ]
            for col, value in enumerate(values):
                self.room_table.setItem(row, col, QTableWidgetItem(value))

    def refresh_sessions(self) -> None:
        try:
            self.sessions = exam_controller.list_exam_sessions()
            self.proctors = exam_controller.list_proctors()
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi tải ca thi", exc.message)
            return
        self.session_table.setRowCount(len(self.sessions))
        for row, item in enumerate(self.sessions):
            values = [
                item["exam_code"], f"{item['subject_code']} - {item['subject_name']}",
                item.get("period_name") or "—", item["room_name"],
                f"{item['exam_date']} {item['start_time_str']}-{item['end_time_str']}",
                item.get("proctor_name") or "Chưa phân công", str(item.get("candidate_count", 0)),
                item["status"],
            ]
            for col, value in enumerate(values):
                self.session_table.setItem(row, col, QTableWidgetItem(str(value)))

    def _selected(self, records: list[dict[str, Any]], table: QTableWidget) -> dict[str, Any] | None:
        row = table.currentRow()
        return records[row] if 0 <= row < len(records) else None

    def _add_period(self) -> None:
        dialog = PeriodDialog(parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            exam_controller.create_period(dialog.values(False))
            self.refresh_periods()
        except APIError as exc:
            QMessageBox.warning(self, "Không thể thêm kỳ thi", exc.message)

    def _edit_period(self) -> None:
        period = self._selected(self.periods, self.period_table)
        if not period:
            return
        dialog = PeriodDialog(period, self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            exam_controller.update_period(int(period["id"]), dialog.values(True))
            self.refresh_all()
        except APIError as exc:
            QMessageBox.warning(self, "Không thể cập nhật kỳ thi", exc.message)

    def _delete_period(self) -> None:
        period = self._selected(self.periods, self.period_table)
        if not period or QMessageBox.question(self, "Xóa kỳ thi", "Xóa kỳ thi này? Các ca thi sẽ vẫn được giữ lại.") != QMessageBox.Yes:
            return
        try:
            exam_controller.delete_period(int(period["id"]))
            self.refresh_all()
        except APIError as exc:
            QMessageBox.warning(self, "Không thể xóa kỳ thi", exc.message)

    def _add_room(self) -> None:
        dialog = RoomDialog(parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            exam_controller.create_room(dialog.values(False))
            self.refresh_rooms()
        except APIError as exc:
            QMessageBox.warning(self, "Không thể thêm phòng", exc.message)

    def _edit_room(self) -> None:
        room = self._selected(self.rooms, self.room_table)
        if not room:
            return
        dialog = RoomDialog(room, self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            exam_controller.update_room(int(room["id"]), dialog.values(True))
            self.refresh_all()
        except APIError as exc:
            QMessageBox.warning(self, "Không thể cập nhật phòng", exc.message)

    def _delete_room(self) -> None:
        room = self._selected(self.rooms, self.room_table)
        if not room or QMessageBox.question(self, "Xóa phòng thi", "Xóa phòng thi này?") != QMessageBox.Yes:
            return
        try:
            exam_controller.delete_room(int(room["id"]))
            self.refresh_rooms()
        except APIError as exc:
            QMessageBox.warning(self, "Không thể xóa phòng", exc.message)

    def _add_session(self) -> None:
        if not self.periods or not any(p["status"] == "OPEN" for p in self.periods):
            QMessageBox.information(self, "Chưa có kỳ thi mở", "Hãy tạo hoặc mở một kỳ thi trước.")
            return
        if not any(r["status"] == "ACTIVE" and r["is_online"] for r in self.rooms):
            QMessageBox.information(self, "Chưa có phòng trực tuyến", "Hãy tạo hoặc mở một phòng thi trước.")
            return
        dialog = ExamSessionDialog(self.periods, self.rooms, self.proctors, parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            exam_controller.create_exam_session(dialog.values())
            self.refresh_sessions()
        except APIError as exc:
            QMessageBox.warning(self, "Không thể thêm ca thi", exc.message)

    def _edit_session(self) -> None:
        exam = self._selected(self.sessions, self.session_table)
        if not exam:
            return
        dialog = ExamSessionDialog(self.periods, self.rooms, self.proctors, exam, self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            exam_controller.update_exam_session(int(exam["id"]), dialog.values())
            self.refresh_sessions()
        except APIError as exc:
            QMessageBox.warning(self, "Không thể sửa ca thi", exc.message)

    def _delete_session(self) -> None:
        exam = self._selected(self.sessions, self.session_table)
        if not exam or QMessageBox.question(self, "Xóa ca thi", f"Xóa ca {exam['exam_code']} và dữ liệu xếp lịch của ca?") != QMessageBox.Yes:
            return
        try:
            exam_controller.delete_exam_session(int(exam["id"]))
            self.refresh_sessions()
        except APIError as exc:
            QMessageBox.warning(self, "Không thể xóa ca thi", exc.message)

    def _assign_candidates(self) -> None:
        exam = self._selected(self.sessions, self.session_table)
        if not exam:
            return
        try:
            roster = exam_controller.get_session_candidates(int(exam["id"]))
            dialog = CandidateAssignmentDialog(roster, parent=self)
            if dialog.exec() == QDialog.Accepted:
                exam_controller.assign_candidates(int(exam["id"]), dialog.student_ids())
                self.refresh_sessions()
        except APIError as exc:
            QMessageBox.warning(self, "Không thể xếp thí sinh", exc.message)

    def _manage_eligibility(self) -> None:
        exam = self._selected(self.sessions, self.session_table)
        if not exam:
            return
        try:
            students = exam_controller.list_eligibility(exam["subject_code"])
            dialog = CandidateAssignmentDialog(
                {"students": students},
                title=f"Đủ điều kiện dự thi — {exam['subject_code']}",
                selection_key="eligible",
                eligibility_mode=True,
                parent=self,
            )
            if dialog.exec() == QDialog.Accepted:
                exam_controller.set_eligibility(
                    exam["subject_code"], dialog.student_ids()
                )
                QMessageBox.information(self, "Đã cập nhật", "Danh sách đủ điều kiện đã được lưu.")
        except APIError as exc:
            QMessageBox.warning(self, "Không thể cập nhật danh sách", exc.message)

    def _edit_matrix(self) -> None:
        exam = self._selected(self.sessions, self.session_table)
        if not exam:
            return
        try:
            dialog = ExamMatrixDialog(exam_controller.get_exam_matrix(int(exam["id"])), self)
            if dialog.exec() == QDialog.Accepted:
                rules = dialog.rules()
                keys = [(r["question_type"], r["difficulty"]) for r in rules if r["question_count"]]
                if len(keys) != len(set(keys)):
                    QMessageBox.warning(self, "Ma trận không hợp lệ", "Không nhập trùng dạng câu hỏi và mức độ.")
                    return
                exam_controller.save_exam_matrix(int(exam["id"]), rules)
                QMessageBox.information(self, "Đã lưu", "Ma trận đề thi đã được lưu.")
        except APIError as exc:
            QMessageBox.warning(self, "Không thể lưu ma trận", exc.message)

    def _add_bank_question(self) -> None:
        exam = self._selected(self.sessions, self.session_table)
        if not exam:
            return
        dialog = BankQuestionDialog(exam["subject_code"], self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            payload = dialog.values()
            if (
                not payload["content"]
                or payload["correct_answer"] is None
                or payload["correct_answer"] == ""
            ):
                QMessageBox.warning(self, "Thiếu dữ liệu", "Cần nhập nội dung và đáp án đúng hợp lệ.")
                return
            exam_controller.create_bank_question(payload)
            QMessageBox.information(self, "Đã thêm câu hỏi", "Câu hỏi đã được thêm vào ngân hàng môn học.")
        except (APIError, ValueError, json.JSONDecodeError) as exc:
            message = exc.message if isinstance(exc, APIError) else "Dữ liệu JSON phương án/đáp án không hợp lệ."
            QMessageBox.warning(self, "Không thể thêm câu hỏi", message)

    def _generate_papers(self) -> None:
        exam = self._selected(self.sessions, self.session_table)
        if not exam:
            return
        try:
            result = exam_controller.generate_papers(int(exam["id"]))
            papers = result.get("papers", [])
            summary = "\n".join(f"{p['username']}: {p['exam_code']}" for p in papers[:30])
            if len(papers) > 30:
                summary += f"\n... và {len(papers) - 30} mã đề khác"
            QMessageBox.information(self, "Đã sinh mã đề", f"Đã sinh {len(papers)} mã đề riêng.\n{summary}")
            self.refresh_sessions()
        except APIError as exc:
            QMessageBox.warning(self, "Không thể sinh đề", exc.message)
