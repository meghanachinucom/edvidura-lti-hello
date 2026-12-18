-- Phase 4: roster / analytics query indexes (school list + quiz rollups).
-- Join filters on class_id were only covered by tenant-wide indexes.

CREATE INDEX IF NOT EXISTS class_teachers_class_idx
    ON class_teachers (class_id);

CREATE INDEX IF NOT EXISTS class_enrollments_class_idx
    ON class_enrollments (class_id);

CREATE INDEX IF NOT EXISTS class_enrollments_student_idx
    ON class_enrollments (student_id);

-- Analytics tenant_dashboard GROUP BY subject / learner rollups.
CREATE INDEX IF NOT EXISTS quiz_attempts_tenant_subject_idx
    ON quiz_attempts (tenant_id, subject);
