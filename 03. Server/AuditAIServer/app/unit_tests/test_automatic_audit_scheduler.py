import asyncio
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.services import automatic_audit_scheduler as scheduler_module
from app.services.audit_service import AuditService


class FakeDb:
    def __init__(self):
        self.closed = False
        self.rollbacks = 0

    def close(self):
        self.closed = True

    def rollback(self):
        self.rollbacks += 1


class FakeAutomaticAuditService:
    def __init__(self):
        self.schedule = SimpleNamespace(
            id=7,
            station_id=1,
            audit_type_id=2,
            scheduled_hour=13,
        )
        self.records = {
            date(2026, 7, 10): SimpleNamespace(status_id="ERROR"),
            date(2026, 7, 11): SimpleNamespace(status_id="NORMAL"),
            date(2026, 7, 12): SimpleNamespace(status_id="NO_VIDEO"),
        }
        self.calls = []

    def get_auto_audit_schedules(self, db):
        return [self.schedule]

    def get_last_terminal_auto_date(self, db, schedule, eligible_end):
        return date(2026, 7, 12)

    def get_first_retryable_auto_date(self, db, schedule, eligible_end):
        return date(2026, 7, 10)

    def find_existing_slot(self, db, station_id, audit_type_id, inspection_date, schedule_id):
        return self.records.get(inspection_date)

    def run_full_audit(
        self,
        db,
        station_id,
        audit_type_id,
        inspection_date,
        schedule,
        execution_mode="automatic",
    ):
        assert execution_mode == "automatic"
        parsed_date = date.fromisoformat(inspection_date)
        self.calls.append(parsed_date)
        status = "NORMAL"
        self.records[parsed_date] = SimpleNamespace(status_id=status)
        return {"status": status, "inspection_id": len(self.calls)}, 200


def test_midweek_batches_close_on_tuesday_and_thursday():
    assert scheduler_module.get_latest_eligible_midweek_batch(date(2026, 7, 14)) == (
        date(2026, 7, 9),
        date(2026, 7, 12),
        date(2026, 7, 14),
    )
    assert scheduler_module.get_latest_eligible_midweek_batch(date(2026, 7, 16)) == (
        date(2026, 7, 13),
        date(2026, 7, 15),
        date(2026, 7, 16),
    )
    assert scheduler_module.get_latest_eligible_midweek_batch(date(2026, 7, 13)) == (
        date(2026, 7, 6),
        date(2026, 7, 8),
        date(2026, 7, 9),
    )


def test_scheduler_checks_pending_dates_immediately_when_started():
    scheduler = scheduler_module.AutomaticAuditScheduler()
    calls = []

    async def execute_once():
        calls.append("startup")
        scheduler._stop_event.set()

    async def run_test():
        scheduler._stop_event = asyncio.Event()
        scheduler._execute_due_audits = execute_once
        await scheduler._run_loop()

    asyncio.run(run_test())
    assert calls == ["startup"]


def test_scheduler_skips_completed_dates_retries_error_and_accepts_no_video(monkeypatch):
    fake_db = FakeDb()
    fake_service = FakeAutomaticAuditService()
    monkeypatch.setattr(scheduler_module, "SessionLocal", lambda: fake_db)
    monkeypatch.setattr(scheduler_module, "audit_service", fake_service)

    scheduler = scheduler_module.AutomaticAuditScheduler()
    result = scheduler.run_due_audits(today=date(2026, 7, 14))

    assert fake_service.calls == [date(2026, 7, 10)]
    assert result == {"status": "COMPLETED", "processed_dates": ["2026-07-10"]}
    assert scheduler.get_status()["events"][0]["inspection_date"] == "2026-07-10"
    assert len(scheduler.get_status({(1, 2)})["events"]) == 1
    assert scheduler.get_status({(99, 99)})["events"] == []
    assert fake_db.closed is True


def test_automatic_retries_error_but_keeps_no_video_terminal():
    with patch("app.services.audit_service.FoodColorAnalyzer"):
        with patch.dict("os.environ", {"APP_TIMEZONE": "UTC"}):
            service = AuditService()

    schedule = SimpleNamespace(id=7, scheduled_hour=13)
    error_inspection = SimpleNamespace(id=1, status_id="ERROR")
    no_video_inspection = SimpleNamespace(id=2, status_id="NO_VIDEO")
    db = MagicMock()

    service._is_future_slot = MagicMock(return_value=False)
    service.find_existing_slot = MagicMock(return_value=error_inspection)
    assert service.validate_slot_can_run(db, 1, 2, date(2026, 7, 12), schedule) == (None, None)

    service.find_existing_slot.return_value = no_video_inspection
    blocked, status_code = service.validate_slot_can_run(db, 1, 2, date(2026, 7, 12), schedule)
    assert status_code == 409
    assert blocked["status"] == "SKIPPED"


