"""Giao diện Sinh viên: 7.1 Lịch thi cá nhân & 7.2 Phòng chờ trực tuyến."""
from typing import Any, Optional

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from client.api.http_client import APIError
from client.controllers.exam_controller import exam_controller
from client.models.user_model import session_state
from client.socket_client.tcp_client import realtime_socket


class ScheduleWaitingView(QWidget):
    """Màn hình 7.1 (Lịch thi cá nhân) & 7.2 (Phòng chờ trực tuyến)."""

    enter_exam_requested = Signal(int)      # exam_session_id
    view_result_requested = Signal(int)     # exam_session_id

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._schedule: list[dict[str, Any]] = []
        self._waiting_session_id: Optional[int] = None

        self._build_ui()
        realtime_socket.packet_received.connect(self._on_socket_packet)
        session_state.socket_state_changed.connect(self._update_conn_status)
        self._update_conn_status(session_state.socket_online, session_state.latency_ms)
        self.load_schedule()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(14)

        # ---------------- 7.1 Lịch thi cá nhân ----------------
        sched_card = QFrame()
        sched_card.setObjectName("Card")
        sl = QVBoxLayout(sched_card)
        sl.setContentsMargins(16, 14, 16, 14)
        sl.setSpacing(10)

        head_row = QHBoxLayout()
        title = QLabel("Lịch thi cá nhân")
        title.setObjectName("SectionTitle")
        btn_reload = QPushButton("Làm mới lịch thi")
        btn_reload.clicked.connect(self.load_schedule)
        head_row.addWidget(title)
        head_row.addStretch()
        head_row.addWidget(btn_reload)
        sl.addLayout(head_row)

        self.tbl_schedule = QTableWidget(0, 8)
        self.tbl_schedule.setHorizontalHeaderLabels([
            "Mã ca thi", "Môn thi", "Ngày thi", "Khung giờ", "Phòng thi", "Kỳ thi", "Bài làm", "Thao tác"
        ])
        self.tbl_schedule.setAlternatingRowColors(True)
        self.tbl_schedule.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_schedule.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        sl.addWidget(self.tbl_schedule)
        root.addWidget(sched_card, 3)

        # ---------------- 7.2 Phòng chờ trực tuyến ----------------
        wait_card = QFrame()
        wait_card.setObjectName("Card")
        wl = QVBoxLayout(wait_card)
        wl.setContentsMargins(16, 14, 16, 14)
        wl.setSpacing(10)

        w_head = QHBoxLayout()
        w_title = QLabel("Phòng chờ trực tuyến")
        w_title.setObjectName("SectionTitle")
        self.lbl_socket = QLabel("Kết nối Server: Đang kiểm tra...")
        self.lbl_socket.setStyleSheet("font-weight: 700;")
        w_head.addWidget(w_title)
        w_head.addStretch()
        w_head.addWidget(self.lbl_socket)
        wl.addLayout(w_head)

        self.lbl_waiting_info = QLabel("Chọn một ca thi ở bảng trên và bấm 'Vào phòng chờ' để sẵn sàng nhận đề.")
        self.lbl_waiting_info.setWordWrap(True)
        self.lbl_waiting_info.setStyleSheet("color: #334155; font-size: 13px;")
        wl.addWidget(self.lbl_waiting_info)

        self.lst_notices = QListWidget()
        self.lst_notices.setMaximumHeight(130)
        wl.addWidget(self.lst_notices)

        btn_row = QHBoxLayout()
        self.btn_enter_exam = QPushButton("Vào làm bài thi ngay")
        self.btn_enter_exam.setObjectName("SuccessBtn")
        self.btn_enter_exam.setEnabled(False)
        self.btn_enter_exam.clicked.connect(self._on_enter_exam_clicked)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_enter_exam)
        wl.addLayout(btn_row)

        root.addWidget(wait_card, 2)

    def _update_conn_status(self, online: bool, latency_ms: Any) -> None:
        if online:
            rtt = f" ({latency_ms:.0f} ms)" if isinstance(latency_ms, (int, float)) else ""
            self.lbl_socket.setText(f"Kết nối Server: Sẵn sàng (Online{rtt})")
            self.lbl_socket.setStyleSheet("font-weight: 700; color: #15803d;")
        else:
            self.lbl_socket.setText("Kết nối Server: Mất kết nối (Offline)")
            self.lbl_socket.setStyleSheet("font-weight: 700; color: #dc2626;")

    def load_schedule(self) -> None:
        try:
            self._schedule = exam_controller.get_student_schedule()
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi tải lịch thi", exc.message)
            return

        self.tbl_schedule.setRowCount(len(self._schedule))
        for row, item in enumerate(self._schedule):
            self.tbl_schedule.setItem(
                row, 0, QTableWidgetItem(item.get("paper_code") or item["exam_code"])
            )
            self.tbl_schedule.setItem(row, 1, QTableWidgetItem(f"{item['subject_name']} ({item['subject_code']})"))
            self.tbl_schedule.setItem(row, 2, QTableWidgetItem(item["exam_date"]))
            self.tbl_schedule.setItem(row, 3, QTableWidgetItem(f"{item['start_time_str']} - {item['end_time_str']}"))
            self.tbl_schedule.setItem(row, 4, QTableWidgetItem(item["room_name"]))
            self.tbl_schedule.setItem(row, 5, QTableWidgetItem(item["status"]))

            cand_st = item["candidate_status"]
            st_text = f"{cand_st} ({item['score']}/{item['max_score']})" if item["score"] is not None else cand_st
            st_item = QTableWidgetItem(st_text)
            if cand_st in ("SUBMITTED", "FORCE_SUBMITTED"):
                st_item.setForeground(QColor("#1d4ed8"))
            self.tbl_schedule.setItem(row, 6, st_item)

            if cand_st in ("SUBMITTED", "FORCE_SUBMITTED", "VIOLATION_LOCKED"):
                btn = QPushButton("Xem kết quả")
                btn.setObjectName("PrimaryBtn")
                btn.clicked.connect(lambda _=False, sid=item["id"]: self.view_result_requested.emit(sid))
            elif item.get("attendance") != "PRESENT":
                btn = QPushButton("Chờ điểm danh")
                btn.setEnabled(False)
            elif item["exam_released"]:
                btn = QPushButton("Làm bài")
                btn.setObjectName("SuccessBtn")
                btn.clicked.connect(lambda _=False, sid=item["id"]: self.enter_exam_requested.emit(sid))
            else:
                btn = QPushButton("Vào phòng chờ")
                btn.clicked.connect(lambda _=False, sid=item["id"]: self.join_waiting_room(sid))
            self.tbl_schedule.setCellWidget(row, 7, btn)

    def join_waiting_room(self, exam_session_id: int) -> None:
        try:
            data = exam_controller.join_waiting_room(exam_session_id)
        except APIError as exc:
            QMessageBox.warning(self, "Không thể vào phòng chờ", exc.message)
            return

        self._waiting_session_id = exam_session_id
        sess = data["session"]
        self.lbl_waiting_info.setText(
            f"Đang ở phòng chờ: {sess['exam_name']} — Môn {sess['subject_name']} — Phòng {sess['room_name']}. "
            f"Thời lượng: {sess['duration_minutes']} phút. Vui lòng giữ kết nối để nhận đề khi Cán bộ coi thi phát đề."
        )
        self.lst_notices.clear()
        for n in data.get("notifications", []):
            self.lst_notices.addItem(f"[{n['created_at'][11:19]}] {n['title']}: {n['message']}")

        self.btn_enter_exam.setEnabled(bool(sess.get("exam_released")))
        if sess.get("exam_released"):
            self.enter_exam_requested.emit(exam_session_id)

    def _on_enter_exam_clicked(self) -> None:
        if self._waiting_session_id:
            self.enter_exam_requested.emit(self._waiting_session_id)

    def _on_socket_packet(self, ptype: str, data: dict) -> None:
        if ptype == "exam.notice":
            title = data.get("title", "Thông báo từ Cán bộ coi thi")
            msg = data.get("message", "")
            self.lst_notices.insertItem(0, f"[Mới] {title}: {msg}")
            QMessageBox.information(self, title, msg)
        elif ptype == "exam.paper_released":
            sid = data.get("exam_session_id")
            if sid and (self._waiting_session_id == sid or any(s["id"] == sid for s in self._schedule)):
                self.load_schedule()
                if self._waiting_session_id == sid:
                    self.btn_enter_exam.setEnabled(True)
                    QMessageBox.information(self, "Đã phát đề", "Cán bộ coi thi đã phát đề! Chuyển vào màn hình làm bài.")
                    self.enter_exam_requested.emit(int(sid))
        elif ptype == "exam.state_changed":
            self.load_schedule()
