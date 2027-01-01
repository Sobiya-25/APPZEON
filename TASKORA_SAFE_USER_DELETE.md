# Taskora: safe Team members Delete option
Follow-up to the simple email login patch at migration b3e7a2c91d04. No new database migration. No existing accounts or records are changed merely by applying these code files.

## Behavior
- Admins see a red Delete action alongside Edit and Deactivate. Deactivate an unused user first to enable deletion.
- Confirm the irreversible action. The backend independently checks the caller role, company, account status, own-account/active-admin protection, actual user-linked work and populated employee profile.
- Only inactive, unused accounts can be permanently removed. The database's existing cascade removes an empty auto-created profile and password-reset data, and the email routing trigger removes the obsolete login mapping. If the user has any linked business records, a populated profile or profile photo, the API rejects deletion and retains all history. Keep former employees inactive in that case. An admin-owned non-FK activity audit record remains when an unused account is deleted.
- This is not a bulk delete or a way to purge employee history. No data is deleted until a company Admin explicitly deactivates, confirms and submits Delete.

## Apply in local staging only
Stop backend and frontend (Ctrl+C), preserving the existing terminals and DATABASE_URL. Back up current local changes. Extract overlay into APPZEON root. From backend with activated venv and verified staging runtime URL:
    python -m compileall -q app tests
    $env:TASKORA_TEST_DATABASE_URL = $env:DATABASE_URL
    $env:TASKORA_TEST_ALLOW_WRITES = "disposable-staging-only"
    python -m pytest -q tests/test_company_isolation_postgres.py
    Remove-Item Env:TASKORA_TEST_DATABASE_URL
    Remove-Item Env:TASKORA_TEST_ALLOW_WRITES
Expected 5 passed (actual PostgreSQL and API verification required on staging).
Test uses synthetic accounts and projects; it deletes only a newly created disposable user. Never run against production.
Start backend with signup false and correct staging database; restart local frontend. Run npm run build before release.

## Browser test
Sign into Nova Admin locally. Add a temporary developer with a unique example.com address, no profile edits or tasks. Delete is disabled until the account is deactivated. Click Deactivate, then Delete, cancel first to ensure it remains; confirm on the second attempt and verify account disappears and can't log in. Verify another company's user list is unchanged. For an inactive PM linked to a project the server must reject deletion. Keep linked employees inactive.

## Validation status
Python syntax compilation and source inspection done for this overlay. Actual API and PostgreSQL integration tests and Next production build must be completed on your staging setup. Previous four tests passed before this patch; that does not validate the new deletion feature. No production change.