def test_manual_hour_retry_accepts_error_and_no_video_only():
    with patch("app.services.audit_service.FoodColorAnalyzer"):
        with patch.dict("os.environ", {"APP_TIMEZONE": "UTC"}):
            service = AuditService()

    schedule = SimpleNamespace(id=7, scheduled_hour=13)
    db = MagicMock()
    service._is_future_slot = MagicMock(return_value=False)

    for retryable_status in ("ERROR", "NO_VIDEO"):
        service.find_existing_slot = MagicMock(
            return_value=SimpleNamespace(id=1, status_id=retryable_status)
        )
        assert service.validate_slot_can_run(
            db,
            1,
            2,
            date(2026, 7, 12),
            schedule,
            execution_mode="manual_retry",
        ) == (None, None)

    for blocked_inspection in (None, SimpleNamespace(id=2, status_id="NORMAL")):
        service.find_existing_slot = MagicMock(return_value=blocked_inspection)
        blocked, status_code = service.validate_slot_can_run(
            db,
            1,
            2,
            date(2026, 7, 12),
            schedule,
            execution_mode="manual_retry",
        )
        assert status_code == 409
        assert blocked["code"] == "A011"


def test_manual_full_day_is_blocked_when_the_date_has_any_sample():
    with patch("app.services.audit_service.FoodColorAnalyzer"):
        with patch.dict("os.environ", {"APP_TIMEZONE": "UTC"}):
            service = AuditService()

    existing = SimpleNamespace(
        id=9,
        status_id="NO_VIDEO",
        schedule=SimpleNamespace(scheduled_hour=12),
    )
    service.get_existing_slots = MagicMock(return_value=[existing])
    result, status_code = asyncio.run(service.run_daily_audit(MagicMock(), 1, 2, "2026-07-12"))

    assert status_code == 409
    assert result["code"] == "A010"
    assert result["retryable_hours"] == [
        {"hour": 12, "status": "NO_VIDEO", "inspection_id": 9}
    ]


def test_persist_reuses_error_record_instead_of_creating_a_duplicate():
    with patch("app.services.audit_service.FoodColorAnalyzer"):
        with patch.dict("os.environ", {"APP_TIMEZONE": "UTC"}):
            service = AuditService()

    existing = SimpleNamespace(
        id=42,
        status_id="ERROR",
        model_version="old",
        video_minute=0.0,
        screenshot_url="old",
        details=[],
    )
    service.find_existing_slot = MagicMock(return_value=existing)
    db = MagicMock()

    result = service._persist_inspection(
        db,
        station_id=1,
        audit_type_id=2,
        date_obj=date(2026, 7, 12),
        schedule_id=7,
        status="NORMAL",
        model="new-model",
        second=15.0,
        url="video#t=15",
    )

    assert result == {"status": "NORMAL", "inspection_id": 42}
    assert existing.status_id == "NORMAL"
    assert existing.model_version == "new-model"
    assert existing.video_minute == 15.0
    assert existing.screenshot_url == "video#t=15"
    db.commit.assert_called_once()


def test_persist_can_reuse_no_video_for_manual_retry():
    with patch("app.services.audit_service.FoodColorAnalyzer"):
        with patch.dict("os.environ", {"APP_TIMEZONE": "UTC"}):
            service = AuditService()

    existing = SimpleNamespace(
        id=43,
        status_id="NO_VIDEO",
        model_version="old",
        video_minute=0.0,
        screenshot_url="N/A",
        details=[],
    )
    service.find_existing_slot = MagicMock(return_value=existing)
    db = MagicMock()

    result = service._persist_inspection(
        db,
        station_id=1,
        audit_type_id=2,
        date_obj=date(2026, 7, 12),
        schedule_id=7,
        status="NORMAL",
        model="new-model",
        retry_statuses={"ERROR", "NO_VIDEO"},
    )

    assert result == {"status": "NORMAL", "inspection_id": 43}
    assert existing.status_id == "NORMAL"
    db.commit.assert_called_once()
