"""Giao diện Phòng Khảo thí: 5.6 Quản lý & thống kê kết quả thi, phổ điểm & xuất Excel/PDF."""
from pathlib import Path
from typing import Any, Optional

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from client.api.http_client import APIError
from client.controllers.exam_controller import exam_controller


class AnswerHistoryDialog(QDialog):
    """Hộp thoại tra cứu lịch sử chọn đáp án của thí sinh (5.6.1)."""

    def __init__(self, data: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        stu = data["student"]
        self.setWindowTitle(f"Lịch sử bài làm: {stu['username']} - {stu['full_name']}")
        self.resize(820, 520)

        layout = QVBoxLayout(self)
        head = QLabel(
            f"Thí sinh: <b>{stu['full_name']}</b> ({stu['username']}) | "
            f"Trạng thái: {stu['status']} | Điểm: <b>{stu['score']}/{stu['max_score']}</b>"
        )
        layout.addWidget(head)

        tabs = QTabWidget()

        # Tab 1: Đáp án cuối cùng
        t1 = QTableWidget(len(data.get("final_answers", [])), 5)
        t1.setHorizontalHeaderLabels(["Câu", "Nội dung", "Đáp án chọn", "Đáp án đúng", "Điểm"])
        t1.setEditTriggers(QTableWidget.NoEditTriggers)
        t1.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        for row, a in enumerate(data.get("final_answers", [])):
            t1.setItem(row, 0, QTableWidgetItem(str(a["order_index"])))
            t1.setItem(row, 1, QTableWidgetItem(a["content"]))
            t1.setItem(row, 2, QTableWidgetItem(str(a["selected_answer"] or "--")))
            t1.setItem(row, 3, QTableWidgetItem(str(a["correct_answer"])))
            t1.setItem(row, 4, QTableWidgetItem(f"{a['earned_points']}/{a['max_points']}"))
        tabs.addTab(t1, "Đáp án cuối cùng")

        # Tab 2: Nhật ký chọn/đổi đáp án (Auto-save)
        logs = data.get("history_logs", [])
        t2 = QTableWidget(len(logs), 5)
        t2.setHorizontalHeaderLabels(["Thời gian", "Câu", "Thao tác", "Giá trị đã chọn", "Gắn cờ"])
        t2.setEditTriggers(QTableWidget.NoEditTriggers)
        t2.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        for row, h in enumerate(logs):
            t2.setItem(row, 0, QTableWidgetItem(h["created_at"][:19].replace("T", " ")))
            t2.setItem(row, 1, QTableWidgetItem(f"Câu {h['order_index']}"))
            t2.setItem(row, 2, QTableWidgetItem(h["action_type"]))
            t2.setItem(row, 3, QTableWidgetItem(str(h["selected_answer"] or "--")))
            t2.setItem(row, 4, QTableWidgetItem("Có" if h["is_flagged"] else "Không"))
        tabs.addTab(t2, "Lịch sử thao tác Auto-save")

        layout.addWidget(tabs)
        btn_close = QPushButton("Đóng")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close)


