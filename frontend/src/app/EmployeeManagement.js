"use client";

import { useCallback, useEffect, useState } from "react";
import { Clock, CalendarDays, RefreshCw } from "lucide-react";

import {
  checkInAttendance,
  checkOutAttendance,
  getTodayAttendance,
  getAttendanceHistory,
  getTeamAttendance,
  applyLeave,
  getMyLeaveRequests,
  getLeaveRequests,
  reviewLeave,
  cancelLeave,
} from "@/lib/api";

import styles from "./EmployeeManagement.module.css";


function todayIST() {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());

  const values = Object.fromEntries(
    parts.map(({ type, value }) => [type, value])
  );

  return `${values.year}-${values.month}-${values.day}`;
}


function time(value) {
  if (!value) return "-";

  return new Date(value).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  });
}


function duration(minutes) {
  if (minutes === null || minutes === undefined) return "-";

  return `${Math.floor(minutes / 60)}h ${minutes % 60}m`;
}


function useResource(loader) {
  const [version, setVersion] = useState(0);

  const [state, setState] = useState({
    data: null,
    loading: true,
    error: "",
  });

  useEffect(() => {
    let active = true;

    setState({
      data: null,
      loading: true,
      error: "",
    });

    loader()
      .then((data) => {
        if (active) {
          setState({ data, loading: false, error: "" });
        }
      })
      .catch((err) => {
        if (active) {
          setState({
            data: null,
            loading: false,
            error: err.message,
          });
        }
      });

    return () => {
      active = false;
    };
  }, [loader, version]);

  return {
    ...state,
    refresh: () => setVersion((value) => value + 1),
  };
}


function Badge({ status }) {
  const value = status || "not_checked_in";

  return (
    <span className={`${styles.badge} ${styles[value] || ""}`}>
      {value.replaceAll("_", " ")}
    </span>
  );
}


