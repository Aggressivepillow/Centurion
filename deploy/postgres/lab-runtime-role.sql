-- Run only as the lab database/schema owner AFTER Queue.initialize().
-- The deployment administrator separately creates a non-superuser LOGIN and grants
-- membership in guardian_lab_runtime. Never give the runtime a migration-owner login.
BEGIN;
DO $$
BEGIN
  IF current_database() <> 'pg_guardian_lab' THEN
    RAISE EXCEPTION 'Dedicated lab database required';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='guardian_lab_runtime') THEN
    CREATE ROLE guardian_lab_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
  END IF;
END $$;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON SCHEMA guardian_lab FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA guardian_lab FROM PUBLIC, guardian_lab_runtime;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA guardian_lab FROM PUBLIC, guardian_lab_runtime;
GRANT USAGE ON SCHEMA guardian_lab TO guardian_lab_runtime;
GRANT SELECT ON guardian_lab.schema_version TO guardian_lab_runtime;
GRANT SELECT, UPDATE ON guardian_lab.control TO guardian_lab_runtime;
GRANT SELECT, INSERT, UPDATE ON guardian_lab.tasks, guardian_lab.broker_limits, guardian_lab.outbox TO guardian_lab_runtime;
GRANT SELECT, INSERT ON guardian_lab.events, guardian_lab.outbox_events TO guardian_lab_runtime;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA guardian_lab TO guardian_lab_runtime;
COMMIT;
