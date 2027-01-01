# Taskora — Company isolation and named Project Managers
**Status: implementation candidate. Validate in an isolated PostgreSQL staging branch before production.**
Source baseline: c98a93fa4112c2e905c75385cdc69738c0facb68 (uploaded archive).

## What changed
- Added a Companies catalog and required company_id to all 31 existing business tables.
- The migration assigns ALL existing records to the single legacy workspace named Taskora Demo, code **taskora-demo**. This assumes the existing database contains only one company/demo. If multiple companies already entered data, STOP and prepare an explicit mapping instead.
- PostgreSQL RLS filters normal reads/writes at database level, including ORM and HR/finance Core queries. Same-company composite foreign keys protect relationships. Existing foreign keys and original deletion actions remain.
- Signup creates a new workspace and its first Admin; existing company employees are created by their company Admin in Team members. Public workspace signup defaults to disabled, and is enabled only for controlled onboarding.
- Sign in using workspace code, email and password. The backend defaults to taskora-demo for an old sign-in request without a workspace code. Old tokens must be replaced by signing in again. Email uniqueness is now per company.
- Admin is a company role, NOT a provider-wide role. No subscription/billing or provider console was added.
- New/Edit Project lists active PMs with names/emails; UUID remains internal. Project cards also show the PM name.
- The application refuses DB owner/bypass-RLS credentials and missing/inactive RLS. The /health endpoint also checks this.
- Demo passwords, IDs, roles, tasks, files, reports and data are not deleted/reset.

## 1. Safely apply the supplied overlay
ZIP contains ONLY changed/new files with original relative paths, not a rebuilt repo or omitted local configs. In Windows PowerShell inside your APPZEON repo:

    git status --short
    git log -1 --oneline
    git switch -c fix/company-isolation-and-manager

The baseline should be the supplied commit or verified equivalent. If local code differs, review conflicts first. Extract ZIP into a separate folder, review then copy its backend/, frontend/ and documentation into the new branch, preserving all other local files. Check git diff and git status. Keep original Git branch and a pre-migration database backup. Both backend and frontend changes are required.

## 2. Prepare an isolated database
Create a disposable Neon staging branch from existing DB (NOT production). Verify the owner connection refers to staging. Keep a restorable pre-migration backup. Confirm the old data is one legacy workspace. With existing activated Python environment on your computer:

    cd backend
    $env:TASKORA_MIGRATION_DATABASE_URL = "<STAGING OWNER PostgreSQL URL>"
    python -m alembic current
    python -m alembic upgrade head
    python -m alembic current
    Remove-Item Env:TASKORA_MIGRATION_DATABASE_URL

Expected revision after success: f72a1c9d803e. Migration requires original schema at e91b3a7c40d2, PostgreSQL and expected 31 tables, and refuses unknown tables. Safe rollback restores the verified pre-migration branch/backup; dropping the company boundary to downgrade is blocked. Do not run on production yet.

## 3. Set up the least-privilege app login (mandatory)
Run backend/scripts/taskora_runtime_role.sql once in STAGING as its owner. It creates a separate PostgreSQL role and grants application DML and needed sequence privileges. Do not use a role with inherited ownership or BYPASSRLS. If role already exists, stop and inspect it. Set a strong random password securely without storing in Git/screenshots (interactive psql command: \password taskora_runtime). If database CONNECT is not granted by default, grant it explicitly on the staging database.

Use this role's connection URL as DATABASE_URL, ideally direct/unpooled staging URL with TLS, correct role/password, database and staging host. Use existing APPZEON_SECRET_KEY and APPZEON_PASSWORD_RESET_SECRET securely; never commit secrets or either connection URL. Runtime login must NOT inherit owner, SUPERUSER, BYPASSRLS or migration credentials. If Neon rejects role creation or /health returns 503, stop and resolve role setup; never disable the RLS guard.

In activated backend Python environment, use:

    $env:DATABASE_URL = "<STAGING taskora_runtime connection URL>"
    $env:TASKORA_ALLOW_COMPANY_SIGNUP = "true"
    python -m uvicorn app.main:app --reload --port 8000

Use existing frontend setup, local NEXT_PUBLIC_API_URL=http://127.0.0.1:8000, and run npm run dev from frontend. Keep original CORS and Gemini settings. Sign in using workspace code **taskora-demo** and existing Admin credentials. All demo records should remain.

## 4. Required regression testing in staging
Included test writes NEW randomly named workspaces; use disposable DB. With project dependencies installed and from backend:

    $env:TASKORA_TEST_DATABASE_URL = "<STAGING taskora_runtime connection URL>"
    $env:TASKORA_TEST_ALLOW_WRITES = "disposable-staging-only"
    python -m pytest -q tests/test_company_isolation_postgres.py
    Remove-Item Env:TASKORA_TEST_ALLOW_WRITES
    Remove-Item Env:TASKORA_TEST_DATABASE_URL

Run npm run build in frontend with existing lockfile and Node setup. Also test actual browser flows:
- Existing Taskora Demo Admin, HR, PM, Developer logins and data counts.
- Create new company A and B via Create workspace, with different codes. Create PM, Developer and HR in each under Team members. Admin A/B must see only own members, projects, tasks, HR, clients, invoices, analytics, leave, attendance, comments, notifications, attachments. Copy known other-company IDs into API requests; reads, edits and deletes must fail. Test attachments, downloads, candidate interviews, leave review and employee directory with synthetic data.
- New/Edit Project: only active PMs appear; select by name, save, edit, verify name after refresh. Try inactive or foreign PM IDs, no PM and failed network response.
- Sign out and sign into another company in same browser: no previous company state/data should flash.
- Wrong workspace/password, deactivated users, stale tokens, role changes and unauthenticated requests.
- No company scope results in no business rows. Privileged DB credentials must produce 503.
- Test backup restore, migration locks and deployment health. Review security further before real customers.

Validation performed here: Python syntax compilation; JS/JSX parser checks; static comparison of all 31 model tables and migration policies. **Not executed here:** actual SQLAlchemy/FastAPI import, Alembic migration against PostgreSQL, integration tests, Next.js production build or end-to-end browser tests. PostgreSQL and required dependencies are unavailable here and the Python package download failed. Do not treat this as production-certified.

## 5. Production release (only after staging passes)
Take a fresh backup, schedule maintenance and stop writes from old deployed backend. Apply migration with separate owner connection, configure restricted runtime role and DATABASE_URL in Render, deploy backend and matching frontend together. Do not run automatic Alembic upgrades using runtime credentials; run migrations separately with owner. Keep migration credentials out of runtime and frontend. Vercel NEXT_PUBLIC_API_URL remains backend URL. Old backend is incompatible with new schema; do not roll back old code alone. Verify /health and all roles. Close public registration by setting TASKORA_ALLOW_COMPANY_SIGNUP=false. Only share synthetic demo data in portfolios.

Reference: PostgreSQL row-security docs (owner/BYPASSRLS exception and foreign-key checks):
https://www.postgresql.org/docs/current/ddl-rowsecurity.html
