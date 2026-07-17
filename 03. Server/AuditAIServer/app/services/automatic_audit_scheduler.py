import asyncio
import os
from collections import defaultdict, deque
from datetime import date, datetime, timedelta
from threading import Lock
from uuid import uuid4

import pytz

from app.db.session import SessionLocal
from app.services.audit_service import audit_service


# HORA DEL PROCESAMIENTO AUTOMATICO: cambia 13 por una hora entre 0 y 23.
# Si defines AUTO_AUDIT_HOUR en el archivo .env, ese valor tiene prioridad.
DEFAULT_AUTO_AUDIT_HOUR = 13
DEFAULT_AUTO_AUDIT_MINUTE = 0


def _env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        print(f"AUTO AUDIT: invalid {name}, using {default}.")
        return default
    if value < minimum or value > maximum:
        print(f"AUTO AUDIT: {name} out of range, using {default}.")
        return default
    return value


def get_latest_eligible_midweek_batch(today: date):
    """Return the latest closed business batch available on or before today."""
    last_tuesday = today - timedelta(days=(today.weekday() - 1) % 7)
    last_thursday = today - timedelta(days=(today.weekday() - 3) % 7)

    candidates = [
        (
            last_tuesday,
            last_tuesday - timedelta(days=5),  # Thursday
            last_tuesday - timedelta(days=2),  # Sunday
        ),
        (
            last_thursday,
            last_thursday - timedelta(days=3),  # Monday
            last_thursday - timedelta(days=1),  # Wednesday
        ),
    ]
    available_on, batch_start, batch_end = max(candidates, key=lambda item: item[0])
    return batch_start, batch_end, available_on


