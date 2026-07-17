-- Run with autocommit enabled because CREATE INDEX CONCURRENTLY cannot run
-- inside a transaction block.

ALTER TABLE public.audit_schedule
  ADD COLUMN IF NOT EXISTS is_active boolean NOT NULL DEFAULT true;

-- Schedule 13 was created by the previous scheduler implementation for the
-- trigger time. It is not one of the configured sample hours (10-20 every 2h).
-- Keep its historical inspections linked, but exclude it from future runs.
UPDATE public.audit_schedule
SET is_active = false
WHERE station_id = 1
  AND audit_type_id = 1
  AND scheduled_hour = 13;

CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_assignment_auditor_status_config
  ON public.station_audit_assignment (auditor_id, status, station_id, audit_type_id);

CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_audit_schedule_active_config
  ON public.audit_schedule (is_active, station_id, audit_type_id, scheduled_hour);

CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_inspection_date_id
  ON public.inspection (inspection_date, id);

CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_inspection_status_date
  ON public.inspection (status_id, inspection_date);

CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_inspection_correction_date
  ON public.inspection (correction_status, inspection_date);

CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_inspection_details_inspection_status
  ON public.inspection_details (inspection_id, ai_status);
