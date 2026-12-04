"""Controller phía Client cho phân hệ Phòng CTSV (2.1)."""
from pathlib import Path
from typing import Any, Optional

from client.api.ctsv_api import ctsv_api


class CtsvController:
    # -------------------- Khóa / Ngành / Lớp --------------------
    def list_cohorts(self) -> list[dict[str, Any]]:
        return ctsv_api.list_cohorts()

    def create_cohort(
        self, code: str, name: str, start_year: int, end_year: int, is_active: bool = True
    ) -> dict[str, Any]:
        return ctsv_api.create_cohort(
            {
                "code": code.strip(),
                "name": name.strip(),
                "start_year": int(start_year),
                "end_year": int(end_year),
                "is_active": is_active,
            }
        )

    def update_cohort(
        self, cohort_id: int, name: str, start_year: int, end_year: int, is_active: bool
    ) -> dict[str, Any]:
        return ctsv_api.update_cohort(
            cohort_id,
            {
                "name": name.strip(),
                "start_year": int(start_year),
                "end_year": int(end_year),
                "is_active": is_active,
            },
        )

    def delete_cohort(self, cohort_id: int) -> None:
        ctsv_api.delete_cohort(cohort_id)

    def list_majors(self) -> list[dict[str, Any]]:
        return ctsv_api.list_majors()

    def create_major(
        self, code: str, name: str, faculty_name: str = "", is_active: bool = True
    ) -> dict[str, Any]:
        return ctsv_api.create_major(
            {
                "code": code.strip(),
                "name": name.strip(),
                "faculty_name": faculty_name.strip() or None,
                "is_active": is_active,
            }
        )

    def update_major(
        self, major_id: int, name: str, faculty_name: str, is_active: bool
    ) -> dict[str, Any]:
        return ctsv_api.update_major(
            major_id,
            {
                "name": name.strip(),
                "faculty_name": faculty_name.strip() or None,
                "is_active": is_active,
            },
        )

    def delete_major(self, major_id: int) -> None:
        ctsv_api.delete_major(major_id)

    def list_classes(
        self, cohort_id: Optional[int] = None, major_id: Optional[int] = None
    ) -> list[dict[str, Any]]:
        return ctsv_api.list_classes(cohort_id=cohort_id, major_id=major_id)

    def create_class(
        self,
        code: str,
        name: str,
        cohort_id: int,
        major_id: int,
        advisor_name: str = "",
        is_active: bool = True,
    ) -> dict[str, Any]:
        return ctsv_api.create_class(
            {
                "code": code.strip(),
                "name": name.strip(),
                "cohort_id": cohort_id,
                "major_id": major_id,
                "advisor_name": advisor_name.strip() or None,
                "is_active": is_active,
            }
        )

    def update_class(
        self,
        class_id: int,
        name: str,
        cohort_id: int,
        major_id: int,
        advisor_name: str,
        is_active: bool,
    ) -> dict[str, Any]:
        return ctsv_api.update_class(
            class_id,
            {
                "name": name.strip(),
                "cohort_id": cohort_id,
                "major_id": major_id,
                "advisor_name": advisor_name.strip() or None,
                "is_active": is_active,
            },
        )

    def delete_class(self, class_id: int) -> None:
        ctsv_api.delete_class(class_id)

    # -------------------- Hồ sơ sinh viên --------------------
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
        resp = ctsv_api.list_students(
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

    def create_student(self, payload: dict[str, Any]) -> dict[str, Any]:
        return ctsv_api.create_student(payload)

    def update_student(self, student_profile_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return ctsv_api.update_student(student_profile_id, payload)

    def update_study_status(
        self, student_profile_id: int, study_status: str, note: Optional[str] = None
    ) -> dict[str, Any]:
        return ctsv_api.update_study_status(student_profile_id, study_status, note)

    def set_account_status(self, student_profile_id: int, is_active: bool) -> dict[str, Any]:
        return ctsv_api.set_account_status(student_profile_id, is_active)

    def download_excel_template(self, destination: Path) -> Path:
        return ctsv_api.download_excel_template(destination)

    def import_students_excel(self, file_path: Path, update_existing: bool = True) -> dict[str, Any]:
        return ctsv_api.import_students_excel(file_path, update_existing=update_existing)


ctsv_controller = CtsvController()
