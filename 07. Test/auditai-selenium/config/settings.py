from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")


def _bool_env(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "si", "s"}


def _int_env(name: str, default: int) -> int:
    value = os.getenv(name)
    return int(value) if value else default


@dataclass(frozen=True)
class Settings:
    base_url: str = os.getenv("BASE_URL", "http://localhost:5173").rstrip("/")
    browser: str = os.getenv("BROWSER", "chrome").lower()
    headless: bool = _bool_env("HEADLESS", False)
    wait_seconds: int = _int_env("WAIT_SECONDS", 15)
    video_tolerance_seconds: int = _int_env("VIDEO_TOLERANCE_SECONDS", 2)
    manual_audit_timeout_seconds: int = _int_env("MANUAL_AUDIT_TIMEOUT_SECONDS", 180)

    admin_email: str = os.getenv("ADMIN_EMAIL", "")
    admin_password: str = os.getenv("ADMIN_PASSWORD", "")
    auditor_email: str = os.getenv("AUDITOR_EMAIL", "")
    auditor_password: str = os.getenv("AUDITOR_PASSWORD", "")
    no_role_email: str = os.getenv("NO_ROLE_EMAIL", "")
    no_role_password: str = os.getenv("NO_ROLE_PASSWORD", "")
    invalid_email: str = os.getenv("INVALID_EMAIL", "test@test.com")
    invalid_password: str = os.getenv("INVALID_PASSWORD", "12345")

    test_location: str = os.getenv("TEST_LOCATION", "New Hope JM TD")
    test_date: str = os.getenv("TEST_DATE", "")
    test_week_start: str = os.getenv("TEST_WEEK_START", "")
    test_week_end: str = os.getenv("TEST_WEEK_END", "")
    test_audit_type: str = os.getenv("TEST_AUDIT_TYPE", "")
    test_manual_date: str = os.getenv("TEST_MANUAL_DATE", "")
    test_manual_hour: str = os.getenv("TEST_MANUAL_HOUR", "")

    expected_daily_reports: int = _int_env("TEST_EXPECTED_DAILY_REPORTS", 6)
    normal_inspection_id: str = os.getenv("TEST_NORMAL_INSPECTION_ID", "")
    incident_inspection_id: str = os.getenv("TEST_INCIDENT_INSPECTION_ID", "")
    incident_fail_ingredient: str = os.getenv("TEST_INCIDENT_FAIL_INGREDIENT", "")
    no_video_inspection_id: str = os.getenv("TEST_NO_VIDEO_INSPECTION_ID", "")
    review_inspection_id: str = os.getenv("TEST_REVIEW_INSPECTION_ID", "")
    correction_inspection_id: str = os.getenv("TEST_CORRECTION_INSPECTION_ID", "")
    video_inspection_id: str = os.getenv("TEST_VIDEO_INSPECTION_ID", "")
    video_expected_second: str = os.getenv("TEST_VIDEO_EXPECTED_SECOND", "")
    export_expected_min_rows: int = _int_env("TEST_EXPORT_EXPECTED_MIN_ROWS", 1)

    reports_dir: Path = ROOT_DIR / "reports"
    screenshots_dir: Path = ROOT_DIR / "reports" / "screenshots"
    downloads_dir: Path = ROOT_DIR / "downloads"

    def missing(self, *names: str) -> list[str]:
        return [name for name in names if not getattr(self, name)]


settings = Settings()
