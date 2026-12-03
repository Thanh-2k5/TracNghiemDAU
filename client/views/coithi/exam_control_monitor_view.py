"""Giao diện Cán bộ coi thi: 6.3 Điều khiển kỳ thi, 6.4 Giám sát thời gian thực, 6.5 Xử lý sự cố & vi phạm."""
from typing import Any, Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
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
    QVBoxLayout,
    QWidget,
)

from client.api.http_client import APIError
from client.controllers.exam_controller import exam_controller
from client.socket_client.tcp_client import realtime_socket


class ViolationDialog(QDialog):
    """Hộp thoại lập biên bản vi phạm quy chế thi (6.5.2)."""

    def __init__(self, candidates: list[dict[str, Any]], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Lập biên bản vi phạm quy chế thi")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.cb_student = QComboBox()
        for c in candidates:
            self.cb_student.addItem(f"{c['username']} - {c['full_name']}", c["student_id"])

        self.cb_type = QComboBox()
        self.cb_type.setEditable(True)
        self.cb_type.addItems([
            "Sử dụng tài liệu trái phép",
            "Trao đổi bài với thí sinh khác",
            "Sử dụng thiết bị thu phát / điện thoại",
            "Chuyển cửa sổ / thoát màn hình thi",
            "Vi phạm khác",
        ])

        self.cb_action = QComboBox()
        self.cb_action.addItem("Cảnh cáo (Nhắc nhở)", "WARNING")
        self.cb_action.addItem("Trừ 25% số điểm", "DEDUCT_25")
        self.cb_action.addItem("Trừ 50% số điểm", "DEDUCT_50")
        self.cb_action.addItem("Đình chỉ thi (Khóa bài & 0 điểm)", "SUSPEND_EXAM")

        self.txt_desc = QTextEdit()
        self.txt_desc.setPlaceholderText("Mô tả chi tiết hành vi vi phạm, thời điểm, bằng chứng...")
        self.txt_desc.setFixedHeight(90)

        form.addRow("Thí sinh:", self.cb_student)
        form.addRow("Loại vi phạm:", self.cb_type)
        form.addRow("Hình thức xử lý:", self.cb_action)
        form.addRow("Nội dung biên bản:", self.txt_desc)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self) -> None:
        if len(self.txt_desc.toPlainText().strip()) < 3:
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập nội dung mô tả vi phạm.")
            return
        self.accept()

    def values(self) -> tuple[int, str, str, str]:
        return (
            int(self.cb_student.currentData()),
            self.cb_type.currentText().strip(),
            self.txt_desc.toPlainText().strip(),
            str(self.cb_action.currentData()),
        )


