"use client";

import { useEffect, useState } from "react";
import {
  ClipboardList,
  Sparkles,
  RefreshCw,
  Send,
  CalendarDays,
} from "lucide-react";

import {
  getDailyReports,
  generateDailyReportDraft,
  saveDailyReport,
  submitDailyReport,
} from "@/lib/api";

import styles from "./DailyReports.module.css";

const PAGE_SIZE = 20;

function todayIST() {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());

  const get = (type) =>
    parts.find((part) => part.type === type)?.value;

  return `${get("year")}-${get("month")}-${get("day")}`;
}

function formatTimestamp(value) {
  if (!value) return "";

  return new Date(value).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function ReportStats({ facts }) {
  if (!facts) return null;

  return (
    <div className={styles.stats}>
      {[
        ["Activity events", facts.activity_events],
        ["Tasks with activity", facts.tasks_with_activity],
        ["Work submissions", facts.submissions],
      ].map(([label, value]) => (
        <div key={label} className={styles.stat}>
          <strong>{value ?? 0}</strong>
          <span>{label}</span>
        </div>
      ))}
    </div>
  );
}

function ReportCard({ report }) {
  return (
    <article className={styles.card}>
      <div className={styles.header}>
        <div>
          <h3>{report.developer_name}</h3>
          <p>{report.project_name}</p>
        </div>

        <span className={styles.submitted}>
          Submitted
        </span>
      </div>

      <p className={styles.muted}>
        Report date: {report.report_date}
      </p>

      <ReportStats facts={report.activity_snapshot} />

      <details>
        <summary>View full report</summary>

        <div className={styles.reportText}>
          {report.report_text}
        </div>

        <p className={styles.muted}>
          Submitted: {formatTimestamp(report.submitted_at)}
        </p>
      </details>
    </article>
  );
}

export default function DailyReports({ user, projects = [] }) {
  const developer = user.role === "developer";

  const [projectFilter, setProjectFilter] = useState("");
  const [date, setDate] = useState(developer ? todayIST() : "");
  const [skip, setSkip] = useState(0);
  const [refresh, setRefresh] = useState(0);

  const projectId = developer
    ? projects.some((project) => project.id === projectFilter)
      ? projectFilter
      : projects[0]?.id || ""
    : projectFilter;

  const [reports, setReports] = useState([]);
  const [saved, setSaved] = useState(null);
  const [draft, setDraft] = useState("");
  const [facts, setFacts] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadedKey, setLoadedKey] = useState("");
  const [action, setAction] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const key = JSON.stringify([projectId, date, skip, refresh]);

  const ready = !loading && loadedKey === key;
  const submitted = saved?.status === "submitted";

  const dirty =
    developer && draft !== (saved?.report_text || "");

  useEffect(() => {
    const controller = new AbortController();

    setLoading(true);
    setError("");
    setMessage("");
    setReports([]);
    setSaved(null);
    setDraft("");
    setFacts(null);

    async function load() {
      try {
        if (developer && (!projectId || !date)) return;

        const result = await getDailyReports(
          {
            project_id: projectId,
            report_date: date,
            skip: developer ? 0 : skip,
            limit: developer ? 1 : PAGE_SIZE,
          },
          controller.signal
        );

        if (controller.signal.aborted) return;

        if (!Array.isArray(result)) {
          throw new Error("Invalid daily report response.");
        }

        setReports(result);

        if (developer) {
          const report = result[0] || null;

          setSaved(report);
          setDraft(report?.report_text || "");
          setFacts(report?.activity_snapshot || null);
        }

        setLoadedKey(key);
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err.message || "Unable to load reports.");
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    load();

    return () => controller.abort();
  }, [developer, projectId, date, skip, key]);

  useEffect(() => {
    if (!dirty) return;

    function warn(event) {
      event.preventDefault();
      event.returnValue = "";
    }

    window.addEventListener("beforeunload", warn);

    return () =>
      window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  function canChangeSelection() {
    if (action) return false;

    return !dirty || window.confirm(
      "Discard unsaved changes?"
    );
  }

  function changeProject(value) {
    if (!canChangeSelection()) return;

    setProjectFilter(value);
    setSkip(0);
  }

  function changeDate(value) {
    if (!canChangeSelection()) return;

    setDate(value);
    setSkip(0);
  }

  function reload() {
    if (!canChangeSelection()) return;

    setRefresh((value) => value + 1);
  }

  async function runAction(name, callback) {
    if (action) return;

    setAction(name);
    setError("");
    setMessage("");

    try {
      await callback();
    } catch (err) {
      setError(err.message || "Operation failed.");
    } finally {
      setAction("");
    }
  }

  function generate(useAI) {
    if (!ready || !projectId || !date || submitted) return;

    if (
      draft.trim() &&
      !window.confirm("Replace the current report text?")
    ) return;

    runAction(useAI ? "ai" : "activity", async () => {
      const result = await generateDailyReportDraft({
        project_id: projectId,
        report_date: date,
        use_ai: useAI,
      });

      if (
        typeof result.draft !== "string" ||
        !result.draft.trim()
      ) {
        throw new Error("No valid report was generated.");
      }

      setDraft(result.draft);
      setFacts(result.facts);

      setMessage(
        result.ai_message ||
        (result.ai_used
          ? "AI draft generated. Review and edit before saving."
          : "Activity report generated. Review before saving.")
      );
    });
  }

  function save() {
    if (!ready || submitted || !dirty) return;

    if (draft.trim().length < 10) {
      setError("Enter at least 10 characters.");
      return;
    }

    runAction("save", async () => {
      const result = await saveDailyReport({
        project_id: projectId,
        report_date: date,
        report_text: draft.trim(),
        version: saved?.version || 0,
      });

      setSaved(result);
      setDraft(result.report_text);
      setFacts(result.activity_snapshot);
      setMessage("Daily report draft saved successfully.");
    });
  }

  function submit() {
    if (!ready || !saved || submitted || dirty) return;

    if (!window.confirm(
      "Submit this report to your Project Manager? " +
      "It cannot be edited after submission."
    )) return;

    runAction("submit", async () => {
      const result = await submitDailyReport(
        saved.id,
        saved.version
      );

      setSaved(result);
      setDraft(result.report_text);
      setFacts(result.activity_snapshot);
      setMessage("Report submitted successfully.");
    });
  }

  return (
    <section className={styles.container}>
      <div className={styles.header}>
        <div>
          <h1>Daily Reports</h1>

          <p>
            {developer
              ? "Prepare and submit your daily work report."
              : "Review submitted employee work reports."}
          </p>
        </div>

        <button
          type="button"
          className={styles.secondary}
          onClick={reload}
          disabled={Boolean(action) || loading}
        >
          <RefreshCw size={16} /> Refresh
        </button>
      </div>

      <div className={styles.card}>
        <div className={styles.filters}>
          <label>
            Project

            <select
              value={projectId}
              onChange={(e) => changeProject(e.target.value)}
              disabled={Boolean(action)}
            >
              {!developer && (
                <option value="">All projects</option>
              )}

              {developer && !projects.length && (
                <option value="">No assigned projects</option>
              )}

              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </select>
          </label>

          <label>
            Report date

            <input
              type="date"
              value={date}
              max={todayIST()}
              onChange={(e) => changeDate(e.target.value)}
              disabled={Boolean(action)}
            />
          </label>
        </div>
      </div>

      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}

      {message && (
        <p className={styles.success} role="status">
          {message}
        </p>
      )}

      {loading && <p>Loading daily reports...</p>}

      {developer && !projectId && (
        <div className={styles.card}>
          No assigned projects available.
        </div>
      )}

      {developer && ready && projectId && date && (
        <div className={styles.card}>
          <div className={styles.header}>
            <h2>
              <ClipboardList size={21} /> Daily Work Report
            </h2>

            <span className={
              submitted ? styles.submitted : styles.draft
            }>
              {submitted ? "Submitted" : "Draft"}
            </span>
          </div>

          {!submitted && (
            <div className={styles.aiBox}>
              <h3>
                <Sparkles size={20} /> AI Daily Report Assistant
              </h3>

              <p>
                Generate a report from your recorded task activity.
                Only aggregate activity counts are sent to Gemini.
              </p>

              <div className={styles.actions}>
                <button
                  type="button"
                  className={styles.secondary}
                  disabled={Boolean(action)}
                  onClick={() => generate(false)}
                >
                  <ClipboardList size={16} />
                  {action === "activity"
                    ? "Generating..."
                    : "Generate Activity Report"}
                </button>

                <button
                  type="button"
                  className={styles.primary}
                  disabled={Boolean(action)}
                  onClick={() => generate(true)}
                >
                  <Sparkles size={16} />
                  {action === "ai"
                    ? "Generating..."
                    : "Generate AI Report"}
                </button>
              </div>
            </div>
          )}

          <ReportStats facts={facts} />

          <label className={styles.editor}>
            Report content

            <textarea
              rows={16}
              maxLength={12000}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              readOnly={submitted}
              disabled={Boolean(action)}
              placeholder="Write your daily report or generate a draft above."
            />
          </label>

          {!submitted && (
            <>
              <p className={styles.muted}>
                Review generated content and replace placeholders
                with actual work, blockers and plans.
              </p>

              <div className={styles.actions}>
                <button
                  type="button"
                  className={styles.secondary}
                  onClick={save}
                  disabled={
                    Boolean(action) ||
                    !dirty ||
                    draft.trim().length < 10
                  }
                >
                  {action === "save" ? "Saving..." : "Save Draft"}
                </button>

                <button
                  type="button"
                  className={styles.primary}
                  disabled={Boolean(action) || !saved || dirty}
                  onClick={submit}
                >
                  <Send size={16} />
                  {action === "submit"
                    ? "Submitting..."
                    : "Submit Report"}
                </button>
              </div>

              {dirty && (
                <p className={styles.muted}>
                  Unsaved changes. Save before submitting or leaving.
                </p>
              )}
            </>
          )}

          {submitted && (
            <p className={styles.success}>
              Submitted: {formatTimestamp(saved.submitted_at)}
              {" — "}This report is read-only.
            </p>
          )}
        </div>
      )}

      {!developer && ready && (
        <>
          <h2 className={styles.listHeading}>
            <CalendarDays size={20} /> Submitted Reports
          </h2>

          {!reports.length && (
            <div className={styles.card}>
              No submitted reports found.
            </div>
          )}

          {reports.map((report) => (
            <ReportCard key={report.id} report={report} />
          ))}

          <div className={styles.pagination}>
            <button
              type="button"
              className={styles.secondary}
              disabled={skip === 0}
              onClick={() =>
                setSkip((value) => Math.max(0, value - PAGE_SIZE))
              }
            >
              Previous
            </button>

            <span>Page {Math.floor(skip / PAGE_SIZE) + 1}</span>

            <button
              type="button"
              className={styles.secondary}
              disabled={reports.length < PAGE_SIZE}
              onClick={() => setSkip((value) => value + PAGE_SIZE)}
            >
              Next
            </button>
          </div>
        </>
      )}
    </section>
  );
}
