"""Controller phía Client cho phân hệ Phòng Đào tạo (3.1 - 3.4)."""
from pathlib import Path
from typing import Any, Optional

from client.api.daotao_api import daotao_api


class DaoTaoController:
    # -------------------- 3.1 Tìm kiếm SV (tái sử dụng 2.1.4) --------------------
    def list_students(
        self,
        keyword: str = "",
        cohort_id: Optional[int] = None,
        major_id: Optional[int] = None,
        class_id: Optional[int] = None,
        study_status: Optional[str] = None,
        is_active: Optional[bool] = None,
        page: int = 1,
        page_size: int = 30,
    ) -> tuple[list[dict[str, Any]], int]:
        resp = daotao_api.list_students(
            keyword=keyword.strip() or None,
            cohort_id=cohort_id,
            major_id=major_id,
            class_id=class_id,
            study_status=study_status or None,
            is_active=is_active,
            page=page,
            page_size=page_size,
        )
        items = resp.get("items", [])
        return items, int(resp.get("total", len(items)))

    # -------------------- 3.2 Kiểm tra điều kiện dự thi --------------------
    def get_academic_options(self) -> dict[str, Any]:
        return daotao_api.get_academic_options()

    def list_enrollments(
        self,
        semester: Optional[str] = None,
        subject_code: Optional[str] = None,
        keyword: str = "",
        class_id: Optional[int] = None,
        major_id: Optional[int] = None,
        eligible_only: Optional[bool] = None,
    ) -> list[dict[str, Any]]:
        return daotao_api.list_enrollments(
            semester=semester or None,
            subject_code=subject_code or None,
            keyword=keyword.strip() or None,
            class_id=class_id,
            major_id=major_id,
            eligible_only=eligible_only,
        )

    def upsert_enrollment(self, payload: dict[str, Any]) -> dict[str, Any]:
        return daotao_api.upsert_enrollment(payload)

    def update_enrollment(
        self,
        enrollment_id: int,
        is_registered: bool,
        process_score: Optional[float],
        tuition_paid: bool,
    ) -> dict[str, Any]:
        return daotao_api.update_enrollment(
            enrollment_id,
            {
                "is_registered": is_registered,
                "process_score": process_score,
                "tuition_paid": tuition_paid,
            },
        )

    def check_eligibility(
        self,
        semester: Optional[str] = None,
        subject_code: Optional[str] = None,
        min_process_score: float = 4.0,
        student_ids: Optional[list[int]] = None,
    ) -> dict[str, Any]:
        return daotao_api.check_eligibility(semester, subject_code, min_process_score, student_ids)

    # -------------------- 3.3 Kỳ thi & Danh sách dự thi --------------------
    def list_exam_periods(self) -> list[dict[str, Any]]:
        return daotao_api.list_exam_periods()

    def create_exam_period(self, payload: dict[str, Any]) -> dict[str, Any]:
        return daotao_api.create_exam_period(payload)

    def update_exam_period(self, period_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return daotao_api.update_exam_period(period_id, payload)

    def list_eligibility_lists(
        self,
        exam_period_id: Optional[int] = None,
        subject_code: Optional[str] = None,
        status: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        return daotao_api.list_eligibility_lists(exam_period_id, subject_code, status)

    def get_eligibility_list(self, list_id: int) -> dict[str, Any]:
        return daotao_api.get_eligibility_list(list_id)

    def create_eligibility_list(self, payload: dict[str, Any]) -> dict[str, Any]:
        return daotao_api.create_eligibility_list(payload)

    def update_eligibility_list(self, list_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return daotao_api.update_eligibility_list(list_id, payload)

    def delete_eligibility_list(self, list_id: int) -> None:
        daotao_api.delete_eligibility_list(list_id)

    def populate_eligible(self, list_id: int, min_process_score: float = 4.0) -> dict[str, Any]:
        return daotao_api.populate_eligible(list_id, min_process_score)

    def add_students_to_list(
        self,
        list_id: int,
        student_ids: list[int],
        exam_session_id: Optional[int] = None,
        note: Optional[str] = None,
    ) -> dict[str, Any]:
        return daotao_api.add_students_to_list(list_id, student_ids, exam_session_id, note)

    def update_item(
        self,
        list_id: int,
        item_id: int,
        eligibility_status: str,
        exam_session_id: Optional[int],
        note: Optional[str],
    ) -> dict[str, Any]:
        return daotao_api.update_item(
            list_id,
            item_id,
            {
                "eligibility_status": eligibility_status,
                "exam_session_id": exam_session_id,
                "note": note,
            },
        )

    def remove_item(self, list_id: int, item_id: int) -> dict[str, Any]:
        return daotao_api.remove_item(list_id, item_id)

    def confirm_list(self, list_id: int) -> dict[str, Any]:
        return daotao_api.confirm_list(list_id)

    def lock_list(self, list_id: int) -> dict[str, Any]:
        return daotao_api.lock_list(list_id)

    # -------------------- 3.4 Tra cứu & Xuất Excel --------------------
    def query_candidates(
        self,
        exam_period_id: Optional[int] = None,
        subject_code: Optional[str] = None,
        list_id: Optional[int] = None,
        list_status: Optional[str] = None,
        eligible_only: bool = True,
        keyword: str = "",
    ) -> list[dict[str, Any]]:
        return daotao_api.query_candidates(
            exam_period_id=exam_period_id,
            subject_code=subject_code or None,
            list_id=list_id,
            list_status=list_status or None,
            eligible_only=eligible_only,
            keyword=keyword.strip() or None,
        )

    def export_candidates_excel(
        self,
        destination: Path,
        exam_period_id: Optional[int] = None,
        subject_code: Optional[str] = None,
        list_id: Optional[int] = None,
        list_status: Optional[str] = None,
        eligible_only: bool = True,
        keyword: str = "",
    ) -> Path:
        return daotao_api.export_candidates_excel(
            destination=destination,
            exam_period_id=exam_period_id,
            subject_code=subject_code or None,
            list_id=list_id,
            list_status=list_status or None,
            eligible_only=eligible_only,
            keyword=keyword.strip() or None,
        )


daotao_controller = DaoTaoController()
