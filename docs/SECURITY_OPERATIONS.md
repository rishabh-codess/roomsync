# HOMIE security operations

## Staff
After password sign-in, the staff member needs the existing staff mailbox for initial enrollment. Enter the emailed setup code, add the private key to a time-based authenticator, then enter a current six-digit code. Keep the setup key out of screenshots, logs and tickets. If a device is lost, independently verify the staff member before revoking that device and all active sessions through an authenticated maintenance console. A password reset alone does not remove the device.

## Database
Keep the migration owner connection in HOMIE_NEON_TARGET. Provision a separate login in the same Neon database through a secure administrator session using a generated password. Use a regular PostgreSQL login without role memberships, ownership, database creation, role creation or schema creation privileges. Do not put the password in SQL history. Grant access only to the application tables after migration. Review new tables after each migration.

~~~sql
GRANT CONNECT ON DATABASE homie TO homie_runtime;
GRANT USAGE ON SCHEMA public TO homie_runtime;
DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public'
      AND tablename ~ '^(accounts|auth|connections|core|listings|moderation|notifications|otp_totp|profiles|django)_'
      AND tablename <> 'django_migrations'
  LOOP
    EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.%I TO homie_runtime', t.tablename);
  END LOOP;
END $$;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO homie_runtime;
~~~

Test in an isolated restored Neon branch first. Check the database name, permissions and row totals before adding the SSL-required runtime connection as HOMIE_RUNTIME_DATABASE_URL in Render. Remove only the runtime override to roll back. The migration owner still exists in Render's environment until the build and web services are isolated.

## Recovery and monitoring
Run the synthetic upgrade check with DATABASE_URL=sqlite:///:memory: and no Neon target. Test an actual private Neon restore separately in an isolated branch with outbound email and writes to production media disabled. Compare account, listing, profile and photo records before accepting a restored branch. Restoring the database does not restore R2 objects.

Run python manage.py retry_media against the matching database and bucket to retry failed photo deletions. Monitor media_delete_pending, HTTP 5xx, request_failed and /healthz/. Configure alert destinations with the service owner. Keep deployment logs, storage URLs, tokens and secrets private.

Before Android publication, use an owner-controlled Play upload key, a release build, a real device test and accurate Data Safety declarations. Never publish the local test key.
