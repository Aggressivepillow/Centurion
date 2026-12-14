-- Dedicated synthetic database only. Run as schema administrator AFTER migration.
-- Provision individual LOGIN roles separately; never share the queue runtime login.
BEGIN;
DO $$
BEGIN
  IF current_database() <> 'pg_guardian_lab' THEN
    RAISE EXCEPTION 'Dedicated lab database required';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='guardian_lab_subject') THEN
    CREATE ROLE guardian_lab_subject NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
  END IF;
END $$;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON SCHEMA guardian_lab FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA guardian_lab FROM PUBLIC, guardian_lab_subject;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA guardian_lab FROM PUBLIC, guardian_lab_subject;
GRANT USAGE ON SCHEMA guardian_lab TO guardian_lab_subject;
GRANT SELECT ON guardian_lab.schema_version, guardian_lab.subject_logins TO guardian_lab_subject;
GRANT SELECT, INSERT ON guardian_lab.subject_records TO guardian_lab_subject;
GRANT UPDATE (ciphertext,revision,updated) ON guardian_lab.subject_records TO guardian_lab_subject;
COMMIT;
