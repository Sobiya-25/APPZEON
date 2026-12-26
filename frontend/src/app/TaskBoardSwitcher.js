"use client";

import { useRef, useState } from "react";

import {
  List,
  LayoutGrid,
  GripVertical,
  CalendarDays,
  MessageSquare,
  Eye,
} from "lucide-react";

import styles from "./TaskBoardSwitcher.module.css";

const COLUMNS = [
  { id: "pending", label: "Pending" },
  { id: "in_progress", label: "In Progress" },
  { id: "in_review", label: "In Review" },
  { id: "completed", label: "Completed" },
];

function formatDate(value) {
  if (!value) return "No deadline";

  return new Date(`${value}T00:00:00Z`).toLocaleDateString(
    "en-IN",
    {
      day: "numeric",
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    }
  );
}

export default function TaskBoardSwitcher({
  children,
  tasks = [],
  projects = [],
  userRole,
  loading,
  onStatus,
  onReview,
  onApprove,
  onSendBack,
  onOpenTask,
  onComments,
}) {
  const [view, setView] = useState("list");

  const [draggedId, setDraggedId] = useState(null);
  const [hovered, setHovered] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const draggedRef = useRef(null);
  const moveLock = useRef(false);

  function getMoveAction(task, destination) {
    if (task.status === destination) return null;

    if (userRole === "developer") {
      if (
        task.status === "pending" &&
        destination === "in_progress" &&
        onStatus
      ) {
        return () => onStatus(task, destination);
      }

      if (
        task.status === "in_progress" &&
        destination === "pending" &&
        onStatus
      ) {
        return () => onStatus(task, destination);
      }

      if (
        task.status === "in_progress" &&
        destination === "in_review" &&
        onReview
      ) {
        return () => onReview(task);
      }
    }

    if (userRole === "project_manager") {
      if (
        task.status === "in_review" &&
        destination === "completed" &&
        onApprove
      ) {
        return () => onApprove(task);
      }

      if (
        task.status === "in_review" &&
        destination === "in_progress" &&
        onSendBack
      ) {
        return () => onSendBack(task);
      }

      if (
        ["pending", "in_progress"].includes(task.status) &&
        ["pending", "in_progress"].includes(destination) &&
        onStatus
      ) {
        return () => onStatus(task, destination);
      }
    }

    return null;
  }

  function availableMoves(task) {
    return COLUMNS.filter(
      (column) => getMoveAction(task, column.id)
    );
  }

  async function moveTask(task, destination) {
    if (moveLock.current) return;

    const action = getMoveAction(task, destination);

    if (!action) {
      setError("This task movement is not permitted.");
      return;
    }

    moveLock.current = true;
    setBusy(true);
    setError("");

    try {
      await action();
    } catch (err) {
      setError(err.message || "Unable to move task.");
    } finally {
      moveLock.current = false;
      setBusy(false);
    }
  }

  function clearDrag() {
    draggedRef.current = null;
    setDraggedId(null);
    setHovered(null);
  }

  function handleDragStart(event, task) {
    if (busy || !availableMoves(task).length) {
      event.preventDefault();
      return;
    }

    draggedRef.current = task.id;
    setDraggedId(task.id);

    event.dataTransfer.setData("text/plain", task.id);
    event.dataTransfer.effectAllowed = "move";
  }

  function handleDragOver(event, destination) {
    const task = tasks.find(
      (item) => item.id === draggedRef.current
    );

    if (!task || busy || !getMoveAction(task, destination)) {
      return;
    }

    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
    setHovered(destination);
  }

  function handleDrop(event, destination) {
    event.preventDefault();

    const task = tasks.find(
      (item) => item.id === draggedRef.current
    );

    clearDrag();

    if (task && getMoveAction(task, destination)) {
      moveTask(task, destination);
    }
  }

  return (
    <div className={styles.wrapper}>
      <div className={styles.toolbar}>
        <div>
          <h2>Task Workspace</h2>
          <p>{tasks.length} matching tasks</p>
        </div>

        <div className={styles.switcher} role="group" aria-label="Task view">
          <button
            type="button"
            className={view === "list" ? styles.active : ""}
            aria-pressed={view === "list"}
            onClick={() => setView("list")}
          >
            <List size={17} /> List
          </button>

          <button
            type="button"
            className={view === "board" ? styles.active : ""}
            aria-pressed={view === "board"}
            onClick={() => setView("board")}
          >
            <LayoutGrid size={17} /> Board
          </button>
        </div>
      </div>

      {view === "list" ? (
        children
      ) : (
        <>
          {error && (
            <p className={styles.error} role="alert">{error}</p>
          )}

          <p className={styles.hint}>
            {userRole === "admin"
              ? "Read-only board. View tasks and their current status."
              : "Drag cards between permitted columns or use Move to."}
          </p>

          {busy && (
            <p className={styles.hint} role="status">
              Updating task...
            </p>
          )}

          {loading ? (
            <p className={styles.hint}>Loading tasks...</p>
          ) : (
            <div className={styles.board}>
              {COLUMNS.map((column) => {
                const columnTasks = tasks.filter(
                  (task) => task.status === column.id
                );

                return (
                  <section
                    key={column.id}
                    className={`${styles.column} ${
                      hovered === column.id ? styles.dropTarget : ""
                    }`}
                    onDragOver={(event) => handleDragOver(event, column.id)}
                    onDragLeave={(event) => {
                      if (!event.currentTarget.contains(event.relatedTarget)) {
                        setHovered(null);
                      }
                    }}
                    onDrop={(event) => handleDrop(event, column.id)}
                  >
                    <div className={styles.columnHeader}>
                      <span className={`${styles.dot} ${styles[column.id]}`} />

                      <h3>{column.label}</h3>

                      <span className={styles.count}>
                        {columnTasks.length}
                      </span>
                    </div>

                    {columnTasks.length === 0 && (
                      <div className={styles.empty}>No tasks</div>
                    )}

                    {columnTasks.map((task) => {
                      const moves = availableMoves(task);

                      const project = projects.find(
                        (item) => item.id === task.project_id
                      );

                      const progress = Math.min(
                        100,
                        Math.max(0, Number(task.progress) || 0)
                      );

                      return (
                        <article
                          key={task.id}
                          className={`${styles.card} ${
                            draggedId === task.id ? styles.dragging : ""
                          }`}
                          draggable={moves.length > 0 && !busy}
                          onDragStart={(event) => handleDragStart(event, task)}
                          onDragEnd={clearDrag}
                        >
                          <div className={styles.cardTop}>
                            <span className={`${styles.priority} ${styles[task.priority] || ""}`}>
                              {task.priority || "medium"}
                            </span>

                            {moves.length > 0 && (
                              <GripVertical
                                size={17}
                                className={styles.grip}
                              />
                            )}
                          </div>

                          <button
                            type="button"
                            className={styles.taskTitle}
                            onClick={() => onOpenTask?.(task)}
                          >
                            {task.title}
                          </button>

                          {(project?.name || task.project_name) && (
                            <p className={styles.project}>
                              {project?.name || task.project_name}
                            </p>
                          )}

                          <div className={styles.assignee}>
                            <span className={styles.avatar}>
                              {(task.assigned_to_name || "U").charAt(0).toUpperCase()}
                            </span>
                            <span>{task.assigned_to_name || "Unassigned"}</span>
                          </div>

                          <div className={`${styles.deadline} ${
                            task.is_overdue ? styles.overdue : ""
                          }`}>
                            <CalendarDays size={14} />
                            {formatDate(task.due_date)}
                          </div>

                          <div className={styles.progressHeader}>
                            <span>Progress</span>
                            <strong>{progress}%</strong>
                          </div>

                          <progress
                            value={progress}
                            max={100}
                            aria-label={`Progress of ${task.title}`}
                            className={styles.progress}
                          />

                          <div className={styles.cardActions}>
                            <button
                              type="button"
                              title="View task details and attachments"
                              aria-label="View task details and attachments"
                              onClick={() => onOpenTask?.(task)}
                            >
                              <Eye size={16} />
                            </button>

                            {onComments && (
                              <button
                                type="button"
                                title="View comments"
                                aria-label="View comments"
                                onClick={() => onComments(task)}
                              >
                                <MessageSquare size={16} />
                              </button>
                            )}

                            {moves.length > 0 && (
                              <select
                                aria-label={`Move ${task.title}`}
                                disabled={busy}
                                value=""
                                onChange={(event) => moveTask(task, event.target.value)}
                              >
                                <option value="" disabled>Move to...</option>

                                {moves.map((move) => (
                                  <option key={move.id} value={move.id}>
                                    {move.label}
                                  </option>
                                ))}
                              </select>
                            )}
                          </div>
                        </article>
                      );
                    })}
                  </section>
                );
              })}
            </div>
          )}
        </>
      )}
    </div>
  );
}