class AutomaticAuditScheduler:
    def __init__(self):
        self.enabled = os.getenv("AUTO_AUDIT_ENABLED", "true").lower() in {"1", "true", "yes", "on"}
        self.hour = _env_int("AUTO_AUDIT_HOUR", DEFAULT_AUTO_AUDIT_HOUR, 0, 23)
        self.minute = _env_int("AUTO_AUDIT_MINUTE", DEFAULT_AUTO_AUDIT_MINUTE, 0, 59)
        self.tz_name = os.getenv("APP_TIMEZONE", "UTC")
        self.tz = pytz.timezone(self.tz_name)
        self._task = None
        self._stop_event = None
        self._run_lock = Lock()
        self._status_lock = Lock()
        self._events = deque(maxlen=100)
        self._running = False
        self._current_date = None
        self._last_check_at = None

    def start(self):
        if not self.enabled:
            print("AUTO AUDIT: scheduler disabled.")
            return
        if self._task and not self._task.done():
            return

        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(self._run_loop())
        print(f"AUTO AUDIT: scheduler active at {self.hour:02d}:{self.minute:02d} {self.tz_name}.")

    async def stop(self):
        if self._stop_event:
            self._stop_event.set()
        if self._task:
            await self._task

    def _next_run_at(self):
        now = datetime.now(self.tz)
        next_run = now.replace(hour=self.hour, minute=self.minute, second=0, microsecond=0)
        if next_run <= now:
            next_run += timedelta(days=1)
        return next_run

    async def _run_loop(self):
        # Recover eligible dates immediately whenever the backend is opened.
        await self._execute_due_audits()

        while self._stop_event and not self._stop_event.is_set():
            next_run = self._next_run_at()
            sleep_seconds = max(0, (next_run - datetime.now(self.tz)).total_seconds())
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=sleep_seconds)
                continue
            except asyncio.TimeoutError:
                await self._execute_due_audits()

    async def _execute_due_audits(self):
        try:
            await asyncio.to_thread(self.run_due_audits)
        except Exception as exc:
            # An unexpected failure must not disable the following daily runs.
            print(f"AUTO AUDIT ERROR: automatic processing failed: {exc}")

    def _set_processing_state(self, running: bool, current_date=None):
        with self._status_lock:
            self._running = running
            self._current_date = current_date.isoformat() if hasattr(current_date, "isoformat") else None
            if not running:
                self._last_check_at = datetime.now(self.tz).isoformat()

    def _publish_completed_date(self, inspection_date: date, schedules):
        event = {
            "id": str(uuid4()),
            "inspection_date": inspection_date.isoformat(),
            "created_at": datetime.now(self.tz).isoformat(),
            "targets": [
                {
                    "station_id": schedule.station_id,
                    "audit_type_id": schedule.audit_type_id,
                    "scheduled_hour": schedule.scheduled_hour,
                }
                for schedule in schedules
            ],
        }
        with self._status_lock:
            self._events.append(event)

    def get_status(self, allowed_pairs=None):
        with self._status_lock:
            events = list(self._events)
            if allowed_pairs is not None:
                filtered_events = []
                for event in events:
                    allowed_targets = [
                        target
                        for target in event["targets"]
                        if (target["station_id"], target["audit_type_id"]) in allowed_pairs
                    ]
                    if allowed_targets:
                        filtered_events.append({**event, "targets": allowed_targets})
                events = filtered_events
            return {
                "enabled": self.enabled,
                "running": self._running,
                "current_date": self._current_date,
                "last_check_at": self._last_check_at,
                "events": events,
            }

    def run_due_audits(self, today: date = None):
        if not self._run_lock.acquire(blocking=False):
            print("AUTO AUDIT: processing is already running; duplicate invocation skipped.")
            return {"status": "ALREADY_RUNNING", "processed_dates": []}

        today = today or datetime.now(self.tz).date()
        batch_start, eligible_end, available_on = get_latest_eligible_midweek_batch(today)
        processed_dates = []
        db = None
        self._set_processing_state(True)
        try:
            db = SessionLocal()
            schedules = audit_service.get_auto_audit_schedules(db)
            if not schedules:
                print("AUTO AUDIT: no active configured sample schedules.")
                return {"status": "NO_ASSIGNMENTS", "processed_dates": []}

            print(
                "AUTO AUDIT: checking pending midweek dates "
                f"through {eligible_end.isoformat()} (batch available {available_on.isoformat()}) "
                f"for {len(schedules)} configured sample hours."
            )

            pending_by_date = defaultdict(list)
            for schedule in schedules:
                last_terminal_date = audit_service.get_last_terminal_auto_date(
                    db, schedule, eligible_end
                )
                first_retryable_date = audit_service.get_first_retryable_auto_date(
                    db, schedule, eligible_end
                )
                pending_date = (
                    last_terminal_date + timedelta(days=1)
                    if last_terminal_date
                    else batch_start
                )
                if first_retryable_date and first_retryable_date < pending_date:
                    pending_date = first_retryable_date

                while pending_date <= eligible_end:
                    existing = audit_service.find_existing_slot(
                        db,
                        schedule.station_id,
                        schedule.audit_type_id,
                        pending_date,
                        schedule.id,
                    )
                    if existing is None or existing.status_id == "ERROR":
                        pending_by_date[pending_date].append(schedule)
                    pending_date += timedelta(days=1)

            if not pending_by_date:
                print("AUTO AUDIT: there are no eligible pending dates.")
                return {"status": "UP_TO_DATE", "processed_dates": []}

            for inspection_date in sorted(pending_by_date):
                self._set_processing_state(True, inspection_date)
                date_schedules = pending_by_date[inspection_date]

                for schedule in date_schedules:
                    try:
                        audit_service.run_full_audit(
                            db,
                            schedule.station_id,
                            schedule.audit_type_id,
                            inspection_date.isoformat(),
                            schedule,
                            execution_mode="automatic",
                        )
                    except Exception as exc:
                        db.rollback()
                        print(
                            "AUTO AUDIT ERROR: "
                            f"station={schedule.station_id} audit_type={schedule.audit_type_id} "
                            f"date={inspection_date.isoformat()} hour={schedule.scheduled_hour} error={exc}"
                        )

                date_is_complete = all(
                    (
                        existing := audit_service.find_existing_slot(
                            db,
                            schedule.station_id,
                            schedule.audit_type_id,
                            inspection_date,
                            schedule.id,
                        )
                    ) is not None
                    and existing.status_id != "ERROR"
                    for schedule in date_schedules
                )
                if date_is_complete:
                    self._publish_completed_date(inspection_date, date_schedules)
                    processed_dates.append(inspection_date.isoformat())

            return {"status": "COMPLETED", "processed_dates": processed_dates}
        finally:
            if db is not None:
                db.close()
            self._set_processing_state(False)
            self._run_lock.release()


automatic_audit_scheduler = AutomaticAuditScheduler()
