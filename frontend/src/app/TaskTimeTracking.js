"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  Clock3,
  Play,
  Pause,
  Square,
  RefreshCw,
} from "lucide-react";

import {
  getActiveTaskTimer,
  startTaskTimer,
  changeTaskTimer,
  getTaskTimeSummary,
  getTaskTimeSessions,
  updateTaskTimeEstimate,
  getProjectTimeSummary,
} from "@/lib/api";

import styles from "./DailyReports.module.css";
import timerStyles from "./TaskTimeTracking.module.css";

const PAGE_SIZE = 20;

function duration(ms) {
  const seconds = Math.floor(
    Math.max(0, Number(ms) || 0) / 1000
  );

  return [
    Math.floor(seconds / 3600),
    Math.floor((seconds % 3600) / 60),
    seconds % 60,
  ].map((value) => String(value).padStart(2, "0")).join(":");
}

function formatDate(value) {
  if (!value) return "—";

  return new Date(value).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function useTimeResource(key, load, busy, interval = 15000) {
  const [state, setState] = useState({
    key: "",
    data: null,
    error: "",
    receivedAt: 0,
  });

  useEffect(() => {
    if (!key || busy) return;

    const controller = new AbortController();
    let pending = false;

    async function refresh() {
      if (pending || controller.signal.aborted) return;

      pending = true;

      try {
        const data = await load(controller.signal);

        if (!controller.signal.aborted) {
          setState({
            key,
            data,
            error: "",
            receivedAt: performance.now(),
          });
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setState({
            key,
            data: null,
            error: err.message || "Unable to load time data.",
            receivedAt: 0,
          });
        }
      } finally {
        pending = false;
      }
    }

    refresh();

    const timer = window.setInterval(refresh, interval);

    function onVisible() {
      if (document.visibilityState === "visible") refresh();
    }

    document.addEventListener("visibilitychange", onVisible);

    return () => {
      controller.abort();
      window.clearInterval(timer);
      document.removeEventListener(
        "visibilitychange",
        onVisible
      );
    };
  }, [key, load, busy, interval]);

  if (state.key !== key) {
    return {
      ready: false,
      data: null,
      error: "",
      receivedAt: 0,
    };
  }

  return {
    ...state,
    ready: Boolean(key) && !state.error,
  };
}

function LiveClock({ session, receivedAt }) {
  const [tick, setTick] = useState(0);

  useEffect(() => {
    if (session?.status !== "running") return;

    const update = () => setTick(performance.now());

    update();

    const timer = window.setInterval(update, 1000);

    return () => window.clearInterval(timer);
  }, [session?.id, session?.status, receivedAt]);

  const additional =
    session?.status === "running"
      ? Math.max(0, tick - receivedAt)
      : 0;

  return (
    <div className={timerStyles.clock}>
      {duration((session?.elapsed_ms || 0) + additional)}
    </div>
  );
}

function Stats({ items }) {
  return (
    <div className={styles.stats}>
      {items.map(([label, value]) => (
        <div className={styles.stat} key={label}>
          <strong>{value}</strong>
          <span>{label}</span>
        </div>
      ))}
    </div>
  );
}

function EstimateEditor({ value, busy, onSave }) {
  const [minutes, setMinutes] = useState(
    value == null ? "" : String(value)
  );

  const valid =
    minutes === "" ||
    (
      /^\d+$/.test(minutes) &&
      Number(minutes) >= 1 &&
      Number(minutes) <= 60000
    );

  const nextValue =
    minutes === "" ? null : Number(minutes);

  return (
    <div className={timerStyles.estimate}>
      <label>
        Estimated minutes

        <input
          type="number"
          min={1}
          max={60000}
          step={1}
          value={minutes}
          disabled={busy}
          onChange={(e) => setMinutes(e.target.value)}
          placeholder="120"
        />
      </label>

      <button
        type="button"
        className={styles.primary}
        disabled={busy || !valid || nextValue === value}
        onClick={() => onSave(nextValue)}
      >
        Save Estimate
      </button>
    </div>
  );
}

export default function TaskTimeTracking({
  user,
  projects = [],
  tasks = [],
}) {
  const developer = user.role === "developer";
  const manager = user.role === "project_manager";

  const [projectFilter, setProjectFilter] = useState("");
  const [taskFilter, setTaskFilter] = useState("");
  const [skip, setSkip] = useState(0);
  const [revision, setRevision] = useState(0);

  const [action, setAction] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const actionLock = useRef(false);

  const projectId = projects.some(
    (project) => project.id === projectFilter
  )
    ? projectFilter
    : projects[0]?.id || "";

  const visibleTasks = tasks.filter(
    (task) =>
      (!projectId || task.project_id === projectId) &&
      (!developer || task.assigned_to === user.id)
  );

  const selectedTask =
    visibleTasks.find((task) => task.id === taskFilter) ||
    (developer
      ? visibleTasks.find((task) => task.status === "in_progress")
      : null) ||
    visibleTasks[0];

  const taskId = selectedTask?.id || "";

  const loadActive = useCallback(
    (signal) => getActiveTaskTimer(signal),
    []
  );

  const loadTask = useCallback(
    async (signal) => {
      const [summary, sessions] = await Promise.all([
        getTaskTimeSummary(taskId, signal),
        getTaskTimeSessions(taskId, skip, signal),
      ]);

      return { summary, sessions };
    },
    [taskId, skip]
  );

  const loadProject = useCallback(
    (signal) => getProjectTimeSummary(projectId, signal),
    [projectId]
  );

  const active = useTimeResource(
    developer ? `active:${revision}` : "",
    loadActive,
    Boolean(action)
  );

  const taskData = useTimeResource(
    taskId ? `task:${taskId}:${skip}:${revision}` : "",
    loadTask,
    Boolean(action)
  );

  const projectData = useTimeResource(
    !developer && projectId
      ? `project:${projectId}:${revision}`
      : "",
    loadProject,
    Boolean(action)
  );

  const session = active.data;
  const summary = taskData.data?.summary;
  const sessions = taskData.data?.sessions || [];
  const projectSummary = projectData.data;

  async function runAction(name, operation, success) {
    if (actionLock.current) return;

    actionLock.current = true;
    setAction(name);
    setError("");
    setMessage("");

    try {
      await operation();
      setMessage(success);
    } catch (err) {
      setError(err.message || "Time tracking operation failed.");
    } finally {
      actionLock.current = false;
      setAction("");
      setRevision((value) => value + 1);
    }
  }

  function start() {
    if (
      !active.ready ||
      session ||
      !selectedTask ||
      selectedTask.status !== "in_progress"
    ) return;

    runAction(
      "start",
      () => startTaskTimer(taskId),
      "Timer started successfully."
    );
  }

  function transition(nextAction) {
    if (!active.ready || !session) return;

    if (
      nextAction === "stop" &&
      !window.confirm("Stop and save this work session?")
    ) return;

    runAction(
      nextAction,
      () => changeTaskTimer(
        session.id,
        nextAction,
        session.version
      ),
      `Timer ${{
        pause: "paused",
        resume: "resumed",
        stop: "stopped",
      }[nextAction]} successfully.`
    );
  }

  function saveEstimate(minutes) {
    if (!manager || !taskData.ready) return;

    runAction(
      "estimate",
      () => updateTaskTimeEstimate(taskId, minutes),
      "Task estimate updated successfully."
    );
  }

  return (
    <section className={styles.container}>
      <div className={styles.header}>
        <div>
          <h1>Time Tracking</h1>
          <p>
            {developer
              ? "Track time spent on your assigned tasks."
              : "Review project estimates and recorded working time."}
          </p>
        </div>

        <button
          type="button"
          className={styles.secondary}
          disabled={Boolean(action)}
          onClick={() => {
            setError("");
            setMessage("");
            setRevision((value) => value + 1);
          }}
        >
          <RefreshCw size={16} /> Refresh
        </button>
      </div>

      {error && (
        <p className={styles.error} role="alert">{error}</p>
      )}

      {message && (
        <p className={styles.success} role="status">
          {message}
        </p>
      )}

      {developer && (
        <div className={styles.card}>
          <div className={styles.header}>
            <h2><Clock3 size={22} /> My Timer</h2>

            {active.ready && (
              <span className={
                session?.status === "running"
                  ? styles.submitted
                  : styles.draft
              }>
                {session?.status || "Not running"}
              </span>
            )}
          </div>

          {active.error && (
            <p className={styles.error}>{active.error}</p>
          )}

          {!active.ready && !active.error && (
            <p>Loading timer...</p>
          )}

          {active.ready && (
            <>
              <div className={timerStyles.timerPanel}>
                <p>
                  {session?.task_title ||
                    selectedTask?.title ||
                    "Select a task"}
                </p>

                <LiveClock
                  session={session}
                  receivedAt={active.receivedAt}
                />

                <p className={styles.muted}>
                  {session?.status === "paused"
                    ? "Paused time is excluded."
                    : "Time is recorded using server timestamps."}
                </p>
              </div>

              <div className={timerStyles.timerActions}>
                {!session && (
                  <button
                    type="button"
                    className={styles.primary}
                    disabled={
                      Boolean(action) ||
                      selectedTask?.status !== "in_progress"
                    }
                    onClick={start}
                  >
                    <Play size={18} /> Start Timer
                  </button>
                )}

                {session?.status === "running" && (
                  <button
                    type="button"
                    className={styles.secondary}
                    disabled={Boolean(action)}
                    onClick={() => transition("pause")}
                  >
                    <Pause size={18} /> Pause
                  </button>
                )}

                {session?.status === "paused" && (
                  <button
                    type="button"
                    className={styles.primary}
                    disabled={Boolean(action)}
                    onClick={() => transition("resume")}
                  >
                    <Play size={18} /> Resume
                  </button>
                )}

                {session && (
                  <button
                    type="button"
                    className={timerStyles.stopButton}
                    disabled={Boolean(action)}
                    onClick={() => transition("stop")}
                  >
                    <Square size={16} /> Stop
                  </button>
                )}
              </div>

              {!session &&
                selectedTask?.status !== "in_progress" && (
                <p className={styles.muted}>
                  Select an In Progress task to start tracking.
                </p>
              )}

              {session && session.task_id !== taskId && (
                <p className={styles.muted}>
                  Your open timer belongs to another task.
                  Stop it before starting a new session.
                </p>
              )}

              <p className={styles.muted}>
                Pause during breaks. Stop tracking before
                submitting completed work. Timers persist
                after refreshing or leaving this page.
              </p>
            </>
          )}
        </div>
      )}

      <div className={styles.card}>
        <div className={styles.filters}>
          <label>
            Project

            <select
              value={projectId}
              disabled={Boolean(action)}
              onChange={(e) => {
                setProjectFilter(e.target.value);
                setTaskFilter("");
                setSkip(0);
              }}
            >
              {!projects.length && (
                <option value="">No projects available</option>
              )}

              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </select>
          </label>

          <label>
            Task

            <select
              value={taskId}
              disabled={Boolean(action)}
              onChange={(e) => {
                setTaskFilter(e.target.value);
                setSkip(0);
              }}
            >
              {!visibleTasks.length && (
                <option value="">No tasks available</option>
              )}

              {visibleTasks.map((task) => (
                <option key={task.id} value={task.id}>
                  {task.title} — {task.status.replaceAll("_", " ")}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      {!developer && projectId && (
        <div className={styles.card}>
          <h2>Project Time Overview</h2>

          {projectData.error && (
            <p className={styles.error}>{projectData.error}</p>
          )}

          {!projectData.ready && !projectData.error && (
            <p>Loading project time...</p>
          )}

          {projectSummary && (
            <>
              <Stats items={[
                [
                  "Estimated time",
                  duration(projectSummary.total_estimated_minutes * 60000),
                ],
                [
                  "Total tracked time",
                  duration(projectSummary.tracked_ms),
                ],
                [
                  "Stopped sessions time",
                  duration(projectSummary.stopped_ms),
                ],
              ]} />

              <p className={styles.muted}>
                {projectSummary.estimated_task_count} of{" "}
                {projectSummary.task_count} tasks have estimates.
                Tracked time includes open sessions.
              </p>
            </>
          )}
        </div>
      )}

      {taskId && (
        <div className={styles.card}>
          <div className={styles.header}>
            <h2>{selectedTask.title}</h2>
            <span className={styles.muted}>
              {selectedTask.assigned_to_name}
            </span>
          </div>

          {taskData.error && (
            <p className={styles.error}>{taskData.error}</p>
          )}

          {!taskData.ready && !taskData.error && (
            <p>Loading task time...</p>
          )}

          {summary && (
            <>
              <Stats items={[
                [
                  "Estimated time",
                  summary.estimated_minutes == null
                    ? "Not set"
                    : duration(summary.estimated_minutes * 60000),
                ],
                ["Tracked time", duration(summary.tracked_ms)],
                ["Sessions", summary.session_count],
              ]} />

              {manager && (
                <EstimateEditor
                  key={`${taskId}:${summary.estimated_minutes}`}
                  value={summary.estimated_minutes}
                  busy={Boolean(action)}
                  onSave={saveEstimate}
                />
              )}

              <h3>Session History</h3>

              {!sessions.length && (
                <p>No recorded time sessions.</p>
              )}

              {sessions.length > 0 && (
                <div className={timerStyles.tableWrap}>
                  <table className={timerStyles.table}>
                    <thead>
                      <tr>
                        <th>Developer</th>
                        <th>Started</th>
                        <th>Duration</th>
                        <th>Status</th>
                        <th>Stopped</th>
                      </tr>
                    </thead>

                    <tbody>
                      {sessions.map((item) => (
                        <tr key={item.id}>
                          <td>{item.developer_name}</td>
                          <td>{formatDate(item.started_at)}</td>
                          <td>{duration(item.elapsed_ms)}</td>
                          <td>
                            <span className={
                              item.status === "paused"
                                ? styles.draft
                                : styles.submitted
                            }>
                              {item.status}
                            </span>
                          </td>
                          <td>{formatDate(item.stopped_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <div className={styles.pagination}>
                <button
                  type="button"
                  className={styles.secondary}
                  disabled={skip === 0 || Boolean(action)}
                  onClick={() =>
                    setSkip((value) =>
                      Math.max(0, value - PAGE_SIZE)
                    )
                  }
                >
                  Previous
                </button>

                <span>
                  Page {Math.floor(skip / PAGE_SIZE) + 1}
                </span>

                <button
                  type="button"
                  className={styles.secondary}
                  disabled={
                    Boolean(action) ||
                    sessions.length < PAGE_SIZE
                  }
                  onClick={() =>
                    setSkip((value) => value + PAGE_SIZE)
                  }
                >
                  Next
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </section>
  );
}