function AttendanceTable({ records, team = false }) {
  if (!records.length) {
    return <p className={styles.empty}>No attendance records found.</p>;
  }

  return (
    <div className={styles.tableWrap}>
      <table className={styles.table}>
        <thead>
          <tr>
            {team && <th>Employee</th>}
            <th>Date</th>
            <th>Punch in</th>
            <th>Punch out</th>
            <th>Working hours</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {records.map((item) => (
            <tr key={item.id}>
              {team && <td>{item.employee_name || "-"}</td>}
              <td>{item.work_date}</td>
              <td>{time(item.check_in_at)}</td>
              <td>{time(item.check_out_at)}</td>
              <td>{duration(item.worked_minutes)}</td>
              <td><Badge status={item.status} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}


export function AttendancePanel({ user }) {
  const canViewTeam = ["admin", "project_manager"].includes(user.role);

  const [teamDate, setTeamDate] = useState(todayIST);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const loadPersonal = useCallback(
    () => Promise.all([
      getTodayAttendance(),
      getAttendanceHistory({ limit: 50 }),
    ]),
    []
  );

  const loadTeam = useCallback(
    () => canViewTeam
      ? getTeamAttendance({ work_date: teamDate, limit: 100 })
      : Promise.resolve([]),
    [canViewTeam, teamDate]
  );

  const personal = useResource(loadPersonal);
  const team = useResource(loadTeam);

  const [today, history] = personal.data || [null, []];

  function refresh() {
    personal.refresh();
    team.refresh();
  }

  async function punch(action) {
    setBusy(true);
    setError("");
    setMessage("");

    try {
      if (action === "in") {
        await checkInAttendance();
      } else {
        await checkOutAttendance();
      }

      setMessage(`Punch-${action} successful.`);
      refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className={styles.panel}>
      <div className={styles.heading}>
        <div>
          <h1>Attendance Management</h1>
          <p>Track your daily working hours in IST.</p>
        </div>

        <button className={styles.secondary} onClick={refresh}>
          <RefreshCw size={16} /> Refresh
        </button>
      </div>

      {(error || personal.error) && (
        <p className={styles.error} role="alert">
          {error || personal.error}
        </p>
      )}

      {message && <p className={styles.success} role="status">{message}</p>}

      <div className={styles.card}>
        <div className={styles.heading}>
          <h2><Clock size={20} /> My Attendance</h2>
          <Badge status={today?.status} />
        </div>

        <p>{today?.work_date || todayIST()}</p>

        <div className={styles.stats}>
          <div><span>Punch in</span><strong>{time(today?.check_in_at)}</strong></div>
          <div><span>Punch out</span><strong>{time(today?.check_out_at)}</strong></div>
          <div><span>Working duration</span><strong>{duration(today?.worked_minutes)}</strong></div>
        </div>

        <div className={styles.actions}>
          <button
            className={styles.primary}
            disabled={busy || personal.loading || !!personal.error || !!today}
            onClick={() => punch("in")}
          >
            Punch in
          </button>

          <button
            className={styles.secondary}
            disabled={busy || personal.loading || today?.status !== "checked_in"}
            onClick={() => punch("out")}
          >
            Punch out
          </button>
        </div>
      </div>

      <div className={styles.card}>
        <h2>Attendance History</h2>

        {personal.loading
          ? <p>Loading attendance...</p>
          : <AttendanceTable records={history} />}

        <p className={styles.muted}>Latest 50 records</p>
      </div>

      {canViewTeam && (
        <div className={styles.card}>
          <div className={styles.heading}>
            <h2>{user.role === "admin" ? "Employee Attendance" : "My Team Attendance"}</h2>

            <label className={styles.field}>
              Attendance date
              <input
                type="date"
                value={teamDate}
                onChange={(e) => e.target.value && setTeamDate(e.target.value)}
              />
            </label>
          </div>

          {team.error && <p className={styles.error}>{team.error}</p>}

          {team.loading
            ? <p>Loading team attendance...</p>
            : <AttendanceTable records={team.data || []} team />}

          <p className={styles.muted}>Up to 100 recorded entries</p>
        </div>
      )}
    </section>
  );
}


function emptyForm() {
  return {
    leave_type: "casual",
    start_date: todayIST(),
    end_date: todayIST(),
    reason: "",
  };
}


export function LeavePanel({ user }) {
  const isAdmin = user.role === "admin";

  const [form, setForm] = useState(emptyForm);
  const [filter, setFilter] = useState("");
  const [notes, setNotes] = useState({});
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(
    () => isAdmin
      ? getLeaveRequests({ leave_status: filter, limit: 100 })
      : getMyLeaveRequests({ limit: 100 }),
    [isAdmin, filter]
  );

  const resource = useResource(load);
  const requests = resource.data || [];

  function update(e) {
    const { name, value } = e.target;
    setForm((previous) => ({ ...previous, [name]: value }));
  }

  async function runAction(action, successMessage) {
    setBusy(true);
    setError("");
    setMessage("");

    try {
      await action();
      setMessage(successMessage);
      resource.refresh();
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function submit(e) {
    e.preventDefault();

    if (!form.reason.trim() || form.end_date < form.start_date) {
      setError("Please provide a valid reason and date range.");
      return;
    }

    const success = await runAction(
      () => applyLeave({ ...form, reason: form.reason.trim() }),
      "Leave request submitted successfully."
    );

    if (success) setForm(emptyForm());
  }

  function decide(id, status) {
    runAction(
      () => reviewLeave(id, {
        status,
        review_note: notes[id]?.trim() || null,
      }),
      `Leave ${status} successfully.`
    );
  }

  function cancel(id) {
    if (window.confirm("Cancel this leave request?")) {
      runAction(
        () => cancelLeave(id),
        "Leave request cancelled."
      );
    }
  }

  return (
    <section className={styles.panel}>
      <div className={styles.heading}>
        <div>
          <h1>Leave Management</h1>
          <p>{isAdmin ? "Manage employee leave requests." : "Apply for leave and track your requests."}</p>
        </div>

        <button className={styles.secondary} onClick={resource.refresh}>
          <RefreshCw size={16} /> Refresh
        </button>
      </div>

      {(error || resource.error) && (
        <p className={styles.error} role="alert">{error || resource.error}</p>
      )}

      {message && <p className={styles.success} role="status">{message}</p>}

      {!isAdmin && (
        <div className={styles.card}>
          <h2><CalendarDays size={20} /> Apply for Leave</h2>

          <form onSubmit={submit} className={styles.form}>
            <label className={styles.field}>
              Leave type
              <select name="leave_type" value={form.leave_type} onChange={update}>
                <option value="casual">Casual Leave</option>
                <option value="sick">Sick Leave</option>
                <option value="annual">Annual Leave</option>
                <option value="unpaid">Unpaid Leave</option>
                <option value="other">Other</option>
              </select>
            </label>

            <div className={styles.formGrid}>
              <label className={styles.field}>
                Start date
                <input type="date" name="start_date" min={todayIST()} value={form.start_date} onChange={update} required />
              </label>

              <label className={styles.field}>
                End date
                <input type="date" name="end_date" min={form.start_date} value={form.end_date} onChange={update} required />
              </label>
            </div>

            <label className={styles.field}>
              Reason
              <textarea name="reason" value={form.reason} onChange={update} rows={3} maxLength={1000} required />
            </label>

            <div className={styles.actions}>
              <button className={styles.primary} disabled={busy} type="submit">
                Submit Leave Request
              </button>
            </div>
          </form>
        </div>
      )}

      <div className={styles.card}>
        <div className={styles.heading}>
          <h2>{isAdmin ? "Employee Leave Requests" : "My Leave Requests"}</h2>

          {isAdmin && (
            <label className={styles.field}>
              Filter by status
              <select value={filter} onChange={(e) => setFilter(e.target.value)}>
                <option value="">All statuses</option>
                <option value="pending">Pending</option>
                <option value="approved">Approved</option>
                <option value="rejected">Rejected</option>
                <option value="cancelled">Cancelled</option>
              </select>
            </label>
          )}
        </div>

        {resource.loading ? (
          <p>Loading requests...</p>
        ) : requests.length === 0 ? (
          <p className={styles.empty}>No leave requests found.</p>
        ) : (
          requests.map((item) => (
            <article key={item.id} className={styles.leaveItem}>
              <div className={styles.heading}>
                <h3>{isAdmin ? item.employee_name : `${item.leave_type} leave`}</h3>
                <Badge status={item.status} />
              </div>

              <p>{item.start_date} to {item.end_date} | {item.total_days} day(s)</p>
              <p><strong>Leave type:</strong> {item.leave_type}</p>
              <p><strong>Reason:</strong> {item.reason}</p>

              {item.review_note && (
                <p><strong>Admin note:</strong> {item.review_note}</p>
              )}

              {isAdmin && item.status === "pending" && (
                <>
                  <label className={styles.field}>
                    Review note (optional)
                    <textarea
                      rows={2}
                      maxLength={1000}
                      value={notes[item.id] || ""}
                      onChange={(e) => setNotes((previous) => ({
                        ...previous,
                        [item.id]: e.target.value,
                      }))}
                    />
                  </label>

                  <div className={styles.actions}>
                    <button className={styles.approve} disabled={busy} onClick={() => decide(item.id, "approved")}>
                      Approve
                    </button>

                    <button className={styles.reject} disabled={busy} onClick={() => decide(item.id, "rejected")}>
                      Reject
                    </button>
                  </div>
                </>
              )}

              {!isAdmin && item.status === "pending" && (
                <div className={styles.actions}>
                  <button className={styles.reject} disabled={busy} onClick={() => cancel(item.id)}>
                    Cancel Request
                  </button>
                </div>
              )}
            </article>
          ))
        )}

        <p className={styles.muted}>Showing up to 100 requests</p>
      </div>
    </section>
  );
}
