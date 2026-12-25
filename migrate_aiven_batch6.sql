-- Migration Aiven PostgreSQL — Batch 6 (idempotente)
-- 1) Vérification manuelle préalable des éventuels doublons de référence Mobile Money :
--    SELECT UPPER(TRIM(reference)) AS ref, COUNT(*) AS n
--    FROM enrollments
--    WHERE reference IS NOT NULL AND TRIM(reference) <> '' AND status IN ('en_attente', 'valide')
--    GROUP BY UPPER(TRIM(reference)) HAVING COUNT(*) > 1;

BEGIN;

CREATE INDEX IF NOT EXISTS i_courses_status_cat ON courses(status, category_id);
CREATE INDEX IF NOT EXISTS i_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS i_reviews_course ON reviews(course_id);
CREATE INDEX IF NOT EXISTS i_quiz_attempts_user_course ON quiz_attempts(user_id, course_id);

CREATE UNIQUE INDEX IF NOT EXISTS i_enr_ref_unique
  ON enrollments (UPPER(TRIM(reference)))
  WHERE reference IS NOT NULL AND TRIM(reference) <> '' AND status IN ('en_attente', 'valide');

COMMIT;
