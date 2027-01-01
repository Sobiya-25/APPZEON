"""Resolve a unique email to its company without opening tenant tables.

Existing per-company email uniqueness is intentionally preserved. An email
used in multiple workspaces still requires the explicit workspace code.
"""
from alembic import op
import sqlalchemy as sa

revision = "b3e7a2c91d04"
down_revision = "f72a1c9d803e"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        raise RuntimeError("Company isolation requires PostgreSQL.")
    # Block concurrent user writes during backfill/trigger installation.
    op.execute("LOCK TABLE public.users IN SHARE ROW EXCLUSIVE MODE")
    op.execute("CREATE SCHEMA taskora_auth_private")
    op.execute("REVOKE ALL ON SCHEMA taskora_auth_private FROM PUBLIC")
    op.execute("""
        CREATE TABLE taskora_auth_private.email_routes (
            user_id varchar(36) PRIMARY KEY,
            company_id varchar(36) NOT NULL,
            email text NOT NULL
        )
    """)
    op.execute("REVOKE ALL ON TABLE taskora_auth_private.email_routes FROM PUBLIC")
    op.execute("CREATE INDEX ix_email_routes_email ON taskora_auth_private.email_routes (email)")
    # Respect FORCE RLS even during migration; never disable the tenant policy.
    companies = bind.execute(sa.text("SELECT id FROM public.companies")).scalars().all()
    for company_id in companies:
        bind.execute(sa.text("SELECT pg_catalog.set_config('taskora.company_id', :id, true)"), {"id": company_id})
        bind.execute(sa.text("""
            INSERT INTO taskora_auth_private.email_routes (user_id, company_id, email)
            SELECT id, company_id, email FROM public.users WHERE company_id = :id
        """), {"id": company_id})
    bind.execute(sa.text("SELECT pg_catalog.set_config('taskora.company_id', '', true)"))
    op.execute("""
        CREATE FUNCTION taskora_auth_private.sync_email_route()
        RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $body$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                DELETE FROM taskora_auth_private.email_routes WHERE user_id = OLD.id;
                RETURN OLD;
            END IF;
            IF TG_OP = 'UPDATE' AND OLD.id IS DISTINCT FROM NEW.id THEN
                DELETE FROM taskora_auth_private.email_routes WHERE user_id = OLD.id;
            END IF;
            INSERT INTO taskora_auth_private.email_routes(user_id, company_id, email)
            VALUES (NEW.id, NEW.company_id, NEW.email)
            ON CONFLICT (user_id) DO UPDATE
            SET company_id = EXCLUDED.company_id, email = EXCLUDED.email;
            RETURN NEW;
        END;
        $body$
    """)
    op.execute("REVOKE ALL ON FUNCTION taskora_auth_private.sync_email_route() FROM PUBLIC")
    op.execute("""
        CREATE TRIGGER taskora_sync_email_route
        AFTER INSERT OR UPDATE OF id, company_id, email OR DELETE ON public.users
        FOR EACH ROW EXECUTE FUNCTION taskora_auth_private.sync_email_route()
    """)
    # Narrow, exact-match routing only. No password hashes or user records
    # are exposed; ambiguous/missing emails both return NULL.
    op.execute("""
        CREATE FUNCTION public.taskora_company_for_email(p_email text)
        RETURNS text
        LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $body$
            SELECT min(r.company_id::text)
            FROM taskora_auth_private.email_routes AS r
            WHERE r.email = p_email
            HAVING count(*) = 1
        $body$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.taskora_company_for_email(text) FROM PUBLIC")
    # Existing staging runtime role may already exist; fresh setup creates
    # it afterwards and grants the same narrowly scoped function privilege.
    op.execute("""
        DO $body$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'taskora_runtime') THEN
                EXECUTE 'REVOKE ALL ON SCHEMA taskora_auth_private FROM taskora_runtime';
                EXECUTE 'REVOKE ALL ON TABLE taskora_auth_private.email_routes FROM taskora_runtime';
                EXECUTE 'GRANT EXECUTE ON FUNCTION public.taskora_company_for_email(text) TO taskora_runtime';
            END IF;
        END;
        $body$
    """)


def downgrade():
    op.execute("DROP TRIGGER taskora_sync_email_route ON public.users")
    op.execute("DROP FUNCTION public.taskora_company_for_email(text)")
    op.execute("DROP FUNCTION taskora_auth_private.sync_email_route()")
    op.execute("DROP TABLE taskora_auth_private.email_routes")
    op.execute("DROP SCHEMA taskora_auth_private")
