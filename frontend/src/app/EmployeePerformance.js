"use client";

import { useEffect, useRef, useState } from "react";
import { BarChart3, RefreshCw, Eye } from "lucide-react";

import {
  getEmployeePerformance,
  getEmployeePerformanceDetails,
} from "@/lib/api";

import styles from "./EmployeePerformance.module.css";

const PAGE_SIZE = 20;

function todayIST() {
  return new Date(Date.now() + 330 * 60000)
    .toISOString()
    .slice(0, 10);
}

function getRange(days) {
  const end = todayIST();
  const start = new Date(`${end}T00:00:00Z`);

  start.setUTCDate(start.getUTCDate() - days + 1);

  return {
    start_date: start.toISOString().slice(0, 10),
    end_date: end,
  };
}

function formatDuration(ms) {
  if (ms === null || ms === undefined) return "Not set";

  const seconds = Math.floor(Math.max(0, Number(ms)) / 1000);
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const remaining = seconds % 60;

  return `${hours}h ${minutes}m ${remaining}s`;
}

function roleName(role) {
  if (role === "hr") return "Human Resources";
  return role === "project_manager"
    ? "Project Manager"
    : "Developer";
}

function Metric({ label, value }) {
  return (
    <div className={styles.metric}>
      <strong>{value ?? "?"}</strong>
      <span>{label}</span>
    </div>
  );
}

function HRMetrics({ metrics }) {
  const labels = {
    candidates_registered: "Candidates registered",
    hiring_requests_supported: "Hiring requests supported",
    interviews_coordinated: "Interviews coordinated",
    interviews_completed: "Interviews completed",
    rounds_reviewed: "Rounds reviewed",
    onboardings_started: "Onboardings started",
    onboardings_completed: "Onboardings completed",
    daily_reports_submitted: "HR daily reports",
    attendance_days: "Attendance days recorded",
    completed_attendance_days: "Completed attendance days",
    approved_leave_requests: "Approved leave requests",
  };
  return <div className={styles.metrics}>
    {Object.entries(labels).map(([key, label]) =>
      <Metric key={key} label={label} value={metrics?.[key] ?? 0} />
    )}
  </div>;
}

function Progress({ value }) {
  if (value === null || value === undefined) {
    return <span className={styles.muted}>No assigned tasks</span>;
  }

  return (
    <div className={styles.progress}>
      <strong>{value}%</strong>
      <div className={styles.track}>
        <div
          className={styles.fill}
          style={{ width: `${Math.min(100, Math.max(0, value))}%` }}
        />
      </div>
    </div>
  );
}

function ActivityChart({ rows }) {
  const maximum = Math.max(
    1,
    ...rows.flatMap((row) => [
      row.work_submissions,
      row.daily_reports_submitted,
    ])
  );

  return (
    <div className={styles.chart}>
      <div className={styles.legend}>
        <span className={styles.purple}>Work submissions</span>
        <span className={styles.green}>Daily reports</span>
      </div>

      {rows.map((row) => (
        <div className={styles.chartRow} key={row.date}>
          <span>{row.date}</span>

          <div>
            <div className={styles.barLine}>
              <div
                className={styles.bar}
                style={{
                  width: `${row.work_submissions / maximum * 100}%`,
                }}
              />
            </div>

            <div className={styles.barLine}>
              <div
                className={styles.reportBar}
                style={{
                  width: `${row.daily_reports_submitted / maximum * 100}%`,
                }}
              />
            </div>
          </div>

          <span>
            {row.work_submissions} / {row.daily_reports_submitted}
          </span>
        </div>
      ))}
    </div>
  );
}

