"""REST API Client cho phân hệ Phòng Đào tạo (3.1 - 3.4)."""
from pathlib import Path
from typing import Any, Optional

from client.api.http_client import api_client


class DaoTaoAPI:
    # -------------------- 3.1 Tái sử dụng tìm kiếm SV --------------------
    @staticmethod
    def list_students(
        keyword: Optional[str] = None,
        cohort_id: Optional[int] = None,
        major_id: Optional[int] = None,
        class_id: Optional[int] = None,
        study_status: Optional[str] = None,
        is_active: Optional[bool] = None,
        page: int = 1,
        page_size: int = 30,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"page": page, "page_size": page_size}
        if keyword:
            params["keyword"] = keyword
        if cohort_id is not None:
            params["cohort_id"] = cohort_id
        if major_id is not None:
            params["major_id"] = major_id
        if class_id is not None:
            params["class_id"] = class_id
        if study_status:
            params["study_status"] = study_status
        if is_active is not None:
            params["is_active"] = is_active
        return api_client.get("/api/daotao/students", params=params)

    # -------------------- 3.2 Kiểm tra điều kiện dự thi --------------------
    @staticmethod
    def get_academic_options() -> dict[str, Any]:
        return api_client.get("/api/daotao/meta/options")

    @staticmethod
    def list_enrollments(
        semester: Optional[str] = None,
        subject_code: Optional[str] = None,
        keyword: Optional[str] = None,
        class_id: Optional[int] = None,
        major_id: Optional[int] = None,
        eligible_only: Optional[bool] = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {}
        if semester:
            params["semester"] = semester
        if subject_code:
            params["subject_code"] = subject_code
        if keyword:
            params["keyword"] = keyword
        if class_id is not None:
            params["class_id"] = class_id
        if major_id is not None:
            params["major_id"] = major_id
        if eligible_only is not None:
            params["eligible_only"] = eligible_only
        return api_client.get("/api/daotao/enrollments", params=params)

    @staticmethod
    def upsert_enrollment(payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.post("/api/daotao/enrollments", payload)

    @staticmethod
    def update_enrollment(enrollment_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.put(f"/api/daotao/enrollments/{enrollment_id}", payload)

    @staticmethod
    def check_eligibility(
        semester: Optional[str] = None,
        subject_code: Optional[str] = None,
        min_process_score: float = 4.0,
        student_ids: Optional[list[int]] = None,
    ) -> dict[str, Any]:
        return api_client.post(
            "/api/daotao/eligibility/check",
            {
                "semester": semester or None,
                "subject_code": subject_code or None,
                "min_process_score": min_process_score,
                "student_ids": student_ids,
            },
        )

    # -------------------- 3.3 Kỳ thi & Danh sách dự thi --------------------
    @staticmethod
    def list_exam_periods() -> list[dict[str, Any]]:
        return api_client.get("/api/daotao/exam-periods")

    @staticmethod
    def create_exam_period(payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.post("/api/daotao/exam-periods", payload)

    @staticmethod
    def update_exam_period(period_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.put(f"/api/daotao/exam-periods/{period_id}", payload)

    @staticmethod
    def list_eligibility_lists(
        exam_period_id: Optional[int] = None,
        subject_code: Optional[str] = None,
        status: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {}
        if exam_period_id is not None:
            params["exam_period_id"] = exam_period_id
        if subject_code:
            params["subject_code"] = subject_code
        if status:
            params["status"] = status
        return api_client.get("/api/daotao/eligibility-lists", params=params)

    @staticmethod
    def get_eligibility_list(list_id: int) -> dict[str, Any]:
        return api_client.get(f"/api/daotao/eligibility-lists/{list_id}")

    @staticmethod
    def create_eligibility_list(payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.post("/api/daotao/eligibility-lists", payload)

    @staticmethod
    def update_eligibility_list(list_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.put(f"/api/daotao/eligibility-lists/{list_id}", payload)

    @staticmethod
    def delete_eligibility_list(list_id: int) -> dict[str, Any]:
        return api_client.delete(f"/api/daotao/eligibility-lists/{list_id}")

    @staticmethod
    def populate_eligible(list_id: int, min_process_score: float = 4.0) -> dict[str, Any]:
        return api_client.request(
            "POST",
            f"/api/daotao/eligibility-lists/{list_id}/populate-eligible",
            params={"min_process_score": min_process_score},
        )

    @staticmethod
    def add_students_to_list(
        list_id: int,
        student_ids: list[int],
        exam_session_id: Optional[int] = None,
        note: Optional[str] = None,
    ) -> dict[str, Any]:
        return api_client.post(
            f"/api/daotao/eligibility-lists/{list_id}/items",
            {"student_ids": student_ids, "exam_session_id": exam_session_id, "note": note},
        )

    @staticmethod
    def update_item(list_id: int, item_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.put(f"/api/daotao/eligibility-lists/{list_id}/items/{item_id}", payload)

    @staticmethod
    def remove_item(list_id: int, item_id: int) -> dict[str, Any]:
        return api_client.delete(f"/api/daotao/eligibility-lists/{list_id}/items/{item_id}")

    @staticmethod
    def confirm_list(list_id: int) -> dict[str, Any]:
        return api_client.post(f"/api/daotao/eligibility-lists/{list_id}/confirm", {})

    @staticmethod
    def lock_list(list_id: int) -> dict[str, Any]:
        return api_client.post(f"/api/daotao/eligibility-lists/{list_id}/lock", {})

    # -------------------- 3.4 Tra cứu & Xuất Excel --------------------
    @staticmethod
    def query_candidates(
        exam_period_id: Optional[int] = None,
        subject_code: Optional[str] = None,
        list_id: Optional[int] = None,
        list_status: Optional[str] = None,
        eligible_only: bool = True,
        keyword: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"eligible_only": eligible_only}
        if exam_period_id is not None:
            params["exam_period_id"] = exam_period_id
        if subject_code:
            params["subject_code"] = subject_code
        if list_id is not None:
            params["list_id"] = list_id
        if list_status:
            params["list_status"] = list_status
        if keyword:
            params["keyword"] = keyword
        return api_client.get("/api/daotao/candidates/query", params=params).get("items", [])

    @staticmethod
    def export_candidates_excel(
        destination: Path,
        exam_period_id: Optional[int] = None,
        subject_code: Optional[str] = None,
        list_id: Optional[int] = None,
        list_status: Optional[str] = None,
        eligible_only: bool = True,
        keyword: Optional[str] = None,
    ) -> Path:
        params: dict[str, Any] = {"eligible_only": eligible_only}
        if exam_period_id is not None:
            params["exam_period_id"] = exam_period_id
        if subject_code:
            params["subject_code"] = subject_code
        if list_id is not None:
            params["list_id"] = list_id
        if list_status:
            params["list_status"] = list_status
        if keyword:
            params["keyword"] = keyword
        return api_client.download_file("/api/daotao/candidates/export/excel", destination, params=params)


daotao_api = DaoTaoAPI()
