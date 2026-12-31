
import sqlalchemy as s


def define_tables(metadata):

    def fk(name, target, kind=None, nullable=False):
        return s.Column(
            name,
            kind if kind is not None else s.String(36),
            s.ForeignKey(target, ondelete="RESTRICT"),
            nullable=nullable,
            index=True,
        )

    def text(name, length, nullable=False):
        return s.Column(name, s.String(length), nullable=nullable)

    def date(name, nullable=False):
        return s.Column(name, s.Date, nullable=nullable)

    def common():
        return [
            s.Column("id", s.Integer, primary_key=True),
            s.Column(
                "version", s.Integer,
                nullable=False, server_default="1"
            ),
            s.Column(
                "created_at", s.DateTime(timezone=True),
                nullable=False, server_default=s.func.now()
            ),
        ]

    hiring = s.Table(
        "hr_hiring_requests", metadata,
        *common(),
        fk("requested_by", "users.id"),
        fk("project_id", "projects.id", nullable=True),
        text("title", 150),
        text("department", 100),
        s.Column("positions", s.Integer, nullable=False),
        text("skills", 3000),
        text("experience", 150),
        text("description", 5000, True),
        text("priority", 20),
        text("status", 20),
        s.CheckConstraint("positions > 0"),
    )

    candidates = s.Table(
        "hr_candidates", metadata,
        *common(),
        fk("hiring_request_id", "hr_hiring_requests.id", s.Integer),
        text("full_name", 150),
        text("email", 255),
        text("phone", 30, True),
        text("qualification", 200, True),
        s.Column("experience_months", s.Integer, nullable=False),
        text("skills", 3000),
        text("stage", 30),
        fk("created_by", "users.id"),
        s.UniqueConstraint("hiring_request_id", "email"),
    )

    interviews = s.Table(
        "hr_interviews", metadata,
        *common(),
        fk("candidate_id", "hr_candidates.id", s.Integer),
        fk("interviewer_id", "users.id"),
        fk("created_by", "users.id"),
        text("title", 150),
        s.Column("starts_at", s.DateTime(timezone=True), nullable=False),
        s.Column("ends_at", s.DateTime(timezone=True), nullable=False),
        text("location", 250, True),
        text("meeting_url", 2048, True),
        text("status", 20),
        text("feedback", 5000, True),
        s.CheckConstraint("ends_at > starts_at"),
    )

    onboarding = s.Table(
        "hr_onboarding", metadata,
        *common(),
        fk("candidate_id", "hr_candidates.id", s.Integer),
        fk("employee_user_id", "users.id", nullable=True),
        fk("created_by", "users.id"),
        date("joining_date"),
        s.Column("welcome_done", s.Boolean, nullable=False, server_default=s.false()),
        s.Column("access_ready", s.Boolean, nullable=False, server_default=s.false()),
        s.Column("orientation_done", s.Boolean, nullable=False, server_default=s.false()),
        text("notes", 3000, True),
        s.UniqueConstraint("candidate_id"),
        s.UniqueConstraint("employee_user_id"),
    )

    reports = s.Table(
        "hr_daily_reports", metadata,
        *common(),
        fk("reporter_id", "users.id"),
        date("report_date"),
        text("summary", 5000),
        text("blockers", 3000, True),
        s.UniqueConstraint("reporter_id", "report_date"),
    )

    invoices = s.Table(
        "client_invoices", metadata,
        *common(),
        fk("client_id", "clients.id", s.Integer),
        fk("project_id", "projects.id", nullable=True),
        fk("created_by", "users.id"),
        text("request_id", 36),
        text("issuer_name", 200),
        text("issuer_address", 1000, True),
        text("client_name", 200),
        text("client_email", 255, True),
        text("description", 3000),
        date("invoice_date"),
        date("due_date"),
        text("currency", 3),
        s.Column("amount", s.Numeric(14, 2), nullable=False),
        text("state", 20),
        s.UniqueConstraint("request_id"),
        s.CheckConstraint("amount > 0"),
        s.CheckConstraint("due_date >= invoice_date"),
    )

    payments = s.Table(
        "client_invoice_payments", metadata,
        *common(),
        fk("invoice_id", "client_invoices.id", s.Integer),
        fk("created_by", "users.id"),
        text("request_id", 36),
        s.Column("amount", s.Numeric(14, 2), nullable=False),
        date("payment_date"),
        text("method", 30),
        text("reference", 150, True),
        text("notes", 1000, True),
        s.Column("reversed_at", s.DateTime(timezone=True), nullable=True),
        fk("reversed_by", "users.id", nullable=True),
        text("reversal_reason", 1000, True),
        s.UniqueConstraint("request_id"),
        s.CheckConstraint("amount > 0"),
    )

    return hiring, candidates, interviews, onboarding, reports, invoices, payments


from app.models.entities import Base

(
    hiring, candidates, interviews, onboarding,
    reports, invoices, payments,
) = define_tables(Base.metadata)


# Recruitment round tracking
import sqlalchemy as _round_sa

hiring.append_column(_round_sa.Column("required_rounds", _round_sa.Integer(), nullable=False, server_default=_round_sa.text("2")))

interviews.append_column(_round_sa.Column("round_number", _round_sa.Integer(), nullable=True))

interviews.append_column(_round_sa.Column("round_type", _round_sa.String(30), nullable=True))

interviews.append_column(_round_sa.Column("technical_score", _round_sa.Integer(), nullable=True))

interviews.append_column(_round_sa.Column("communication_score", _round_sa.Integer(), nullable=True))

interviews.append_column(_round_sa.Column("problem_solving_score", _round_sa.Integer(), nullable=True))

interviews.append_column(_round_sa.Column("recommendation", _round_sa.String(20), nullable=True))

interviews.append_column(_round_sa.Column("review_status", _round_sa.String(20), nullable=True))

interviews.append_column(_round_sa.Column("review_notes", _round_sa.Text(), nullable=True))

interviews.append_column(_round_sa.Column("reviewed_by", _round_sa.String(36), nullable=True))

interviews.append_column(_round_sa.Column("reviewed_at", _round_sa.DateTime(timezone=True), nullable=True))

# Additive hiring approval records; never delete existing interviews.
candidates.append_column(s.Column("extra_rounds", s.Integer, nullable=False, server_default="0"))

approvals = s.Table(
    "hr_hiring_approvals", Base.metadata,
    s.Column("id", s.Integer, primary_key=True),
    s.Column("version", s.Integer, nullable=False, server_default="1"),
    s.Column("candidate_id", s.Integer, s.ForeignKey("hr_candidates.id", ondelete="RESTRICT"), nullable=False, index=True),
    s.Column("requested_by", s.String(36), s.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
    s.Column("created_at", s.DateTime(timezone=True), nullable=False, server_default=s.func.now()),
    s.Column("hr_recommendation", s.String(20), nullable=False),
    s.Column("hr_notes", s.Text, nullable=False),
    s.Column("status", s.String(30), nullable=False, server_default="pending"),
    s.Column("decided_by", s.String(36), s.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True),
    s.Column("decided_at", s.DateTime(timezone=True), nullable=True),
    s.Column("admin_notes", s.Text, nullable=True),
    s.Index("uq_hr_pending_approval", "candidate_id", unique=True, postgresql_where=s.text("status = 'pending'")),
)
