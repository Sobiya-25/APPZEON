"""Preserve the original workspace and isolate every company's records.

Run using a migration/owner role. The API must use a separate restricted
PostgreSQL login; see TASKORA_COMPANY_SETUP.md.
"""
import hashlib

from alembic import op
import sqlalchemy as sa

revision = "f72a1c9d803e"
down_revision = "e91b3a7c40d2"
branch_labels = None
depends_on = None

TABLES = (
    "users", "projects", "project_members", "tasks", "task_comments",
    "activity_logs", "password_resets", "notifications", "attendance_records",
    "leave_requests", "task_attachments", "task_submissions", "daily_work_reports",
    "task_time_sessions", "personal_todos", "employee_profiles", "employee_profile_photos",
    "clients", "client_project_links", "client_requirements", "business_meetings",
    "meeting_participants", "admin_plan_items", "hr_hiring_requests", "hr_candidates",
    "hr_interviews", "hr_onboarding", "hr_daily_reports", "client_invoices",
    "client_invoice_payments", "hr_hiring_approvals",
)
LEGACY = "00000000-0000-4000-8000-000000000001"
SCOPE = "NULLIF(current_setting('taskora.company_id', true), '')"


def fk_name(table, columns, target):
    digest = hashlib.sha256(f"{table}:{','.join(columns)}:{target}".encode()).hexdigest()[:12]
    return f"fk_company_{digest}"


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        raise RuntimeError("Company isolation requires PostgreSQL.")
    inspector = sa.inspect(bind)
    actual = set(inspector.get_table_names(schema="public")) - {"alembic_version"}
    if actual != set(TABLES):
        raise RuntimeError("Unexpected schema. Review extra/missing tables before adding company isolation.")
    # Snapshot legacy FK relationships before adding new constraints.
    links = {table: inspector.get_foreign_keys(table, schema="public") for table in TABLES}
    primary_keys = {table: inspector.get_pk_constraint(table, schema="public")["constrained_columns"]
                    for table in TABLES}
    op.create_table(
        "companies",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("slug", sa.String(63), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    bind.execute(sa.text("INSERT INTO companies (id, name, slug) VALUES (:id, :name, :slug)"),
                 {"id": LEGACY, "name": "Taskora Demo", "slug": "taskora-demo"})

    for table in TABLES:
        # No deletion or ID regeneration. All existing records belong to the legacy workspace.
        op.add_column(table, sa.Column("company_id", sa.String(36), nullable=True))
        bind.execute(sa.text(f'UPDATE public."{table}" SET company_id = :id'), {"id": LEGACY})
        op.alter_column(table, "company_id", nullable=False, server_default=sa.text(SCOPE))
        op.create_foreign_key(f"fk_{table}_company", table, "companies", ["company_id"], ["id"])
        op.create_index(f"ix_{table}_company_id", table, ["company_id"])
        op.create_unique_constraint(f"uq_{table}_company_pk", table, ["company_id", *primary_keys[table]])

    # Email is unique within a workspace, not across unrelated companies.
    op.drop_index("ix_users_email", table_name="users")
    op.create_unique_constraint("uq_users_company_email", "users", ["company_id", "email"])
    for table in ("client_invoices", "client_invoice_payments"):
        constraints = inspector.get_unique_constraints(table, schema="public")
        matches = [c for c in constraints if c["column_names"] == ["request_id"]]
        if len(matches) != 1:
            raise RuntimeError(f"Unexpected idempotency constraint on {table}")
        op.drop_constraint(matches[0]["name"], table, type_="unique")
        op.create_unique_constraint(f"uq_{table}_company_request", table, ["company_id", "request_id"])

    # Keep every original FK and its cascade/SET NULL semantics. Add a
    # deferred composite FK that also requires the referenced row's company.
    for table, foreign_keys in links.items():
        for fk in foreign_keys:
            target = fk["referred_table"]
            cols = fk["constrained_columns"]
            refs = fk["referred_columns"]
            if target not in TABLES or refs != primary_keys[target]:
                raise RuntimeError(f"Unexpected foreign key: {table}.{cols} -> {target}.{refs}")
            op.create_foreign_key(
                fk_name(table, cols, target), table, target,
                ["company_id", *cols], ["company_id", *refs],
                deferrable=True, initially="DEFERRED",
            )
    # The existing reviewed_by column was not declared as a database FK.
    op.create_foreign_key(
        fk_name("hr_interviews", ["reviewed_by"], "users"), "hr_interviews", "users",
        ["company_id", "reviewed_by"], ["company_id", "id"],
        deferrable=True, initially="DEFERRED",
    )

    for table in TABLES:
        op.execute(f'ALTER TABLE public."{table}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE public."{table}" FORCE ROW LEVEL SECURITY')
        op.execute(f'''CREATE POLICY taskora_company ON public."{table}"
            FOR ALL TO PUBLIC USING (company_id = {SCOPE})
            WITH CHECK (company_id = {SCOPE})''')


def downgrade():
    # Combining independent companies would disclose data, so rollback must
    # restore the pre-migration backup/branch rather than drop isolation.
    raise RuntimeError("Unsafe downgrade blocked. Restore the verified pre-migration backup instead.")
