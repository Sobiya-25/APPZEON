"use client";

import { useCallback, useEffect, useState } from "react";
import { Clock, CalendarDays, RefreshCw, Sparkles } from "lucide-react";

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
  generateLeaveDraft,
  generateLeaveApplicationDraft,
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
  const canViewTeam = ["admin", "project_manager", "hr"].includes(user.role);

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
            <h2>{user.role !== "project_manager" ? "Employee Attendance" : "My Team Attendance"}</h2>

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
  const [draftDecisions, setDraftDecisions] = useState({});
  const [draftBusy, setDraftBusy] = useState(null);
  const [applicationGenerating, setApplicationGenerating] = useState(false);
  const [applicationDraftType, setApplicationDraftType] = useState(null);

  const canGenerateApplicationDraft = [
    "developer",
    "project_manager",
  ].includes(user.role);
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

    if (name === "reason") {
      setApplicationDraftType(null);
    }
  }

  async function generateApplicationDraft() {
    if (!canGenerateApplicationDraft || busy) return;

    if (
      form.reason.trim() &&
      !window.confirm("Replace your current reason with an AI draft?")
    ) {
      return;
    }

    const leaveType = form.leave_type;

    setBusy(true);
    setApplicationGenerating(true);
    setError("");
    setMessage("");

    try {
      const result = await generateLeaveApplicationDraft(leaveType);

      if (
        result.leave_type !== leaveType ||
        typeof result.draft !== "string" ||
        !result.draft.trim()
      ) {
        throw new Error("AI returned an invalid leave draft.");
      }

      setForm((previous) => ({
        ...previous,
        reason: result.draft.trim(),
      }));

      setApplicationDraftType(leaveType);

      setMessage(
        "AI draft generated. Review and edit the reason before submitting."
      );

    } catch (err) {
      setError(err.message || "Unable to generate leave draft.");
    } finally {
      setBusy(false);
      setApplicationGenerating(false);
    }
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

    if (busy) return;

    if (
      applicationDraftType &&
      applicationDraftType !== form.leave_type
    ) {
      setError("The leave type has changed. Edit the reason or generate a new draft.");
      return;
    }

    if (!form.reason.trim() || form.end_date < form.start_date) {
      setError("Please provide a valid reason and date range.");
      return;
    }

    const success = await runAction(
      () => applyLeave({ ...form, reason: form.reason.trim() }),
      "Leave request submitted successfully."
    );

    if (success) {
      setForm(emptyForm());
      setApplicationDraftType(null);
    }
  }

  async function generateDraft(id, decision) {
    if (!isAdmin || busy) return;

    if (
      notes[id]?.trim() &&
      !window.confirm("Replace the current review note with an AI draft?")
    ) {
      return;
    }

    setBusy(true);
    setDraftBusy({ id, decision });
    setError("");
    setMessage("");

    try {
      const result = await generateLeaveDraft(id, decision);

      if (
        result.decision !== decision ||
        typeof result.draft !== "string" ||
        !result.draft.trim()
      ) {
        throw new Error("AI returned an invalid draft.");
      }

      setNotes((previous) => ({
        ...previous,
        [id]: result.draft.trim(),
      }));

      setDraftDecisions((previous) => ({
        ...previous,
        [id]: decision,
      }));

      setMessage("AI draft generated. Review it before submitting.");

    } catch (err) {
      setError(err.message || "Unable to generate AI draft.");
    } finally {
      setBusy(false);
      setDraftBusy(null);
    }
  }

  function updateReviewNote(id, value) {
    setNotes((previous) => ({
      ...previous,
      [id]: value,
    }));

    if (!value.trim()) {
      setDraftDecisions((previous) => ({
        ...previous,
        [id]: null,
      }));
    }
  }

  function decide(id, status) {
    if (
      notes[id]?.trim() &&
      draftDecisions[id] &&
      draftDecisions[id] !== status
    ) {
      setError("Generate a matching draft or clear the existing AI note.");
      return;
    }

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
              <select name="leave_type" value={form.leave_type} onChange={update} disabled={applicationGenerating}>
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

            {canGenerateApplicationDraft && (
              <div className={styles.aiDraftBox}>
                <div className={styles.aiDraftHeader}>
                  <Sparkles size={18} />
                  <strong>AI Leave Request Writer</strong>
                </div>

                <p>
                  Generate a professional draft based on your
                  selected leave type. No personal reason is sent to AI.
                </p>

                <div className={styles.aiDraftActions}>
                  <button
                    type="button"
                    className={styles.aiDraftButton}
                    disabled={busy}
                    onClick={generateApplicationDraft}
                  >
                    <Sparkles size={15} />
                    {applicationGenerating
                      ? "Generating..."
                      : "Generate AI Draft"}
                  </button>
                </div>

                {applicationDraftType && (
                  <p className={styles.aiDraftNotice} role="status">
                    {applicationDraftType !== form.leave_type
                      ? "Leave type changed. Edit your reason or generate a new draft."
                      : "Review the generated text to ensure it accurately reflects your reason before submitting."}
                  </p>
                )}
              </div>
            )}

            <label className={styles.field}>
              Reason
              <textarea
                name="reason"
                value={form.reason}
                onChange={update}
                rows={3}
                maxLength={1000}
                disabled={applicationGenerating}
                required
              />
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
                  <div className={styles.aiDraftBox}>
                    <div className={styles.aiDraftHeader}>
                      <Sparkles size={18} />
                      <strong>AI Leave Assistant</strong>
                    </div>

                    <p>
                      Generate an editable review note.
                      You make the final decision.
                    </p>

                    <div className={styles.aiDraftActions}>
                      <button
                        type="button"
                        className={styles.aiDraftButton}
                        disabled={busy}
                        onClick={() => generateDraft(item.id, "approved")}
                      >
                        <Sparkles size={15} />
                        {draftBusy?.id === item.id &&
                         draftBusy?.decision === "approved"
                          ? "Generating..."
                          : "Generate approval draft"}
                      </button>

                      <button
                        type="button"
                        className={styles.aiDraftButton}
                        disabled={busy}
                        onClick={() => generateDraft(item.id, "rejected")}
                      >
                        <Sparkles size={15} />
                        {draftBusy?.id === item.id &&
                         draftBusy?.decision === "rejected"
                          ? "Generating..."
                          : "Generate rejection draft"}
                      </button>
                    </div>

                    {draftDecisions[item.id] && notes[item.id]?.trim() && (
                      <p className={styles.aiDraftNotice} role="status">
                        AI draft for {draftDecisions[item.id]} decision.
                        Review before submitting. To change the decision,
                        generate a matching draft or clear the note.
                      </p>
                    )}
                  </div>

                  <label className={styles.field}>
                    Review note (optional)
                    <textarea
                      rows={2}
                      maxLength={1000}
                      value={notes[item.id] || ""}
                      disabled={busy}
                      onChange={(e) => updateReviewNote(item.id, e.target.value)}
                    />
                  </label>

                  <div className={styles.actions}>
                    <button className={styles.approve} disabled={busy || (Boolean(notes[item.id]?.trim()) && draftDecisions[item.id] === "rejected")} onClick={() => decide(item.id, "approved")}>
                      Approve
                    </button>

                    <button className={styles.reject} disabled={busy || (Boolean(notes[item.id]?.trim()) && draftDecisions[item.id] === "approved")} onClick={() => decide(item.id, "rejected")}>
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
