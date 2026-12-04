"""Màn hình 6.1 - 6.2: phòng được phân công, sĩ số, điểm danh và trạng thái phòng chờ."""
from typing import Any

from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from client.api.http_client import APIError
from client.controllers.exam_controller import exam_controller


class AssignedRoomView(QWidget):
    """Danh sách thí sinh trong các ca thi do tài khoản hiện tại phụ trách."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._sessions: list[dict[str, Any]] = []
        self._current_session_id: int | None = None
        self._candidates: list[dict[str, Any]] = []
        self._loading = False

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        top = QFrame()
        top.setObjectName("Card")
        top_layout = QHBoxLayout(top)
        top_layout.setContentsMargins(14, 10, 14, 10)
        top_layout.addWidget(QLabel("Phòng thi được phân công:"))
        self.cb_session = QComboBox()
        self.cb_session.setMinimumWidth(420)
        self.cb_session.currentIndexChanged.connect(self._select_session)
        top_layout.addWidget(self.cb_session, 1)
        refresh_btn = QPushButton("Làm mới")
        refresh_btn.clicked.connect(self.load_sessions)
        top_layout.addWidget(refresh_btn)
        root.addWidget(top)

        self.lbl_summary = QLabel("Tổng: 0 | Có mặt: 0 | Vắng: 0 | Sẵn sàng: 0")
        self.lbl_summary.setObjectName("SectionTitle")
        root.addWidget(self.lbl_summary)

        self.tbl_candidates = QTableWidget(0, 5)
        self.tbl_candidates.setHorizontalHeaderLabels(
            ["Mã sinh viên", "Họ và tên", "Điểm danh", "Kết nối phòng chờ", "Sẵn sàng"]
        )
        self.tbl_candidates.setAlternatingRowColors(True)
        self.tbl_candidates.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_candidates.setSelectionBehavior(QTableWidget.SelectRows)
        self.tbl_candidates.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        root.addWidget(self.tbl_candidates, 1)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh_room)
        self._timer.start(5000)
        self.load_sessions()

    def load_sessions(self) -> None:
        try:
            self._sessions = exam_controller.list_proctor_sessions()
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi tải phòng thi", exc.message)
            return
        self.cb_session.blockSignals(True)
        self.cb_session.clear()
        for session in self._sessions:
            self.cb_session.addItem(
                f"[{session['exam_code']}] {session['subject_name']} — "
                f"{session['exam_date']} {session['start_time_str']} | {session['room_name']}",
                session["id"],
            )
        self.cb_session.blockSignals(False)
        if self._sessions:
            self.cb_session.setCurrentIndex(0)
            self._current_session_id = int(self.cb_session.currentData())
            self.refresh_room()
        else:
            self._current_session_id = None
            self._candidates = []
            self._render_candidates()
            self.lbl_summary.setText("Chưa có phòng thi được phân công.")

    def _select_session(self) -> None:
        session_id = self.cb_session.currentData()
        self._current_session_id = int(session_id) if session_id else None
        self.refresh_room()

    def refresh_room(self) -> None:
        if self._loading or not self._current_session_id:
            return
        self._loading = True
        try:
            data = exam_controller.get_proctor_room(self._current_session_id)
        except APIError as exc:
            self._loading = False
            QMessageBox.warning(self, "Lỗi tải sĩ số", exc.message)
            return
        self._loading = False
        self._candidates = data.get("candidates", [])
        summary = data.get("attendance_summary", {})
        self.lbl_summary.setText(
            f"Tổng: {summary.get('total', len(self._candidates))} | "
            f"Có mặt: {summary.get('present', 0)} | Vắng: {summary.get('absent', 0)} | "
            f"Đang kết nối: {summary.get('online', 0)} | "
            f"Sẵn sàng (có mặt + kết nối): {summary.get('ready', 0)}"
        )
        self._render_candidates()

    def _render_candidates(self) -> None:
        self.tbl_candidates.setRowCount(len(self._candidates))
        for row, candidate in enumerate(self._candidates):
            self.tbl_candidates.setItem(row, 0, QTableWidgetItem(candidate["username"]))
            self.tbl_candidates.setItem(row, 1, QTableWidgetItem(candidate["full_name"]))
            attendance = QComboBox()
            attendance.addItem("Đã vào", "PRESENT")
            attendance.addItem("Vắng mặt", "ABSENT")
            index = attendance.findData(candidate.get("attendance", "ABSENT"))
            attendance.blockSignals(True)
            attendance.setCurrentIndex(max(0, index))
            attendance.blockSignals(False)
            attendance.currentIndexChanged.connect(
                lambda _=0, sid=candidate["student_id"], combo=attendance:
                self._set_attendance(sid, str(combo.currentData()))
            )
            self.tbl_candidates.setCellWidget(row, 2, attendance)

            connected = bool(candidate.get("is_online"))
            connection_item = QTableWidgetItem("Đã kết nối" if connected else "Chưa kết nối")
            connection_item.setForeground(QColor("#15803d" if connected else "#dc2626"))
            self.tbl_candidates.setItem(row, 3, connection_item)
            ready = connected and candidate.get("attendance") == "PRESENT"
            readiness_item = QTableWidgetItem("Sẵn sàng" if ready else "Chưa sẵn sàng")
            readiness_item.setForeground(QColor("#15803d" if ready else "#b45309"))
            self.tbl_candidates.setItem(row, 4, readiness_item)

    def _set_attendance(self, student_id: int, attendance: str) -> None:
        if not self._current_session_id:
            return
        try:
            exam_controller.update_attendance(
                self._current_session_id, student_id, attendance
            )
        except APIError as exc:
            QMessageBox.warning(self, "Không thể cập nhật điểm danh", exc.message)
        self.refresh_room()