class ResultStatisticsView(QWidget):
    """Màn hình 5.6: Quản lý, thống kê phổ điểm & xuất báo cáo Excel/PDF."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._sessions: list[dict[str, Any]] = []
        self._current_session_id: Optional[int] = None
        self._current_exam_code: str = ""
        self._dist_bars: list[tuple[QLabel, QProgressBar, QLabel]] = []

        self._build_ui()
        self.load_sessions()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # ---------------- Thanh chọn ca thi & nút xuất ----------------
        top_card = QFrame()
        top_card.setObjectName("Card")
        tl = QHBoxLayout(top_card)
        tl.setContentsMargins(16, 12, 16, 12)

        tl.addWidget(QLabel("Chọn ca thi:"))
        self.cb_session = QComboBox()
        self.cb_session.setMinimumWidth(340)
        self.cb_session.currentIndexChanged.connect(self._on_session_changed)
        tl.addWidget(self.cb_session, 1)

        btn_refresh = QPushButton("Làm mới")
        btn_refresh.clicked.connect(self.refresh_statistics)
        btn_excel = QPushButton("Xuất Excel (.xlsx)")
        btn_excel.setObjectName("SuccessBtn")
        btn_excel.clicked.connect(self._export_excel)
        btn_pdf = QPushButton("Xuất PDF (.pdf)")
        btn_pdf.setObjectName("PrimaryBtn")
        btn_pdf.clicked.connect(self._export_pdf)

        tl.addWidget(btn_refresh)
        tl.addWidget(btn_excel)
        tl.addWidget(btn_pdf)
        root.addWidget(top_card)

        # ---------------- Thẻ thống kê phổ điểm ----------------
        stats_row = QHBoxLayout()
        self.lbl_avg = self._make_stat(stats_row, "Điểm trung bình", "0.0", "#1d4ed8")
        self.lbl_high = self._make_stat(stats_row, "Điểm cao nhất", "0.0", "#15803d")
        self.lbl_low = self._make_stat(stats_row, "Điểm thấp nhất", "0.0", "#dc2626")
        self.lbl_pass = self._make_stat(stats_row, "Tỷ lệ đạt (>=50%)", "0%", "#0f766e")
        root.addLayout(stats_row)

        # ---------------- Phổ điểm trực quan ----------------
        dist_card = QFrame()
        dist_card.setObjectName("Card")
        dl = QVBoxLayout(dist_card)
        dl.setContentsMargins(16, 12, 16, 12)
        dl.setSpacing(6)
        d_title = QLabel("Phổ điểm (quy đổi thang 10)")
        d_title.setObjectName("SectionTitle")
        dl.addWidget(d_title)

        for label_txt in ("0.0 - 2.0", "2.1 - 4.0", "4.1 - 5.0", "5.1 - 6.5", "6.6 - 8.0", "8.1 - 10.0"):
            row_l = QHBoxLayout()
            lbl_r = QLabel(label_txt)
            lbl_r.setFixedWidth(85)
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setFixedHeight(14)
            bar.setStyleSheet(
                "QProgressBar { background: #f1f5f9; border-radius: 5px; } "
                "QProgressBar::chunk { background: #be123c; border-radius: 5px; }"
            )
            lbl_cnt = QLabel("0 SV")
            lbl_cnt.setFixedWidth(60)
            row_l.addWidget(lbl_r)
            row_l.addWidget(bar, 1)
            row_l.addWidget(lbl_cnt)
            dl.addLayout(row_l)
            self._dist_bars.append((lbl_r, bar, lbl_cnt))
        root.addWidget(dist_card)

        # ---------------- Bảng điểm chi tiết ----------------
        self.tbl_results = QTableWidget(0, 7)
        self.tbl_results.setHorizontalHeaderLabels([
            "STT", "Mã SV", "Họ và tên", "Trạng thái", "Số câu đúng", "Điểm số", "Lịch sử đáp án"
        ])
        self.tbl_results.setAlternatingRowColors(True)
        self.tbl_results.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_results.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        root.addWidget(self.tbl_results, 1)

    def _make_stat(self, parent_layout: QHBoxLayout, title: str, val: str, color: str) -> QLabel:
        card = QFrame()
        card.setObjectName("StatCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 10, 14, 10)
        lt = QLabel(title)
        lt.setObjectName("MutedText")
        lv = QLabel(val)
        lv.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {color};")
        cl.addWidget(lt)
        cl.addWidget(lv)
        parent_layout.addWidget(card)
        return lv

    def load_sessions(self) -> None:
        try:
            self._sessions = exam_controller.list_report_sessions()
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi tải danh sách ca thi", exc.message)
            return

        self.cb_session.blockSignals(True)
        self.cb_session.clear()
        for s in self._sessions:
            self.cb_session.addItem(
                f"[{s['exam_code']}] {s['subject_name']} ({s['submitted_count']}/{s['total_candidates']} bài)",
                s["id"],
            )
        self.cb_session.blockSignals(False)
        if self._sessions:
            self._current_session_id = self._sessions[0]["id"]
            self._current_exam_code = self._sessions[0]["exam_code"]
            self.refresh_statistics()

    def _on_session_changed(self) -> None:
        idx = self.cb_session.currentIndex()
        if idx >= 0 and idx < len(self._sessions):
            self._current_session_id = self._sessions[idx]["id"]
            self._current_exam_code = self._sessions[idx]["exam_code"]
            self.refresh_statistics()

    def refresh_statistics(self) -> None:
        if not self._current_session_id:
            return
        try:
            data = exam_controller.get_exam_statistics(self._current_session_id)
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi thống kê", exc.message)
            return

        sm = data["summary"]
        self.lbl_avg.setText(str(sm["average_score"]))
        self.lbl_high.setText(str(sm["highest_score"]))
        self.lbl_low.setText(str(sm["lowest_score"]))
        self.lbl_pass.setText(f"{sm['pass_rate']}%")

        dist = data.get("distribution", [])
        max_cnt = max([d["count"] for d in dist] + [1])
        for i, d in enumerate(dist):
            if i < len(self._dist_bars):
                lbl_r, bar, lbl_cnt = self._dist_bars[i]
                lbl_r.setText(d["range"])
                bar.setMaximum(max_cnt)
                bar.setValue(d["count"])
                lbl_cnt.setText(f"{d['count']} SV")

        results = data.get("results", [])
        self.tbl_results.setRowCount(len(results))
        for row, r in enumerate(results):
            self.tbl_results.setItem(row, 0, QTableWidgetItem(str(row + 1)))
            self.tbl_results.setItem(row, 1, QTableWidgetItem(r["username"]))
            self.tbl_results.setItem(row, 2, QTableWidgetItem(r["full_name"]))
            self.tbl_results.setItem(row, 3, QTableWidgetItem(r["status"]))
            self.tbl_results.setItem(row, 4, QTableWidgetItem(f"{r['correct_count']}/{r['total_questions']}"))
            score_txt = f"{r['score']}/{r['max_score']}" if r["score"] is not None else "Chưa chấm"
            self.tbl_results.setItem(row, 5, QTableWidgetItem(score_txt))

            btn_hist = QPushButton("Xem lịch sử")
            btn_hist.clicked.connect(lambda _=False, sid=r["student_id"]: self._open_history(sid))
            self.tbl_results.setCellWidget(row, 6, btn_hist)

    def _open_history(self, student_id: int) -> None:
        if not self._current_session_id:
            return
        try:
            data = exam_controller.get_candidate_history(self._current_session_id, student_id)
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi", exc.message)
            return
        AnswerHistoryDialog(data, self).exec()

    def _export_excel(self) -> None:
        if not self._current_session_id:
            return
        default_name = f"BangDiem_{self._current_exam_code or self._current_session_id}.xlsx"
        path_str, _ = QFileDialog.getSaveFileName(self, "Lưu bảng điểm Excel", default_name, "Excel (*.xlsx)")
        if not path_str:
            return
        try:
            saved = exam_controller.download_excel(self._current_session_id, Path(path_str))
            QMessageBox.information(self, "Xuất Excel thành công", f"Đã lưu báo cáo tại:\n{saved}")
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi xuất Excel", exc.message)

    def _export_pdf(self) -> None:
        if not self._current_session_id:
            return
        default_name = f"BangDiem_{self._current_exam_code or self._current_session_id}.pdf"
        path_str, _ = QFileDialog.getSaveFileName(self, "Lưu bảng điểm PDF", default_name, "PDF (*.pdf)")
        if not path_str:
            return
        try:
            saved = exam_controller.download_pdf(self._current_session_id, Path(path_str))
            QMessageBox.information(self, "Xuất PDF thành công", f"Đã lưu báo cáo tại:\n{saved}")
        except APIError as exc:
            QMessageBox.warning(self, "Lỗi xuất PDF", exc.message)
