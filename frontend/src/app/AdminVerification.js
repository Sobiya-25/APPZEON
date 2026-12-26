"use client";

import { useEffect, useRef, useState } from "react";
import { ShieldCheck, RefreshCw, Eye } from "lucide-react";

import {
  getAdminVerificationQueue,
  reviewAdminVerification,
  getTaskVerificationHistory,
} from "@/lib/api";

import styles from "./AdminVerification.module.css";

const labels = {
  not_requested: "Not yet submitted for admin verification",
  awaiting_verification: "Awaiting admin verification",
  verified: "Admin verified",
  changes_requested: "Admin requested changes",
};

const historyLabels = {
  task_admin_verification_requested: "Submitted for admin verification",
  task_admin_verified: "Verified by admin",
  task_admin_changes_requested: "Changes requested",
};

function formatTime(value) {
  if (!value) return "";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return value;

  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Kolkata",
  }).format(date);
}

export function VerificationBadge({ task, showPending = false }) {
  const status = task.admin_verification_status;

  if (!status || (status === "not_requested" && !showPending)) {
    return null;
  }

  return (
    <span className={styles.badge} data-status={status}>
      {labels[status] || status}
    </span>
  );
}

export function AdminVerificationQueue({
  summary,
  projects,
  onOpenTask,
}) {
  const [items, setItems] = useState([]);
  const [page, setPage] = useState(0);
  const [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const limit = 10;
  const total = summary?.awaiting_verification_tasks;
  const hasTotal = Number.isInteger(total);

  const currentPage = hasTotal
    ? Math.min(page, Math.max(0, Math.ceil(total / limit) - 1))
    : page;

  useEffect(() => {
    let active = true;

    setLoading(true);
    setError("");

    getAdminVerificationQueue(currentPage * limit, limit)
      .then((result) => {
        if (!Array.isArray(result)) {
          throw new Error("Invalid verification queue response.");
        }

        if (active) setItems(result);
      })
      .catch((err) => {
        if (active) setError(err.message || "Unable to load verification queue.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => { active = false; };
  }, [currentPage, refresh, summary]);

  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <h3>Pending Admin Verification</h3>
          <p>Review completed work approved by Project Managers.</p>
        </div>
        <ShieldCheck size={22} />
      </div>

      {hasTotal && (
        <div className={styles.stats}>
          <div><strong>{total}</strong><span>Awaiting review</span></div>
          <div><strong>{summary.verified_tasks}</strong><span>Verified</span></div>
          <div><strong>{summary.changes_requested_tasks}</strong><span>Corrections</span></div>
        </div>
      )}

      <div className={styles.actions}>
        <button
          type="button"
          className={styles.secondary}
          onClick={() => setRefresh((value) => value + 1)}
          disabled={loading}
        >
          <RefreshCw size={15} /> Refresh queue
        </button>
      </div>

      {loading ? (
        <p className={styles.muted}>Loading verification queue...</p>
      ) : error ? (
        <p className={styles.error} role="alert">{error}</p>
      ) : items.length === 0 ? (
        <p className={styles.muted}>No tasks awaiting admin verification.</p>
      ) : (
        <div className={styles.list}>
          {items.map((task) => (
            <article className={styles.item} key={task.id}>
              <div className={styles.itemContent}>
                <strong>{task.title}</strong>
                <span>
                  {projects.find((project) => project.id === task.project_id)?.name
                    || "Project"}
                </span>
                <span>Developer: {task.assigned_to_name}</span>
                <VerificationBadge task={task} />
              </div>
              <button
                type="button"
                className={styles.secondary}
                onClick={() => onOpenTask(task)}
              >
                <Eye size={16} /> Review work
              </button>
            </article>
          ))}
        </div>
      )}

      {(currentPage > 0 || (hasTotal && total > limit)) && (
        <div className={styles.pagination}>
          <button
            type="button"
            className={styles.secondary}
            disabled={currentPage === 0 || loading}
            onClick={() => setPage(currentPage - 1)}
          >
            Previous
          </button>

          <span>Page {currentPage + 1}</span>

          <button
            type="button"
            className={styles.secondary}
            disabled={loading || (
              hasTotal
                ? (currentPage + 1) * limit >= total
                : items.length < limit
            )}
            onClick={() => setPage(currentPage + 1)}
          >
            Next
          </button>
        </div>
      )}
    </section>
  );
}

export function TaskVerificationPanel({ task, user, onSaved }) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [history, setHistory] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState("");

  const lock = useRef(false);

  const status = task.admin_verification_status;
  const version = task.admin_verification_version;

  const canReview =
    user.role === "admin" &&
    task.status === "completed" &&
    status === "awaiting_verification" &&
    Number.isInteger(version) &&
    version > 0;

  useEffect(() => {
    let active = true;

    setHistory([]);
    setHistoryError("");

    if (!(version > 0)) {
      setHistoryLoading(false);
      return;
    }

    setHistoryLoading(true);

    getTaskVerificationHistory(task.id)
      .then((result) => {
        if (active) setHistory(result);
      })
      .catch((err) => {
        if (active) setHistoryError(err.message);
      })
      .finally(() => {
        if (active) setHistoryLoading(false);
      });

    return () => { active = false; };
  }, [task.id, status, version]);

  async function decide(decision) {
    if (!canReview || lock.current) return;

    const reviewNote = note.trim();

    if (decision === "changes_requested" && !reviewNote) {
      setError("Please provide correction remarks.");
      return;
    }

    const message = decision === "verified"
      ? "Confirm final verification of this completed task?"
      : "Return this task to In Progress for corrections?";

    if (!window.confirm(message)) return;

    lock.current = true;
    setBusy(true);
    setError("");
    setNotice("");

    try {
      const updated = await reviewAdminVerification(task.id, {
        decision,
        version,
        review_note: reviewNote,
      });

      setNote("");
      setNotice(
        decision === "verified"
          ? "Task verified successfully."
          : "Corrections requested successfully."
      );

      try {
        await onSaved(updated);
      } catch {
        setError("Decision saved. Refresh workspace to update the dashboard.");
      }
    } catch (err) {
      setError(err.message || "Unable to save verification.");
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  return (
    <section className={styles.verificationPanel}>
      <div className={styles.heading}>
        <ShieldCheck size={19} />
        Final Admin Verification
      </div>

      {status ? (
        <VerificationBadge task={task} showPending />
      ) : (
        <p className={styles.muted}>Verification data unavailable. Refresh the task.</p>
      )}

      {task.admin_reviewed_name && (
        <p>Reviewed by: <strong>{task.admin_reviewed_name}</strong></p>
      )}

      {task.admin_reviewed_at && (
        <p>{formatTime(task.admin_reviewed_at)}</p>
      )}

      {task.admin_review_note && (
        <div className={styles.feedback}>
          <strong>Admin remarks</strong>
          <p>{task.admin_review_note}</p>
        </div>
      )}

      {canReview && (
        <>
          <p className={styles.muted}>
            Review the task details and submitted attachments before deciding.
          </p>

          <label className={styles.label}>
            Verification remarks
            <textarea
              rows={3}
              value={note}
              maxLength={1000}
              disabled={busy}
              placeholder="Enter review remarks"
              onChange={(e) => setNote(e.target.value)}
            />
          </label>

          <div className={styles.actions}>
            <button
              type="button"
              className={styles.verify}
              disabled={busy}
              onClick={() => decide("verified")}
            >
              {busy ? "Saving..." : "Verify & Close"}
            </button>

            <button
              type="button"
              className={styles.reject}
              disabled={busy || !note.trim()}
              onClick={() => decide("changes_requested")}
            >
              Request Changes
            </button>
          </div>

          <p className={styles.muted}>
            Remarks are required when requesting corrections.
          </p>
        </>
      )}

      {notice && <p className={styles.success} role="status">{notice}</p>}
      {error && <p className={styles.error} role="alert">{error}</p>}

      {version > 0 && (
        <div className={styles.history}>
          <h4>Verification history</h4>

          {historyLoading ? (
            <p className={styles.muted}>Loading history...</p>
          ) : historyError ? (
            <p className={styles.error}>{historyError}</p>
          ) : history.length === 0 ? (
            <p className={styles.muted}>No admin review events recorded yet.</p>
          ) : (
            <>
              <div className={styles.list}>
                {history.map((entry) => (
                  <div className={styles.historyItem} key={entry.id}>
                    <strong>{historyLabels[entry.action] || entry.action}</strong>
                    <small>
                      {entry.reviewer_name || "User"} - {formatTime(entry.created_at)}
                    </small>
                    <p>{entry.details}</p>
                  </div>
                ))}
              </div>
              <small className={styles.muted}>Latest 20 verification events</small>
            </>
          )}
        </div>
      )}
    </section>
  );
}
