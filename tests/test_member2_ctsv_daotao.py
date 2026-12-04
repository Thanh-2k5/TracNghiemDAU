"""Kiểm thử tự động cho phân hệ Thành viên 2: Phòng CTSV (2.1) & Phòng Đào tạo (3.1 - 3.4)."""
from io import BytesIO
import os
from pathlib import Path
import sys
import tempfile

from openpyxl import Workbook, load_workbook
import pytest

# Cấu hình SQLite tạm trước khi import server.main / server.database.db
_TMP_DIR = tempfile.TemporaryDirectory()
_TEST_DB_PATH = Path(_TMP_DIR.name) / "test_member2.sqlite3"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH.as_posix()}"
os.environ["SOCKET_AUTO_START"] = "False"

from fastapi.testclient import TestClient  # noqa: E402

from server.database.db import engine  # noqa: E402
from server.database.init_db import init_database  # noqa: E402
from server.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    init_database()
    with TestClient(app) as c:
        yield c
    engine.dispose()
    try:
        _TMP_DIR.cleanup()
    except OSError:
        pass


def _login(client: TestClient, username: str, password: str) -> str:
    resp = client.post(
        "/api/auth/login",
        json={"username": username, "password": password, "force": True},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_ctsv_org_and_student_crud_and_filter(client: TestClient):
    ctsv_token = _login(client, "ctsv01", "Dau@123456")
    headers = _auth_header(ctsv_token)

    # 1. Quản lý Khóa / Ngành / Lớp
    c_resp = client.post(
        "/api/ctsv/cohorts",
        json={"code": "K25", "name": "Khóa 2025", "start_year": 2025, "end_year": 2029},
        headers=headers,
    )
    assert c_resp.status_code == 201, c_resp.text
    cohort_id = c_resp.json()["id"]

    m_resp = client.post(
        "/api/ctsv/majors",
        json={"code": "AI", "name": "Trí tuệ nhân tạo", "faculty_name": "Khoa CNTT"},
        headers=headers,
    )
    assert m_resp.status_code == 201, m_resp.text
    major_id = m_resp.json()["id"]

    cls_resp = client.post(
        "/api/ctsv/classes",
        json={
            "code": "25AI1",
            "name": "Lớp 25AI1",
            "cohort_id": cohort_id,
            "major_id": major_id,
            "advisor_name": "TS. Nguyễn Văn A",
        },
        headers=headers,
    )
    assert cls_resp.status_code == 201, cls_resp.text
    class_id = cls_resp.json()["id"]

    # 2. Thêm sinh viên mới (2.1.1)
    stu_resp = client.post(
        "/api/ctsv/students",
        json={
            "student_code": "sv251001",
            "full_name": "Nguyễn Minh Trí",
            "email": "sv251001@dau.edu.vn",
            "phone": "0905888999",
            "class_id": class_id,
            "date_of_birth": "2007-02-14",
            "gender": "Nam",
            "study_status": "DANG_HOC",
        },
        headers=headers,
    )
    assert stu_resp.status_code == 201, stu_resp.text
    stu = stu_resp.json()
    assert stu["student_code"] == "sv251001"
    assert stu["class_code"] == "25AI1"
    assert stu["major_code"] == "AI"
    assert stu["must_change_password"] is True

    # 3. Sửa hồ sơ & Cập nhật trạng thái học tập (2.1.1)
    upd = client.patch(
        f"/api/ctsv/students/{stu['id']}/study-status",
        json={"study_status": "BAO_LUU", "note": "Bảo lưu HK2"},
        headers=headers,
    )
    assert upd.status_code == 200
    assert upd.json()["study_status"] == "BAO_LUU"
    assert upd.json()["study_status_label"] == "Bảo lưu"

    # 4. Khóa / Mở khóa tài khoản (2.1.1)
    lock_resp = client.patch(
        f"/api/ctsv/students/{stu['id']}/account-status",
        json={"is_active": False},
        headers=headers,
    )
    assert lock_resp.status_code == 200
    assert lock_resp.json()["is_active"] is False

    unlock_resp = client.patch(
        f"/api/ctsv/students/{stu['id']}/account-status",
        json={"is_active": True},
        headers=headers,
    )
    assert unlock_resp.status_code == 200
    assert unlock_resp.json()["is_active"] is True

    # 5. Tìm kiếm & Lọc (2.1.4)
    search_resp = client.get(
        "/api/ctsv/students",
        params={"keyword": "Minh Trí", "major_id": major_id, "study_status": "BAO_LUU"},
        headers=headers,
    )
    assert search_resp.status_code == 200
    data = search_resp.json()
    assert data["total"] == 1
    assert data["items"][0]["student_code"] == "sv251001"


def test_ctsv_excel_template_and_import(client: TestClient):
    ctsv_token = _login(client, "ctsv01", "Dau@123456")
    headers = _auth_header(ctsv_token)

    tpl = client.get("/api/ctsv/students/excel-template", headers=headers)
    assert tpl.status_code == 200
    assert "spreadsheetml" in tpl.headers["content-type"]

    wb = Workbook()
    ws = wb.active
    ws.append([
        "Mã SV (*)", "Họ và tên (*)", "Ngày sinh", "Giới tính",
        "Email", "Số điện thoại", "Mã khóa", "Mã ngành", "Mã lớp", "Trạng thái học tập",
    ])
    ws.append([
        "sv251002", "Lê Thảo Nhi", "2007-04-12", "Nữ",
        "sv251002@dau.edu.vn", "0905777666", "K25", "AI", "25AI1", "Đang học",
    ])
    ws.append([
        "sv251003", "Trần Quốc Tuấn", "2007-09-01", "Nam",
        "sv251003@dau.edu.vn", "0905777555", "K25", "AI", "25AI1", "Đình chỉ thi",
    ])
    ws.append(["", "Dòng lỗi thiếu mã SV", "", "", "", "", "", "", "", ""])
    buf = BytesIO()
    wb.save(buf)

    imp = client.post(
        "/api/ctsv/students/import-excel",
        files={"file": ("students.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=headers,
    )
    assert imp.status_code == 200, imp.text
    report = imp.json()
    assert report["total_rows"] == 3
    assert report["created_count"] == 2
    assert len(report["errors"]) == 1


def test_daotao_lookup_eligibility_approval_lock_and_export(client: TestClient):
    daotao_token = _login(client, "daotao01", "Dau@123456")
    headers = _auth_header(daotao_token)

    # 3.1.1 Tái sử dụng 2.1.4
    sv_list = client.get(
        "/api/daotao/students",
        params={"keyword": "sv22100"},
        headers=headers,
    )
    assert sv_list.status_code == 200
    assert sv_list.json()["total"] >= 8

    # 3.2.1 Kiểm tra điều kiện dự thi tự động cho IT401
    chk = client.post(
        "/api/daotao/eligibility/check",
        json={"semester": "HK2-2025-2026", "subject_code": "IT401", "min_process_score": 4.0},
        headers=headers,
    )
    assert chk.status_code == 200, chk.text
    summary = chk.json()
    assert summary["eligible_count"] == 4   # sv221001..sv221004
    assert summary["ineligible_count"] == 4 # sv221005 (diem 3.0), sv221006 (bao luu), sv221007 (dinh chi), sv221008 (hoc phi)

    reasons_by_code = {i["student_code"]: (i["is_eligible"], i["ineligible_reasons"] or "") for i in summary["items"]}
    assert reasons_by_code["sv221001"][0] is True
    assert reasons_by_code["sv221005"][0] is False and "Điểm quá trình" in reasons_by_code["sv221005"][1]
    assert reasons_by_code["sv221006"][0] is False and "Bảo lưu" in reasons_by_code["sv221006"][1]
    assert reasons_by_code["sv221007"][0] is False and "Đình chỉ thi" in reasons_by_code["sv221007"][1]
    assert reasons_by_code["sv221008"][0] is False and "học phí" in reasons_by_code["sv221008"][1]

    # 3.3.1 Tạo kỳ thi & Lập danh sách dự thi cho IT302
    periods = client.get("/api/daotao/exam-periods", headers=headers).json()
    assert len(periods) >= 1
    gk_id = periods[0]["id"]

    new_list_resp = client.post(
        "/api/daotao/eligibility-lists",
        json={
            "list_code": "DSDT-GK2026-IT302",
            "title": "Danh sách dự thi Mạng máy tính",
            "exam_period_id": gk_id,
            "subject_code": "IT302",
            "subject_name": "Mạng máy tính",
        },
        headers=headers,
    )
    assert new_list_resp.status_code == 201, new_list_resp.text
    list_id = new_list_resp.json()["id"]

    # Nạp tự động SV đủ điều kiện
    pop = client.post(f"/api/daotao/eligibility-lists/{list_id}/populate-eligible", headers=headers)
    assert pop.status_code == 200, pop.text
    assert pop.json()["added_count"] == 4  # sv221001, 02, 04, 05 (sv221003 chưa ĐK tín chỉ)

    # Xác nhận danh sách
    conf = client.post(f"/api/daotao/eligibility-lists/{list_id}/confirm", headers=headers)
    assert conf.status_code == 200
    assert conf.json()["status"] == "CONFIRMED"

    # Chốt khóa chính thức
    lock = client.post(f"/api/daotao/eligibility-lists/{list_id}/lock", headers=headers)
    assert lock.status_code == 200
    assert lock.json()["status"] == "LOCKED"

    # Thử sửa/xóa sau khi đã chốt khóa -> phải bị chặn 403
    item_id = lock.json()["items"][0]["id"]
    blocked = client.delete(f"/api/daotao/eligibility-lists/{list_id}/items/{item_id}", headers=headers)
    assert blocked.status_code == 403

    # 3.4.1 Tra cứu & Xuất Excel
    q_resp = client.get(
        "/api/daotao/candidates/query",
        params={"subject_code": "IT302", "eligible_only": True},
        headers=headers,
    )
    assert q_resp.status_code == 200
    assert len(q_resp.json()["items"]) == 4

    xl_resp = client.get(
        "/api/daotao/candidates/export/excel",
        params={"subject_code": "IT302", "eligible_only": True},
        headers=headers,
    )
    assert xl_resp.status_code == 200
    wb = load_workbook(BytesIO(xl_resp.content))
    ws = wb.active
    assert ws.title == "DanhSachDuThi"
    assert "Danh sách" in str(ws["A1"].value).title() or "DAU" in str(ws["A1"].value)
    assert ws.max_row >= 8


def test_pyside6_views_instantiate_cleanly(client: TestClient, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from client.api.http_client import api_client
    from client.views.ctsv.dashboard import CTSVDashboardView
    from client.views.daotao.dashboard import DaoTaoDashboardView

    token = _login(client, "daotao01", "Dau@123456")
    api_client.set_token(token)

    def _fake_request(method, endpoint, *, params=None, json_data=None, **_kwargs):
        resp = client.request(
            method,
            endpoint,
            params=params,
            json=json_data,
            headers=_auth_header(token),
        )
        assert 200 <= resp.status_code < 300, resp.text
        return resp.json() if resp.content else {}

    monkeypatch.setattr(api_client, "request", _fake_request)

    app_qt = QApplication.instance() or QApplication(sys.argv)
    assert app_qt is not None

    ctsv_win = CTSVDashboardView()
    daotao_win = DaoTaoDashboardView()
    assert ctsv_win.stack.count() == 3
    assert daotao_win.stack.count() == 5
    assert ctsv_win.student_view.directory.table.rowCount() >= 8
    assert daotao_win.eligibility_check_view.table.rowCount() >= 10
    assert daotao_win.exam_list_view.list_table.rowCount() >= 1
    assert daotao_win.export_view.table.rowCount() >= 4
    ctsv_win.deleteLater()
    daotao_win.deleteLater()
