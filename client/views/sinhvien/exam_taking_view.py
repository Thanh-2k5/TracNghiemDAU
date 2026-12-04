"""Giao diện Sinh viên: 7.3 Làm bài thi, 7.4 Auto-save & Khôi phục, 7.5 Nộp bài & Xem kết quả."""
from datetime import datetime
from typing import Any, Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from client.api.http_client import APIError
from client.controllers.exam_controller import exam_controller
from client.socket_client.tcp_client import realtime_socket


class ExamTakingView(QWidget):
    """Màn hình 7.3 - 7.5: Làm bài thi trực tuyến, Auto-save, Khôi phục & Xem điểm."""

    back_to_schedule = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._exam_session_id: Optional[int] = None
        self._questions: list[dict[str, Any]] = []
        self._answers: dict[int, Any] = {}
        self._flags: dict[int, bool] = {}
        self._current_index: int = 0
        self._remaining_seconds: int = 0
        self._exam_active: bool = False
        self._nav_buttons: list[QPushButton] = []

        self._build_ui()

        realtime_socket.connection_changed.connect(self._on_socket_connection_changed)
        realtime_socket.packet_received.connect(self._on_socket_packet)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick_timer)
        self._timer.start(1000)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        self.stack = QStackedWidget()
        root.addWidget(self.stack)

        # ---------------- Page 0: Chưa chọn ca thi ----------------
        empty_page = QFrame()
        empty_page.setObjectName("Card")
        el = QVBoxLayout(empty_page)
        el.setContentsMargins(30, 30, 30, 30)
        lbl_empty = QLabel("Chưa có bài thi nào đang mở. Vui lòng chọn ca thi từ tab 'Lịch thi & Phòng chờ'.")
        lbl_empty.setObjectName("MutedText")
        btn_go = QPushButton("Quay lại Lịch thi")
        btn_go.setObjectName("PrimaryBtn")
        btn_go.clicked.connect(self.back_to_schedule.emit)
        el.addWidget(lbl_empty)
        el.addWidget(btn_go, alignment=Qt.AlignLeft)
        el.addStretch()
        self.stack.addWidget(empty_page)

        # ---------------- Page 1: Màn hình Làm bài thi ----------------
        exam_page = QWidget()
        ex_l = QVBoxLayout(exam_page)
        ex_l.setContentsMargins(0, 0, 0, 0)
        ex_l.setSpacing(10)

        # Banner cảnh báo mất kết nối (7.4.2)
        self.disconnect_banner = QFrame()
        self.disconnect_banner.setStyleSheet(
            "QFrame { background-color: #fef2f2; border: 1px solid #fecaca; border-radius: 8px; }"
        )
        db_l = QHBoxLayout(self.disconnect_banner)
        db_l.setContentsMargins(12, 8, 12, 8)
        self.lbl_disconnect = QLabel("Mất kết nối mạng với Server! Bạn cần gửi yêu cầu kết nối lại để tiếp tục.")
        self.lbl_disconnect.setStyleSheet("color: #b91c1c; font-weight: 700;")
        self.btn_reconnect = QPushButton("Gửi yêu cầu Reconnect")
        self.btn_reconnect.setObjectName("DangerBtn")
        self.btn_reconnect.clicked.connect(self._send_reconnect_request)
        db_l.addWidget(self.lbl_disconnect, 1)
        db_l.addWidget(self.btn_reconnect)
        self.disconnect_banner.setVisible(False)
        ex_l.addWidget(self.disconnect_banner)

        # Header thông tin bài thi + đồng hồ Server
        hdr = QFrame()
        hdr.setObjectName("Card")
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(16, 10, 16, 10)
        self.lbl_exam_title = QLabel("Bài thi")
        self.lbl_exam_title.setObjectName("SectionTitle")
        self.lbl_autosave = QLabel("Auto-save: Sẵn sàng")
        self.lbl_autosave.setObjectName("MutedText")
        self.lbl_countdown = QLabel("00:00")
        self.lbl_countdown.setStyleSheet(
            "font-size: 18px; font-weight: 800; color: #b91c1c; background: #fff1f2; "
            "border: 1px solid #fecdd3; border-radius: 6px; padding: 4px 14px;"
        )
        self.btn_submit = QPushButton("Nộp bài sớm")
        self.btn_submit.setObjectName("PrimaryBtn")
        self.btn_submit.clicked.connect(self._confirm_submit)

        hl.addWidget(self.lbl_exam_title, 1)
        hl.addWidget(self.lbl_autosave)
        hl.addSpacing(12)
        hl.addWidget(self.lbl_countdown)
        hl.addSpacing(10)
        hl.addWidget(self.btn_submit)
        ex_l.addWidget(hdr)

        # Nội dung chính: Trái = Câu hỏi, Phải = Bảng điều hướng câu
        body = QHBoxLayout()
        body.setSpacing(12)

        q_card = QFrame()
        q_card.setObjectName("Card")
        ql = QVBoxLayout(q_card)
        ql.setContentsMargins(20, 18, 20, 18)
        ql.setSpacing(12)

        q_top = QHBoxLayout()
        self.lbl_q_index = QLabel("Câu 1")
        self.lbl_q_index.setObjectName("SectionTitle")
        self.lbl_q_meta = QLabel("")
        self.lbl_q_meta.setObjectName("MutedText")
        self.btn_flag = QPushButton("Gắn cờ câu hỏi")
        self.btn_flag.setCheckable(True)
        self.btn_flag.clicked.connect(self._toggle_flag)
        q_top.addWidget(self.lbl_q_index)
        q_top.addWidget(self.lbl_q_meta)
        q_top.addStretch()
        q_top.addWidget(self.btn_flag)
        ql.addLayout(q_top)

        self.lbl_q_content = QLabel("")
        self.lbl_q_content.setWordWrap(True)
        self.lbl_q_content.setStyleSheet("font-size: 14px; font-weight: 600; color: #0f172a;")
        ql.addWidget(self.lbl_q_content)

        self.options_scroll = QScrollArea()
        self.options_scroll.setWidgetResizable(True)
        self.options_scroll.setFrameShape(QFrame.NoFrame)
        self.options_container = QWidget()
        self.options_layout = QVBoxLayout(self.options_container)
        self.options_layout.setContentsMargins(0, 4, 0, 4)
        self.options_layout.setSpacing(8)
        self.options_scroll.setWidget(self.options_container)
        ql.addWidget(self.options_scroll, 1)

        nav_row = QHBoxLayout()
        self.btn_prev = QPushButton("← Câu trước")
        self.btn_prev.clicked.connect(lambda: self._go_to(self._current_index - 1))
        self.btn_next = QPushButton("Câu tiếp →")
        self.btn_next.setObjectName("PrimaryBtn")
        self.btn_next.clicked.connect(lambda: self._go_to(self._current_index + 1))
        nav_row.addWidget(self.btn_prev)
        nav_row.addStretch()
        nav_row.addWidget(self.btn_next)
        ql.addLayout(nav_row)

        body.addWidget(q_card, 3)

        # Panel điều hướng bên phải
        nav_card = QFrame()
        nav_card.setObjectName("Card")
        nav_card.setFixedWidth(240)
        nl = QVBoxLayout(nav_card)
        nl.setContentsMargins(14, 14, 14, 14)
        nl.setSpacing(10)
        nl.addWidget(QLabel("Danh sách câu hỏi"))

        self.grid_widget = QWidget()
        self.grid_layout = QGridLayout(self.grid_widget)
        self.grid_layout.setSpacing(6)
        nl.addWidget(self.grid_widget)
        nl.addStretch()

        legend = QLabel("Xanh: Đã làm | Vàng: Gắn cờ | Xám: Chưa làm")
        legend.setWordWrap(True)
        legend.setObjectName("MutedText")
        nl.addWidget(legend)
        body.addWidget(nav_card, 1)

        ex_l.addLayout(body, 1)
        self.stack.addWidget(exam_page)

        # ---------------- Page 2: Màn hình Kết quả thi (7.5.2) ----------------
        res_page = QFrame()
        res_page.setObjectName("Card")
        rl = QVBoxLayout(res_page)
        rl.setContentsMargins(20, 18, 20, 18)
        rl.setSpacing(12)

        res_head = QHBoxLayout()
        self.lbl_res_title = QLabel("Kết quả bài thi")
        self.lbl_res_title.setObjectName("PageTitle")
        self.lbl_res_score = QLabel("Điểm: --")
        self.lbl_res_score.setStyleSheet("font-size: 20px; font-weight: 800; color: #15803d;")
        btn_back = QPushButton("Về Lịch thi")
        btn_back.clicked.connect(self.back_to_schedule.emit)
        res_head.addWidget(self.lbl_res_title)
        res_head.addStretch()
        res_head.addWidget(self.lbl_res_score)
        res_head.addSpacing(12)
        res_head.addWidget(btn_back)
        rl.addLayout(res_head)

        self.tbl_result = QTableWidget(0, 6)
        self.tbl_result.setHorizontalHeaderLabels([
            "Câu", "Nội dung câu hỏi", "Đáp án đã chọn", "Đáp án đúng", "Kết quả", "Điểm"
        ])
        self.tbl_result.setAlternatingRowColors(True)
        self.tbl_result.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_result.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        rl.addWidget(self.tbl_result, 1)
        self.stack.addWidget(res_page)

    # ======================= Tải đề & Khôi phục =======================
    def start_exam(self, exam_session_id: int) -> None:
        try:
            data = exam_controller.get_exam_paper(exam_session_id)
        except APIError as exc:
            QMessageBox.warning(self, "Không thể mở bài thi", exc.message)
            return

        self._exam_session_id = exam_session_id
        sess = data["session"]
        self.lbl_exam_title.setText(
            f"{sess['subject_name']} ({data.get('paper_code') or sess['exam_code']})"
        )
        self._remaining_seconds = int(data.get("remaining_seconds") or 0)
        self._questions = data.get("questions", [])
        self._answers = {}
        self._flags = {}
        for q in self._questions:
            qid = q["id"]
            if q.get("selected_answer") is not None:
                self._answers[qid] = q["selected_answer"]
            self._flags[qid] = bool(q.get("is_flagged", False))

        self._exam_active = True
        self._build_nav_grid()
        self._go_to(0)
        self._update_countdown_label()
        self.disconnect_banner.setVisible(not realtime_socket.is_connected)
        self.stack.setCurrentIndex(1)

    def show_result(self, exam_session_id: int) -> None:
        try:
            data = exam_controller.get_student_result(exam_session_id)
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi xem kết quả", exc.message)
            return
        self._render_result(data)

    def _build_nav_grid(self) -> None:
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._nav_buttons = []
        for idx, _q in enumerate(self._questions):
            btn = QPushButton(str(idx + 1))
            btn.setFixedSize(38, 34)
            btn.clicked.connect(lambda _=False, i=idx: self._go_to(i))
            self.grid_layout.addWidget(btn, idx // 5, idx % 5)
            self._nav_buttons.append(btn)
        self._refresh_nav_styles()

    def _refresh_nav_styles(self) -> None:
        for idx, btn in enumerate(self._nav_buttons):
            qid = self._questions[idx]["id"]
            flagged = self._flags.get(qid, False)
            answered = qid in self._answers and self._answers[qid] not in (None, "", [], {})
            border = "2px solid #0f172a" if idx == self._current_index else "1px solid #cbd5e1"
            if flagged:
                bg, fg = "#fef08a", "#854d0e"
            elif answered:
                bg, fg = "#bbf7d0", "#166534"
            else:
                bg, fg = "#f1f5f9", "#334155"
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {bg}; color: {fg}; border: {border}; border-radius: 6px; font-weight: 700; }}"
            )

    def _go_to(self, index: int) -> None:
        if not self._questions:
            return
        index = max(0, min(index, len(self._questions) - 1))
        self._current_index = index
        q = self._questions[index]
        qid = q["id"]

        self.lbl_q_index.setText(f"Câu {index + 1} / {len(self._questions)}")
        self.lbl_q_meta.setText(f"[{q['question_type']} • {q['difficulty']} • {q['points']} điểm]")
        self.lbl_q_content.setText(q["content"])

        self.btn_flag.blockSignals(True)
        self.btn_flag.setChecked(self._flags.get(qid, False))
        self.btn_flag.setText("Bỏ gắn cờ" if self.btn_flag.isChecked() else "Gắn cờ câu hỏi")
        self.btn_flag.blockSignals(False)

        self.btn_prev.setEnabled(index > 0)
        self.btn_next.setEnabled(index < len(self._questions) - 1)

        self._render_question_inputs(q)
        self._refresh_nav_styles()

    def _render_question_inputs(self, q: dict[str, Any]) -> None:
        while self.options_layout.count():
            item = self.options_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        qid = q["id"]
        qtype = (q.get("question_type") or "SINGLE_CHOICE").upper()
        opts = q.get("options")
        current = self._answers.get(qid)

        if qtype in ("SINGLE_CHOICE", "TRUE_FALSE") and isinstance(opts, list):
            group = QButtonGroup(self.options_container)
            for opt in opts:
                rb = QRadioButton(str(opt))
                rb.setStyleSheet("font-size: 13px; padding: 6px;")
                if current == opt:
                    rb.setChecked(True)
                rb.toggled.connect(lambda checked, val=opt, q_id=qid: checked and self._save_answer(q_id, val))
                group.addButton(rb)
                self.options_layout.addWidget(rb)

        elif qtype == "MULTIPLE_CHOICE" and isinstance(opts, list):
            cur_list = list(current) if isinstance(current, list) else []
            checks: list[tuple[str, QCheckBox]] = []
            for opt in opts:
                cb = QCheckBox(str(opt))
                cb.setStyleSheet("font-size: 13px; padding: 6px;")
                if opt in cur_list:
                    cb.setChecked(True)
                checks.append((str(opt), cb))
                self.options_layout.addWidget(cb)

            def _on_multi_changed(_=0, q_id=qid, c_list=checks):
                selected = [label for label, box in c_list if box.isChecked()]
                self._save_answer(q_id, selected)

            for _, cb in checks:
                cb.stateChanged.connect(_on_multi_changed)

        elif qtype == "MATCHING" and isinstance(opts, dict):
            left_items = opts.get("left", [])
            right_items = opts.get("right", [])
            cur_dict = dict(current) if isinstance(current, dict) else {}
            combos: dict[str, QComboBox] = {}
            for left_val in left_items:
                row_w = QWidget()
                rl = QHBoxLayout(row_w)
                rl.setContentsMargins(0, 2, 0, 2)
                rl.addWidget(QLabel(f"<b>{left_val}</b>  →"), 1)
                cb = QComboBox()
                cb.addItem("-- Chọn --", "")
                for rv in right_items:
                    cb.addItem(str(rv), str(rv))
                if str(left_val) in cur_dict:
                    idx = cb.findData(str(cur_dict[str(left_val)]))
                    if idx >= 0:
                        cb.setCurrentIndex(idx)
                combos[str(left_val)] = cb
                rl.addWidget(cb, 1)
                self.options_layout.addWidget(row_w)

            def _on_match_changed(_=0, q_id=qid, cmap=combos):
                mapping = {k: box.currentData() for k, box in cmap.items() if box.currentData()}
                self._save_answer(q_id, mapping)

            for box in combos.values():
                box.currentIndexChanged.connect(_on_match_changed)

        else:
            # FILL_IN_BLANK, LIST, DRAG_DROP fallback
            edt = QLineEdit()
            edt.setPlaceholderText("Nhập đáp án của bạn...")
            if current is not None:
                edt.setText(", ".join(current) if isinstance(current, list) else str(current))
            edt.editingFinished.connect(
                lambda q_id=qid, e=edt, qt=qtype: self._save_answer(
                    q_id,
                    [x.strip() for x in e.text().split(",") if x.strip()]
                    if qt in ("LIST", "DRAG_DROP")
                    else e.text().strip(),
                )
            )
            self.options_layout.addWidget(edt)

        self.options_layout.addStretch()

    def _save_answer(self, question_id: int, value: Any) -> None:
        if not self._exam_active or not self._exam_session_id:
            return
        self._answers[question_id] = value
        self._refresh_nav_styles()
        try:
            exam_controller.autosave_answer(
                self._exam_session_id,
                question_id,
                value,
                self._flags.get(question_id, False),
                "AUTOSAVE",
            )
            self.lbl_autosave.setText(f"Auto-save: Đã lưu lúc {datetime.now().strftime('%H:%M:%S')}")
        except APIError:
            self.lbl_autosave.setText("Auto-save: Lỗi đồng bộ (sẽ thử lại)")

    def _toggle_flag(self) -> None:
        if not self._questions or not self._exam_session_id:
            return
        q = self._questions[self._current_index]
        qid = q["id"]
        flagged = self.btn_flag.isChecked()
        self._flags[qid] = flagged
        self.btn_flag.setText("Bỏ gắn cờ" if flagged else "Gắn cờ câu hỏi")
        self._refresh_nav_styles()
        try:
            exam_controller.autosave_answer(
                self._exam_session_id,
                qid,
                self._answers.get(qid),
                flagged,
                "FLAG",
            )
        except APIError:
            pass

    # ======================= Nộp bài & Kết quả =======================
    def _confirm_submit(self) -> None:
        if not self._exam_session_id:
            return
        answered = sum(1 for q in self._questions if self._answers.get(q["id"]) not in (None, "", [], {}))
        ans = QMessageBox.question(
            self,
            "Xác nhận nộp bài",
            f"Bạn đã trả lời {answered}/{len(self._questions)} câu hỏi.\nBạn có chắc chắn muốn nộp bài ngay?",
        )
        if ans == QMessageBox.Yes:
            self._submit_now()

    def _submit_now(self) -> None:
        if not self._exam_session_id:
            return
        self._exam_active = False
        try:
            result = exam_controller.submit_exam(self._exam_session_id)
            self._render_result(result)
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi nộp bài", exc.message)

    def _render_result(self, data: dict[str, Any]) -> None:
        self._exam_active = False
        sess = data["session"]
        self.lbl_res_title.setText(f"Kết quả: {sess['exam_name']} ({sess['subject_name']})")
        self.lbl_res_score.setText(
            f"Điểm: {data['score']} / {data['max_score']}  (Đúng {data['correct_count']}/{data['total_questions']} câu)"
        )

        details = data.get("details", [])
        self.tbl_result.setRowCount(len(details))
        for row, d in enumerate(details):
            self.tbl_result.setItem(row, 0, QTableWidgetItem(str(d["order_index"])))
            self.tbl_result.setItem(row, 1, QTableWidgetItem(d["content"]))
            self.tbl_result.setItem(row, 2, QTableWidgetItem(str(d["selected_answer"] or "--")))
            self.tbl_result.setItem(row, 3, QTableWidgetItem(str(d["correct_answer"])))
            self.tbl_result.setItem(row, 4, QTableWidgetItem("Đúng" if d["is_correct"] else "Sai"))
            self.tbl_result.setItem(row, 5, QTableWidgetItem(f"{d['earned_points']}/{d['max_points']}"))
        self.stack.setCurrentIndex(2)

    # ======================= Kết nối lại & Đồng hồ =======================
    def _on_socket_connection_changed(self, online: bool) -> None:
        if self._exam_active:
            self.disconnect_banner.setVisible(not online)

    def _send_reconnect_request(self) -> None:
        if not self._exam_session_id:
            return
        try:
            exam_controller.request_reconnect(self._exam_session_id, "Mất kết nối mạng trong khi làm bài")
            QMessageBox.information(
                self,
                "Đã gửi yêu cầu",
                "Yêu cầu xin kết nối lại đã được gửi tới Cán bộ coi thi. Vui lòng chờ duyệt.",
            )
        except APIError as exc:
            QMessageBox.warning(self, "Không thể gửi yêu cầu", exc.message)

    def _on_socket_packet(self, ptype: str, data: dict) -> None:
        if data.get("exam_session_id") != self._exam_session_id:
            return
        if ptype == "exam.time_added" and self._exam_active:
            extra = int(data.get("extra_minutes") or 0)
            self._remaining_seconds += extra * 60
            self._update_countdown_label()
            QMessageBox.information(self, "Cộng giờ bù", f"Cán bộ coi thi đã cộng thêm {extra} phút làm bài.")
        elif ptype == "exam.force_submit" and self._exam_active:
            QMessageBox.warning(self, "Thu bài", "Cán bộ coi thi đã cưỡng chế thu bài toàn phòng!")
            self.show_result(self._exam_session_id)
        elif ptype == "exam.reconnect_result":
            if data.get("approve"):
                QMessageBox.information(self, "Đã duyệt kết nối lại", "Cán bộ coi thi đã duyệt. Hệ thống đang khôi phục bài làm!")
                self.start_exam(self._exam_session_id)
            else:
                QMessageBox.warning(self, "Từ chối kết nối lại", "Yêu cầu kết nối lại của bạn đã bị từ chối.")

    def _tick_timer(self) -> None:
        if not self._exam_active:
            return
        if self._remaining_seconds > 0:
            self._remaining_seconds -= 1
            self._update_countdown_label()
            if self._remaining_seconds == 0:
                QMessageBox.information(self, "Hết giờ làm bài", "Thời gian làm bài đã hết. Hệ thống tự động nộp bài!")
                self._submit_now()

    def _update_countdown_label(self) -> None:
        mins, secs = divmod(max(0, self._remaining_seconds), 60)
        self.lbl_countdown.setText(f"{mins:02d}:{secs:02d}")
