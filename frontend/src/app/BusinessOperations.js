"use client";
import { Bell as HRBellIcon, RefreshCw as HRRefreshIcon } from "lucide-react";

import {
  LayoutDashboard,
  FolderKanban,
  CalendarCheck,
  Menu,
  X,
} from "lucide-react";

import { useEffect, useRef, useState } from "react";
import {
  Users, BriefcaseBusiness, CalendarDays, UserPlus,
  ClipboardList, Receipt, RefreshCw, Plus,
  LogOut, Printer, IndianRupee,
} from "lucide-react";

import { apiRequest } from "../lib/api";
import styles from "./BusinessOperations.module.css";
import MeetingScheduler from "./MeetingScheduler";
import EmployeeAvailability from "./EmployeeAvailability";
import { AttendancePanel } from "./EmployeeManagement";
import PersonalTodos from "./PersonalTodos";
import { MyEmployeePhoto } from "./EmployeeAvatar";

const HR = "/api/hr";
const FIN = "/api/finance";
const LIMIT = 50;

const pretty = (value) =>
  String(value ?? "").replace(/_/g, " ");

function todayIST() {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

function dateTime(value) {
  if (!value) return "Not set";

  return new Date(value).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function money(value, currency = "INR") {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency,
  }).format(Number(value || 0));
}

function request(url, method, payload) {
  return apiRequest(url, {
    method,
    body: JSON.stringify(payload),
  });
}

const field = (name, label, type = "text", extra = {}) => ({
  name, label, type, required: true, ...extra,
});

const choices = (values) =>
  values.map((value) => ({ value, label: pretty(value) }));

const select = (name, label, options, required = true) =>
  field(name, label, "select", { options, required });

const options = (items = [], label = "name") =>
  items.map((item) => ({
    value: String(item.id),
    label: item[label],
  }));

function Badge({ value }) {
  return (
    <span className={styles.badge} data-status={value}>
      {pretty(value)}
    </span>
  );
}

