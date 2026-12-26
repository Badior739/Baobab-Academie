-- Migration Aiven PostgreSQL — Batch 11 : Analytics visiteurs + Motif refus paiement
BEGIN;

CREATE TABLE IF NOT EXISTS page_views (
  id BIGSERIAL PRIMARY KEY,
  day TEXT NOT NULL,
  path TEXT NOT NULL,
  course_id BIGINT REFERENCES courses(id) ON DELETE SET NULL,
  visitor_hash TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS i_pv_day_path ON page_views(day, path);
CREATE INDEX IF NOT EXISTS i_pv_course_day ON page_views(course_id, day);

ALTER TABLE enrollments ADD COLUMN IF NOT EXISTS reject_reason TEXT DEFAULT '';

COMMIT;
