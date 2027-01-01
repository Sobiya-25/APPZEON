"use client";

import { apiRequest as interviewAccessRequest } from "@/lib/api";
import { CalendarDays as TemporaryInterviewIcon } from "lucide-react";

import AdminDailyPlanner from "./AdminDailyPlanner";
import { RecruitmentWorkspace, HRWorkspace, FinanceWorkspace } from "./BusinessOperations";
import { UsersRound as RecruitmentIcon, Receipt as FinanceIcon } from "lucide-react";
import { CalendarDays as DailyPlannerIcon } from "lucide-react";
import EmployeeAvailability from "./EmployeeAvailability";
import { CalendarCheck as AvailabilityCalendarIcon } from "lucide-react";

import MeetingScheduler from "./MeetingScheduler";
import { CalendarDays as MeetingCalendarIcon } from "lucide-react";
import ClientManagement from "./ClientManagement";

import {
  MyEmployeePhoto,
  CurrentEmployeeAvatar,
} from "./EmployeeAvatar";

import EmployeeDirectory from "./EmployeeDirectory";

import EmployeePerformance from "./EmployeePerformance";
import PersonalTodos from "./PersonalTodos";
import { ClipboardList as PersonalTodoNavIcon } from "lucide-react";

import TaskTimeTracking from "./TaskTimeTracking";
import { Clock3 as TimeTrackingNavIcon } from "lucide-react";

import DailyReports from "./DailyReports";
import { ClipboardList as DailyReportsNavIcon } from "lucide-react";


import {
  TaskSubmissionForm,
  TaskSubmissionHistory,
} from "./TaskSubmission";

import {
  AdminVerificationQueue,
  TaskVerificationPanel,
  VerificationBadge,
} from "./AdminVerification";

import ProjectProgressPanel from "./ProjectProgressPanel";

import TaskDescriptionAssistant from "./TaskDescriptionAssistant";

import { useCallback, useEffect, useMemo, useState } from "react";
import NotificationCenter from "./NotificationCenter";
import TaskAttachments from "./TaskAttachments";
import TaskBoardSwitcher from "./TaskBoardSwitcher";
import { AttendancePanel, LeavePanel } from "./EmployeeManagement";
import { CalendarCheck as AttendanceIcon, CalendarDays as LeaveIcon } from "lucide-react";
import {
  Activity,
  AlertCircle,
  ArrowRight,
  BarChart3,
  CalendarDays,
  CheckCircle2,
  CheckSquare,
  CircleDot,
  Clock3,
  Eye,
  EyeOff,
  Filter,
  FolderKanban,
  LayoutDashboard,
  Loader2,
  LogOut,
  Menu,
  MessageSquare,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Send,
  ShieldCheck,
  Trash2,
  UserCircle,
  Users,
  X,
} from "lucide-react";

import {
  addComment,
  clearToken,
  createProject,
  createTask,
  createUser,
  deleteProject,
  deleteTask,
  deleteUser,
  getActivity,
  getComments,
  getCurrentUser,
  getDashboard,
  getProjects,
  getProjectDevelopers,
  getTasks,
  getToken,
  getUsers,
  loginUser,
  saveToken,
  submitTaskForReview,
  updateProject,
  updateTask,
  updateUser,
} from "@/lib/api";

const PAGE_SIZE = 10;
const TASK_BATCH_SIZE = 100;

const NAV_ITEMS = [
  {
    id: "my-interviews",
    label: "My Interviews",
    icon: TemporaryInterviewIcon,
    roles: ["project_manager"],
  },
  { id: "dashboard", label: "Overview", icon: LayoutDashboard },
  { id: "employee-performance", label: "Employee Performance", icon: Users, roles: ["admin"] },
  { id: "employee-directory", label: "Employee Directory", icon: Users, roles: ["admin"] },
  { id: "users", label: "Team members", icon: Users, roles: ["admin"] },
  { id: "clients", label: "Client Management", icon: Users, roles: ["admin"] },
  { id: "projects", label: "Projects", icon: FolderKanban },
  { id: "meetings", label: "Meeting Scheduler", icon: MeetingCalendarIcon, roles: ["admin", "project_manager", "developer"] },
  { id: "employee-availability", label: "Employee Availability", icon: AvailabilityCalendarIcon, roles: ["admin", "project_manager", "developer"] },
  { id: "daily-planner", label: "Daily Planner", icon: DailyPlannerIcon, roles: ["admin"] },
  { id: "hr-management", label: "HR Management", icon: RecruitmentIcon, roles: ["admin"] },
  { id: "recruitment", label: "Recruitment Requests", icon: RecruitmentIcon, roles: ["project_manager"] },
  { id: "assigned-interviews", label: "Assigned Interviews", icon: RecruitmentIcon, roles: ["developer"] },
  { id: "finance", label: "Invoices & Revenue", icon: FinanceIcon, roles: ["admin"] },
  { id: "tasks", label: "Tasks", icon: CheckSquare },
  { id: "attendance", label: "Attendance", icon: AttendanceIcon },
  { id: "leave", label: "Leave Management", icon: LeaveIcon },

  { id: "daily-reports", label: "Daily Reports", icon: DailyReportsNavIcon },
  { id: "time-tracking", label: "Time Tracking", icon: TimeTrackingNavIcon },
  { id: "personal-todos", label: "My To-Do List", icon: PersonalTodoNavIcon },
  { id: "activity", label: "Activity", icon: Activity },
  { id: "profile", label: "My profile", icon: UserCircle },
];

const statusLabel = (value = "") =>
  String(value).replaceAll("_", " ").replace(/\b\w/g, (c) => c.toUpperCase());

const getItems = (data) =>
  Array.isArray(data) ? data : data?.items || data?.results || [];

const formatDate = (value) => {
  if (!value) return "Not set";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
        year: "numeric",
      });
};

const isTaskOverdue = (task) => {
  if (task.is_overdue !== undefined && task.is_overdue !== null) {
    return Boolean(task.is_overdue);
  }

  if (!task.due_date || task.status === "completed") return false;

  const due = new Date(task.due_date);
  const today = new Date();

  due.setHours(0, 0, 0, 0);
  today.setHours(0, 0, 0, 0);

  return due < today;
};

async function getAllTasks() {
  const allTasks = [];
  let skip = 0;

  while (true) {
    const result = await getTasks({
      skip,
      limit: TASK_BATCH_SIZE,
    });

    const batch = getItems(result);
    allTasks.push(...batch);

    if (batch.length < TASK_BATCH_SIZE) break;

    skip += TASK_BATCH_SIZE;
  }

  return allTasks;
}