function Stat({ label, value }) {
  return (
    <div className={styles.stat}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function ActionForm({ config, onClose, onSaved }) {
  const ref = useRef(null);
  const requestId = useRef(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [aiBusy, setAiBusy] = useState(false);
  const [aiError, setAiError] = useState("");
  const [aiNotice, setAiNotice] = useState("");

  const [values, setValues] = useState(() =>
    Object.fromEntries(config.fields.map((item) => [
      item.name,
      config.initial?.[item.name] ??
      item.initial ??
      (item.type === "checkbox" ? false : ""),
    ]))
  );

  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      ref.current?.querySelector("input,select,textarea")
        ?.focus({ preventScroll: true });

      ref.current?.scrollIntoView({
        behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "auto" : "smooth",
        block: "start",
      });
    });

    return () => cancelAnimationFrame(frame);
  }, []);

  async function generateLeaveReason() {
    if (!values.leave_type) {
      setAiError("Select a leave type first.");
      return;
    }

    if (busy || aiBusy) return;

    if (
      String(values.reason || "").trim() &&
      !window.confirm("Replace the existing reason with an AI draft?")
    ) return;

    setAiBusy(true);
    setAiError("");
    setAiNotice("");

    try {
      const result = await request(
        "/api/leave/application-draft",
        "POST",
        { leave_type: values.leave_type }
      );

      if (typeof result.draft !== "string" || !result.draft.trim()) {
        throw new Error("Gemini did not return a leave draft.");
      }

      setValues((previous) => ({
        ...previous,
        reason: result.draft,
      }));

      setAiNotice("AI draft generated. Review and edit it before saving.");

    } catch (err) {
      setAiError(err.message || "Unable to generate AI leave reason.");
    } finally {
      setAiBusy(false);
    }
  }

  async function submit(event) {
    event.preventDefault();

    if (busy || aiBusy) return;

    setBusy(true);
    setError("");

    try {
      const payload = { ...config.extra };

      for (const item of config.fields) {
        let value = values[item.name];

        if (item.type === "checkbox") {
          value = Boolean(value);
        } else if (item.type === "datetime-local" && value) {
          value = `${value.slice(0, 16)}:00+05:30`;
        } else if (typeof value === "string") {
          value = value.trim() || null;
        }

        payload[item.name] = value;
      }

      if (config.idempotent) {
        if (!requestId.current) {
          requestId.current = crypto.randomUUID();
        }

        payload.request_id = requestId.current;
      }

      await request(config.url, config.method || "POST", payload);
      onSaved();

    } catch (err) {
      setError(err.message || "Unable to save record.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section ref={ref} className={`${styles.panel} ${styles.formPanel}`}>
      <h2>{config.title}</h2>

      {error && <div role="alert" className={styles.error}>{error}</div>}

      <form onSubmit={submit}>
        <div className={styles.formGrid}>
          {config.fields.map((item) => {
            const change = (value) => setValues((previous) => {
              const next = {
                ...previous,
                [item.name]: value,
                ...(item.reset ? { [item.reset]: "" } : {}),
              };
              return config.onFieldChange ? config.onFieldChange(item.name, next) : next;
            });

            const availableOptions =
              typeof item.options === "function"
                ? item.options(values)
                : item.options || [];

            if (item.type === "checkbox") {
              return (
                <label key={item.name} className={styles.checkbox}>
                  <input
                    type="checkbox"
                    checked={Boolean(values[item.name])}
                    onChange={(e) => change(e.target.checked)}
                  />
                  {item.label}
                </label>
              );
            }

            return (
              <label
                key={item.name}
                className={item.type === "textarea" ? styles.full : ""}
              >
                {item.label}{item.required ? " *" : ""}

                {item.type === "select" ? (
                  <select
                    disabled={aiBusy && item.name === "leave_type"}
                    required={item.required}
                    value={values[item.name]}
                    onChange={(e) => change(e.target.value)}
                  >
                    <option value="">Select {item.label}</option>
                    {availableOptions.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                ) : item.type === "textarea" ? (
                  <textarea
                    disabled={aiBusy && item.name === "reason"}
                    rows={4}
                    required={item.required}
                    value={values[item.name]}
                    onChange={(e) => change(e.target.value)}
                    maxLength={item.maxLength || 5000}
                  />
                ) : (
                  <input
                    type={item.type}
                    readOnly={item.readOnly}
                    required={item.required}
                    value={values[item.name]}
                    min={item.type === "number" ? item.min ?? 0 : undefined}
                    max={item.max}
                    step={item.step || (item.type === "number" ? "1" : undefined)}
                    maxLength={item.maxLength}
                    onChange={(e) => change(e.target.value)}
                  />
                )}
              </label>
            );
          })}
        </div>

        {config.aiLeave && (
          <div className={styles.aiTools}>
            <button
              type="button"
              className={styles.aiButton}
              disabled={busy || aiBusy || !values.leave_type}
              onClick={generateLeaveReason}
            >
              {aiBusy ? "Generating with Gemini..." : "Gemini AI - Generate Leave Reason"}
            </button>

            {!values.leave_type && (
              <p>Select a leave type to enable Gemini AI.</p>
            )}

            {aiError && (
              <p role="alert" className={styles.aiError}>{aiError}</p>
            )}

            {aiNotice && (
              <p role="status" className={styles.aiNotice}>{aiNotice}</p>
            )}
          </div>
        )}

        <div className={styles.actions}>
          <button
            type="button"
            className={styles.secondary}
            disabled={busy || aiBusy}
            onClick={onClose}
          >
            Cancel
          </button>

          <button type="submit" className={styles.primary} disabled={busy || aiBusy}>
            {busy ? "Saving..." : "Save"}
          </button>
        </div>
      </form>
    </section>
  );
}

function Record({ title, status, children, actions }) {
  return (
    <article className={styles.record}>
      <div className={styles.recordHeader}>
        <h3>{title}</h3>
        {status && <Badge value={status} />}
      </div>

      <div className={styles.details}>{children}</div>

      {actions && <div className={styles.actions}>{actions}</div>}
    </article>
  );
}

function Info({ label, value }) {
  return (
    <div className={styles.info}>
      <span>{label}</span>
      <strong>{value ?? "Not provided"}</strong>
    </div>
  );
}

function Button({ children, onClick, primary = false, disabled = false }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={primary ? styles.primary : styles.secondary}
    >
      {children}
    </button>
  );
}

function Pagination({ page, total, loading, change }) {
  return (
    <div className={styles.pagination}>
      <Button disabled={page === 0 || loading} onClick={() => change(page - 1)}>
        Previous
      </Button>

      <span>Page {page + 1} | {total} records</span>

      <Button
        disabled={(page + 1) * LIMIT >= total || loading}
        onClick={() => change(page + 1)}
      >
        Next
      </Button>
    </div>
  );
}

export function RecruitmentWorkspace({ user, activeTab, refreshSignal = 0 }) {
  const admin = user.role === "admin";
  const hr = user.role === "hr";
  const pm = user.role === "project_manager";
  const manage = admin || hr;

  const [localTab, setTab] = useState(
    user.role === "developer" ? "interviews" : "hiring"
  );

  const tab = activeTab ?? (pm ? "hiring" : localTab);

  const [data, setData] = useState(null);
  const [leave, setLeave] = useState([]);
  const [leaveError, setLeaveError] = useState("");
  const [form, setForm] = useState(null);
  const [page, setPage] = useState(0);
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    window.dispatchEvent(
      new Event("taskora-interviews-changed")
    );
  }, [refresh]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 10000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (activeTab) {
      setPage(0);
      setForm(null);
      setNotice("");
    }
  }, [activeTab]);

  const tabs = [
    ...(user.role !== "developer" ? [["hiring", "Recruitment Requests"]] : []),
    ...(hr ? [["candidates", "Candidates"]] : []),
    ...(!pm || activeTab === "interviews" ? [["interviews", hr ? "Interviews" : "My Interviews"]] : []),
    ...(manage ? [
      ["approvals", "Hiring Approvals"],
      ["onboarding", "Onboarding"],
      ["reports", "HR Daily Reports"],
      ...(admin ? [["interviewers", "Authorized Interviewers"]] : []),
    ] : []),
    ...(hr ? [["leave", "My Leave"]] : []),
  ];

  useEffect(() => {
    let active = true;

    setLoading(true);

    apiRequest(`${HR}/workspace?skip=${page * LIMIT}&limit=${LIMIT}`)
      .then((result) => {
        if (active) {
          setData(result);
          setError("");
        }
      })
      .catch((err) => {
        if (active) setError(err.message || "Unable to load recruitment.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    if (hr) {
      apiRequest("/api/leave/my-requests")
        .then((items) => {
          if (active) {
            setLeave(Array.isArray(items) ? items : items.items || []);
            setLeaveError("");
          }
        })
        .catch((err) => {
          if (active) setLeaveError(err.message);
        });
    }

    return () => { active = false; };
  }, [page, refresh, user.id, hr, refreshSignal]);

  function open(config) {
    setNotice("");
    setForm({ ...config, key: Date.now() });
  }

  function saved() {
    setError("");
    setForm(null);
    setNotice("Record saved successfully.");
    setRefresh((value) => value + 1);
  }

  async function change(url, payload, confirmation) {
    if (confirmation && !window.confirm(confirmation)) return;

    try {
      await request(url, "PATCH", payload);
      saved();
    } catch (err) {
      setError(err.message || "Unable to update record.");
      setRefresh((value) => value + 1);
    }
  }

  function createHiring() {
    open({
      title: "New Recruitment Request",
      url: `${HR}/hiring`,
      fields: [
        field("title", "Job title"),
        field("department", "Department"),
        field("positions", "Number of openings", "number", { min: 1, max: 100, initial: 1 }),
        field("required_rounds", "Required interview rounds", "number", { min: 1, max: 8, initial: 2 }),
        field("experience", "Required experience"),
        field("skills", "Required skills", "textarea"),
        field("description", "Job description", "textarea", { required: false }),
        select("priority", "Priority", choices(["low", "medium", "high"])),
        select("project_id", "Related project", options(data?.projects), false),
      ],
      initial: { priority: "medium" },
    });
  }

  function createCandidate() {
    open({
      title: "Register Candidate",
      url: `${HR}/candidates`,
      fields: [
        select("hiring_request_id", "Hiring request", options(data?.hiring_options, "title")),
        field("full_name", "Candidate name"),
        field("email", "Email address", "email"),
        field("phone", "Phone number", "tel", { required: false }),
        field("qualification", "Qualification", "text", { required: false }),
        field("experience_months", "Experience in months", "number", { initial: 0 }),
        field("skills", "Technical skills", "textarea"),
      ],
    });
  }

  function editCandidate(item) {
    const contactOnly = item.approval_started ||
      ["awaiting_approval", "selected"].includes(item.stage);
    open({
      title: contactOnly ? "Edit Candidate Contact Details" : "Edit Candidate",
      url: `${HR}/candidates/${item.id}`,
      method: "PATCH",
      extra: { version: item.version },
      initial: item,
      fields: [
        field("full_name", "Candidate name", "text", { maxLength: 150 }),
        field("email", "Email address", "email", { maxLength: 255 }),
        field("phone", "Phone number", "tel", { required: false, maxLength: 30 }),
        ...(!contactOnly ? [
          field("qualification", "Qualification", "text", { required: false, maxLength: 200 }),
          field("experience_months", "Experience in months", "number", { min: 0, max: 720 }),
          field("skills", "Technical skills", "textarea", { maxLength: 3000 }),
        ] : []),
      ],
    });
  }

  function schedule(candidateId = "") {
    const eligible = (data?.candidate_options || []).filter(item => item.can_schedule);
    const chosen = eligible.find(item => String(item.id) === String(candidateId));
    if (!eligible.length || (candidateId && !chosen)) {
      setError("Shortlist a candidate, complete or cancel pending interviews, and clear earlier rounds before scheduling.");
      return;
    }
    setError("");
    open({
      title: "Schedule Interview",
      url: `${HR}/interviews`,
      fields: [
        select("candidate_id", "Candidate", eligible.map(item => ({
          value: String(item.id),
          label: `${item.full_name} — Level ${item.next_round}`,
        }))),
        field("round_number", "Next interview round", "number", { min: 1, max: 8, readOnly: true }),
        select("round_type", "Interview type", choices([
          "technical", "managerial", "hr", "final", "other"
        ])),
        select("interviewer_id", "Interviewer", (data?.interviewer_options || []).map(item => ({
          value: item.id, label: `${item.full_name} (${pretty(item.role)})`,
        }))),
        field("title", "Interview title"),
        field("starts_at", "Start date and time (IST)", "datetime-local"),
        field("ends_at", "End date and time (IST)", "datetime-local"),
        field("location", "Location", "text", { required: false }),
        field("meeting_url", "HTTPS meeting link", "url", { required: false }),
      ],
      initial: {
        candidate_id: chosen ? String(chosen.id) : "",
        round_number: chosen?.next_round ?? "",
        round_type: "technical",
      },
      onFieldChange: (name, values) => name === "candidate_id" ? {
        ...values,
        round_number: eligible.find(item => String(item.id) === values.candidate_id)?.next_round ?? "",
      } : values,
    });
  }

  function configureRounds(item) {
    open({
      title: "Configure Required Rounds",
      url: `${HR}/hiring/${item.id}/rounds`, method: "PATCH",
      extra: { version: item.version },
      fields: [field("required_rounds", "Required interview rounds", "number", { min: 1, max: 8 })],
      initial: { required_rounds: item.required_rounds },
    });
  }

  function submitApproval(item) {
    open({
      title: "Forward Candidate for Admin Approval",
      url: `${HR}/candidates/${item.id}/approval`,
      extra: { version: item.version },
      fields: [
        select("hr_recommendation", "HR recommendation", choices(["hire", "do_not_hire"])),
        field("hr_notes", "HR final assessment", "textarea"),
      ],
    });
  }

  function decideApproval(item) {
    open({
      title: "Final Hiring Decision",
      url: `${HR}/approvals/${item.id}`, method: "PATCH",
      extra: { version: item.version },
      fields: [
        select("decision", "Admin decision", choices(["approved", "rejected", ...(item.required_rounds < 8 ? ["more_evaluation"] : [])])),
        field("admin_notes", "Decision notes", "textarea"),
      ],
    });
  }

  function feedback(item) {
    open({
      title: "Submit Interview Feedback",
      url: `${HR}/interviews/${item.id}`,
      method: "PATCH",
      extra: { status: "completed", version: item.version },
      fields: [
        field("technical_score", "Technical knowledge (1-5)", "number", { min: 1, max: 5 }),
        field("communication_score", "Communication skills (1-5)", "number", { min: 1, max: 5 }),
        field("problem_solving_score", "Problem solving (1-5)", "number", { min: 1, max: 5 }),
        select("recommendation", "Interview recommendation", choices(["pass", "hold", "reject"])),
        field("feedback", "Detailed interview feedback", "textarea"),
      ],
    });
  }

  function reviewInterview(item) {
    const legacy = item.round_number == null;
    const candidate = (data?.candidate_options || []).find(
      candidate => String(candidate.id) === String(item.candidate_id)
    );
    if (legacy && !candidate?.next_round) {
      setError("This candidate has no remaining numbered rounds to review.");
      return;
    }

    open({
      title: legacy
        ? "Review Legacy Interview"
        : `Review Level ${item.round_number} Interview`,
      url: `${HR}/interviews/${item.id}/round-review`,
      method: "PATCH",
      extra: { version: item.version },
      initial: legacy ? {
        legacy_round_number: candidate?.next_round ?? 1,
        legacy_round_type: "technical",
      } : {},
      fields: [
        ...(legacy ? [
          field(
            "legacy_round_number",
            "Next required round",
            "number",
            { min: 1, max: 8, readOnly: true }
          ),
          select(
            "legacy_round_type",
            "Interview type",
            choices([
              "technical",
              "managerial",
              "hr",
              "final",
              "other"
            ])
          ),
        ] : []),
        select("review_status", "HR decision", [
          { value: "cleared", label: "Clear round — proceed" },
          { value: "hold", label: "Hold — review later" },
          { value: "retry", label: "Retry this round" },
        ]),
        field("review_notes", "HR review notes", "textarea"),
      ],
    });
  }

  function newOnboarding(candidateId = "") {
    open({
      title: "New Employee Onboarding",
      url: `${HR}/onboarding`,
      fields: [
        select(
          "candidate_id",
          "Selected candidate",
          options(
            (data?.candidate_options || []).filter((item) => item.stage === "selected"),
            "full_name"
          )
        ),
        field("joining_date", "Joining date", "date"),
        field("notes", "Onboarding notes", "textarea", { required: false }),
      ],
      initial: { candidate_id: String(candidateId) },
    });
  }

  function checklist(item) {
    open({
      title: "Onboarding Checklist",
      url: `${HR}/onboarding/${item.id}`,
      method: "PATCH",
      extra: { version: item.version },
      initial: item,
      fields: [
        field("welcome_done", "Welcome and introduction completed", "checkbox"),
        field("access_ready", "Workspace access ready", "checkbox"),
        field("orientation_done", "Orientation completed", "checkbox"),
        field("notes", "Notes", "textarea", { required: false }),
      ],
    });
  }

  function employeeLink(item) {
    open({
      title: "Link Employee Account",
      url: `${HR}/onboarding/${item.id}/employee`,
      method: "PATCH",
      extra: { version: item.version },
      fields: [
        select(
          "employee_user_id",
          "Employee account matching candidate email",
          options(data?.staff, "full_name")
        ),
      ],
    });
  }

  function newReport() {
    open({
      title: "Submit HR Daily Report",
      url: `${HR}/reports`,
      fields: [
        field("report_date", "Report date", "date", { initial: todayIST() }),
        field("summary", "Work completed today", "textarea"),
        field("blockers", "Blockers and follow-ups", "textarea", { required: false }),
      ],
    });
  }

  function applyLeave() {
    open({
      title: "Apply for Leave",
      url: "/api/leave/apply",
      aiLeave: true,
      fields: [
        select("leave_type", "Leave type", choices(["casual", "sick", "annual", "unpaid", "other"])),
        field("start_date", "Start date", "date"),
        field("end_date", "End date", "date"),
        field("reason", "Reason", "textarea"),
      ],
    });
  }

  function switchTab(value) {
    setTab(value);
    setPage(0);
    setForm(null);
    setNotice("");
  }

  const list = tab === "leave" ? leave : data?.[tab]?.items || [];
  const total = tab === "leave" ? leave.length : data?.[tab]?.total || 0;

  const creation =
    tab === "hiring" && (admin || pm) ? ["New Request", createHiring] :
    tab === "candidates" && hr ? ["Add Candidate", createCandidate] :
    tab === "interviews" && hr ? ["Schedule Interview", () => schedule()] :
    tab === "onboarding" && hr ? ["New Onboarding", () => newOnboarding()] :
    tab === "reports" && hr ? ["Submit Report", newReport] :
    tab === "leave" && hr ? ["Apply Leave", applyLeave] : null;

  return (
    <section className={styles.workspace}>
      <header className={styles.header}>
        <div>
          <h1>
            {hr ? "HR Dashboard" : admin ? "HR Management" :
              pm ? "Recruitment & Interviews" : "Assigned Interviews"}
          </h1>
          <p>Recruitment, interview schedules and employee onboarding.</p>
        </div>

        <Button onClick={() => setRefresh((value) => value + 1)}>
          <RefreshCw size={17} /> Refresh
        </Button>
      </header>

      {error && <div role="alert" className={styles.error}>{error}</div>}
      {notice && <div role="status" className={styles.success}>{notice}</div>}

      <div className={styles.stats}>
        {data?.hiring && <Stat label="Recruitment Requests" value={data.hiring.total} />}
        {data?.candidates && <Stat label="Candidates" value={data.candidates.total} />}
        {admin && data?.hr_summary && <Stat label="All registered candidates" value={data.hr_summary.candidates} />}
        {admin && data?.hr_summary && <Stat label="All HR interviews" value={data.hr_summary.interviews} />}
        <Stat label={hr ? "Interviews" : "Assigned Interviews"} value={data?.interviews?.total ?? "-"} />
        {admin && data?.hr_summary && <Stat label="Pending hiring approvals" value={data.hr_summary.pending_approvals} />}
        {data?.onboarding && <Stat label="Onboarding Records" value={data.onboarding.total} />}
        {data?.reports && <Stat label="HR Daily Reports" value={data.reports.total} />}
      </div>

      {tab === "overview" ? (
        <section className={styles.panel}>
          <h2>Upcoming Interviews</h2>

          {loading && <p>Loading schedule...</p>}

          {!loading && !(data?.interviews?.items || []).some(
            (item) => item.status === "scheduled" &&
              new Date(item.ends_at) >= new Date()
          ) && (
            <div className={styles.empty}>
              No upcoming interviews.
            </div>
          )}

          {(data?.interviews?.items || [])
            .filter(
              (item) => item.status === "scheduled" &&
                new Date(item.ends_at) >= new Date()
            )
            .sort(
              (a, b) => new Date(a.starts_at) - new Date(b.starts_at)
            )
            .slice(0, 5)
            .map((item) => (
              <Record
                key={item.id}
                title={item.title}
                status={item.status}
              >
                <Info label="Candidate" value={item.candidate_name} />
                <Info label="Interviewer" value={item.interviewer_name} />
                <Info label="Start time (IST)" value={dateTime(item.starts_at)} />
              </Record>
            ))}
        </section>
      ) : (
        <>
      {activeTab == null && (
      <nav className={styles.tabs}>
        {tabs.map(([value, label]) => (
          <button
            key={value}
            type="button"
            className={tab === value ? styles.activeTab : ""}
            onClick={() => switchTab(value)}
          >
            {label}
          </button>
        ))}
      </nav>
      )}

      <div className={styles.sectionHeading}>
        <h2>{tabs.find(([value]) => value === tab)?.[1]}</h2>

        {creation && (
          <Button primary disabled={loading || !data} onClick={creation[1]}>
            <Plus size={18} /> {creation[0]}
          </Button>
        )}
      </div>

      {form && (
        <ActionForm
          key={form.key}
          config={form}
          onClose={() => setForm(null)}
          onSaved={saved}
        />
      )}

      {tab === "leave" && leaveError && (
        <div className={styles.error}>{leaveError}</div>
      )}

      {loading && <p>Loading workspace...</p>}

      {!loading && list.length === 0 && (
        <div className={styles.empty}>No records found.</div>
      )}

      <div className={styles.records}>
        {tab === "hiring" && list.map((item) => (
          <Record
            key={item.id}
            title={item.title}
            status={item.status}
            actions={manage && (
              <>
              {hr && !item.has_candidates && ["open", "in_progress"].includes(item.status) && (
                <Button onClick={() => configureRounds(item)}>Configure Rounds</Button>
              )}
              <select
                value={item.status}
                disabled={loading}
                onChange={(e) => change(
                  `${HR}/hiring/${item.id}`,
                  { status: e.target.value, version: item.version }
                )}
              >
                {choices(["open", "in_progress", "closed", "cancelled"]).map(
                  (option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  )
                )}
              </select>
              </>
            )}
          >
            <Info label="Required rounds" value={item.required_rounds} />
            <Info label="Department" value={item.department} />
            <Info label="Openings" value={item.positions} />
            <Info label="Experience" value={item.experience} />
            <Info label="Priority" value={pretty(item.priority)} />
            <Info label="Required skills" value={item.skills} />
            <Info label="Description" value={item.description} />
          </Record>
        ))}

        {tab === "candidates" && list.map((item) => (
          <Record
            key={item.id}
            title={item.full_name}
            status={item.stage}
            actions={
              <>
                {hr && !item.employee_linked &&
                  ["applied", "shortlisted", "interviewing", "awaiting_approval", "selected"].includes(item.stage) && (
                    <Button onClick={() => editCandidate(item)}>Edit Candidate</Button>
                )}

                {item.stage === "applied" && (
                  <Button onClick={() => change(
                    `${HR}/candidates/${item.id}/stage`,
                    { stage: "shortlisted", version: item.version }
                  )}>Shortlist</Button>
                )}

                {item.can_schedule && (
                  <Button onClick={() => schedule(item.id)}>Schedule Level {item.next_round}</Button>
                )}

                {item.ready_for_approval && (
                  <Button primary onClick={() => submitApproval(item)}>Submit for Admin Approval</Button>
                )}

                {["applied", "shortlisted", "interviewing"].includes(item.stage) && (
                  <Button onClick={() => change(
                    `${HR}/candidates/${item.id}/stage`,
                    { stage: "rejected", version: item.version },
                    "Reject this candidate?"
                  )}>Reject</Button>
                )}

                {item.stage === "selected" && (
                  <Button primary onClick={() => newOnboarding(item.id)}>Start Onboarding</Button>
                )}
              </>
            }
          >
            <Info label="Position" value={item.position} />
            <Info label="Email" value={item.email} />
            <Info label="Interview progress" value={
              `${item.rounds_cleared || 0}/${item.required_rounds || 2} rounds cleared`
            } />
            <Info label="Next step" value={
              item.stage === "selected" ? "Ready for onboarding" :
              item.stage === "awaiting_approval" ? "Awaiting Admin decision" :
              item.stage === "rejected" ? "Rejected" :
              item.stage === "applied" ? "Shortlist candidate" :
              item.has_pending_interview ? "Awaiting interview feedback" :
              item.has_legacy_review ? "Review completed legacy interview in Interviews" :
              item.ready_for_approval ? "Submit for Admin approval" :
              item.can_schedule ? `Schedule Level ${item.next_round}` : "Awaiting HR round review"
            } />
            <Info label="Phone" value={item.phone} />
            <Info label="Qualification" value={item.qualification} />
            <Info label="Experience" value={`${item.experience_months} months`} />
            <Info label="Skills" value={item.skills} />
          </Record>
        ))}

        {tab === "interviews" && list.map((item) => (
          <Record
            key={item.id}
            title={item.title}
            status={item.status}
            actions={
              <>
                {item.meeting_url && String(item.interviewer_id) === String(user.id) && item.status === "scheduled" && (
                  <a
                    className={styles.primary}
                    href={item.meeting_url}
                    target="_blank"
                    rel="noopener noreferrer"
                  >Join Interview</a>
                )}

                {item.status === "scheduled" &&
                  String(item.interviewer_id) === String(user.id) && (
                  <Button disabled={new Date(item.starts_at).getTime() > now} onClick={() => feedback(item)}>
                    {new Date(item.starts_at).getTime() > now ? "Feedback available at start time" : "Submit Feedback"}
                  </Button>
                )}

                {hr && item.status === "completed" &&
                  (!item.review_status ||
                    ["pending", "hold"].includes(item.review_status)) && (
                  <Button primary onClick={() => reviewInterview(item)}>
                    {item.round_number == null
                      ? "Review Legacy Interview"
                      : "Review Round"}
                  </Button>
                )}

                {manage && item.status === "scheduled" && (
                  <Button onClick={() => change(
                    `${HR}/interviews/${item.id}`,
                    { status: "cancelled", version: item.version, feedback: null },
                    "Cancel this interview?"
                  )}>Cancel Interview</Button>
                )}
              </>
            }
          >
            <Info label="Candidate" value={item.candidate_name} />
            <Info label="Position" value={item.position} />
            <Info label="Interviewer" value={item.interviewer_name} />
            <Info label="Start time (IST)" value={dateTime(item.starts_at)} />
            <Info label="End time (IST)" value={dateTime(item.ends_at)} />
            <Info label="Location" value={item.location} />
            <Info label="Interview round" value={
              item.round_number ? `Level ${item.round_number}` : "Legacy interview"
            } />
            {item.round_type && <Info label="Round type" value={pretty(item.round_type)} />}
            {item.technical_score != null && <Info label="Technical score" value={`${item.technical_score}/5`} />}
            {item.communication_score != null && <Info label="Communication" value={`${item.communication_score}/5`} />}
            {item.problem_solving_score != null && <Info label="Problem solving" value={`${item.problem_solving_score}/5`} />}
            {item.recommendation && <Info label="Recommendation" value={pretty(item.recommendation)} />}
            {item.review_status && <Info label="HR review" value={pretty(item.review_status)} />}
            {item.review_notes && <Info label="HR review notes" value={item.review_notes} />}
            {item.feedback && <Info label="Feedback" value={item.feedback} />}
          </Record>
        ))}

        {manage && tab === "approvals" && list.map(item => (
          <Record key={item.id} title={item.candidate_name} status={item.status}
            actions={admin && item.status === "pending" && (
              <Button primary onClick={() => decideApproval(item)}>Make Final Decision</Button>
            )}>
            <Info label="Position" value={item.position} />
            <Info label="Required rounds" value={item.required_rounds} />
            <Info label="Candidate stage" value={pretty(item.candidate_stage)} />
            <Info label="Email" value={item.email} />
            <Info label="Qualification" value={item.qualification} />
            <Info label="Experience" value={`${item.experience_months} months`} />
            <Info label="Skills" value={item.skills} />
            <Info label="HR reviewer" value={item.hr_name} />
            <Info label="HR recommendation" value={pretty(item.hr_recommendation)} />
            <Info label="HR assessment" value={item.hr_notes} />
            {item.admin_notes && <Info label="Admin decision notes" value={item.admin_notes} />}
            <div style={{ gridColumn: "1 / -1" }}>
              <h4>Interview history and feedback</h4>
              {(item.interview_history || []).map(round => (
                <Record key={round.id} title={`${round.round_number ? "Level " + round.round_number : "Legacy"} — ${round.title}`} status={round.status}>
                  <Info label="Interviewer" value={round.interviewer_name} />
                  <Info label="Type" value={pretty(round.round_type) || "Not recorded"} />
                  <Info label="Interview time (IST)" value={dateTime(round.starts_at)} />
                  <Info label="Technical score" value={round.technical_score == null ? "Not recorded" : `${round.technical_score}/5`} />
                  <Info label="Communication" value={round.communication_score == null ? "Not recorded" : `${round.communication_score}/5`} />
                  <Info label="Problem solving" value={round.problem_solving_score == null ? "Not recorded" : `${round.problem_solving_score}/5`} />
                  <Info label="Recommendation" value={pretty(round.recommendation) || "Not recorded"} />
                  <Info label="Feedback" value={round.feedback} />
                  <Info label="HR review" value={pretty(round.review_status) || "Not recorded"} />
                  <Info label="HR review notes" value={round.review_notes} />
                </Record>
              ))}
            </div>
          </Record>
        ))}

        {admin && tab === "interviewers" && list.map(item => (
          <Record key={item.id} title={item.full_name} status={item.can_conduct_interviews ? "authorized" : "not_authorized"}
            actions={<Button onClick={() => change(
              `${HR}/interviewers/${item.id}`, { enabled: !item.can_conduct_interviews },
              item.can_conduct_interviews ? "Remove permission for future interview assignments?" : "Authorize this developer to conduct interviews?"
            )}>{item.can_conduct_interviews ? "Revoke Future Authorization" : "Authorize Interviewer"}</Button>}>
            <Info label="Role" value="Developer" />
            <Info label="New interview assignments" value={item.can_conduct_interviews ? "Allowed" : "Not allowed"} />
          </Record>
        ))}

        {tab === "onboarding" && list.map((item) => {
          const completed = Boolean(
            item.employee_user_id && item.welcome_done &&
            item.access_ready && item.orientation_done
          );

          return (
            <Record
              key={item.id}
              title={item.candidate_name}
              status={completed ? "completed" : "in_progress"}
              actions={
                <>
                  <Button onClick={() => checklist(item)}>Update Checklist</Button>

                  {admin && !item.employee_user_id && (
                    <Button primary onClick={() => employeeLink(item)}>Link Employee</Button>
                  )}
                </>
              }
            >
              <Info label="Candidate email" value={item.candidate_email} />
              <Info label="Joining date" value={item.joining_date} />
              <Info label="Welcome" value={item.welcome_done ? "Completed" : "Pending"} />
              <Info label="Account access" value={item.access_ready ? "Ready" : "Pending"} />
              <Info label="Orientation" value={item.orientation_done ? "Completed" : "Pending"} />
              <Info label="Employee account" value={item.employee_user_id ? "Linked" : "Not linked"} />
              <Info label="Notes" value={item.notes} />
            </Record>
          );
        })}

        {tab === "reports" && list.map((item) => (
          <Record key={item.id} title={`${item.report_date} - ${item.reporter_name}`}>
            <Info label="Work completed" value={item.summary} />
            <Info label="Blockers" value={item.blockers} />
          </Record>
        ))}

        {tab === "leave" && list.map((item) => (
          <Record key={item.id} title={pretty(item.leave_type) + " leave"} status={item.status}>
            <Info label="Start date" value={item.start_date} />
            <Info label="End date" value={item.end_date} />
            <Info label="Reason" value={item.reason} />
            <Info label="Admin review" value={item.review_note} />
          </Record>
        ))}
      </div>

      {tab !== "leave" && data && (
        <Pagination
          page={page}
          total={total}
          loading={loading}
          change={(value) => { setData(null); setPage(value); }}
        />
      )}
        </>
      )}
    </section>
  );
}


function HRNotificationBell({ refreshSignal }) {
  const [opened, setOpened] = useState(false);
  const [items, setItems] = useState([]);
  const [unread, setUnread] = useState(0);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    let sequence = 0;

    async function load() {
      const request = ++sequence;
      try {
        const result = await apiRequest("/api/notifications?limit=30");
        if (active && request === sequence) {
          setItems(result.items || []);
          setUnread(result.unread_count || 0);
          setError("");
        }
      } catch (err) {
        if (active && request === sequence) {
          setError(err.message || "Unable to load notifications.");
        }
      } finally {
        if (active && request === sequence) setLoading(false);
      }
    }

    load();
    const timer = setInterval(load, 30000);
    window.addEventListener("focus", load);

    return () => {
      active = false;
      clearInterval(timer);
      window.removeEventListener("focus", load);
    };
  }, [refreshSignal, reload]);

  async function markRead(id) {
    setBusy(true);
    try {
      await apiRequest(
        id
          ? `/api/notifications/${id}/read`
          : "/api/notifications/read-all",
        { method: "PATCH" }
      );
      setReload(value => value + 1);
    } catch (err) {
      setError(err.message || "Unable to update notification.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.hrNotificationWrap}>
      <button
        type="button"
        className={styles.hrHeaderButton}
        title="Notifications"
        aria-label={`Notifications, ${unread} unread`}
        aria-expanded={opened}
        onClick={() => {
          setOpened(!opened);
          setReload(value => value + 1);
        }}
      >
        <HRBellIcon size={22} />
        {unread > 0 && (
          <span className={styles.hrUnreadBadge}>
            {unread > 99 ? "99+" : unread}
          </span>
        )}
      </button>

      {opened && (
        <div className={styles.hrNotificationPopup}>
          <div className={styles.hrNotificationHeading}>
            <strong>Notifications</strong>
            <button type="button" onClick={() => setOpened(false)}>
              Close
            </button>
          </div>

          <div className={styles.hrNotificationHeading}>
            <small>{unread} unread</small>
            <button
              type="button"
              disabled={busy || unread === 0}
              onClick={() => markRead(null)}
            >
              Mark all as read
            </button>
          </div>

          {error && <p role="alert">{error}</p>}
          {loading && <p>Loading notifications...</p>}

          {!loading && !error && items.length === 0 && (
            <p>No notifications yet.</p>
          )}

          {items.map(item => (
            <div
              key={item.id}
              className={styles.hrNotificationItem}
              data-unread={!item.read_at}
            >
              <strong>{item.title}</strong>
              <p>{item.message}</p>
              <small>
                {new Date(item.created_at).toLocaleString("en-IN", {
                  timeZone: "Asia/Kolkata"
                })}
              </small>
              {!item.read_at && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => markRead(item.id)}
                >
                  Mark as read
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function HREmployeeDirectory() {
  const [data, setData] = useState(null);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    setData(null);
    setError("");
    const params = new URLSearchParams({ search, skip: String(page * LIMIT), limit: String(LIMIT) });
    apiRequest(`${HR}/employee-directory?${params}`)
      .then(result => { if (active) setData(result); })
      .catch(err => { if (active) setError(err.message); });
    return () => { active = false; };
  }, [search, page]);
  return (
    <section className={styles.workspace}>
      <header className={styles.header}><div><h1>Employee Directory</h1><p>Active employee work information for HR coordination.</p></div></header>
      <label>Search employees
        <input value={search} onChange={e => { setSearch(e.target.value); setPage(0); }} placeholder="Name, department or designation" />
      </label>
      {error && <div role="alert" className={styles.error}>{error}</div>}
      {!data && !error && <p>Loading employees...</p>}
      {data?.items.map(item => (
        <Record key={item.id} title={item.full_name} status={item.role}>
          <Info label="Email" value={item.email} />
          <Info label="Department" value={item.department} />
          <Info label="Designation" value={item.designation} />
          <Info label="Joining date" value={item.joining_date} />
          <Info label="Skills" value={(item.skills || []).join(", ")} />
        </Record>
      ))}
      {data?.items.length === 0 && <p>No employees found.</p>}
      {data && <Pagination page={page} total={data.total} change={setPage} />}
    </section>
  );
}

export function HRWorkspace({ user, onLogout }) {
  const [hrRefresh, setHrRefresh] = useState(0);
  const [activeTab, setActiveTab] = useState("overview");
  const [mobileOpen, setMobileOpen] = useState(false);

  const hrNavigation = [
    { id: "overview", label: "Overview", icon: LayoutDashboard },
    { id: "hiring", label: "Recruitment Requests", icon: BriefcaseBusiness },
    { id: "candidates", label: "Candidates", icon: Users },
    { id: "interviews", label: "Interviews", icon: CalendarDays },
    { id: "approvals", label: "Hiring Approvals", icon: ClipboardList },
    { id: "onboarding", label: "Onboarding", icon: UserPlus },
    { id: "reports", label: "HR Daily Reports", icon: ClipboardList },
    { id: "leave", label: "My Leave", icon: CalendarCheck },
    { id: "directory", label: "Employee Directory", icon: Users },
    { id: "meetings", label: "Meeting Scheduler", icon: CalendarDays },
    { id: "availability", label: "Employee Availability", icon: CalendarCheck },
    { id: "attendance", label: "Attendance", icon: CalendarCheck },
    { id: "todos", label: "My To-Do List", icon: ClipboardList },
    { id: "profile", label: "My Profile", icon: UserPlus },
  ];

  const selected = hrNavigation.find(
    (item) => item.id === activeTab
  );

  return (
    <div className={styles.hrShell}>
      <aside className={`${styles.hrSidebar} ${mobileOpen ? styles.hrOpen : ""}`}>

        <div className={styles.hrBrand}>
          <div className={styles.hrBrandIcon}>
            <FolderKanban size={24} />
          </div>

          <strong>Taskora</strong>

          <button
            type="button"
            className={styles.hrMobileToggle}
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          >
            <X size={20} />
          </button>
        </div>

        <div className={styles.hrLabel}>WORKSPACE</div>

        <nav className={styles.hrNav}>
          {hrNavigation.map((item) => {
            const Icon = item.icon;

            return (
              <button
                type="button"
                key={item.id}
                className={`${styles.hrNavItem} ${
                  activeTab === item.id ? styles.hrNavActive : ""
                }`}
                aria-current={activeTab === item.id ? "page" : undefined}
                onClick={() => {
                  setActiveTab(item.id);
                  setMobileOpen(false);
                  window.scrollTo({ top: 0, behavior: "auto" });
                }}
              >
                <Icon size={20} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className={styles.hrBottom}>
          <button
            type="button"
            className={styles.hrNavItem}
            onClick={onLogout}
          >
            <LogOut size={20} /> Sign out
          </button>
        </div>
      </aside>

      <main className={styles.hrContent}>
        <header className={styles.hrTopbar}>
          <div className={styles.hrBreadcrumb}>
            <button
              type="button"
              className={styles.hrMobileToggle}
              onClick={() => setMobileOpen((value) => !value)}
              aria-label="Open navigation"
              aria-expanded={mobileOpen}
            >
              <Menu size={23} />
            </button>

            <span>Workspace / </span>

            <strong>{selected?.label}</strong>
          </div>

          <div className={styles.hrAccount}>
            <div className={styles.hrHeaderControls}>
              <button
                type="button"
                className={styles.hrHeaderButton}
                title="Refresh workspace"
                aria-label="Refresh workspace"
                onClick={() => setHrRefresh(value => value + 1)}
              >
                <HRRefreshIcon size={22} />
              </button>

              <HRNotificationBell
                key={user.id}
                refreshSignal={hrRefresh}
              />
            </div>
            <div className={styles.avatar}>
              {user.full_name?.[0] || "H"}
            </div>

            <div>
              <strong>{user.full_name}</strong>
              <small>Human Resources</small>
            </div>
          </div>
        </header>

        <div className={styles.hrBody}>
          {activeTab === "directory" ? <HREmployeeDirectory key={hrRefresh} /> :
            activeTab === "meetings" ? <MeetingScheduler key={hrRefresh} user={user} /> :
            activeTab === "availability" ? <EmployeeAvailability key={hrRefresh} user={user} /> :
            activeTab === "attendance" ? <AttendancePanel key={hrRefresh} user={user} /> :
            activeTab === "todos" ? <PersonalTodos key={hrRefresh} /> :
            activeTab === "profile" ? <div className={styles.panel}><MyEmployeePhoto key={hrRefresh} user={user} /></div> :
            <RecruitmentWorkspace user={user} activeTab={activeTab} refreshSignal={hrRefresh} />
          }
        </div>
      </main>
    </div>
  );
}

function printInvoice(item) {
  const popup = window.open("", "_blank", "width=850,height=900");

  if (!popup) {
    window.alert("Allow popups to print the invoice.");
    return;
  }

  popup.opener = null;

  const doc = popup.document;
  doc.title = item.invoice_number;

  const style = doc.createElement("style");

  style.textContent = `
    body { font-family: Arial, sans-serif; padding: 40px; color: #292137; }
    h1 { color: #7549b6; }
    table { border-collapse: collapse; width: 100%; margin: 30px 0; }
    th, td { padding: 14px; border-bottom: 1px solid #ddd; text-align: left; }
    p { white-space: pre-wrap; line-height: 1.6; }
  `;

  doc.head.appendChild(style);

  function append(tag, value) {
    const element = doc.createElement(tag);
    element.textContent = value || "";
    doc.body.appendChild(element);
  }

  append("h1", item.issuer_name);
  append("p", item.issuer_address);
  append("h2", `INVOICE ${item.invoice_number}`);
  append("p", `Bill to: ${item.client_name}\n${item.client_email || ""}`);
  append("p", `Invoice date: ${item.invoice_date}\nDue date: ${item.due_date}`);
  append("p", item.description);

  const table = doc.createElement("table");

  [
    ["Invoice amount", money(item.amount, item.currency)],
    ["Amount received", money(item.paid_amount, item.currency)],
    ["Outstanding balance", money(item.balance, item.currency)],
    ["Status", pretty(item.status)],
  ].forEach(([label, value]) => {
    const tr = table.insertRow();
    tr.insertCell().textContent = label;
    tr.insertCell().textContent = value;
  });

  doc.body.appendChild(table);

  popup.focus();
  setTimeout(() => popup.print(), 250);
}

export function FinanceWorkspace() {
  const [tab, setTab] = useState("invoices");
  const [currency, setCurrency] = useState("INR");
  const [data, setData] = useState(null);
  const [revenue, setRevenue] = useState(null);
  const [lookups, setLookups] = useState({});
  const [form, setForm] = useState(null);
  const [detailId, setDetailId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [page, setPage] = useState(0);
  const [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const detailRef = useRef(null);

  useEffect(() => {
    let active = true;

    setLoading(true);

    Promise.all([
      apiRequest(`${FIN}/options`),
      apiRequest(`${FIN}/invoices?currency=${currency}&skip=${page * LIMIT}&limit=${LIMIT}`),
      apiRequest(`${FIN}/revenue?currency=${currency}`),
    ]).then(([lookup, items, analytics]) => {
      if (!active) return;

      setLookups(lookup);
      setData(items);
      setRevenue(analytics);
      setError("");
    }).catch((err) => {
      if (active) setError(err.message || "Unable to load finance records.");
    }).finally(() => {
      if (active) setLoading(false);
    });

    return () => { active = false; };
  }, [currency, page, refresh]);

  useEffect(() => {
    let active = true;

    if (!detailId) {
      setDetail(null);
      return;
    }

    apiRequest(`${FIN}/invoices/${detailId}`)
      .then((item) => { if (active) setDetail(item); })
      .catch((err) => { if (active) setError(err.message); });

    return () => { active = false; };
  }, [detailId, refresh]);

  useEffect(() => {
    if (detail?.id) {
      detailRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    }
  }, [detail?.id]);

  function open(config) {
    setNotice("");
    setForm({ ...config, key: Date.now() });
  }

  function saved() {
    setForm(null);
    setNotice("Financial record saved successfully.");
    setRefresh((value) => value + 1);
  }

  function createInvoice() {
    open({
      title: `Create Client Invoice (${currency})`,
      url: `${FIN}/invoices`,
      idempotent: true,
      extra: { currency },
      fields: [
        {
          ...select(
            "client_id",
            "Client company",
            (lookups.clients || []).map((item) => ({
              value: String(item.id),
              label: item.company || item.name,
            }))
          ),
          reset: "project_id",
        },
        select(
          "project_id", "Linked project",
          (values) => options((lookups.projects || []).filter(
            (item) => String(item.client_id) === String(values.client_id)
          )),
          false
        ),
        field("issuer_name", "Your company name"),
        field("issuer_address", "Company address", "textarea", { required: false }),
        field("description", "Service description", "textarea"),
        field("invoice_date", "Invoice date", "date", { initial: todayIST() }),
        field("due_date", "Payment due date", "date"),
        field("amount", `Invoice total (${currency})`, "number", { min: 0.01, step: "0.01" }),
      ],
    });
  }

  function recordPayment(item) {
    open({
      title: `Record Payment - ${item.invoice_number}`,
      url: `${FIN}/invoices/${item.id}/payments`,
      idempotent: true,
      fields: [
        field("amount", `Payment amount (${item.currency})`, "number", {
          min: 0.01, step: "0.01", max: Number(item.balance),
        }),
        field("payment_date", "Payment received date", "date", { initial: todayIST() }),
        select("method", "Payment method", choices(["bank_transfer", "upi", "cash", "cheque", "other"])),
        field("reference", "Transaction reference", "text", { required: false }),
        field("notes", "Notes", "textarea", { required: false }),
      ],
    });
  }

  function reversePayment(item) {
    open({
      title: "Reverse Incorrect Payment Record",
      url: `${FIN}/payments/${item.id}/reverse`,
      method: "PATCH",
      fields: [field("reason", "Reason for reversal", "textarea")],
    });
  }

  async function voidInvoice(item) {
    if (!window.confirm(`Void invoice ${item.invoice_number}?`)) return;

    try {
      await apiRequest(`${FIN}/invoices/${item.id}/void`, { method: "PATCH" });
      saved();
    } catch (err) {
      setError(err.message);
    }
  }

  const list = data?.items || [];

  const maximum = Math.max(
    1, ...(revenue?.monthly || []).map((item) => Number(item.received))
  );

  return (
    <section className={styles.workspace}>
      <header className={styles.header}>
        <div>
          <h1>Invoices & Revenue</h1>
          <p>Manage client invoices, payments and company collections.</p>
        </div>
        <Button primary disabled={loading || !data} onClick={createInvoice}>
          <Plus size={18} /> Create Invoice
        </Button>
      </header>

      <div className={styles.toolbar}>
        <label>
          Currency
          <select value={currency} onChange={(e) => {
            setCurrency(e.target.value);
            setData(null);
            setRevenue(null);
            setDetailId(null);
            setDetail(null);
            setForm(null);
            setPage(0);
          }}>
            {["INR", "USD", "EUR", "GBP"].map((value) => (
              <option key={value}>{value}</option>
            ))}
          </select>
        </label>

        <Button onClick={() => setRefresh((value) => value + 1)}>
          <RefreshCw size={16} /> Refresh
        </Button>
      </div>

      {error && <div role="alert" className={styles.error}>{error}</div>}
      {notice && <div className={styles.success}>{notice}</div>}

      <div className={styles.stats}>
        <Stat label="Current Month Collections"
          value={revenue ? money(revenue.current_month_received, currency) : "-"} />
        <Stat label="Previous Month Collections"
          value={revenue ? money(revenue.previous_month_received, currency) : "-"} />
        <Stat label="Outstanding Payments"
          value={revenue ? money(revenue.outstanding, currency) : "-"} />
        <Stat label="Overdue Payments"
          value={revenue ? money(revenue.overdue, currency) : "-"} />
      </div>

      <nav className={styles.tabs}>
        <button className={tab === "invoices" ? styles.activeTab : ""}
          onClick={() => setTab("invoices")}>Client Invoices</button>
        <button className={tab === "analytics" ? styles.activeTab : ""}
          onClick={() => setTab("analytics")}>Revenue Analytics</button>
      </nav>

      {form && (
        <ActionForm
          key={form.key}
          config={form}
          onClose={() => setForm(null)}
          onSaved={saved}
        />
      )}

      {loading && <p>Loading financial records...</p>}

      {tab === "analytics" && revenue && (
        <section className={styles.panel}>
          <h2>Company Revenue Analytics</h2>

          <div className={styles.compare}>
            <Stat label={`${revenue.current_month} - Month to Date`}
              value={money(revenue.current_month_received, currency)} />
            <Stat label={revenue.previous_month}
              value={money(revenue.previous_month_received, currency)} />
            <Stat label="Month-to-Date vs Previous Full Month"
              value={revenue.growth_percentage === null
                ? "Not available"
                : `${Number(revenue.growth_percentage).toFixed(2)}%`} />
          </div>

          <h3>Collections - Last Six Months</h3>

          <div className={styles.chart}>
            {revenue.monthly.map((item) => (
              <div className={styles.chartRow} key={item.month}>
                <span>{item.month}</span>
                <div className={styles.track}>
                  <div
                    className={styles.fill}
                    style={{ width: `${100 * Number(item.received) / maximum}%` }}
                  />
                </div>
                <strong>{money(item.received, currency)}</strong>
              </div>
            ))}
          </div>

          <p className={styles.muted}>
            Recorded payments only. Reversed payments are excluded.
            Current month totals may represent a partial month.
            Different currencies are not combined.
          </p>
        </section>
      )}

      {tab === "invoices" && (
        <section className={styles.panel}>
          <h2>Client Invoices</h2>

          {!loading && list.length === 0 && (
            <div className={styles.empty}>No invoices found for {currency}.</div>
          )}

          {list.map((item) => (
            <Record
              key={item.id}
              title={item.invoice_number + " - " + item.client_name}
              status={item.status}
              actions={
                <>
                  <Button onClick={() => {
                    setDetail(null);
                    setDetailId(item.id);
                    if (detailId === item.id) {
                      setRefresh((value) => value + 1);
                    }
                  }}>View Details</Button>

                  <Button onClick={() => printInvoice(item)}>
                    <Printer size={16} /> Print
                  </Button>

                  {item.state !== "void" && Number(item.balance) > 0 && (
                    <Button primary onClick={() => recordPayment(item)}>Record Payment</Button>
                  )}
                </>
              }
            >
              <Info label="Invoice date" value={item.invoice_date} />
              <Info label="Due date" value={item.due_date} />
              <Info label="Total invoice" value={money(item.amount, item.currency)} />
              <Info label="Paid amount" value={money(item.paid_amount, item.currency)} />
              <Info label="Outstanding" value={money(item.balance, item.currency)} />
              <Info label="Services" value={item.description} />
            </Record>
          ))}

          {data && (
            <Pagination page={page} total={data.total} loading={loading}
              change={(value) => { setData(null); setPage(value); }} />
          )}
        </section>
      )}

      {detail && (
        <section ref={detailRef} className={`${styles.panel} ${styles.formPanel}`}>
          <div className={styles.sectionHeading}>
            <h2>{detail.invoice_number} - Payment History</h2>
            <Button onClick={() => setDetailId(null)}>Close</Button>
          </div>

          <div className={styles.stats}>
            <Stat label="Invoice Total" value={money(detail.amount, detail.currency)} />
            <Stat label="Amount Received" value={money(detail.paid_amount, detail.currency)} />
            <Stat label="Outstanding" value={money(detail.balance, detail.currency)} />
          </div>

          <div className={styles.actions}>
            {detail.state !== "void" && Number(detail.balance) > 0 && (
              <Button primary onClick={() => recordPayment(detail)}>Record Payment</Button>
            )}

            {detail.state !== "void" && Number(detail.paid_amount) === 0 && (
              <Button onClick={() => voidInvoice(detail)}>Void Invoice</Button>
            )}

            <Button onClick={() => printInvoice(detail)}>Print Invoice</Button>
          </div>

          {(detail.payments || []).length === 0 && <p>No payments recorded.</p>}

          {(detail.payments || []).map((item) => (
            <Record
              key={item.id}
              title={money(item.amount, detail.currency)}
              status={item.reversed_at ? "reversed" : "received"}
              actions={!item.reversed_at && (
                <Button onClick={() => reversePayment(item)}>Reverse Incorrect Entry</Button>
              )}
            >
              <Info label="Payment date" value={item.payment_date} />
              <Info label="Payment method" value={pretty(item.method)} />
              <Info label="Reference" value={item.reference} />
              <Info label="Notes" value={item.notes} />
              {item.reversed_at && (
                <Info label="Reversal reason" value={item.reversal_reason} />
              )}
            </Record>
          ))}
        </section>
      )}
    </section>
  );
}