export default function EmployeePerformance({ user }) {
  const [role, setRole] = useState("");
  const [includeInactive, setIncludeInactive] = useState(false);
  const [page, setPage] = useState(0);

  const [list, setList] = useState(null);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(null);

  const [details, setDetails] = useState(null);
  const [detailError, setDetailError] = useState("");
  const [range, setRange] = useState(() => getRange(7));
  const [draft, setDraft] = useState(() => getRange(7));
  const [rangeError, setRangeError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [detailRequest, setDetailRequest] = useState(0);
  const detailsRef = useRef(null);
  const selectedId = selected?.employee_id;

  useEffect(() => {
    if (user.role !== "admin") return;

    const controller = new AbortController();

    setList(null);
    setError("");

    getEmployeePerformance(
      {
        ...(role ? { role } : {}),
        include_inactive: includeInactive,
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
      },
      { signal: controller.signal }
    )
      .then((data) => {
        if (!controller.signal.aborted) setList(data);
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setError(err.message || "Unable to load performance data.");
        }
      });

    return () => controller.abort();
  }, [user.id, user.role, role, includeInactive, page, refresh]);

  useEffect(() => {
    if (!selected) return;

    detailsRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }, [selected]);

  useEffect(() => {
    if (!selectedId || user.role !== "admin") return;

    const controller = new AbortController();

    setDetails(null);
    setDetailError("");

    const timeout = setTimeout(() => {
      setDetailError(
        "The performance request timed out. Please retry or check the backend server."
      );

      controller.abort();
    }, 20000);

    getEmployeePerformanceDetails(
      selectedId,
      {
        start_date: range.start_date,
        end_date: range.end_date,
      },
      { signal: controller.signal }
    )
      .then((data) => {
        if (!controller.signal.aborted) {
          if (!data?.current_workload || !data?.period_totals) {
            throw new Error("Invalid performance response.");
          }

          setDetails(data);
        }
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setDetailError(
            err.message || "Unable to load employee details."
          );
        }
      })
      .finally(() => clearTimeout(timeout));

    return () => {
      clearTimeout(timeout);
      controller.abort();
    };
  }, [
    selectedId,
    range.start_date,
    range.end_date,
    detailRequest,
    refresh,
    user.id,
    user.role,
  ]);

  function applyRange(next) {
    setRangeError("");

    const start = Date.parse(next.start_date);
    const end = Date.parse(next.end_date);

    if (
      !Number.isFinite(start) ||
      !Number.isFinite(end) ||
      start > end ||
      next.end_date > todayIST() ||
      (end - start) / 86400000 > 91
    ) {
      setRangeError("Choose a valid date range of up to 92 days.");
      return;
    }

    setDetails(null);
    setDraft(next);
    setRange({ ...next });
    setDetailRequest((value) => value + 1);
  }

  function changePage(next) {
    setSelected(null);
    setDetails(null);
    setList(null);
    setPage(next);
  }

  if (user.role !== "admin") return null;

  const workload = details?.current_workload;
  const totals = details?.period_totals;

  return (
    <div className={styles.workspace}>
      <header className={styles.header}>
        <div>
          <h2><BarChart3 size={24} /> Employee Performance</h2>
          <p>Monitor recorded work, task progress and verification.</p>
        </div>

        <button
          className={styles.secondary}
          onClick={() => {
            setList(null);
            setDetails(null);
            setRefresh((value) => value + 1);
          }}
        >
          <RefreshCw size={16} /> Refresh
        </button>
      </header>

      <section className={styles.panel}>
        <h3>Employee Overview</h3>

        <div className={styles.filters}>
          <label>
            Employee role
            <select
              value={role}
              onChange={(e) => {
                setRole(e.target.value);
                changePage(0);
              }}
            >
              <option value="">All employee roles</option>
              <option value="developer">Developer</option>
              <option value="project_manager">Project Manager</option>
              <option value="hr">Human Resources</option>
            </select>
          </label>

          <label className={styles.checkbox}>
            <input
              type="checkbox"
              checked={includeInactive}
              onChange={(e) => {
                setIncludeInactive(e.target.checked);
                changePage(0);
              }}
            />
            Include inactive employees
          </label>
        </div>

        {error && <p className={styles.error} role="alert">{error}</p>}

        {!list && !error && <p>Loading employees...</p>}

        {list && (
          <>
            <p className={styles.muted}>
              {list.total_employees} matching employees
            </p>

            {list.employees.some(employee => employee.role !== "hr") && (
            <div className={styles.tableWrap}>
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th>Employee</th>
                    <th>Tasks</th>
                    <th>Completed</th>
                    <th>Verified</th>
                    <th>In review</th>
                    <th>Overdue</th>
                    <th>Completion</th>
                    <th>Details</th>
                  </tr>
                </thead>

                <tbody>
                  {list.employees.filter(employee => employee.role !== "hr").map((employee) => (
                    <tr key={employee.employee_id}>
                      <td>
                        <strong>{employee.employee_name}</strong>
                        <small>
                          {roleName(employee.role)}
                          {!employee.is_active ? " ? Inactive" : ""}
                        </small>
                        {employee.role === "project_manager" && (
                          <small>
                            Managed team - {employee.managed_projects} projects
                          </small>
                        )}
                      </td>

                      {employee.role === "hr" ? (
                        <td colSpan={6}>
                          {employee.hr_metrics?.interviews_coordinated ?? 0} interviews coordinated · {" "}
                          {employee.hr_metrics?.daily_reports_submitted ?? 0} HR reports · {" "}
                          {employee.hr_metrics?.onboardings_completed ?? 0} onboardings completed
                        </td>
                      ) : <>
                      <td>{employee.total_tasks}</td>
                      <td>{employee.completed_tasks}</td>
                      <td>{employee.verified_tasks}</td>
                      <td>{employee.in_review_tasks}</td>
                      <td>{employee.overdue_tasks}</td>

                      <td>
                        <Progress value={employee.completion_percentage} />
                      </td>
                      </>}

                      <td>
                        <button
                          className={styles.secondary}
                          aria-label={`View ${employee.employee_name} performance`}
                          aria-pressed={selected?.employee_id === employee.employee_id}
                          onClick={() => {
                            setDetails(null);
                            setSelected({ ...employee });
                            setDetailRequest((value) => value + 1);
                          }}
                        >
                          <Eye size={16} /> View
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>

            </div>

            )}

            {list.employees.some(employee => employee.role === "hr") && (
              <>
                <h3 className={styles.subheading}>
                  HR Performance Overview
                </h3>

                <div className={styles.tableWrap}>
                  <table className={styles.table}>
                    <thead>
                      <tr>
                        <th>HR Employee</th>
                        <th>Candidates Registered</th>
                        <th>Interviews Coordinated</th>
                        <th>Interviews Completed</th>
                        <th>Rounds Reviewed</th>
                        <th>Daily Reports</th>
                        <th>Onboardings Completed</th>
                        <th>Details</th>
                      </tr>
                    </thead>

                    <tbody>
                      {list.employees
                        .filter(employee => employee.role === "hr")
                        .map(employee => (
                        <tr key={employee.employee_id}>
                          <td>
                            <strong>{employee.employee_name}</strong>
                            <small>
                              Human Resources
                              {!employee.is_active ? " - Inactive" : ""}
                            </small>
                          </td>

                          <td>{employee.hr_metrics?.candidates_registered ?? "-"}</td>
                          <td>{employee.hr_metrics?.interviews_coordinated ?? "-"}</td>
                          <td>{employee.hr_metrics?.interviews_completed ?? "-"}</td>
                          <td>{employee.hr_metrics?.rounds_reviewed ?? "-"}</td>
                          <td>{employee.hr_metrics?.daily_reports_submitted ?? "-"}</td>
                          <td>{employee.hr_metrics?.onboardings_completed ?? "-"}</td>

                          <td>
                            <button
                              className={styles.secondary}
                              aria-label={`View ${employee.employee_name} performance`}
                              aria-pressed={selected?.employee_id === employee.employee_id}
                              onClick={() => {
                                setDetails(null);
                                setSelected({ ...employee });
                                setDetailRequest(value => value + 1);
                              }}
                            >
                              <Eye size={16} /> View
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}

            {!list.employees.length && <p>No employees found.</p>}

            <div className={styles.pagination}>
              <button
                className={styles.secondary}
                disabled={page === 0}
                onClick={() => changePage(page - 1)}
              >
                Previous
              </button>

              <span>Page {page + 1}</span>

              <button
                className={styles.secondary}
                disabled={(page + 1) * PAGE_SIZE >= list.total_employees}
                onClick={() => changePage(page + 1)}
              >
                Next
              </button>
            </div>
          </>
        )}
      </section>

      {selected && (
        <section
          ref={detailsRef}
          className={styles.panel}
          style={{ scrollMarginTop: "120px" }}
        >
          <h3>{selected.employee_name}</h3>

          <p className={styles.muted}>
            {roleName(selected.role)}
            {selected.role === "project_manager"
              ? " - Managed project performance"
              : " - Personal recorded performance"}
          </p>

          {selected.role === "hr" ? <HRMetrics metrics={selected.hr_metrics} /> : (
          <div className={styles.metrics}>
            <Metric label="Assigned or managed tasks" value={selected.total_tasks} />
            <Metric label="Completed tasks" value={selected.completed_tasks} />
            <Metric label="Admin verified" value={selected.verified_tasks} />
            <Metric label="Awaiting verification" value={selected.awaiting_verification_tasks} />
            <Metric label="Changes requested" value={selected.changes_requested_tasks} />
            <Metric
              label="Verification percentage"
              value={selected.verification_percentage == null
                ? "?"
                : `${selected.verification_percentage}%`}
            />
          </div>

          )}

          <h3 className={styles.subheading}>Recorded activity</h3>

          <div className={styles.filters}>
            <label>
              Start date
              <input
                type="date"
                value={draft.start_date}
                max={todayIST()}
                onChange={(e) =>
                  setDraft({ ...draft, start_date: e.target.value })
                }
              />
            </label>

            <label>
              End date
              <input
                type="date"
                value={draft.end_date}
                max={todayIST()}
                onChange={(e) =>
                  setDraft({ ...draft, end_date: e.target.value })
                }
              />
            </label>

            <button
              className={styles.primary}
              onClick={() => applyRange(draft)}
            >
              Apply
            </button>

            <button
              className={styles.secondary}
              onClick={() => applyRange(getRange(7))}
            >
              Last 7 days
            </button>

            <button
              className={styles.secondary}
              onClick={() => applyRange(getRange(30))}
            >
              Last 30 days
            </button>
          </div>

          {rangeError && <p className={styles.error}>{rangeError}</p>}

          {detailError && (
            <div className={styles.error} role="alert">
              <p>{detailError}</p>
              <button
                type="button"
                className={styles.secondary}
                onClick={() =>
                  setDetailRequest((value) => value + 1)
                }
              >
                Retry
              </button>
            </div>
          )}

          {!details && !detailError && <p>Loading detailed analytics...</p>}

          {details && (
            <>
              {selected.role === "hr" ? <HRMetrics metrics={totals} /> : <>
              <div className={styles.metrics}>
                <Metric label="Work submissions" value={totals.work_submissions} />

                <Metric
                  label="On-time submissions"
                  value={totals.on_time_submission_percentage == null
                    ? "?"
                    : `${totals.on_time_submission_percentage}%`}
                />

                <Metric label="Daily reports submitted" value={totals.daily_reports_submitted} />

                <Metric
                  label="Duration of sessions stopped in period"
                  value={formatDuration(totals.stopped_session_ms)}
                />
              </div>

              <h3 className={styles.subheading}>Activity trend</h3>

              <ActivityChart rows={details.daily_trend} />

              <h3 className={styles.subheading}>
                Current workload ? all dates
              </h3>

              <div className={styles.metrics}>
                <Metric
                  label="Estimated time"
                  value={workload.estimated_minutes == null
                    ? "Not set"
                    : formatDuration(workload.estimated_minutes * 60000)}
                />

                <Metric
                  label="Finalized time on estimated tasks"
                  value={formatDuration(workload.stopped_ms_on_estimated_tasks)}
                />

                <Metric
                  label="Total finalized task time"
                  value={formatDuration(workload.stopped_tracked_ms)}
                />

                <Metric
                  label="Tasks with estimates"
                  value={`${workload.estimated_tasks} / ${workload.total_tasks}`}
                />

                <Metric label="Open sessions" value={workload.open_sessions} />
              </div>

              </>}

              <details className={styles.notes}>
                <summary>How these metrics are calculated</summary>
                <ul>
                  {details.metric_notes.map((note) => (
                    <li key={note}>{note}</li>
                  ))}
                </ul>
              </details>
            </>
          )}
        </section>
      )}
    </div>
  );
}
