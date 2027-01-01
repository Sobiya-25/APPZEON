-- Run after the new migration as the DATABASE OWNER on a dedicated Taskora
-- staging database. Role creation is a one-time owner operation.
-- Set its password securely with psql \password taskora_runtime afterwards.
CREATE ROLE taskora_runtime LOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS NOCREATEROLE NOCREATEDB;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO taskora_runtime;
GRANT SELECT, INSERT ON public.companies TO taskora_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON
  public.users, public.projects, public.project_members, public.tasks,
  public.task_comments, public.activity_logs, public.password_resets,
  public.notifications, public.attendance_records, public.leave_requests,
  public.task_attachments, public.task_submissions, public.daily_work_reports,
  public.task_time_sessions, public.personal_todos, public.employee_profiles,
  public.employee_profile_photos, public.clients, public.client_project_links,
  public.client_requirements, public.business_meetings, public.meeting_participants,
  public.admin_plan_items, public.hr_hiring_requests, public.hr_candidates,
  public.hr_interviews, public.hr_onboarding, public.hr_daily_reports,
  public.client_invoices, public.client_invoice_payments, public.hr_hiring_approvals
TO taskora_runtime;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO taskora_runtime;
-- No DDL, ownership, elevated role membership, TRUNCATE, or BYPASSRLS grants.
-- The app refuses to serve requests when RLS is not active for its connection.

-- Apply the email-login migration before setting up a fresh runtime role.
GRANT EXECUTE ON FUNCTION public.taskora_company_for_email(text) TO taskora_runtime;
REVOKE ALL ON SCHEMA taskora_auth_private FROM taskora_runtime;
REVOKE ALL ON TABLE taskora_auth_private.email_routes FROM taskora_runtime;
