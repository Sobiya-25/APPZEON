"use client";

import { useEffect, useRef, useState } from "react";
import {
  CalendarDays,
  Clock,
  Plus,
  RefreshCw,
  CheckCircle2,
  Pencil,
  XCircle,
} from "lucide-react";

import {
  taskoraPlannerCalendar,
  taskoraPlannerCreate,
  taskoraPlannerUpdate,
  taskoraPlannerStatus,
} from "../lib/api";

import styles from "./AdminDailyPlanner.module.css";

const CATEGORIES = {
  business: "Business Activity",
  interview: "Interview",
  onboarding: "Employee Onboarding",
  follow_up: "Client Follow-up",
  review: "Project Review",
  other: "Other Activity",
};

const SOURCES = {
  manual: "Admin Plan",
  meeting: "Meeting",
  client_followup: "Client Follow-up",
  employee_joining: "New Employee Joining",
  task_deadline: "Task Deadline",
  personal_todo: "Personal To-Do",
  hr_interview: "HR Interview",
  hr_onboarding: "HR Onboarding",
};

function todayIST() {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());

  const get = (name) =>
    parts.find((part) => part.type === name)?.value;

  return `${get("year")}-${get("month")}-${get("day")}`;
}

function addDays(value, days) {
  const date = new Date(`${value}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

function formatDate(value) {
  if (!value) return "Not scheduled";

  return new Date(`${value.slice(0, 10)}T00:00:00Z`)
    .toLocaleDateString("en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    });
}

function formatTime(item) {
  const options = {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
    timeZone: "Asia/Kolkata",
  };

  if (item.starts_at) {
    const start = new Date(item.starts_at)
      .toLocaleTimeString("en-IN", options);

    const end = item.ends_at
      ? new Date(item.ends_at)
          .toLocaleTimeString("en-IN", options)
      : "";

    return end ? `${start} - ${end}` : start;
  }

  if (!item.scheduled_time) return "All day";

  const value = item.scheduled_time.slice(0, 5);

  return new Date(`2000-01-01T${value}:00+05:30`)
    .toLocaleTimeString("en-IN", options);
}

function emptyForm(date = todayIST()) {
  return {
    title: "",
    description: "",
    category: "business",
    plan_date: date,
    scheduled_time: "",
    priority: "medium",
  };
}

function label(value) {
  return String(value || "Not set").replace(/_/g, " ");
}

export default function AdminDailyPlanner() {
  const [range, setRange] = useState(() => ({
    start: todayIST(),
    end: todayIST(),
  }));

  const [start, setStart] = useState(todayIST);
  const [end, setEnd] = useState(todayIST);

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [page, setPage] = useState(0);
  const [refresh, setRefresh] = useState(0);

  const [showForm, setShowForm] = useState(false);
  const formPanelRef = useRef(null);
  const [formOpenRequest, setFormOpenRequest] = useState(0);

  useEffect(() => {
    if (!showForm) return;

    const frame = requestAnimationFrame(() => {
      const panel = formPanelRef.current;

      if (!panel) return;

      panel.querySelector("input")?.focus({
        preventScroll: true,
      });

      const reduceMotion = window.matchMedia(
        "(prefers-reduced-motion: reduce)"
      ).matches;

      panel.scrollIntoView({
        behavior: reduceMotion ? "auto" : "smooth",
        block: "start",
      });
    });

    return () => cancelAnimationFrame(frame);
  }, [showForm, formOpenRequest]);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(emptyForm);

  const limit = 50;

  useEffect(() => {
    let active = true;
    let sequence = 0;

    async function load() {
      const request = ++sequence;

      setLoading(true);

      try {
        const result = await taskoraPlannerCalendar(
          range.start,
          range.end,
          page * limit,
          limit
        );

        if (active && request === sequence) {
          setData(result);
          setError("");
        }
      } catch (err) {
        if (active && request === sequence) {
          setError(err.message || "Unable to load planner.");
        }
      } finally {
        if (active && request === sequence) {
          setLoading(false);
        }
      }
    }

    load();

    const timer = setInterval(load, 60000);
    window.addEventListener("focus", load);

    return () => {
      active = false;
      clearInterval(timer);
      window.removeEventListener("focus", load);
    };
  }, [range.start, range.end, page, refresh]);

  function applyRange(from, to) {
    if (!from || !to || from > to) {
      setError("Select a valid start and end date.");
      return;
    }

    const days =
      (Date.parse(to) - Date.parse(from)) / 86400000 + 1;

    if (days > 31) {
      setError("Select a maximum of 31 days.");
      return;
    }

    setStart(from);
    setEnd(to);
    setPage(0);
    setError("");
    setData(null);
    setRange({ start: from, end: to });
    setRefresh((value) => value + 1);
  }

  function preset(days) {
    const today = todayIST();
    applyRange(today, addDays(today, days - 1));
  }

  function createPlan() {
    setEditing(null);
    setForm(emptyForm(range.start));
    setShowForm(true);
    setFormOpenRequest((value) => value + 1);
    setError("");
    setMessage("");
  }

  function editPlan(item) {
    setEditing(item);

    setForm({
      title: item.title,
      description: item.description || "",
      category: item.category || "other",
      plan_date: item.activity_date,
      scheduled_time: item.scheduled_time
        ? item.scheduled_time.slice(0, 5)
        : "",
      priority: item.priority || "medium",
    });

    setShowForm(true);
    setFormOpenRequest((value) => value + 1);
    setError("");
    setMessage("");
  }

  function updateField(name, value) {
    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  }

  async function savePlan(event) {
    event.preventDefault();

    if (saving) return;

    setSaving(true);
    setError("");
    setMessage("");

    const payload = {
      ...form,
      title: form.title.trim(),
      description: form.description.trim() || null,
      scheduled_time: form.scheduled_time
        ? `${form.scheduled_time}:00`
        : null,
    };

    try {
      if (editing) {
        await taskoraPlannerUpdate(
          editing.source_id,
          {
            ...payload,
            version: editing.version,
          }
        );
      } else {
        await taskoraPlannerCreate(payload);
      }

      setMessage(
        editing ? "Plan updated successfully."
          : "Plan created successfully."
      );

      setShowForm(false);
      setEditing(null);
      setRefresh((value) => value + 1);
    } catch (err) {
      setError(err.message || "Unable to save plan.");
    } finally {
      setSaving(false);
    }
  }

  async function changeStatus(item, status) {
    if (saving) return;

    if (
      status === "cancelled" &&
      !window.confirm("Cancel this plan?")
    ) return;

    setSaving(true);
    setError("");
    setMessage("");

    try {
      await taskoraPlannerStatus(item.source_id, {
        status,
        version: item.version,
      });

      setMessage("Plan status updated successfully.");
      setRefresh((value) => value + 1);
    } catch (err) {
      setError(err.message || "Unable to update status.");
      setRefresh((value) => value + 1);
    } finally {
      setSaving(false);
    }
  }

  const meetings = data?.today_meetings || [];
  const activities = data?.activities || [];
  const total = data?.total || 0;

  const scheduledMeetings = meetings.filter(
    (item) => item.status === "scheduled"
  );

  const pendingPlans = activities.filter(
    (item) =>
      item.source === "manual" &&
      item.status === "pending"
  ).length;

  const completedPlans = activities.filter(
    (item) =>
      item.source === "manual" &&
      item.status === "completed"
  ).length;

  return (
    <section className={styles.planner}>

      <header className={styles.header}>
        <div>
          <p className={styles.eyebrow}>
            ADMIN WORKSPACE
          </p>
          <h1>Daily Planner</h1>
          <p>
            Manage your company schedule and daily priorities.
          </p>
        </div>

        <button
          type="button"
          className={styles.primary}
          onClick={createPlan}
        >
          <Plus size={18} /> Add Plan
        </button>
      </header>

      {error && (
        <div role="alert" className={styles.error}>
          {error}
        </div>
      )}

      {message && (
        <div role="status" className={styles.success}>
          {message}
        </div>
      )}

      <div className={styles.stats}>
        <div className={styles.stat}>
          <span>Today's Scheduled Meetings</span>
          <strong>{data ? scheduledMeetings.length : "-"}</strong>
        </div>

        <div className={styles.stat}>
          <span>Activities in Selected Period</span>
          <strong>{data ? total : "-"}</strong>
        </div>

        <div className={styles.stat}>
          <span>Pending Plans on This Page</span>
          <strong>{data ? pendingPlans : "-"}</strong>
        </div>

        <div className={styles.stat}>
          <span>Completed Plans on This Page</span>
          <strong>{data ? completedPlans : "-"}</strong>
        </div>

        <div className={styles.stat}>
          <span>Overdue Admin Plans</span>
          <strong>{data ? data.overdue_manual_count ?? 0 : "-"}</strong>
        </div>
      </div>

      <section className={styles.panel}>
        <div className={styles.sectionHeader}>
          <div>
            <h2>
              <CalendarDays size={21} />
              Today's Meetings
            </h2>
            <p>{formatDate(data?.today || todayIST())} | IST</p>
          </div>

          <button
            type="button"
            className={styles.secondary}
            onClick={() => setRefresh((value) => value + 1)}
          >
            <RefreshCw size={16} /> Refresh
          </button>
        </div>

        {!data ? (
          <p>{loading ? "Loading meetings..." : "Meetings unavailable."}</p>
        ) : meetings.length === 0 ? (
          <div className={styles.empty}>
            No meetings scheduled for today.
          </div>
        ) : (
          <div className={styles.meetingGrid}>
            {meetings.map((item) => (
              <article
                key={item.source_id || item.id}
                className={styles.meeting}
              >
                <span className={styles.badge}>
                  {label(item.status)}
                </span>

                <h3>{item.title}</h3>

                <p>
                  <Clock size={16} /> {formatTime(item)}
                </p>

                {item.description && (
                  <p>{item.description}</p>
                )}
              </article>
            ))}
          </div>
        )}
      </section>

      {showForm && (
        <section
          ref={formPanelRef}
          className={`${styles.panel} ${styles.formPanel}`}
        >
          <h2>{editing ? "Edit Plan" : "Create New Plan"}</h2>

          <form onSubmit={savePlan}>
            <div className={styles.formGrid}>
              <label className={styles.full}>
                Activity title *
                <input
                  required
                  minLength={2}
                  maxLength={200}
                  value={form.title}
                  onChange={(e) =>
                    updateField("title", e.target.value)
                  }
                />
              </label>

              <label>
                Category
                <select
                  value={form.category}
                  onChange={(e) =>
                    updateField("category", e.target.value)
                  }
                >
                  {Object.entries(CATEGORIES).map(([key, value]) => (
                    <option key={key} value={key}>
                      {value}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Plan date *
                <input
                  required
                  type="date"
                  value={form.plan_date}
                  onChange={(e) =>
                    updateField("plan_date", e.target.value)
                  }
                />
              </label>

              <label>
                Scheduled time (IST)
                <input
                  type="time"
                  value={form.scheduled_time}
                  onChange={(e) =>
                    updateField("scheduled_time", e.target.value)
                  }
                />
              </label>

              <label>
                Priority
                <select
                  value={form.priority}
                  onChange={(e) =>
                    updateField("priority", e.target.value)
                  }
                >
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                </select>
              </label>

              <label className={styles.full}>
                Description
                <textarea
                  rows={4}
                  value={form.description}
                  onChange={(e) =>
                    updateField("description", e.target.value)
                  }
                />
              </label>
            </div>

            <div className={styles.actions}>
              <button
                type="button"
                className={styles.secondary}
                disabled={saving}
                onClick={() => setShowForm(false)}
              >
                Cancel
              </button>

              <button
                type="submit"
                className={styles.primary}
                disabled={saving}
              >
                {saving ? "Saving..." : "Save Plan"}
              </button>
            </div>
          </form>
        </section>
      )}

      <section className={styles.panel}>
        <h2>Company Schedule</h2>

        <div className={styles.filters}>
          <label>
            Start date
            <input
              type="date"
              value={start}
              onChange={(e) => setStart(e.target.value)}
            />
          </label>

          <label>
            End date
            <input
              type="date"
              value={end}
              onChange={(e) => setEnd(e.target.value)}
            />
          </label>

          <button
            type="button"
            className={styles.primary}
            onClick={() => applyRange(start, end)}
          >
            Apply
          </button>

          <button type="button"
            className={styles.secondary}
            onClick={() => preset(1)}>
            Today
          </button>

          <button type="button"
            className={styles.secondary}
            onClick={() => preset(7)}>
            Next 7 Days
          </button>

          <button type="button"
            className={styles.secondary}
            onClick={() => preset(30)}>
            Next 30 Days
          </button>
        </div>

        <p className={styles.muted}>
          {formatDate(range.start)} - {formatDate(range.end)}
        </p>

        {loading && <p>Loading schedule...</p>}

        {data && activities.length === 0 && (
          <div className={styles.empty}>
            No activities found for this period.
          </div>
        )}

        <div className={styles.timeline}>
          {activities.map((item, index) => (
            <article
              className={styles.activity}
              key={`${item.source}-${item.source_id}-${index}`}
            >
              <div className={styles.dateBlock}>
                <CalendarDays size={19} />
                <strong>{formatDate(item.activity_date)}</strong>
                <span>{formatTime(item)}</span>
              </div>

              <div className={styles.activityBody}>
                <div className={styles.tags}>
                  <span className={styles.badge}>
                    {SOURCES[item.source] || label(item.source)}
                  </span>

                  {item.category && (
                    <span className={styles.category}>
                      {CATEGORIES[item.category] || label(item.category)}
                    </span>
                  )}

                  {item.priority && (
                    <span className={
                      item.priority === "high"
                        ? styles.highPriority : styles.category
                    }>
                      {label(item.priority)} priority
                    </span>
                  )}
                </div>

                <h3>{item.title}</h3>

                {item.description && (
                  <p>{item.description}</p>
                )}

                <span className={
                  item.status === "completed"
                    ? styles.completed : styles.badge
                }>
                  {label(item.status)}
                </span>
              </div>

              {item.source === "manual" && (
                <div className={styles.actions}>
                  {item.status === "pending" ? (
                    <>
                      <button
                        className={styles.secondary}
                        disabled={saving}
                        onClick={() => editPlan(item)}
                      >
                        <Pencil size={15} /> Edit
                      </button>

                      <button
                        className={styles.completeButton}
                        disabled={saving}
                        onClick={() => changeStatus(item, "completed")}
                      >
                        <CheckCircle2 size={15} /> Complete
                      </button>

                      <button
                        className={styles.cancelButton}
                        disabled={saving}
                        onClick={() => changeStatus(item, "cancelled")}
                      >
                        <XCircle size={15} /> Cancel
                      </button>
                    </>
                  ) : (
                    <button
                      className={styles.secondary}
                      disabled={saving}
                      onClick={() => changeStatus(item, "pending")}
                    >
                      Reopen
                    </button>
                  )}
                </div>
              )}
            </article>
          ))}
        </div>

        {data && (
          <div className={styles.pagination}>
            <button
              className={styles.secondary}
              disabled={page === 0 || loading}
              onClick={() => {
                setData(null);
                setPage((value) => value - 1);
              }}
            >
              Previous
            </button>

            <span>Page {page + 1}</span>

            <button
              className={styles.secondary}
              disabled={(page + 1) * limit >= total || loading}
              onClick={() => {
                setData(null);
                setPage((value) => value + 1);
              }}
            >
              Next
            </button>
          </div>
        )}

        <p className={styles.muted}>
          Meetings, follow-ups, joining dates, task deadlines
          and personal to-dos are synchronized from their
          original modules. Edit those records in their
          respective modules.
        </p>
      </section>
    </section>
  );
}
