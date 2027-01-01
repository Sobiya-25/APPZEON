"""Database-enforced tenant boundary. PostgreSQL only."""
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import event, text
from sqlalchemy.orm import Session

TENANT_TABLES = ('users', 'projects', 'project_members', 'tasks', 'task_comments', 'activity_logs', 'password_resets', 'notifications', 'attendance_records', 'leave_requests', 'task_attachments', 'task_submissions', 'daily_work_reports', 'task_time_sessions', 'personal_todos', 'employee_profiles', 'employee_profile_photos', 'clients', 'client_project_links', 'client_requirements', 'business_meetings', 'meeting_participants', 'admin_plan_items', 'hr_hiring_requests', 'hr_candidates', 'hr_interviews', 'hr_onboarding', 'hr_daily_reports', 'client_invoices', 'client_invoice_payments', 'hr_hiring_approvals')
LEGACY_COMPANY_ID = "00000000-0000-4000-8000-000000000001"
DEFAULT_COMPANY_SLUG = "taskora-demo"
COMPANY_DEFAULT_SQL = "NULLIF(current_setting('taskora.company_id', true), '')"


class TenantSession(Session):
    """One request, one company; a transaction never inherits a previous request."""


def _set_context(connection, company_id):
    connection.execute(
        text("SELECT set_config('taskora.company_id', :company, true)"),
        {"company": company_id or ""},
    )


@event.listens_for(TenantSession, "after_begin")
def _initialize_transaction(session, transaction, connection):
    if transaction.nested:
        return
    if connection.dialect.name != "postgresql":
        raise HTTPException(503, "Taskora company isolation requires PostgreSQL.")
    connection.execute(text("SET LOCAL search_path TO public, pg_catalog"))
    connection.execute(text("SET LOCAL row_security TO on"))
    # Reject privileged/owner credentials, missing migrations, or disabled RLS.
    # This runs before any request SQL, including ORM and Core SQL.
    active = connection.execute(text("""
        SELECT count(*)
        FROM pg_catalog.pg_class AS c
        JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public'
          AND c.relname::text = ANY(CAST(:tables AS text[]))
          AND c.relrowsecurity AND c.relforcerowsecurity
          AND pg_catalog.row_security_active(c.oid)
          AND NOT pg_catalog.pg_has_role(current_user, c.relowner, 'MEMBER')
          AND (SELECT count(*) FROM pg_catalog.pg_policy p
               WHERE p.polrelid = c.oid) = 1
          AND EXISTS (SELECT 1 FROM pg_catalog.pg_policy p
                      WHERE p.polrelid = c.oid AND p.polname = 'taskora_company')
    """), {"tables": list(TENANT_TABLES)}).scalar_one()
    if active != len(TENANT_TABLES):
        raise HTTPException(503, "Company isolation is not configured. Contact the service administrator.")
    # Require the new exact-email resolver; fail closed if its migration
    # or restricted function grant has not been applied.
    resolver_ready = connection.execute(text("""
        SELECT COALESCE(pg_catalog.has_function_privilege(
            pg_catalog.to_regprocedure('public.taskora_company_for_email(text)'),
            'EXECUTE'), false)
          AND NOT COALESCE(pg_catalog.has_schema_privilege(
            pg_catalog.to_regnamespace('taskora_auth_private'), 'USAGE'), true)
    """)).scalar_one()
    if not resolver_ready:
        raise HTTPException(503, "Company sign-in is not configured. Contact the service administrator.")
    _set_context(connection, session.info.get("company_id"))


def bind_company(db: Session, company_id: str):
    if not isinstance(db, TenantSession):
        raise RuntimeError("TenantSession is required")
    company_id = str(UUID(company_id))
    previous = db.info.get("company_id")
    if previous is not None and previous != company_id:
        raise RuntimeError("Cannot change company inside a request")
    db.info["company_id"] = company_id
    if db.in_transaction():
        _set_context(db.connection(), company_id)
