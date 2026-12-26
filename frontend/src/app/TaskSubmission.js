"use client";

import { useEffect, useRef, useState } from "react";
import {
  GitPullRequest,
  ClipboardList,
  Send,
  RefreshCw,
} from "lucide-react";

import { getTaskSubmissions } from "@/lib/api";
import styles from "./TaskSubmission.module.css";

const emptyForm = {
  completion_description: "",
  github_repo_url: "",
  branch_name: "",
  github_pr_url: "",
  testing_notes: "",
};

export function TaskSubmissionForm({
  onSubmit,
  onCancel,
  onBusyChange,
}) {
  const [form, setForm] = useState(emptyForm);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const lock = useRef(false);

  function update(event) {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  }

  async function submit(event) {
    event.preventDefault();

    if (lock.current) return;

    const description = form.completion_description.trim();

    if (description.length < 10) {
      setError("Enter at least 10 characters describing your completed work.");
      return;
    }

    lock.current = true;
    setBusy(true);
    onBusyChange(true);
    setError("");

    try {
      await onSubmit({
        completion_description: description,
        github_repo_url: form.github_repo_url.trim() || null,
        branch_name: form.branch_name.trim() || null,
        github_pr_url: form.github_pr_url.trim() || null,
        testing_notes: form.testing_notes.trim(),
      });
    } catch (err) {
      setError(err.message || "Unable to submit completed work.");
    } finally {
      lock.current = false;
      setBusy(false);
      onBusyChange(false);
    }
  }

  return (
    <form className="modal-form" onSubmit={submit}>
      <fieldset className={styles.fields} disabled={busy}>
        <label className="field">
          <span>Completion description *</span>
          <textarea
            name="completion_description"
            rows={5}
            minLength={10}
            maxLength={3000}
            placeholder="Describe the work you completed..."
            value={form.completion_description}
            onChange={update}
            required
          />
          <small className="muted">
            {form.completion_description.length}/3000 characters
          </small>
        </label>

        <section className={styles.githubPanel}>
          <h4 className={styles.heading}>
            <GitPullRequest size={20} />
            GitHub details (optional)
          </h4>

          <label className="field">
            <span>Repository URL</span>
            <input
              type="url"
              name="github_repo_url"
              maxLength={500}
              placeholder="https://github.com/owner/repository"
              value={form.github_repo_url}
              onChange={update}
            />
          </label>

          <label className="field">
            <span>Branch name</span>
            <input
              name="branch_name"
              maxLength={200}
              placeholder="feature/task-name"
              value={form.branch_name}
              onChange={update}
            />
          </label>

          <label className="field">
            <span>Pull request URL</span>
            <input
              type="url"
              name="github_pr_url"
              maxLength={500}
              placeholder="https://github.com/owner/repo/pull/12"
              value={form.github_pr_url}
              onChange={update}
            />
          </label>

          <small className="muted">
            Do not include credentials or access tokens in links.
          </small>
        </section>

        <label className="field">
          <span>Testing notes (optional)</span>
          <textarea
            name="testing_notes"
            rows={3}
            maxLength={3000}
            placeholder="Describe the tests you actually performed..."
            value={form.testing_notes}
            onChange={update}
          />
        </label>
      </fieldset>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      <div className="modal-actions">
        <button
          type="button"
          className="btn btn-secondary"
          disabled={busy}
          onClick={onCancel}
        >
          Cancel
        </button>

        <button
          type="submit"
          className="btn btn-primary"
          disabled={busy}
        >
          <Send size={16} />
          {busy ? "Submitting..." : "Submit for Review"}
        </button>
      </div>
    </form>
  );
}

function GitHubLink({ value, label }) {
  if (!value) return null;

  try {
    const url = new URL(value);

    if (
      url.protocol !== "https:" ||
      url.hostname !== "github.com" ||
      url.username ||
      url.password ||
      url.port
    ) return null;

    return (
      <a
        className={styles.link}
        href={url.href}
        target="_blank"
        rel="noopener noreferrer"
      >
        <GitPullRequest size={16} />
        {label}
      </a>
    );
  } catch {
    return null;
  }
}

export function TaskSubmissionHistory({ task }) {
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [page, setPage] = useState(0);
  const [refresh, setRefresh] = useState(0);
  const limit = 20;

  useEffect(() => {
    let active = true;

    setLoading(true);
    setError("");

    getTaskSubmissions(task.id, page * limit, limit)
      .then((data) => {
        if (active) setRecords(Array.isArray(data) ? data : []);
      })
      .catch((err) => {
        if (active) {
          setRecords([]);
          setError(err.message);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => { active = false; };
  }, [task.id, task.updated_at, page, refresh]);

  return (
    <section className={styles.history}>
      <div className={styles.header}>
        <h4 className={styles.heading}>
          <ClipboardList size={20} />
          Work submission history
        </h4>

        <button
          type="button"
          className="icon-button"
          aria-label="Refresh submission history"
          disabled={loading}
          onClick={() => setRefresh((value) => value + 1)}
        >
          <RefreshCw size={16} />
        </button>
      </div>

      {loading && <p className="muted">Loading submissions...</p>}

      {!loading && error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      {!loading && !error && records.length === 0 && (
        <p className="muted">
          No submission descriptions recorded on this page.
        </p>
      )}

      {!loading && !error && records.map((item, index) => (
        <article className={styles.record} key={item.id}>
          <div className={styles.header}>
            <strong>
              {page === 0 && index === 0
                ? "Latest submission"
                : "Previous submission"}
            </strong>
          </div>

          <small className="muted">
            {item.submitted_by_name} ? {
              new Date(item.created_at).toLocaleString("en-IN", {
                timeZone: "Asia/Kolkata",
                dateStyle: "medium",
                timeStyle: "short",
              })
            }
          </small>

          <strong>Completed work</strong>
          <p className={styles.description}>
            {item.completion_description}
          </p>

          {item.branch_name && (
            <p className={styles.description}>
              <strong>Branch:</strong> {item.branch_name}
            </p>
          )}

          <div className={styles.links}>
            <GitHubLink
              value={item.github_repo_url}
              label="Open repository"
            />
            <GitHubLink
              value={item.github_pr_url}
              label="Open pull request"
            />
          </div>

          {item.testing_notes && (
            <>
              <strong>Testing notes</strong>
              <p className={styles.description}>
                {item.testing_notes}
              </p>
            </>
          )}
        </article>
      ))}

      {(page > 0 || records.length === limit) && (
        <div className="modal-actions">
          <button
            type="button"
            className="btn btn-secondary"
            disabled={loading || page === 0}
            onClick={() => setPage((value) => value - 1)}
          >
            Previous
          </button>

          <button
            type="button"
            className="btn btn-secondary"
            disabled={loading || records.length < limit}
            onClick={() => setPage((value) => value + 1)}
          >
            Next
          </button>
        </div>
      )}
    </section>
  );
}