function Button({
  children,
  variant = "primary",
  className = "",
  ...props
}) {
  return (
    <button
      className={`btn btn-${variant} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

function StatusBadge({ value }) {
  const key = (value || "pending").toLowerCase();

  return (
    <span className={`status status-${key}`}>
      <span />
      {statusLabel(key)}
    </span>
  );
}

function StatCard({ icon: Icon, label, value, detail, color }) {
  return (
    <div className="stat-card">
      <div className={`stat-icon ${color || ""}`}>
        <Icon size={21} />
      </div>

      <div className="stat-info">
        <span>{label}</span>
        <strong>{value ?? 0}</strong>
        <small>{detail}</small>
      </div>
    </div>
  );
}

function EmptyState({
  icon: Icon = FolderKanban,
  title,
  description,
}) {
  return (
    <div className="empty-state">
      <div className="empty-icon">
        <Icon size={27} />
      </div>
      <h3>{title}</h3>
      <p>{description}</p>
    </div>
  );
}

/* ---------------- AUTHENTICATION ---------------- */

function AuthScreen({ onAuthenticated }) {
  const [useWorkspaceCode, setUseWorkspaceCode] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState({ email: "", password: "", company_slug: "" });

  async function handleSubmit(event) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const result = await loginUser({
        email: form.email.trim(),
        password: form.password,
        ...(useWorkspaceCode ? { company_slug: form.company_slug.trim().toLowerCase() } : {}),
      });
      const token = result.access_token || result.token || result.accessToken;
      if (!token) throw new Error("Login response did not contain an access token.");
      saveToken(token);
      const currentUser = result.user || await getCurrentUser();
      onAuthenticated(currentUser.user || currentUser);
    } catch (err) {
      setError(err.message || "Authentication failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-shell">
        <aside className="auth-visual">
          <div className="brand brand-light">
            <div className="brand-mark">
              <FolderKanban size={25} />
            </div>
            <span>TASKORA</span>
          </div>

          <div className="auth-visual-content">
            <span className="overline">
              ONE WORKSPACE. EVERY POSSIBILITY.
            </span>

            <h1>
              Bring your team's best work <span>together.</span>
            </h1>

            <p>
              Plan projects, manage tasks, collaborate with your team
              and track every milestone in one place.
            </p>

            <div className="auth-benefits">
              <div>
                <CheckCircle2 />
                Project visibility for everyone
              </div>
              <div>
                <ShieldCheck />
                Secure role-based access
              </div>
              <div>
                <BarChart3 />
                Progress and performance insights
              </div>
            </div>
          </div>

          <div className="visual-footer">
            TASKORA · Project & Team Management
          </div>
        </aside>

        <section className="auth-panel">
          <div className="mobile-brand brand">
            <div className="brand-mark">
              <FolderKanban size={23} />
            </div>
            <span>TASKORA</span>
          </div>

          <div className="auth-form-wrap">
            <div className="auth-tag">
              <span />
              YOUR WORKSPACE AWAITS
            </div>

            <h2>Welcome back</h2>
            <p className="muted">Sign in to continue to your workspace.</p>

            <form onSubmit={handleSubmit}>
              {useWorkspaceCode && (
                <label className="field">
                  <span>Workspace code</span>
                  <input value={form.company_slug}
                    onChange={(e) => setForm({ ...form, company_slug: e.target.value.toLowerCase() })}
                    placeholder="example-company" minLength={3} maxLength={63}
                    pattern="[a-z0-9]+(-[a-z0-9]+)*" autoCapitalize="none" required />
                </label>
              )}

              <label className="field">
                <span>Email address</span>
                <input
                  type="email"
                  autoComplete="username"
                  value={form.email}
                  onChange={(e) =>
                    setForm({ ...form, email: e.target.value })
                  }
                  placeholder="you@example.com"
                  required
                />
              </label>

              <label className="field">
                <span>Password</span>

                <div className="password-input">
                  <input
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    value={form.password}
                    onChange={(e) =>
                      setForm({ ...form, password: e.target.value })
                    }
                    placeholder="Enter your password"
                    minLength={8}
                    maxLength={128}
                    required
                  />

                  <button
                    type="button"
                    className="icon-button"
                    onClick={() => setShowPassword(!showPassword)}
                    aria-label="Toggle password visibility"
                  >
                    {showPassword
                      ? <EyeOff size={18} />
                      : <Eye size={18} />}
                  </button>
                </div>
              </label>

              {error && (
                <div className="alert alert-error">
                  <AlertCircle size={17} />
                  {error}
                </div>
              )}

              <Button
                type="submit"
                disabled={loading}
                className="full-width auth-submit"
              >
                {loading && <Loader2 className="spin" size={18} />}
                {loading ? "Please wait..." : "Sign in to workspace"}
                {!loading && <ArrowRight size={18} />}
              </Button>
            </form>

            <button type="button" className="auth-workspace-link" disabled={loading}
              aria-expanded={useWorkspaceCode}
              onClick={() => { setUseWorkspaceCode(value => !value); setError(""); }}>
              {useWorkspaceCode ? "Sign in with email only" : "Use a workspace code"}
            </button>

            <div className="auth-security">
              <ShieldCheck size={17} />
              Protected with JWT authentication
            </div>

            <p className="copyright">
              © 2026 TASKORA. All rights reserved.
            </p>
          </div>
        </section>
      </section>
    </main>
  );
}

/* ---------------- DASHBOARD ---------------- */

function DashboardView({ data, user, projects, tasks, onOpenTask }) {
  const summary = data || {};

  const total = summary.total_tasks ?? tasks.length;

  const pending =
    summary.pending_tasks ??
    tasks.filter((task) => task.status === "pending").length;

  const progress =
    summary.in_progress_tasks ??
    tasks.filter((task) => task.status === "in_progress").length;

  const review =
    summary.in_review_tasks ??
    tasks.filter((task) => task.status === "in_review").length;

  const completed =
    summary.completed_tasks ??
    tasks.filter((task) => task.status === "completed").length;

  const overdue = tasks.filter(isTaskOverdue).length;

  const percentage =
    summary.completion_percentage ??
    (total ? Math.round((completed / total) * 100) : 0);

  const statusData = summary.charts?.task_status || [
    { label: "pending", value: pending },
    { label: "in_progress", value: progress },
    { label: "in_review", value: review },
    { label: "completed", value: completed },
  ];

  const priorityData = summary.charts?.task_priority || [
    {
      label: "low",
      value: tasks.filter((task) => task.priority === "low").length,
    },
    {
      label: "medium",
      value: tasks.filter((task) => task.priority === "medium").length,
    },
    {
      label: "high",
      value: tasks.filter((task) => task.priority === "high").length,
    },
    {
      label: "critical",
      value: tasks.filter((task) => task.priority === "critical").length,
    },
  ];

  function renderBars(items) {
    const max = Math.max(
      1,
      ...items.map((item) => Number(item.value || 0))
    );

    return (
      <div className="bar-chart">
        {items.map((item) => {
          const value = Number(item.value || 0);

          return (
            <div className="bar-row" key={item.id === "employee-availability" && user?.role === "developer" ? "My Availability" : item.label}>
              <span>{statusLabel(item.label)}</span>

              <div className="bar-track">
                <div
                  style={{
                    width: `${(value / max) * 100}%`,
                  }}
                />
              </div>

              <strong>{value}</strong>
            </div>
          );
        })}
      </div>
    );
  }

  return (
    <>
      <div className="welcome-heading">
        <div>
          <span className="overline">WORKSPACE OVERVIEW</span>
          <h2>
            Good to see you,{" "}
            {user?.full_name?.split(" ")[0] || "there"}.
          </h2>
          <p>Here's what's happening across your workspace today.</p>
        </div>

        <span className="role-chip">
          {statusLabel(user?.role)}
        </span>
      </div>

      <div className="stats-grid">
        <StatCard
          icon={FolderKanban}
          label="Total projects"
          value={summary.total_projects ?? projects.length}
          detail="Accessible projects"
          color="purple"
        />

        <StatCard
          icon={CheckSquare}
          label="Total tasks"
          value={total}
          detail="Tasks in your workspace"
          color="blue"
        />

        <StatCard
          icon={Clock3}
          label="In progress"
          value={progress}
          detail="Currently being worked on"
          color="orange"
        />

        <StatCard
          icon={CheckCircle2}
          label="Completed"
          value={completed}
          detail="Successfully completed"
          color="green"
        />
      </div>

      <div className="analytics-grid">
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h3>Task progress</h3>
              <p>Completion overview</p>
            </div>
            <BarChart3 size={20} />
          </div>

          <div className="completion-block">
            <div className="completion-number">{percentage}%</div>

            <div className="progress-track">
              <div
                style={{
                  width: `${Math.min(100, Math.max(0, percentage))}%`,
                }}
              />
            </div>

            <span className="muted">
              {completed} of {total} tasks completed
            </span>
          </div>

          <div className="mini-stats">
            <div>
              <span className="dot dot-pending" />
              Pending <strong>{pending}</strong>
            </div>
            <div>
              <span className="dot dot-progress" />
              In progress <strong>{progress}</strong>
            </div>
            <div>
              <span className="dot dot-review" />
              In review <strong>{review}</strong>
            </div>
            <div>
              <span className="dot dot-complete" />
              Completed <strong>{completed}</strong>
            </div>
          </div>
        </section>

        <section className="panel">
          <div className="panel-heading">
            <div>
              <h3>Task status report</h3>
              <p>Distribution by status</p>
            </div>
            <Activity size={20} />
          </div>

          {renderBars(statusData)}
        </section>

        <section className="panel">
          <div className="panel-heading">
            <div>
              <h3>Priority distribution</h3>
              <p>Tasks by priority</p>
            </div>
            <CircleDot size={20} />
          </div>

          {tasks.length || summary.charts?.task_priority ? (
            renderBars(priorityData)
          ) : (
            <EmptyState
              icon={BarChart3}
              title="No priority data"
              description="Priority statistics will appear when tasks are created."
            />
          )}
        </section>

        <section className="panel overdue-panel">
          <div className="panel-heading">
            <div>
              <h3>Attention needed</h3>
              <p>Tasks requiring follow-up</p>
            </div>
            <AlertCircle size={20} />
          </div>

          <div className="overdue-number">
            {summary.overdue_tasks ?? overdue}
          </div>

          <p className="muted">Overdue tasks</p>

          <div className="attention-row">
            <span>Pending tasks</span>
            <strong>{pending}</strong>
          </div>

          <div className="attention-row">
            <span>Waiting for review</span>
            <strong>{review}</strong>
          </div>
        </section>
      </div>

      {user.role === "admin" && (
        <AdminVerificationQueue
          summary={data}
          projects={projects}
          onOpenTask={onOpenTask}
        />
      )}

      {(user.role === "admin" || user.role === "project_manager") && (
        <ProjectProgressPanel projects={summary.project_progress} />
      )}

      <section className="panel">
        <div className="panel-heading">
          <div>
            <h3>Recent tasks</h3>
            <p>Latest task activity across your accessible workspace</p>
          </div>
        </div>

        <TaskTable tasks={tasks.slice(0, 5)} compact />
      </section>
    </>
  );
}

/* ---------------- TASK TABLE ---------------- */



function TaskTable({
  tasks,
  userRole,
  onStatus,
  onReview,
  onApprove,
  onSendBack,
  onReopen,
  onEdit,
  onDelete,
  onComments,
  onOpenTask,
  compact = false,
  loading = false,
}) {
  if (loading) {
    return (
      <div className="table-loading">
        <Loader2 className="spin" size={24} />
        <span>Loading tasks...</span>
      </div>
    );
  }

  if (!tasks.length) {
    return (
      <EmptyState
        icon={CheckSquare}
        title="No tasks found"
        description="Try changing your search or filters."
      />
    );
  }

  const isManager = userRole === "project_manager";
  const isDeveloper = userRole === "developer";

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Task</th>
            <th>Assigned Developer</th>
            <th>Priority</th>
            <th>Status</th>
            <th>Due date</th>
            {!compact && <th>Actions</th>}
          </tr>
        </thead>

        <tbody>
          {tasks.map((task) => {
            const overdue = isTaskOverdue(task);

            return (
              <tr
                key={task.id}
                className={overdue ? "task-overdue-row" : ""}
              >
                <td>
                  {onOpenTask ? (
                    <button
                      type="button"
                      className="table-title"
                      onClick={() => onOpenTask(task)}
                      style={{
                        border: "none",
                        background: "transparent",
                        padding: 0,
                        cursor: "pointer",
                        textAlign: "left",
                        font: "inherit",
                        fontWeight: 700,
                        color: "var(--primary, #6750d8)",
                      }}
                    >
                      {task.title}
                    </button>
                  ) : (
                    <div className="table-title">{task.title}</div>
                  )}

                  <small className="muted">
                    {task.description || "No description"}
                  </small>
                </td>

                <td>
                  <div className="table-title">
                    {task.assigned_to_name || "Unknown Developer"}
                  </div>
                  <small className="muted">
                    {task.assigned_to_email || ""}
                  </small>
                </td>

                <td>
                  <span className={`priority priority-${task.priority}`}>
                    {statusLabel(task.priority)}
                  </span>
                </td>

                <td>
                  <StatusBadge value={task.status} />
                  <VerificationBadge task={task} />
                </td>

                <td>
                  <div className="due-date-cell">
                    <span>{formatDate(task.due_date)}</span>
                    {overdue && (
                      <span className="overdue-badge">Overdue</span>
                    )}
                  </div>
                </td>

                {!compact && (
                  <td>
                    <div className="action-group">
                      {onComments && (
                        <button
                          type="button"
                          className="table-action"
                          title="Comments"
                          onClick={() => onComments(task)}
                        >
                          <MessageSquare size={16} />
                        </button>
                      )}

                      {onOpenTask && (
                        <button
                          type="button"
                          className="table-action"
                          title="View task details"
                          onClick={() => onOpenTask(task)}
                        >
                          <Eye size={16} />
                        </button>
                      )}

                      {isManager &&
                        ["pending", "in_progress"].includes(task.status) &&
                        onEdit && (
                        <button
                          type="button"
                          className="table-action"
                          title="Edit task"
                          onClick={() => onEdit(task)}
                        >
                          <Pencil size={16} />
                        </button>
                      )}

                      {isDeveloper &&
                        onStatus &&
                        ["pending", "in_progress"].includes(task.status) && (
                          <select
                            className="small-select"
                            value={task.status}
                            onChange={(e) =>
                              onStatus(task, e.target.value)
                            }
                            aria-label="Change task status"
                          >
                            <option value="pending">Pending</option>
                            <option value="in_progress">In Progress</option>
                          </select>
                        )}

                      {isDeveloper &&
                        onReview &&
                        task.status === "in_progress" && (
                          <button
                            type="button"
                            className="table-action"
                            title="Submit for review"
                            onClick={() => onReview(task)}
                          >
                            <Send size={16} />
                            <span>Submit for Review</span>
                          </button>
                        )}

                      {isManager && task.status === "in_review" && (
                        <>
                          {onApprove && (
                            <button
                              type="button"
                              className="table-action"
                              title="Approve and mark task as completed"
                              onClick={() => onApprove(task)}
                            >
                              <CheckCircle2 size={16} />
                              <span>Approve</span>
                            </button>
                          )}

                          {onSendBack && (
                            <button
                              type="button"
                              className="table-action"
                              title="Send task back for changes"
                              onClick={() => onSendBack(task)}
                            >
                              <RefreshCw size={16} />
                              <span>Send Back</span>
                            </button>
                          )}
                        </>
                      )}

                      {isManager &&
                        task.status === "completed" &&
                        !(task.admin_verification_version > 0) &&
                        onReopen && (
                          <button
                            type="button"
                            className="table-action"
                            title="Reopen completed task"
                            onClick={() => onReopen(task)}
                          >
                            <RefreshCw size={16} />
                            <span>Reopen Task</span>
                          </button>
                        )}

                      {onDelete &&
                        task.status !== "completed" &&
                        !(task.admin_verification_version > 0) && (
                        <button
                          type="button"
                          className="table-action danger"
                          title="Delete task"
                          onClick={() => onDelete(task)}
                        >
                          <Trash2 size={16} />
                        </button>
                      )}
                    </div>
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}


/* ---------------- PROJECTS ---------------- */


function ProjectsView({
  projects,
  user,
  search,
  setSearch,
  onCreate,
  onDelete,
  onEdit,
}) {
  const [statusFilter, setStatusFilter] = useState("all");

  const isAdmin = user?.role === "admin";
  const canCreate = isAdmin;

  const filteredProjects = projects.filter((project) => {
    const term = search.trim().toLowerCase();

    const matchesSearch =
      !term ||
      project.name?.toLowerCase().includes(term) ||
      project.description?.toLowerCase().includes(term) ||
      project.status?.toLowerCase().includes(term);

    const matchesStatus =
      statusFilter === "all" ||
      project.status === statusFilter;

    return matchesSearch && matchesStatus;
  });

  return (
    <>
      <div className="section-heading">
        <div>
          <span className="overline">WORKSPACE</span>
          <h2>Projects</h2>
          <p>Organize and monitor your team's projects.</p>
        </div>

        {canCreate && (
          <Button onClick={onCreate}>
            <Plus size={17} />
            New project
          </Button>
        )}
      </div>

      <div className="filter-bar">
        <div className="search-box">
          <Search size={17} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search projects..."
          />
        </div>

        <div className="filter-select">
          <Filter size={16} />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter projects by status"
          >
            <option value="all">All statuses</option>
            <option value="planned">Planned</option>
            <option value="active">Active</option>
            <option value="on_hold">On hold</option>
            <option value="completed">Completed</option>
          </select>
        </div>
      </div>

      {filteredProjects.length ? (
        <div className="project-grid">
          {filteredProjects.map((project) => (
            <article className="project-card" key={project.id}>
              <div className="project-card-top">
                <div className="project-icon">
                  <FolderKanban size={22} />
                </div>
                <StatusBadge value={project.status} />
              </div>

              <h3>{project.name}</h3>

              <p>
                {project.description ||
                  "No project description provided."}
              </p>

              <div className="project-meta">
                <span>
                  <CalendarDays size={15} />
                  {formatDate(project.start_date)}
                </span>

                <span>
                  <Clock3 size={15} />
                  {formatDate(project.end_date)}
                </span>
              </div>

              <p className="muted">Manager: {project.manager_name || "Not available"}</p>
              <div className="project-card-footer">
                <span className="muted">
                  Project ID: {String(project.id).slice(0, 8)}
                </span>

                {isAdmin && (
                  <div className="action-group">
                    <button
                      type="button"
                      className="table-action"
                      onClick={() => onEdit(project)}
                    >
                      Edit
                    </button>

                    <button
                      type="button"
                      className="table-action danger"
                      title="Delete project"
                      onClick={() => onDelete(project)}
                    >
                      <Trash2 size={16} />
                    </button>
                  </div>
                )}
              </div>
            </article>
          ))}
        </div>
      ) : (
        <EmptyState
          icon={FolderKanban}
          title="No projects found"
          description="Try changing your search or status filter."
        />
      )}
    </>
  );
}


/* ---------------- USERS ---------------- */

function UsersView({ users, currentUserId, onCreate, onEdit, onUpdate, onDelete, deletingUserId }) {
  return (
    <>
      <div className="section-heading">
        <div>
          <span className="overline">ADMINISTRATION</span>
          <h2>Team members</h2>
          <p>Manage users and their workspace access.</p>
        </div>

        <Button onClick={onCreate}>
          <Plus size={17} />
          Add user
        </Button>
      </div>

      <div className="panel">
        {users.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Member</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Joined</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {users.map((person) => (
                  <tr key={person.id}>
                    <td>
                      <div className="member-cell">
                        <div className="avatar">
                          {(person.full_name || "U")
                            .slice(0, 1)
                            .toUpperCase()}
                        </div>

                        <div>
                          <strong>{person.full_name}</strong>
                          <small>{person.email}</small>
                        </div>
                      </div>
                    </td>

                    <td>{statusLabel(person.role)}</td>

                    <td>
                      <StatusBadge
                        value={
                          person.is_active === false
                            ? "inactive"
                            : "active"
                        }
                      />
                    </td>

                    <td>{formatDate(person.created_at)}</td>

                    <td>
                      <div className="action-group">
                        <button
                          type="button"
                          className="table-action"
                          onClick={() => onEdit(person)}
                          title={`Edit ${person.full_name || "user"}`}
                        >
                          <Pencil size={15} />
                          Edit
                        </button>

                        <button
                          type="button"
                          className="table-action"
                          onClick={() => onUpdate(person)}
                        >
                          {person.is_active === false
                            ? "Activate"
                            : "Deactivate"}
                        </button>

                        <button
                          type="button"
                          className="table-action danger"
                          disabled={person.id === currentUserId || person.is_active !== false || !!deletingUserId}
                          title={person.id === currentUserId ? "You cannot delete your own account" :
                            person.is_active !== false ? "Deactivate this user before deleting" :
                            "Permanently delete an unused account"}
                          onClick={() => onDelete(person)}
                        >
                          <Trash2 size={15} />
                          {deletingUserId === person.id ? "Deleting..." : "Delete"}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={Users}
            title="No users found"
            description="Create team accounts to start collaborating."
          />
        )}
      </div>
    </>
  );
}

/* ---------------- ACTIVITY ---------------- */

function ActivityView({ items }) {
  return (
    <>
      <div className="section-heading">
        <div>
          <span className="overline">WORKSPACE HISTORY</span>
          <h2>Activity</h2>
          <p>Recent actions performed in your workspace.</p>
        </div>
      </div>

      <div className="panel">
        {items.length ? (
          <div className="timeline">
            {items.map((item) => (
              <div className="timeline-item" key={item.id}>
                <div className="timeline-icon">
                  <Activity size={17} />
                </div>

                <div className="timeline-content">
                  <strong>{item.user_name || "Workspace member"}</strong>
                  <p>{item.details || statusLabel(item.action)}</p>
                  <small>
                    {formatDate(item.created_at)} ·{" "}
                    {statusLabel(item.entity_type)}
                  </small>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon={Activity}
            title="No activity recorded"
            description="Changes and updates will appear here."
          />
        )}
      </div>
    </>
  );
}

/* ---------------- MODAL ---------------- */

function Modal({ title, onClose, children }) {
  return (
    <div
      className="modal-backdrop"
      onMouseDown={(e) =>
        e.target === e.currentTarget && onClose()
      }
    >
      <section className="modal">
        <div className="modal-heading">
          <h3>{title}</h3>

          <button
            type="button"
            className="icon-button"
            onClick={onClose}
            aria-label="Close modal"
          >
            <X size={20} />
          </button>
        </div>

        {children}
      </section>
    </div>
  );
}

/* ---------------- MAIN WORKSPACE ---------------- */

export default function Home() {
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [activePage, setActivePage] = useState("dashboard");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [search, setSearch] = useState("");
  const [projectSearch, setProjectSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [priorityFilter, setPriorityFilter] = useState("all");
  const [overdueFilter, setOverdueFilter] = useState("all");
  const [dueDateSort, setDueDateSort] = useState("none");
  const [currentPage, setCurrentPage] = useState(1);

  const [dashboard, setDashboard] = useState(null);
  const [projects, setProjects] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [users, setUsers] = useState([]);
  const [activity, setActivity] = useState([]);

  const [modal, setModal] = useState("");
  const [editingProject, setEditingProject] = useState(null);
  const [editingTask, setEditingTask] = useState(null);
  const [editingUser, setEditingUser] = useState(null);
  const [deletingUserId, setDeletingUserId] = useState(null);
  const [selectedTask, setSelectedTask] = useState(null);
  const [submissionBusy, setSubmissionBusy] = useState(false);

  const [comments, setComments] = useState([]);
  const [commentText, setCommentText] = useState("");

  const [projectManagers, setProjectManagers] = useState([]);
  const [managerLoading, setManagerLoading] = useState(false);
  const [managerError, setManagerError] = useState("");
  const [managerRetry, setManagerRetry] = useState(0);

  const [projectForm, setProjectForm] = useState({
    name: "",
    description: "",
    status: "planned",
    start_date: "",
    end_date: "",
    manager_id: "",
  });

  const [taskForm, setTaskForm] = useState({
    project_id: "",
    title: "",
    description: "",
    assigned_to: "",
    priority: "medium",
    start_date: "",
    due_date: "",
  });

  const [projectDevelopers, setProjectDevelopers] = useState([]);
  const [developerLoading, setDeveloperLoading] = useState(false);

  const [progressValue, setProgressValue] = useState(0);

  const [userForm, setUserForm] = useState({
    full_name: "",
    email: "",
    password: "",
    role: "developer",
  });

  const [interviewAccess, setInterviewAccess] = useState(null);

  const hasAssignedInterview =
    interviewAccess?.userId === user?.id &&
    interviewAccess?.allowed === true;

  useEffect(() => {
    if (!user || !["project_manager", "developer"].includes(user.role)) {
      setInterviewAccess(null);
      return;
    }

    let active = true;
    let requestId = 0;

    async function loadInterviewAccess() {
      const id = ++requestId;

      try {
        const result = await interviewAccessRequest(
          "/api/hr/my-interview-access",
          { cache: "no-store" }
        );

        if (active && id === requestId) {
          setInterviewAccess({
            userId: user.id,
            allowed: result.can_access === true,
          });
        }
      } catch {
        if (active && id === requestId) {
          setInterviewAccess({
            userId: user.id,
            allowed: false,
          });
        }
      }
    }

    loadInterviewAccess();

    const timer = window.setInterval(loadInterviewAccess, 10000);

    window.addEventListener("focus", loadInterviewAccess);
    window.addEventListener(
      "taskora-interviews-changed",
      loadInterviewAccess
    );

    return () => {
      active = false;
      window.clearInterval(timer);

      window.removeEventListener("focus", loadInterviewAccess);
      window.removeEventListener(
        "taskora-interviews-changed",
        loadInterviewAccess
      );
    };
  }, [user?.id, user?.role]);

  useEffect(() => {
    if (
      ["my-interviews", "assigned-interviews"].includes(activePage) &&
      interviewAccess?.userId === user?.id &&
      !hasAssignedInterview
    ) {
      setActivePage("dashboard");
    }
  }, [activePage, interviewAccess, hasAssignedInterview, user?.id]);

  const visibleNav = useMemo(
    () =>
      NAV_ITEMS.filter((item) => {
        const roleAllowed =
          !item.roles || item.roles.includes(user?.role);

        if (!roleAllowed) return false;

        if (
          ["my-interviews", "assigned-interviews"].includes(item.id)
        ) {
          return hasAssignedInterview;
        }

        return true;
      }),
    [user, hasAssignedInterview]
  );

  /* Load all workspace information */

  const loadWorkspace = useCallback(async () => {
    if (!user || user.role === "hr") return;

    setLoading(true);
    setError("");

    const jobs = [
      ["dashboard", getDashboard, setDashboard],
      [
        "projects",
        getProjects,
        (data) => setProjects(getItems(data)),
      ],
    ];

    jobs.push([
      "tasks",
      getAllTasks,
      (data) => setTasks(getItems(data)),
    ]);

    if (user.role === "admin") {
      jobs.push([
        "users",
        getUsers,
        (data) => setUsers(getItems(data)),
      ]);
    }

    jobs.push([
      "activity",
      getActivity,
      (data) => setActivity(getItems(data)),
    ]);

    try {
      const results = await Promise.allSettled(
        jobs.map((job) => job[1]())
      );

      const failed = [];

      results.forEach((result, index) => {
        if (result.status === "fulfilled") {
          jobs[index][2](result.value);
        } else {
          failed.push(
            `${jobs[index][0]}: ${
              result.reason?.message || "Failed"
            }`
          );
        }
      });

      if (failed.length) {
        setError(failed.join(" · "));
      }
    } finally {
      setLoading(false);
    }
  }, [user]);

  /* Restore login session */

  useEffect(() => {
    let active = true;

    async function restoreSession() {
      const token = getToken();

      if (!token) {
        setAuthLoading(false);
        return;
      }

      try {
        const current = await getCurrentUser();

        if (active) {
          setUser(current.user || current);
        }
      } catch {
        clearToken();
      } finally {
        if (active) {
          setAuthLoading(false);
        }
      }
    }

    restoreSession();

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (user) loadWorkspace();
  }, [user, loadWorkspace]);

  /* Fetch every active Project Manager in this workspace, independently of the team list. */
  useEffect(() => {
    if (modal !== "project" || user?.role !== "admin") return;
    let active = true;
    setProjectManagers([]);
    setManagerLoading(true);
    setManagerError("");
    async function loadManagers() {
      try {
        const managers = [];
        for (let skip = 0; ; skip += 100) {
          const page = await getUsers({ role: "project_manager", is_active: true, limit: 100, skip });
          if (!active) return;
          const items = getItems(page);
          managers.push(...items);
          if (items.length < 100) break;
        }
        if (active) {
          const unique = [...new Map(managers.map(manager => [manager.id, manager])).values()];
          unique.sort((a, b) => a.full_name.localeCompare(b.full_name));
          setProjectManagers(unique);
          setProjectForm(previous => ({
            ...previous,
            manager_id: unique.some(manager => manager.id === previous.manager_id) ? previous.manager_id : "",
          }));
        }
      } catch (err) {
        if (active) setManagerError(err.message || "Could not load Project Managers.");
      } finally {
        if (active) setManagerLoading(false);
      }
    }
    loadManagers();
    return () => { active = false; };
  }, [modal, user?.id, user?.role, managerRetry]);

  /* Load developers for the selected project */

  useEffect(() => {
    let active = true;

    async function loadProjectDevelopers() {
      if (
        modal !== "task" ||
        !taskForm.project_id ||
        user?.role !== "project_manager"
      ) {
        setProjectDevelopers([]);
        setDeveloperLoading(false);
        return;
      }

      setDeveloperLoading(true);
      setProjectDevelopers([]);

      try {
        const result = await getProjectDevelopers(taskForm.project_id);

        if (active) {
          setProjectDevelopers(getItems(result));
        }
      } catch (err) {
        if (active) {
          setProjectDevelopers([]);
          setError(
            `Unable to load project developers: ${err.message}`
          );
        }
      } finally {
        if (active) setDeveloperLoading(false);
      }
    }

    loadProjectDevelopers();

    return () => {
      active = false;
    };
  }, [modal, taskForm.project_id, user?.role]);

  function logout() {
    clearToken();
    // Clear all company-specific state and pending requests before the next login.
    window.location.reload();
  }

  function notify(message) {
    setNotice(message);
    setError("");

    window.setTimeout(() => setNotice(""), 3500);
  }

  async function runAction(action, successMessage) {
    try {
      setError("");

      await action();
      await loadWorkspace();

      setModal("");
      notify(successMessage);
    } catch (err) {
      setError(err.message || "The operation failed.");
    }
  }

  /* Project create and edit */

  function openProjectForm(project = null) {
    setProjectManagers([]);
    setManagerError("");
    setManagerLoading(true);
    setEditingProject(project);

    setProjectForm(
      project
        ? {
            name: project.name || "",
            description: project.description || "",
            status: project.status || "planned",
            start_date: project.start_date?.slice(0, 10) || "",
            end_date: project.end_date?.slice(0, 10) || "",
            manager_id: project.manager_id || "",
          }
        : {
            name: "",
            description: "",
            status: "planned",
            start_date: "",
            end_date: "",
            manager_id: "",
          }
    );

    setModal("project");
  }

  async function saveProject(event) {
    event.preventDefault();

    const name = projectForm.name.trim();
    if (managerLoading || managerError || !projectManagers.some(manager => manager.id === projectForm.manager_id)) {
      setError("Select an active Project Manager from your workspace.");
      return;
    }

    if (name.length < 2) {
      setError("Project name must contain at least 2 characters.");
      return;
    }

    if (
      projectForm.start_date &&
      projectForm.end_date &&
      projectForm.end_date < projectForm.start_date
    ) {
      setError("Project end date cannot be earlier than its start date.");
      return;
    }

    const data = {
      name,
      description: projectForm.description.trim(),
      status: projectForm.status,
      start_date: projectForm.start_date || null,
      end_date: projectForm.end_date || null,
      manager_id: projectForm.manager_id || null,
    };

    await runAction(
      () =>
        editingProject
          ? updateProject(editingProject.id, data)
          : createProject(data),
      editingProject ? "Project updated." : "Project created."
    );
  }

  /* Task create and edit */

  function openTaskForm(task = null) {
    setEditingTask(task);

    setTaskForm(
      task
        ? {
            project_id: task.project_id || "",
            title: task.title || "",
            description: task.description || "",
            assigned_to: task.assigned_to || "",
            priority: task.priority || "medium",
            start_date: task.start_date?.slice(0, 10) || "",
            due_date: task.due_date?.slice(0, 10) || "",
          }
        : {
            project_id: projects[0]?.id || "",
            title: "",
            description: "",
            assigned_to: "",
            priority: "medium",
            start_date: "",
            due_date: "",
          }
    );

    setProjectDevelopers([]);
    setModal("task");
  }

  async function saveTask(event) {
    event.preventDefault();

    const title = taskForm.title.trim();

    if (title.length < 2) {
      setError("Task title must contain at least 2 characters.");
      return;
    }

    if (!taskForm.project_id || !taskForm.assigned_to) {
      setError("Select a project and an assigned developer.");
      return;
    }

    if (
      taskForm.start_date &&
      taskForm.due_date &&
      taskForm.due_date < taskForm.start_date
    ) {
      setError("Task due date cannot be earlier than its start date.");
      return;
    }

    const data = {
      title,
      description: taskForm.description.trim(),
      assigned_to: taskForm.assigned_to,
      priority: taskForm.priority,
      start_date: taskForm.start_date || null,
      due_date: taskForm.due_date || null,
    };

    if (editingTask) {
      await runAction(
        () => updateTask(editingTask.id, data),
        "Task updated successfully."
      );
    } else {
      await runAction(
        () =>
          createTask({
            ...data,
            project_id: taskForm.project_id,
          }),
        "Task created and assigned."
      );
    }
  }

  /* User create and edit */

  function openUserForm(person = null) {
    setEditingUser(person);

    setUserForm({
      full_name: person?.full_name || "",
      email: person?.email || "",
      password: "",
      role: person?.role || "developer",
    });

    setError("");
    setModal("user");
  }

  async function saveUser(event) {
    event.preventDefault();

    const data = {
      full_name: userForm.full_name.trim(),
      email: userForm.email.trim(),
      role: userForm.role,
    };

    if (data.full_name.length < 2) {
      setError("Full name must contain at least 2 characters.");
      return;
    }

    if (editingUser) {
      await runAction(
        () => updateUser(editingUser.id, {
          full_name: data.full_name,
          role: data.role,
        }),
        "User details updated successfully."
      );
      return;
    }

    if (!data.email) {
      setError("Enter a valid email address.");
      return;
    }

    if (userForm.password.length < 8) {
      setError("Password must contain at least 8 characters.");
      return;
    }

    await runAction(
      () => createUser({
        ...data,
        password: userForm.password,
      }),
      "User created successfully."
    );
  }

  /* Task actions */

  async function changeTaskStatus(task, status) {
    if (user?.role === "developer" && status === "in_review") {
      return submitReview(task);
    }

    await runAction(
      () => updateTask(task.id, { status }),
      "Task status updated."
    );
  }

  async function submitReview(task) {
    if (
      user?.role !== "developer" ||
      task.assigned_to !== user.id ||
      !["pending", "in_progress"].includes(task.status)
    ) {
      setError("This task cannot be submitted for review.");
      return;
    }

    setError("");
    setSubmissionBusy(false);
    setSelectedTask(task);
    setModal("submit-review");
  }

  async function saveTaskSubmission(task, data) {
    const updated = await submitTaskForReview(task.id, data);

    setTasks((previous) =>
      previous.map((item) =>
        item.id === updated.id ? updated : item
      )
    );

    setSelectedTask((previous) =>
      previous?.id === updated.id ? updated : previous
    );

    setModal("");
    notify("Completed work submitted for review.");

    loadWorkspace().catch(() => {
      setError("Submission saved. Please refresh the workspace.");
    });
  }

  async function approveTask(task) {
    if (
      !window.confirm(
        `Approve "${task.title}" and submit it for final admin verification?`
      )
    ) {
      return;
    }

    await runAction(
      () => updateTask(task.id, { status: "completed" }),
      "Task approved and sent for admin verification."
    );
  }

  async function sendTaskBack(task) {
    if (
      !window.confirm(
        `Send "${task.title}" back to the developer for changes?`
      )
    ) {
      return;
    }

    await runAction(
      () => updateTask(task.id, { status: "in_progress" }),
      "Task sent back for changes."
    );
  }

  function openTaskDetails(task) {
    setSelectedTask(task);
    setProgressValue(Number(task.progress ?? 0));
    setModal("task-details");
  }

  async function saveProgress(event) {
    event.preventDefault();

    if (!selectedTask) return;

    const value = Math.min(100, Math.max(0, Number(progressValue)));

    try {
      await updateTask(selectedTask.id, { progress: value });

      const updatedTask = {
        ...selectedTask,
        progress: value,
      };

      setSelectedTask(updatedTask);
      await loadWorkspace();
      notify("Task progress updated.");
    } catch (err) {
      setError(err.message || "Unable to update task progress.");
    }
  }

  /* Comments */

  async function openComments(task) {
    setSelectedTask(task);
    setComments([]);
    setCommentText("");
    setModal("comments");

    try {
      const data = await getComments(task.id);
      setComments(getItems(data));
    } catch (err) {
      setError(err.message || "Unable to load comments.");
    }
  }

  async function sendComment(event) {
    event.preventDefault();

    if (!commentText.trim() || !selectedTask) return;

    try {
      await addComment(selectedTask.id, commentText.trim());

      setCommentText("");

      const data = await getComments(selectedTask.id);
      setComments(getItems(data));

      await loadWorkspace();
      notify("Comment added.");
    } catch (err) {
      setError(err.message || "Unable to add comment.");
    }
  }

  /* User activation and deactivation */

  async function changeUserStatus(person) {
    await runAction(
      () =>
        updateUser(person.id, {
          is_active: person.is_active === false,
        }),
      "User status updated."
    );
  }

  async function permanentlyDeleteUser(person) {
    if (deletingUserId || person.id === user?.id || person.is_active !== false) return;
    if (!window.confirm(
      `Permanently delete ${person.full_name}? This cannot be undone. Accounts with linked work or employee history cannot be deleted.`
    )) return;
    setDeletingUserId(person.id);
    try {
      await runAction(() => deleteUser(person.id), "Unused account deleted.");
    } finally {
      setDeletingUserId(null);
    }
  }

  /* Task filtering and sorting */

  const filteredTasks = useMemo(() => {
    const term = search.trim().toLowerCase();

    let result = tasks.filter((task) => {
      const matchesText =
        !term ||
        task.title?.toLowerCase().includes(term) ||
        task.description?.toLowerCase().includes(term) ||
        task.assigned_to_name?.toLowerCase().includes(term) ||
        task.assigned_to_email?.toLowerCase().includes(term);

      const matchesStatus =
        statusFilter === "all" || task.status === statusFilter;

      const matchesPriority =
        priorityFilter === "all" || task.priority === priorityFilter;

      const overdue = isTaskOverdue(task);

      const matchesOverdue =
        overdueFilter === "all" ||
        (overdueFilter === "overdue" && overdue) ||
        (overdueFilter === "not_overdue" && !overdue);

      return (
        matchesText &&
        matchesStatus &&
        matchesPriority &&
        matchesOverdue
      );
    });

    if (dueDateSort !== "none") {
      result = [...result].sort((a, b) => {
        const dateA = a.due_date
          ? new Date(a.due_date).getTime()
          : null;

        const dateB = b.due_date
          ? new Date(b.due_date).getTime()
          : null;

        if (dateA === null && dateB === null) return 0;
        if (dateA === null) return 1;
        if (dateB === null) return -1;

        return dueDateSort === "ascending"
          ? dateA - dateB
          : dateB - dateA;
      });
    }

    return result;
  }, [
    tasks,
    search,
    statusFilter,
    priorityFilter,
    overdueFilter,
    dueDateSort,
  ]);

  const totalPages = Math.max(
    1,
    Math.ceil(filteredTasks.length / PAGE_SIZE)
  );

  const paginatedTasks = useMemo(() => {
    const start = (currentPage - 1) * PAGE_SIZE;
    return filteredTasks.slice(start, start + PAGE_SIZE);
  }, [filteredTasks, currentPage]);

  useEffect(() => {
    setCurrentPage(1);
  }, [
    search,
    statusFilter,
    priorityFilter,
    overdueFilter,
    dueDateSort,
  ]);

  useEffect(() => {
    if (currentPage > totalPages) {
      setCurrentPage(totalPages);
    }
  }, [currentPage, totalPages]);

  const canManageTasks = user?.role === "project_manager";

  if (authLoading) {
    return (
      <main className="loading-screen">
        <Loader2 className="spin" size={32} />
        <p>Loading your workspace...</p>
      </main>
    );
  }

  if (user?.role === "hr") {
    return <HRWorkspace key={user.id} user={user} onLogout={logout} />;
  }

  if (!user) {
    return (
      <AuthScreen
        onAuthenticated={(current) => setUser(current)}
      />
    );
  }

  const firstTaskNumber =
    filteredTasks.length === 0
      ? 0
      : (currentPage - 1) * PAGE_SIZE + 1;

  const lastTaskNumber = Math.min(
    currentPage * PAGE_SIZE,
    filteredTasks.length
  );

  return (
    <main className="workspace">
      {sidebarOpen && (
        <button
          className="mobile-overlay"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation"
        />
      )}

      <aside
        className={`sidebar ${
          sidebarOpen ? "sidebar-open" : ""
        }`}
      >
        <div className="sidebar-brand">
          <div className="brand-mark">
            <FolderKanban size={23} />
          </div>

          <span>Taskora</span>

          <button
            type="button"
            className="sidebar-close icon-button"
            onClick={() => setSidebarOpen(false)}
          >
            <X />
          </button>
        </div>

        <div className="workspace-label">WORKSPACE</div>

        <nav className="sidebar-nav">
          {visibleNav.map((item) => {
            const Icon = item.icon;

            return (
              <button
                type="button"
                key={item.id}
                className={`nav-item ${
                  activePage === item.id ? "nav-active" : ""
                }`}
                onClick={() => {
                  setActivePage(item.id);
                  setSidebarOpen(false);
                  setSearch("");
                  setProjectSearch("");
                  setError("");
                }}
              >
                <Icon size={19} />
                <span>{item.id === "employee-availability" && user?.role === "developer" ? "My Availability" : item.label}</span>

                {activePage === item.id && (
                  <span className="nav-indicator" />
                )}
              </button>
            );
          })}
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-help">
            <ShieldCheck size={21} />
            <div>
              <strong>Secure workspace</strong>
              <small>Role-based access enabled</small>
            </div>
          </div>

          <button
            type="button"
            className="nav-item logout-item"
            onClick={logout}
          >
            <LogOut size={18} />
            <span>Sign out</span>
          </button>

          <div className="sidebar-version">
            TASKORA · v1.0.0
          </div>
        </div>
      </aside>

      <section className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="mobile-menu icon-button"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu />
            </button>

            <div>
              <span className="breadcrumb">{user.company_name || "Workspace"} / </span>
              <strong>{statusLabel(activePage)}</strong>
            </div>
          </div>

          <div className="topbar-right">
            <button
              type="button"
              className="icon-button refresh-button"
              title="Refresh workspace"
              onClick={loadWorkspace}
            >
              <RefreshCw size={18} />
            </button>
            <NotificationCenter
  key={user.id}
  user={user}
  projects={projects}
/>

            <div className="topbar-user">
              <CurrentEmployeeAvatar
                key={user.id}
                user={user}
                size={36}
              />

              <div>
                <strong>{user.full_name}</strong>
                <small>{statusLabel(user.role)}</small>
              </div>
            </div>
          </div>
        </header>

        <div className="content">
          {error && (
            <div className="alert alert-error page-alert">
              <AlertCircle size={17} />
              {error}

              <button
                type="button"
                onClick={() => setError("")}
              >
                <X size={16} />
              </button>
            </div>
          )}

          {notice && (
            <div className="alert alert-success page-alert">
              <CheckCircle2 size={17} />
              {notice}
            </div>
          )}

          {loading && (
            <div className="loading-line">
              <Loader2 className="spin" size={16} />
              Updating workspace data...
            </div>
          )}

          {activePage === "employee-directory" && user.role === "admin" && (
            <EmployeeDirectory key={user.id} user={user} />
          )}

          {activePage === "clients" && user.role === "admin" && (
            <ClientManagement
              key={user.id}
              user={user}
              projects={projects}
            />
          )}

          {activePage === "employee-performance" && user.role === "admin" && (
            <EmployeePerformance key={user.id} user={user} />
          )}

          {activePage === "my-interviews" &&
            user.role === "project_manager" &&
            hasAssignedInterview && (
            <RecruitmentWorkspace
              user={user}
              activeTab="interviews"
            />
          )}

          {activePage === "dashboard" && (
            <DashboardView
              data={dashboard}
              user={user}
              projects={projects}
              tasks={tasks}
              onOpenTask={openTaskDetails}
            />
          )}

          {((activePage === "hr-management" && user.role === "admin") ||
            (activePage === "recruitment" && user.role === "project_manager") ||
            (activePage === "assigned-interviews" &&
              user.role === "developer" &&
              hasAssignedInterview)) && (
            <RecruitmentWorkspace key={user.id} user={user} />
          )}

          {activePage === "finance" && user.role === "admin" && (
            <FinanceWorkspace key={user.id} />
          )}

          {activePage === "daily-planner" && user?.role === "admin" && (
            <AdminDailyPlanner key={user.id} />
          )}

          {activePage === "employee-availability" &&
              ["admin", "project_manager", "developer"].includes(user?.role) && (
                <EmployeeAvailability key={user.id} user={user} />
              )}

              {activePage === "meetings" &&
              ["admin", "project_manager", "developer"].includes(user?.role) && (
                <MeetingScheduler key={user.id} user={user} />
              )}

              {activePage === "projects" && (
            <ProjectsView
              projects={projects}
              user={user}
              search={projectSearch}
              setSearch={setProjectSearch}
              onCreate={() => openProjectForm()}
              onEdit={openProjectForm}
              onDelete={(project) => {
                if (
                  window.confirm(
                    `Delete project "${project.name}"?`
                  )
                ) {
                  runAction(
                    () => deleteProject(project.id),
                    "Project deleted."
                  );
                }
              }}
            />
          )}

          {activePage === "tasks" && (
            <>
              <div className="section-heading">
                <div>
                  <span className="overline">WORK MANAGEMENT</span>
                  <h2>Tasks</h2>
                  <p>Track assignments, deadlines and progress.</p>
                </div>

                {canManageTasks && (
                  <Button onClick={() => openTaskForm()}>
                    <Plus size={17} />
                    Create task
                  </Button>
                )}
              </div>

              <div className="filter-bar">
                <div className="search-box">
                  <Search size={17} />
                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search tasks or developers..."
                  />
                </div>

                <div className="filter-select">
                  <Filter size={16} />
                  <select
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    aria-label="Filter by status"
                  >
                    <option value="all">All statuses</option>
                    <option value="pending">Pending</option>
                    <option value="in_progress">In progress</option>
                    <option value="in_review">In review</option>
                    <option value="completed">Completed</option>
                  </select>
                </div>

                <div className="filter-select">
                  <Filter size={16} />
                  <select
                    value={priorityFilter}
                    onChange={(e) => setPriorityFilter(e.target.value)}
                    aria-label="Filter by priority"
                  >
                    <option value="all">All priorities</option>
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="critical">Critical</option>
                  </select>
                </div>

                <div className="filter-select">
                  <AlertCircle size={16} />
                  <select
                    value={overdueFilter}
                    onChange={(e) => setOverdueFilter(e.target.value)}
                    aria-label="Filter overdue tasks"
                  >
                    <option value="all">All deadlines</option>
                    <option value="overdue">Overdue only</option>
                    <option value="not_overdue">Not overdue</option>
                  </select>
                </div>

                <div className="filter-select">
                  <CalendarDays size={16} />
                  <select
                    value={dueDateSort}
                    onChange={(e) => setDueDateSort(e.target.value)}
                    aria-label="Sort by due date"
                  >
                    <option value="none">Default order</option>
                    <option value="ascending">
                      Due date: earliest first
                    </option>
                    <option value="descending">
                      Due date: latest first
                    </option>
                  </select>
                </div>
              </div>

              <section className="panel">
                <TaskBoardSwitcher
                  key={user.id}
                  tasks={filteredTasks}
                  projects={projects}
                  userRole={user.role}
                  loading={loading && tasks.length === 0}
                  onStatus={
                    user.role === "developer" || canManageTasks
                      ? changeTaskStatus
                      : null
                  }
                  onReview={
                    user.role === "developer" ? submitReview : null
                  }
                  onApprove={canManageTasks ? approveTask : null}
                  onSendBack={canManageTasks ? sendTaskBack : null}
                  onOpenTask={openTaskDetails}
                  onComments={
                    user.role === "project_manager" ||
                    user.role === "developer"
                      ? openComments
                      : null
                  }
                >
                <TaskTable
                  tasks={paginatedTasks}
                  userRole={user.role}
                  loading={loading && tasks.length === 0}
                  onStatus={
                    user.role === "developer" || canManageTasks
                      ? changeTaskStatus
                      : null
                  }
                  onReview={
                    user.role === "developer" ? submitReview : null
                  }
                  onApprove={
                    canManageTasks ? approveTask : null
                  }
                  onSendBack={
                    canManageTasks ? sendTaskBack : null
                  }
                  onEdit={
                    canManageTasks
                      ? (task) => openTaskForm(task)
                      : null
                  }
                  onDelete={
                    canManageTasks
                      ? (task) => {
                          if (
                            window.confirm(
                              `Delete task "${task.title}"?`
                            )
                          ) {
                            runAction(
                              () => deleteTask(task.id),
                              "Task deleted."
                            );
                          }
                        }
                      : null
                  }
                  onComments={(user?.role === "project_manager" || user?.role === "developer") ? openComments : null}
                  onOpenTask={openTaskDetails}
                />

                <div className="pagination-bar">
                  <span>
                    Showing {firstTaskNumber}–{lastTaskNumber} of{" "}
                    {filteredTasks.length} tasks
                  </span>

                  <div className="pagination-controls">
                    <Button
                      type="button"
                      variant="secondary"
                      disabled={currentPage <= 1}
                      onClick={() =>
                        setCurrentPage((page) => Math.max(1, page - 1))
                      }
                    >
                      Previous
                    </Button>

                    <span className="pagination-page">
                      Page {currentPage} of {totalPages}
                    </span>

                    <Button
                      type="button"
                      variant="secondary"
                      disabled={currentPage >= totalPages}
                      onClick={() =>
                        setCurrentPage((page) =>
                          Math.min(totalPages, page + 1)
                        )
                      }
                    >
                      Next
                    </Button>
                  </div>
                </div>
                </TaskBoardSwitcher>
              </section>
            </>
          )}

          {activePage === "users" && user.role === "admin" && (
            <UsersView
              users={users}
              currentUserId={user.id}
              deletingUserId={deletingUserId}
              onDelete={permanentlyDeleteUser}
              onCreate={() => openUserForm()}
              onEdit={openUserForm}
              onUpdate={changeUserStatus}
            />
          )}

          {activePage === "attendance" && (
            <AttendancePanel key={user.id} user={user} />
          )}

          {activePage === "leave" && (
            <LeavePanel key={user.id} user={user} />
          )}

          {activePage === "daily-reports" && (
            <DailyReports
              key={user.id}
              user={user}
              projects={projects}
            />
          )}

          {activePage === "time-tracking" && (
            <TaskTimeTracking
              key={user.id}
              user={user}
              projects={projects}
              tasks={tasks}
            />
          )}

          {activePage === "personal-todos" && (
            <PersonalTodos key={user.id} />
          )}

          {activePage === "activity" && (
            <ActivityView items={activity} />
          )}

          {activePage === "profile" && (
            <>
              <div className="section-heading">
                <div>
                  <span className="overline">ACCOUNT SETTINGS</span>
                  <h2>My profile</h2>
                  <p>
                    Your account information and workspace access.
                  </p>
                </div>
              </div>

              <section className="panel profile-card">
                <MyEmployeePhoto key={user.id} user={user} />

                <Button variant="secondary" onClick={logout}>
                  <LogOut size={17} />
                  Sign out
                </Button>
              </section>
            </>
          )}
        </div>
      </section>

      {/* PROJECT FORM */}

      {modal === "project" && (
        <Modal
          title={editingProject ? "Edit project" : "Create project"}
          onClose={() => setModal("")}
        >
          <form className="modal-form" onSubmit={saveProject}>
            <label className="field">
              <span>Project name</span>
              <input
                value={projectForm.name}
                onChange={(e) =>
                  setProjectForm({
                    ...projectForm,
                    name: e.target.value,
                  })
                }
                required
                minLength={2}
                maxLength={150}
              />
            </label>

            <label className="field">
              <span>Description</span>
              <textarea
                value={projectForm.description}
                onChange={(e) =>
                  setProjectForm({
                    ...projectForm,
                    description: e.target.value,
                  })
                }
                rows={3}
              />
            </label>

            <label className="field">
              <span>Status</span>
              <select
                value={projectForm.status}
                onChange={(e) =>
                  setProjectForm({
                    ...projectForm,
                    status: e.target.value,
                  })
                }
              >
                <option value="planned">Planned</option>
                <option value="active">Active</option>
                <option value="on_hold">On hold</option>
                <option value="completed">Completed</option>
              </select>
            </label>

            <div className="form-grid">
              <label className="field">
                <span>Start date</span>
                <input
                  type="date"
                  value={projectForm.start_date}
                  onChange={(e) =>
                    setProjectForm({
                      ...projectForm,
                      start_date: e.target.value,
                    })
                  }
                />
              </label>

              <label className="field">
                <span>End date</span>
                <input
                  type="date"
                  value={projectForm.end_date}
                  min={projectForm.start_date || undefined}
                  onChange={(e) =>
                    setProjectForm({
                      ...projectForm,
                      end_date: e.target.value,
                    })
                  }
                />
              </label>
            </div>

            <label className="field">
              <span>Project manager</span>
              <select
                value={projectForm.manager_id}
                onChange={(e) => setProjectForm(previous => ({
                  ...previous, manager_id: e.target.value,
                }))}
                disabled={managerLoading || !!managerError || projectManagers.length === 0}
                required
              >
                <option value="">
                  {managerLoading ? "Loading project managers..." : "Select a project manager"}
                </option>
                {projectManagers.map(manager => (
                  <option key={manager.id} value={manager.id}>
                    {manager.full_name} ({manager.email})
                  </option>
                ))}
              </select>
              {!managerLoading && !managerError && projectManagers.length === 0 && (
                <small>No active Project Managers. Add one under Team members first.</small>
              )}
              {!managerLoading && !managerError && editingProject?.manager_id &&
                !projectManagers.some(manager => manager.id === editingProject.manager_id) && (
                <small>The previous manager is no longer active or eligible. Select a new manager.</small>
              )}
              {managerError && (
                <div className="alert alert-error">
                  {managerError}
                  <button type="button" className="table-action" onClick={() => setManagerRetry(value => value + 1)}>Retry</button>
                </div>
              )}
            </label>

<div className="modal-actions">
              <Button
                type="button"
                variant="secondary"
                onClick={() => setModal("")}
              >
                Cancel
              </Button>

              <Button type="submit" disabled={managerLoading || !!managerError || !projectManagers.some(manager => manager.id === projectForm.manager_id)}>
                {editingProject ? "Save changes" : "Create project"}
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {/* TASK CREATE / EDIT FORM */}

      {modal === "task" && (
        <Modal
          title={editingTask ? "Edit task" : "Create and assign task"}
          onClose={() => {
            setModal("");
            setProjectDevelopers([]);
            setEditingTask(null);
          }}
        >
          <form className="modal-form" onSubmit={saveTask}>
            <label className="field">
              <span>Project</span>
              <select
                value={taskForm.project_id}
                onChange={(e) =>
                  setTaskForm({
                    ...taskForm,
                    project_id: e.target.value,
                    assigned_to: "",
                  })
                }
                required
                disabled={Boolean(editingTask)}
              >
                <option value="">Select a project</option>
                {projects.map((project) => (
                  <option key={project.id} value={project.id}>
                    {project.name}
                  </option>
                ))}
              </select>
            </label>

            <label className="field">
              <span>Task title</span>
              <input
                value={taskForm.title}
                onChange={(e) =>
                  setTaskForm({
                    ...taskForm,
                    title: e.target.value,
                  })
                }
                required
                minLength={2}
                maxLength={200}
              />
            </label>

            {canManageTasks && !editingTask && (
              <TaskDescriptionAssistant
                title={taskForm.title}
                description={taskForm.description}
                onApply={(draft, draftTitle) =>
                  setTaskForm((previous) =>
                    previous.title.trim() === draftTitle
                      ? { ...previous, description: draft }
                      : previous
                  )
                }
              />
            )}

            <label className="field">
              <span>Description</span>
              <textarea
                rows={3}
                value={taskForm.description}
                onChange={(e) =>
                  setTaskForm({
                    ...taskForm,
                    description: e.target.value,
                  })
                }
              />
            </label>

            <label className="field">
              <span>Assign Developer</span>
              <select
                value={taskForm.assigned_to}
                onChange={(e) =>
                  setTaskForm({
                    ...taskForm,
                    assigned_to: e.target.value,
                  })
                }
                required
                disabled={
                  developerLoading ||
                  !taskForm.project_id ||
                  !projectDevelopers.length
                }
              >
                <option value="">
                  {!taskForm.project_id
                    ? "Select a project first"
                    : developerLoading
                      ? "Loading developers..."
                      : projectDevelopers.length
                        ? "Select a developer"
                        : "No active developers in this project"}
                </option>

                {projectDevelopers.map((developer) => (
                  <option key={developer.id} value={developer.id}>
                    {developer.full_name} ({developer.email})
                  </option>
                ))}
              </select>

              <small className="muted">
                Only developers assigned to this project are listed.
              </small>
            </label>

            <div className="form-grid">
              <label className="field">
                <span>Priority</span>
                <select
                  value={taskForm.priority}
                  onChange={(e) =>
                    setTaskForm({
                      ...taskForm,
                      priority: e.target.value,
                    })
                  }
                >
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                  <option value="critical">Critical</option>
                </select>
              </label>

              <label className="field">
                <span>Start date</span>
                <input
                  type="date"
                  value={taskForm.start_date}
                  onChange={(e) =>
                    setTaskForm({
                      ...taskForm,
                      start_date: e.target.value,
                    })
                  }
                />
              </label>
            </div>

            <label className="field">
              <span>Due date</span>
              <input
                type="date"
                value={taskForm.due_date}
                min={taskForm.start_date || undefined}
                onChange={(e) =>
                  setTaskForm({
                    ...taskForm,
                    due_date: e.target.value,
                  })
                }
              />
            </label>

            <div className="modal-actions">
              <Button
                type="button"
                variant="secondary"
                onClick={() => {
                  setModal("");
                  setProjectDevelopers([]);
                  setEditingTask(null);
                }}
              >
                Cancel
              </Button>

              <Button
                type="submit"
                disabled={
                  developerLoading ||
                  !taskForm.project_id ||
                  !taskForm.assigned_to
                }
              >
                {editingTask ? "Save changes" : "Create task"}
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {/* USER FORM */}

      {modal === "user" && (
        <Modal
          title={editingUser ? "Edit team member" : "Add team member"}
          onClose={() => {
            setModal("");
            setEditingUser(null);
          }}
        >
          <form className="modal-form" onSubmit={saveUser}>
            <label className="field">
              <span>Full name</span>
              <input
                value={userForm.full_name}
                onChange={(e) =>
                  setUserForm({
                    ...userForm,
                    full_name: e.target.value,
                  })
                }
                minLength={2}
                maxLength={100}
                required
              />
            </label>

            <label className="field">
              <span>Email</span>
              <input
                type="email"
                value={userForm.email}
                onChange={(e) =>
                  setUserForm({
                    ...userForm,
                    email: e.target.value,
                  })
                }
                readOnly={Boolean(editingUser)}
                required
              />
              {editingUser && (
                <small className="muted">
                  Email address cannot be changed from this form.
                </small>
              )}
            </label>

            {!editingUser && (
              <label className="field">
                <span>Temporary password</span>
                <input
                  type="password"
                  minLength={8}
                  maxLength={128}
                  value={userForm.password}
                  onChange={(e) =>
                    setUserForm({
                      ...userForm,
                      password: e.target.value,
                    })
                  }
                  required
                />
              </label>
            )}

            <label className="field">
              <span>Role</span>
              <select
                value={userForm.role}
                onChange={(e) =>
                  setUserForm({
                    ...userForm,
                    role: e.target.value,
                  })
                }
              >
                <option value="developer">Developer</option>
                <option value="project_manager">Project Manager</option>
                <option value="hr">HR</option>
                <option value="admin">Admin</option>
              </select>
            </label>

            <div className="modal-actions">
              <Button
                type="button"
                variant="secondary"
                onClick={() => {
                  setModal("");
                  setEditingUser(null);
                }}
              >
                Cancel
              </Button>
              <Button type="submit">
                {editingUser ? "Save changes" : "Create user"}
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {/* TASK DETAILS */}

      {modal === "submit-review" &&
        selectedTask &&
        user.role === "developer" && (
        <Modal
          title={`Submit completed work - ${selectedTask.title}`}
          onClose={() => {
            if (!submissionBusy) setModal("");
          }}
        >
          <div className="modal-form">
            <TaskAttachments
              key={`submit-${user.id}-${selectedTask.id}`}
              task={selectedTask}
              user={user}
            />

            <TaskSubmissionForm
              key={selectedTask.id}
              onSubmit={(data) =>
                saveTaskSubmission(selectedTask, data)
              }
              onBusyChange={setSubmissionBusy}
              onCancel={() => setModal("")}
            />
          </div>
        </Modal>
      )}

      {modal === "task-details" && selectedTask && (
        <Modal
          title="Task Details"
          onClose={() => setModal("")}
        >
          <div className="modal-form">
            <div className="profile-details">
              <div>
                <span>Task ID</span>
                <strong>{selectedTask.id || "Not available"}</strong>
              </div>

              <div>
                <span>Task title</span>
                <strong>{selectedTask.title || "Not available"}</strong>
              </div>

              <div>
                <span>Description</span>
                <strong>
                  {selectedTask.description || "No description"}
                </strong>
              </div>

              <div>
                <span>Assigned project</span>
                <strong>
                  {projects.find(
                    (project) =>
                      String(project.id) ===
                      String(selectedTask.project_id)
                  )?.name ||
                    selectedTask.project_name ||
                    "Not available"}
                </strong>
              </div>

              <div>
                <span>Assigned developer</span>
                <strong>
                  {selectedTask.assigned_to_name || "Not available"}
                </strong>
              </div>

              <div>
                <span>Developer email</span>
                <strong>
                  {selectedTask.assigned_to_email || "Not available"}
                </strong>
              </div>

              <div>
                <span>Priority</span>
                <strong>{statusLabel(selectedTask.priority || "")}</strong>
              </div>

              <div>
                <span>Status</span>
                <strong>{statusLabel(selectedTask.status || "")}</strong>
              </div>

              <div>
                <span>Start date</span>
                <strong>{formatDate(selectedTask.start_date)}</strong>
              </div>

              <div>
                <span>Due date</span>
                <strong>{formatDate(selectedTask.due_date)}</strong>
              </div>

              <div>
                <span>Created date</span>
                <strong>{formatDate(selectedTask.created_at)}</strong>
              </div>

              <div>
                <span>Updated date</span>
                <strong>{formatDate(selectedTask.updated_at)}</strong>
              </div>

              <div>
                <span>Deadline status</span>
                <strong>
                  {isTaskOverdue(selectedTask)
                    ? "Overdue"
                    : "Not overdue"}
                </strong>
              </div>

              <div>
                <span>Progress</span>
                <strong>{Number(selectedTask.progress ?? 0)}%</strong>
              </div>
            </div>

            <TaskAttachments
              key={`${user.id}-${selectedTask.id}`}
              task={selectedTask}
              user={user}
            />

            <TaskSubmissionHistory
              key={`submissions-${user.id}-${selectedTask.id}`}
              task={selectedTask}
            />

            {user.role === "developer" &&
              selectedTask.assigned_to === user.id &&
              ["pending", "in_progress"].includes(selectedTask.status) && (
                <Button
                  type="button"
                  onClick={() => submitReview(selectedTask)}
                >
                  <Send size={16} />
                  Submit for Review
                </Button>
              )}

            {user.role === "project_manager" &&
              selectedTask.status === "in_review" &&
              selectedTask.submitted_for_review && (
                <div className="modal-actions">
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={() => sendTaskBack(selectedTask)}
                  >
                    Request changes
                  </Button>

                  <Button
                    type="button"
                    onClick={() => approveTask(selectedTask)}
                  >
                    Approve and send to Admin
                  </Button>
                </div>
              )}

            <TaskVerificationPanel
              key={`verification-${user.id}-${selectedTask.id}`}
              task={selectedTask}
              user={user}
              onSaved={async (updated) => {
                setSelectedTask((previous) =>
                  previous?.id === updated.id ? updated : previous
                );
                await loadWorkspace();
              }}
            />

            {user.role === "developer" &&
              ["pending", "in_progress"].includes(selectedTask.status) && (
                <form onSubmit={saveProgress}>
                  <label className="field">
                    <span>Update progress (%)</span>
                    <input
                      type="number"
                      min="0"
                      max="100"
                      step="1"
                      value={progressValue}
                      onChange={(e) =>
                        setProgressValue(e.target.value)
                      }
                      required
                    />
                  </label>

                  <Button type="submit">
                    Save progress
                  </Button>
                </form>
              )}

            <div className="modal-actions">
              {(user.role === "project_manager" || user.role === "developer") && (
                <Button
                  variant="secondary"
                  onClick={() => openComments(selectedTask)}
                >
                  <MessageSquare size={16} />
                  View comments
                </Button>
              )}

              <Button onClick={() => setModal("")}>Close</Button>
            </div>
          </div>
        </Modal>
      )}

      {/* COMMENTS */}

      {modal === "comments" &&
        selectedTask &&
        (user.role === "project_manager" || user.role === "developer") && (
        <Modal
          title={`Comments · ${selectedTask.title}`}
          onClose={() => setModal("")}
        >
          <div className="comments-list">
            {comments.length ? (
              comments.map((comment) => (
                <div className="comment-item" key={comment.id}>
                  <div className="avatar">
                    {(comment.user_name || "U")
                      .slice(0, 1)
                      .toUpperCase()}
                  </div>

                  <div>
                    <strong>{comment.user_name || "Member"}</strong>
                    <p>{comment.content}</p>
                    <small>{formatDate(comment.created_at)}</small>
                  </div>
                </div>
              ))
            ) : (
              <EmptyState
                icon={MessageSquare}
                title="No comments yet"
                description="Start the conversation on this task."
              />
            )}
          </div>

          <form className="comment-form" onSubmit={sendComment}>
            <textarea
              rows={2}
              value={commentText}
              onChange={(e) => setCommentText(e.target.value)}
              placeholder="Write a comment..."
              required
            />

            <Button type="submit" disabled={!commentText.trim()}>
              <Send size={16} />
              Send
            </Button>
          </form>
        </Modal>
      )}
    </main>
  );
}