class ExamControlMonitorView(QWidget):
    """Màn hình 6.3 - 6.5 cho Cán bộ coi thi."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._sessions: list[dict[str, Any]] = []
        self._current_session_id: Optional[int] = None
        self._candidates: list[dict[str, Any]] = []
        self._reconnect_requests: list[dict[str, Any]] = []
        self._remaining_seconds: int = 0
        self._exam_status: str = "WAITING"

        self._build_ui()

        realtime_socket.packet_received.connect(self._on_socket_packet)
        self._countdown_timer = QTimer(self)
        self._countdown_timer.timeout.connect(self._tick_countdown)
        self._countdown_timer.start(1000)

        self._sync_timer = QTimer(self)
        self._sync_timer.timeout.connect(self.refresh_room)
        self._sync_timer.start(10000)

        self.load_sessions()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # ---------------- Thanh chọn ca thi ----------------
        top_card = QFrame()
        top_card.setObjectName("Card")
        top_layout = QHBoxLayout(top_card)
        top_layout.setContentsMargins(16, 12, 16, 12)

        top_layout.addWidget(QLabel("Ca thi phụ trách:"))
        self.cb_session = QComboBox()
        self.cb_session.setMinimumWidth(340)
        self.cb_session.currentIndexChanged.connect(self._on_session_changed)
        top_layout.addWidget(self.cb_session, 1)

        self.lbl_status = QLabel("Trạng thái: --")
        self.lbl_status.setStyleSheet("font-weight: 700; color: #0369a1; padding: 0 10px;")
        top_layout.addWidget(self.lbl_status)

        self.lbl_timer = QLabel("00:00")
        self.lbl_timer.setStyleSheet(
            "font-size: 16px; font-weight: 800; color: #be123c; background: #fff1f2; "
            "border: 1px solid #fecdd3; border-radius: 6px; padding: 4px 12px;"
        )
        top_layout.addWidget(self.lbl_timer)

        btn_refresh = QPushButton("Làm mới")
        btn_refresh.clicked.connect(self.refresh_room)
        top_layout.addWidget(btn_refresh)
        root.addWidget(top_card)

        # ---------------- 6.3 Điều khiển kỳ thi & Thông báo ----------------
        ctrl_card = QFrame()
        ctrl_card.setObjectName("Card")
        ctrl_layout = QVBoxLayout(ctrl_card)
        ctrl_layout.setContentsMargins(16, 12, 16, 12)
        ctrl_layout.setSpacing(10)

        row_btn = QHBoxLayout()
        self.btn_start = QPushButton("1. Bắt đầu ca thi")
        self.btn_start.setObjectName("PrimaryBtn")
        self.btn_start.clicked.connect(lambda: self._do_control("START_EXAM"))

        self.btn_release = QPushButton("2. Phát đề đồng loạt")
        self.btn_release.setObjectName("SuccessBtn")
        self.btn_release.clicked.connect(lambda: self._do_control("RELEASE_EXAM"))

        self.spn_extra = QSpinBox()
        self.spn_extra.setRange(1, 120)
        self.spn_extra.setValue(5)
        self.spn_extra.setSuffix(" phút")

        self.btn_add_time = QPushButton("Cộng giờ bù")
        self.btn_add_time.setObjectName("WarningBtn")
        self.btn_add_time.clicked.connect(lambda: self._do_control("ADD_TIME", self.spn_extra.value()))

        self.btn_force_submit = QPushButton("Cưỡng chế thu bài")
        self.btn_force_submit.setObjectName("DangerBtn")
        self.btn_force_submit.clicked.connect(self._confirm_force_submit)

        row_btn.addWidget(self.btn_start)
        row_btn.addWidget(self.btn_release)
        row_btn.addStretch()
        row_btn.addWidget(QLabel("Giờ bù:"))
        row_btn.addWidget(self.spn_extra)
        row_btn.addWidget(self.btn_add_time)
        row_btn.addWidget(self.btn_force_submit)
        ctrl_layout.addLayout(row_btn)

        row_notice = QHBoxLayout()
        self.txt_notice = QLineEdit()
        self.txt_notice.setPlaceholderText("Nhập thông báo nhắc nhở gửi popup tới màn hình tất cả sinh viên...")
        btn_send_notice = QPushButton("Gửi thông báo Popup")
        btn_send_notice.setObjectName("PrimaryBtn")
        btn_send_notice.clicked.connect(self._send_notice)
        row_notice.addWidget(self.txt_notice, 1)
        row_notice.addWidget(btn_send_notice)
        ctrl_layout.addLayout(row_notice)

        root.addWidget(ctrl_card)

        # ---------------- Thẻ thống kê nhanh ----------------
        stats_row = QHBoxLayout()
        self.lbl_stat_total = self._make_stat_card(stats_row, "Tổng thí sinh", "0", "#1e293b")
        self.lbl_stat_online = self._make_stat_card(stats_row, "Đang Online", "0", "#15803d")
        self.lbl_stat_alert = self._make_stat_card(stats_row, "Rớt mạng / Chờ duyệt", "0", "#dc2626")
        self.lbl_stat_submitted = self._make_stat_card(stats_row, "Đã nộp bài", "0", "#1d4ed8")
        root.addLayout(stats_row)

        # ---------------- 6.4 Giám sát thí sinh thời gian thực ----------------
        self.tbl_candidates = QTableWidget(0, 7)
        self.tbl_candidates.setHorizontalHeaderLabels([
            "Mã SV", "Họ và tên", "Kết nối", "Trạng thái thi", "Tiến độ", "Điểm", "Vi phạm"
        ])
        self.tbl_candidates.setAlternatingRowColors(True)
        self.tbl_candidates.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_candidates.setSelectionBehavior(QTableWidget.SelectRows)
        self.tbl_candidates.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        root.addWidget(self.tbl_candidates, 2)

        # ---------------- 6.5 Xử lý sự cố (Reconnect & Vi phạm) ----------------
        bottom_tabs = QTabWidget()

        # Tab Reconnect
        tab_rec = QWidget()
        rec_l = QVBoxLayout(tab_rec)
        self.tbl_reconnect = QTableWidget(0, 5)
        self.tbl_reconnect.setHorizontalHeaderLabels(["Mã SV", "Họ và tên", "Lý do", "Trạng thái", "Xử lý"])
        self.tbl_reconnect.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_reconnect.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        rec_l.addWidget(self.tbl_reconnect)
        bottom_tabs.addTab(tab_rec, "Yêu cầu kết nối lại (Reconnect)")

        # Tab Vi phạm
        tab_viol = QWidget()
        viol_l = QVBoxLayout(tab_viol)
        viol_top = QHBoxLayout()
        viol_top.addStretch()
        btn_add_viol = QPushButton("+ Lập biên bản vi phạm")
        btn_add_viol.setObjectName("DangerBtn")
        btn_add_viol.clicked.connect(self._open_violation_dialog)
        viol_top.addWidget(btn_add_viol)
        viol_l.addLayout(viol_top)

        self.tbl_violations = QTableWidget(0, 5)
        self.tbl_violations.setHorizontalHeaderLabels(["Mã SV", "Họ tên", "Loại vi phạm", "Hình thức xử lý", "Thời điểm"])
        self.tbl_violations.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_violations.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        viol_l.addWidget(self.tbl_violations)
        bottom_tabs.addTab(tab_viol, "Biên bản vi phạm quy chế")

        root.addWidget(bottom_tabs, 1)

    def _make_stat_card(self, parent_layout: QHBoxLayout, title: str, value: str, color: str) -> QLabel:
        card = QFrame()
        card.setObjectName("StatCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 10, 14, 10)
        lbl_t = QLabel(title)
        lbl_t.setObjectName("MutedText")
        lbl_v = QLabel(value)
        lbl_v.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {color};")
        cl.addWidget(lbl_t)
        cl.addWidget(lbl_v)
        parent_layout.addWidget(card)
        return lbl_v

    # ======================= Tải dữ liệu =======================
    def load_sessions(self) -> None:
        try:
            self._sessions = exam_controller.list_proctor_sessions()
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi tải ca thi", exc.message)
            return

        self.cb_session.blockSignals(True)
        self.cb_session.clear()
        for s in self._sessions:
            self.cb_session.addItem(
                f"[{s['exam_code']}] {s['subject_name']} — Phòng {s['room_name']} ({s['status']})",
                s["id"],
            )
        self.cb_session.blockSignals(False)
        if self._sessions:
            self._current_session_id = self._sessions[0]["id"]
            self.refresh_room()

    def _on_session_changed(self) -> None:
        sid = self.cb_session.currentData()
        if sid:
            self._current_session_id = int(sid)
            self.refresh_room()

    def refresh_room(self) -> None:
        if not self._current_session_id:
            return
        try:
            data = exam_controller.get_proctor_room(self._current_session_id)
        except APIError:
            return

        sess = data["session"]
        self._exam_status = sess["status"]
        self._remaining_seconds = int(sess.get("remaining_seconds") or 0)
        rel_text = "Đã phát đề" if sess["exam_released"] else "Chưa phát đề"
        self.lbl_status.setText(f"Trạng thái: {sess['status']} ({rel_text}) | +{sess['extra_minutes']}p")
        self._update_timer_label()

        self._candidates = data.get("candidates", [])
        self._reconnect_requests = data.get("reconnect_requests", [])
        self._render_candidates()
        self._render_reconnects()
        self._render_violations(data.get("violations", []))

    def _render_candidates(self) -> None:
        total = len(self._candidates)
        online = sum(1 for c in self._candidates if c["is_online"])
        alerts = sum(1 for c in self._candidates if c["status"] in ("DISCONNECTED", "RECONNECT_REQUESTED"))
        submitted = sum(1 for c in self._candidates if c["status"] in ("SUBMITTED", "FORCE_SUBMITTED"))

        self.lbl_stat_total.setText(str(total))
        self.lbl_stat_online.setText(str(online))
        self.lbl_stat_alert.setText(str(alerts))
        self.lbl_stat_submitted.setText(str(submitted))

        self.tbl_candidates.setRowCount(total)
        for row, c in enumerate(self._candidates):
            self.tbl_candidates.setItem(row, 0, QTableWidgetItem(c["username"]))
            self.tbl_candidates.setItem(row, 1, QTableWidgetItem(c["full_name"]))

            conn_item = QTableWidgetItem("Online" if c["is_online"] else "Offline")
            conn_item.setForeground(QColor("#15803d" if c["is_online"] else "#dc2626"))
            self.tbl_candidates.setItem(row, 2, conn_item)

            st_item = QTableWidgetItem(c["status"])
            if c["status"] in ("DISCONNECTED", "RECONNECT_REQUESTED", "VIOLATION_LOCKED"):
                st_item.setForeground(QColor("#dc2626"))
            elif c["status"] in ("SUBMITTED", "FORCE_SUBMITTED"):
                st_item.setForeground(QColor("#1d4ed8"))
            self.tbl_candidates.setItem(row, 3, st_item)

            prog = f"{c['answered_count']} / {c['total_questions']}"
            self.tbl_candidates.setItem(row, 4, QTableWidgetItem(prog))

            score_str = f"{c['score']}/{c['max_score']}" if c["score"] is not None else "--"
            self.tbl_candidates.setItem(row, 5, QTableWidgetItem(score_str))

            btn_viol = QPushButton("Lập BB")
            btn_viol.clicked.connect(lambda _=False, sid=c["student_id"]: self._open_violation_dialog(sid))
            self.tbl_candidates.setCellWidget(row, 6, btn_viol)

    def _render_reconnects(self) -> None:
        self.tbl_reconnect.setRowCount(len(self._reconnect_requests))
        for row, r in enumerate(self._reconnect_requests):
            self.tbl_reconnect.setItem(row, 0, QTableWidgetItem(r["username"]))
            self.tbl_reconnect.setItem(row, 1, QTableWidgetItem(r["full_name"]))
            self.tbl_reconnect.setItem(row, 2, QTableWidgetItem(r["reason"]))
            self.tbl_reconnect.setItem(row, 3, QTableWidgetItem(r["status"]))

            if r["status"] == "PENDING":
                box = QWidget()
                hl = QHBoxLayout(box)
                hl.setContentsMargins(2, 2, 2, 2)
                b_ok = QPushButton("Duyệt")
                b_ok.setObjectName("SuccessBtn")
                b_ok.clicked.connect(lambda _=False, rid=r["id"]: self._review_reconnect(rid, True))
                b_no = QPushButton("Từ chối")
                b_no.setObjectName("DangerBtn")
                b_no.clicked.connect(lambda _=False, rid=r["id"]: self._review_reconnect(rid, False))
                hl.addWidget(b_ok)
                hl.addWidget(b_no)
                self.tbl_reconnect.setCellWidget(row, 4, box)
            else:
                self.tbl_reconnect.setItem(row, 4, QTableWidgetItem("Đã xử lý"))

    def _render_violations(self, violations: list[dict[str, Any]]) -> None:
        self.tbl_violations.setRowCount(len(violations))
        for row, v in enumerate(violations):
            self.tbl_violations.setItem(row, 0, QTableWidgetItem(v["username"]))
            self.tbl_violations.setItem(row, 1, QTableWidgetItem(v["full_name"]))
            self.tbl_violations.setItem(row, 2, QTableWidgetItem(v["violation_type"]))
            self.tbl_violations.setItem(row, 3, QTableWidgetItem(v["action_taken"]))
            self.tbl_violations.setItem(row, 4, QTableWidgetItem(v["created_at"][:19].replace("T", " ")))

    # ======================= Thao tác điều khiển =======================
    def _do_control(self, action: str, extra_minutes: int = 0) -> None:
        if not self._current_session_id:
            return
        try:
            exam_controller.control_exam(self._current_session_id, action, extra_minutes)
            self.refresh_room()
        except APIError as exc:
            QMessageBox.warning(self, "Không thể thực hiện", exc.message)

    def _confirm_force_submit(self) -> None:
        ans = QMessageBox.question(
            self,
            "Xác nhận cưỡng chế thu bài",
            "Bạn có chắc muốn cưỡng chế thu bài toàn bộ phòng thi và kết thúc ca thi?",
        )
        if ans == QMessageBox.Yes:
            self._do_control("FORCE_SUBMIT")

    def _send_notice(self) -> None:
        msg = self.txt_notice.text().strip()
        if not msg or not self._current_session_id:
            return
        try:
            exam_controller.broadcast_notice(self._current_session_id, "Nhắc nhở từ Cán bộ coi thi", msg)
            self.txt_notice.clear()
            QMessageBox.information(self, "Đã gửi", "Thông báo popup đã được đẩy tới màn hình sinh viên.")
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi gửi thông báo", exc.message)

    def _review_reconnect(self, request_id: int, approve: bool) -> None:
        try:
            exam_controller.review_reconnect(request_id, approve)
            self.refresh_room()
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi xử lý", exc.message)

    def _open_violation_dialog(self, preselect_student_id: Optional[int] = None) -> None:
        if not self._current_session_id or not self._candidates:
            return
        dlg = ViolationDialog(self._candidates, self)
        if preselect_student_id:
            idx = dlg.cb_student.findData(preselect_student_id)
            if idx >= 0:
                dlg.cb_student.setCurrentIndex(idx)
        if dlg.exec() == QDialog.Accepted:
            sid, vtype, desc, act = dlg.values()
            try:
                exam_controller.create_violation(self._current_session_id, sid, vtype, desc, act)
                self.refresh_room()
                QMessageBox.information(self, "Thành công", "Đã lưu biên bản vi phạm quy chế thi.")
            except APIError as exc:
                QMessageBox.warning(self, "Lỗi", exc.message)

    # ======================= Real-time Socket & Đồng hồ =======================
    def _on_socket_packet(self, ptype: str, data: dict) -> None:
        if data.get("exam_session_id") != self._current_session_id:
            return
        if ptype == "proctor.candidate_update":
            cand = data.get("candidate")
            if cand:
                for i, c in enumerate(self._candidates):
                    if c["student_id"] == cand["student_id"]:
                        self._candidates[i] = cand
                        break
                self._render_candidates()
        elif ptype == "proctor.candidate_alert":
            self.refresh_room()
            QMessageBox.warning(self, "Cảnh báo rớt mạng", data.get("message", "Có thí sinh mất kết nối!"))
        elif ptype == "proctor.reconnect_requested":
            self.refresh_room()

    def _tick_countdown(self) -> None:
        if self._exam_status == "IN_PROGRESS" and self._remaining_seconds > 0:
            self._remaining_seconds -= 1
            self._update_timer_label()

    def _update_timer_label(self) -> None:
        mins, secs = divmod(max(0, self._remaining_seconds), 60)
        self.lbl_timer.setText(f"{mins:02d}:{secs:02d}")
