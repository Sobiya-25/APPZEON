# Taskora — simple employee sign-in
This is a follow-up overlay for the company-isolation patch (current DB revision f72a1c9d803e). Keep your existing local branch and all previous files. Do not deploy to production yet.

## What changes
- The normal employee/PM/HR/Admin login is email + password. No company registration tab.
- A company is determined by an exact email mapping in a private database schema. Tenant-scoped user/password verification happens afterwards, and the JWT still includes the verified company. Existing RLS and manager selection are unchanged.
- More than one company may already use the same email, including the previous automated test fixtures. If so, use the optional "Use a workspace code" link. The server deliberately will not guess or reveal company names. No users, passwords or records are removed.
- Disable public workspace signup, and create new companies through the local operator command (below). Existing Admins add employees under Team members. This does not add a provider web-dashboard.
- No changes to the current public Render/Vercel deployment.

## Install on staging only
Stop backend and frontend with Ctrl+C. Back up local changes first (e.g. commit current patch locally or copy affected files); extract the ZIP overlay at repo root. The edit to page.js includes the previous manager-name fix.
Use the existing backend terminal with both database connection variables (do not share or log credentials). Verify the migration host and runtime host both point at staging:
    python -c "import os; from sqlalchemy.engine import make_url; a=make_url(os.environ['TASKORA_MIGRATION_DATABASE_URL']); b=make_url(os.environ['DATABASE_URL']); assert a.host == b.host == 'ep-empty-union-br5bfqes.c-6.ap-southeast-1.aws.neon.tech'; assert a.username == 'neondb_owner' and b.username == 'taskora_runtime'; print('Verified staging configuration')"
    python -m compileall -q app migrations scripts tests
    python -m alembic current
    python -m alembic upgrade head
    python -m alembic current
Expected head: b3e7a2c91d04. The migration backfills an exact-email index using the existing forced RLS context and installs a trigger for synchronization. It does not weaken RLS or require recreation of the runtime role. The runtime role receives only the new function's execute grant, not access to the directory table. The new app fails closed if the function grant/schema boundary is missing.
Run all four staging integration tests:
    $env:TASKORA_TEST_DATABASE_URL = $env:DATABASE_URL
    $env:TASKORA_TEST_ALLOW_WRITES = "disposable-staging-only"
    python -m pytest -q tests/test_company_isolation_postgres.py
    Remove-Item Env:TASKORA_TEST_DATABASE_URL
    Remove-Item Env:TASKORA_TEST_ALLOW_WRITES
Test creates disposable synthetic records (do not use production). Then close public signup:
    $env:TASKORA_ALLOW_COMPANY_SIGNUP = "false"
    python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
Check /health, restart frontend with localhost API and run npm run build separately before deployment.
Sign in using Vino's email and assigned password alone. Confirm Nova Technologies and PM role. Sign in as Taskora Demo Admin and Nova Admin; compare isolated team members, projects, PM dropdown. Explicit workspace login still works and wrong-workspace attempts must fail.

## Create a company as the software provider
Only the operator with access to the restricted runtime DB connection can execute this locally. Keep public signup false. In backend from activated venv:
    python -m scripts.create_company
Enter company name/code, admin name/email, and a new password (hidden). Use a unique email for convenient sign-in. Do not reuse personal passwords. Share initial credentials securely. Company admin creates PM, HR and developers normally.

## Validation / release
Python syntax checks can be run offline; actual migration, PostgreSQL integration tests and Next build must pass on staging. Do not rely on this overlay as production-certified. Review rate limiting, account onboarding and email verification before real company use. Do not expose runtime database credentials. Do not rerun the original role creation script on staging.

PostgreSQL SECURITY DEFINER function guidance: https://www.postgresql.org/docs/current/sql-createfunction.html
