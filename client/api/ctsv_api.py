"""REST API Client cho phân hệ Phòng CTSV (2.1)."""
from pathlib import Path
from typing import Any, Optional

from client.api.http_client import api_client


class CtsvAPI:
    # -------------------- Khóa / Ngành / Lớp --------------------
    @staticmethod
    def list_cohorts() -> list[dict[str, Any]]:
        return api_client.get("/api/ctsv/cohorts")

    @staticmethod
    def create_cohort(payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.post("/api/ctsv/cohorts", payload)

    @staticmethod
    def update_cohort(cohort_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.put(f"/api/ctsv/cohorts/{cohort_id}", payload)

    @staticmethod
    def delete_cohort(cohort_id: int) -> dict[str, Any]:
        return api_client.delete(f"/api/ctsv/cohorts/{cohort_id}")

    @staticmethod
    def list_majors() -> list[dict[str, Any]]:
        return api_client.get("/api/ctsv/majors")

    @staticmethod
    def create_major(payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.post("/api/ctsv/majors", payload)

    @staticmethod
    def update_major(major_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.put(f"/api/ctsv/majors/{major_id}", payload)

    @staticmethod
    def delete_major(major_id: int) -> dict[str, Any]:
        return api_client.delete(f"/api/ctsv/majors/{major_id}")

    @staticmethod
    def list_classes(
        cohort_id: Optional[int] = None,
        major_id: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {}
        if cohort_id is not None:
            params["cohort_id"] = cohort_id
        if major_id is not None:
            params["major_id"] = major_id
        return api_client.get("/api/ctsv/classes", params=params)

    @staticmethod
    def create_class(payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.post("/api/ctsv/classes", payload)

    @staticmethod
    def update_class(class_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.put(f"/api/ctsv/classes/{class_id}", payload)

    @staticmethod
    def delete_class(class_id: int) -> dict[str, Any]:
        return api_client.delete(f"/api/ctsv/classes/{class_id}")

    # -------------------- Hồ sơ sinh viên --------------------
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
        return api_client.get("/api/ctsv/students", params=params)

    @staticmethod
    def create_student(payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.post("/api/ctsv/students", payload)

    @staticmethod
    def update_student(student_profile_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return api_client.put(f"/api/ctsv/students/{student_profile_id}", payload)

    @staticmethod
    def update_study_status(
        student_profile_id: int,
        study_status: str,
        note: Optional[str] = None,
    ) -> dict[str, Any]:
        return api_client.patch(
            f"/api/ctsv/students/{student_profile_id}/study-status",
            {"study_status": study_status, "note": note},
        )

    @staticmethod
    def set_account_status(student_profile_id: int, is_active: bool) -> dict[str, Any]:
        return api_client.patch(
            f"/api/ctsv/students/{student_profile_id}/account-status",
            {"is_active": is_active},
        )

    @staticmethod
    def download_excel_template(destination: Path) -> Path:
        return api_client.download_file("/api/ctsv/students/excel-template", destination)

    @staticmethod
    def import_students_excel(file_path: Path, update_existing: bool = True) -> dict[str, Any]:
        return api_client.upload_file(
            "/api/ctsv/students/import-excel",
            file_path,
            field_name="file",
            mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            params={"update_existing": update_existing},
        )


ctsv_api = CtsvAPI()
