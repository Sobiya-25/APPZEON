"use client";

import { useEffect, useRef, useState } from "react";

import {
  ClipboardList,
  ShieldCheck,
  Plus,
  Pencil,
  Trash2,
  RefreshCw,
  CalendarDays,
} from "lucide-react";

import {
  getPersonalTodos,
  createPersonalTodo,
  updatePersonalTodo,
  deletePersonalTodo,
} from "@/lib/api";

import styles from "./DailyReports.module.css";
import todoStyles from "./PersonalTodos.module.css";

const PAGE_SIZE = 20;

function emptyForm() {
  return {
    title: "",
    notes: "",
    priority: "medium",
    due_date: "",
  };
}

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

function formatDate(value) {
  if (!value) return "No due date";

  return new Date(`${value}T00:00:00Z`).toLocaleDateString(
    "en-IN",
    {
      timeZone: "UTC",
      day: "numeric",
      month: "short",
      year: "numeric",
    }
  );
}

export default function PersonalTodos() {
  const [form, setForm] = useState(emptyForm);
  const [editing, setEditing] = useState(null);

  const [filter, setFilter] = useState("");
  const [priority, setPriority] = useState("");
  const [skip, setSkip] = useState(0);
  const [revision, setRevision] = useState(0);

  const [data, setData] = useState(null);
  const [loadedKey, setLoadedKey] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const actionLock = useRef(false);

  const key = JSON.stringify([
    filter,
    priority,
    skip,
    revision,
  ]);

  const ready = loadedKey === key && !loading && data !== null;

  useEffect(() => {
    const controller = new AbortController();

    setLoading(true);
    setData(null);

    async function load() {
      try {
        const result = await getPersonalTodos(
          {
            status: filter,
            priority,
            skip,
            limit: PAGE_SIZE,
          },
          controller.signal
        );

        if (controller.signal.aborted) return;

        if (!Array.isArray(result.items)) {
          throw new Error("Invalid to-do list response.");
        }

        setData(result);
        setLoadedKey(key);
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err.message || "Unable to load your to-do list.");
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    load();

    return () => controller.abort();
  }, [filter, priority, skip, key]);

  function updateForm(e) {
    const { name, value } = e.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  }

  function resetForm() {
    setEditing(null);
    setForm(emptyForm());
  }

  function editTodo(item) {
    if (
      (form.title.trim() || form.notes.trim()) &&
      !window.confirm("Replace the current form content?")
    ) return;

    setEditing(item);

    setForm({
      title: item.title,
      notes: item.notes || "",
      priority: item.priority,
      due_date: item.due_date || "",
    });

    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function runAction(operation, success) {
    if (actionLock.current) return;

    actionLock.current = true;
    setBusy(true);
    setError("");
    setMessage("");

    try {
      await operation();

      setMessage(success);
    } catch (err) {
      setError(err.message || "To-do operation failed.");
    } finally {
      actionLock.current = false;

      setBusy(false);
      setRevision((value) => value + 1);
    }
  }

  function saveTodo(e) {
    e.preventDefault();

    if (!form.title.trim()) {
      setError("Please enter a to-do title.");
      return;
    }

    const payload = {
      title: form.title.trim(),
      notes: form.notes.trim(),
      priority: form.priority,
      due_date: form.due_date || null,
    };

    runAction(
      async () => {
        if (editing) {
          await updatePersonalTodo(editing.id, {
            ...payload,
            version: editing.version,
          });
        } else {
          await createPersonalTodo(payload);

          setFilter("");
          setPriority("");
          setSkip(0);
        }

        resetForm();
      },
      editing
        ? "To-do updated successfully."
        : "Personal to-do created successfully."
    );
  }

  function toggleTodo(item) {
    const status =
      item.status === "completed" ? "pending" : "completed";

    runAction(
      () => updatePersonalTodo(item.id, {
        status,
        version: item.version,
      }),
      status === "completed"
        ? "To-do completed."
        : "To-do reopened."
    );
  }

  function removeTodo(item) {
    if (!window.confirm(
      `Delete "${item.title}" from your personal list?`
    )) return;

    runAction(
      async () => {
        await deletePersonalTodo(item.id, item.version);

        if (data?.items.length === 1 && skip > 0) {
          setSkip((value) => Math.max(0, value - PAGE_SIZE));
        }
      },
      "To-do deleted successfully."
    );
  }

  return (
    <section className={styles.container}>
      <div className={styles.header}>
        <div>
          <h1>My To-Do List</h1>
          <p>Organise your personal tasks and daily plans.</p>
        </div>

        <button
          type="button"
          className={styles.secondary}
          disabled={busy || loading}
          onClick={() => {
            setError("");
            setRevision((value) => value + 1);
          }}
        >
          <RefreshCw size={16} /> Refresh
        </button>
      </div>

      <div className={todoStyles.privacy}>
        <ShieldCheck size={22} />

        <div>
          <strong>Private to your account</strong>

          <p>
            Your personal to-dos are not shared with other
            Taskora users or sent to the AI assistant.
          </p>
        </div>
      </div>

      {error && (
        <p className={styles.error} role="alert">{error}</p>
      )}

      {message && (
        <p className={styles.success} role="status">
          {message}
        </p>
      )}

      {ready && (
        <div className={styles.stats}>
          {[
            ["Total to-dos", data.total],
            ["Pending", data.pending],
            ["Completed", data.completed],
          ].map(([label, value]) => (
            <div className={styles.stat} key={label}>
              <strong>{value}</strong>
              <span>{label}</span>
            </div>
          ))}
        </div>
      )}

      <div className={styles.card}>
        <h2 className={todoStyles.heading}>
          {editing ? <Pencil size={21} /> : <Plus size={21} />}
          {editing ? "Edit To-Do" : "Create Personal To-Do"}
        </h2>

        <form onSubmit={saveTodo} className={todoStyles.form}>
          <label>
            Title

            <input
              name="title"
              value={form.title}
              onChange={updateForm}
              maxLength={200}
              required
              placeholder="What do you need to do?"
              disabled={busy}
            />
          </label>

          <label>
            Notes (optional)

            <textarea
              name="notes"
              value={form.notes}
              onChange={updateForm}
              maxLength={2000}
              rows={3}
              placeholder="Add your personal notes..."
              disabled={busy}
            />
          </label>

          <div className={styles.filters}>
            <label>
              Priority

              <select
                name="priority"
                value={form.priority}
                onChange={updateForm}
                disabled={busy}
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </label>

            <label>
              Due date (optional)

              <input
                type="date"
                name="due_date"
                value={form.due_date}
                onChange={updateForm}
                disabled={busy}
              />
            </label>
          </div>

          <div className={styles.actions}>
            <button
              type="submit"
              className={styles.primary}
              disabled={busy || !form.title.trim()}
            >
              {editing ? <Pencil size={16} /> : <Plus size={16} />}
              {busy ? "Saving..." :
                editing ? "Save Changes" : "Add To-Do"}
            </button>

            {editing && (
              <button
                type="button"
                className={styles.secondary}
                onClick={resetForm}
                disabled={busy}
              >
                Cancel Edit
              </button>
            )}
          </div>
        </form>
      </div>

      <div className={styles.card}>
        <div className={styles.header}>
          <h2>
            <ClipboardList size={21} /> My Tasks
          </h2>
        </div>

        <div className={styles.filters}>
          <label>
            Status

            <select
              value={filter}
              disabled={busy}
              onChange={(e) => {
                setFilter(e.target.value);
                setSkip(0);
              }}
            >
              <option value="">All statuses</option>
              <option value="pending">Pending</option>
              <option value="completed">Completed</option>
            </select>
          </label>

          <label>
            Priority

            <select
              value={priority}
              disabled={busy}
              onChange={(e) => {
                setPriority(e.target.value);
                setSkip(0);
              }}
            >
              <option value="">All priorities</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </label>
        </div>

        {loading && <p>Loading your private to-dos...</p>}

        {ready && !data.items.length && (
          <div className={todoStyles.empty}>
            <ClipboardList size={30} />
            <p>No personal to-dos found.</p>
          </div>
        )}

        {ready && data.items.map((item) => {
          const completed = item.status === "completed";

          const overdue =
            !completed &&
            item.due_date &&
            item.due_date < todayIST();

          return (
            <article
              key={item.id}
              className={todoStyles.todoItem}
            >
              <input
                type="checkbox"
                className={todoStyles.check}
                checked={completed}
                disabled={busy || editing?.id === item.id}
                aria-label={
                  completed
                    ? `Reopen ${item.title}`
                    : `Complete ${item.title}`
                }
                onChange={() => toggleTodo(item)}
              />

              <div className={todoStyles.todoContent}>
                <h3 className={completed ? todoStyles.done : ""}>
                  {item.title}
                </h3>

                {item.notes && <p>{item.notes}</p>}

                <div className={todoStyles.meta}>
                  <span
                    className={todoStyles[item.priority]}
                  >
                    {item.priority}
                  </span>

                  <span className={
                    overdue ? todoStyles.overdue : styles.muted
                  }>
                    <CalendarDays size={14} />
                    {formatDate(item.due_date)}
                    {overdue ? " · Overdue" : ""}
                  </span>

                  {completed && (
                    <span className={styles.submitted}>
                      Completed
                    </span>
                  )}
                </div>
              </div>

              <div className={todoStyles.itemActions}>
                <button
                  type="button"
                  className={styles.secondary}
                  aria-label={`Edit ${item.title}`}
                  title="Edit"
                  disabled={busy}
                  onClick={() => editTodo(item)}
                >
                  <Pencil size={16} />
                </button>

                <button
                  type="button"
                  className={todoStyles.deleteButton}
                  aria-label={`Delete ${item.title}`}
                  title="Delete"
                  disabled={busy || editing?.id === item.id}
                  onClick={() => removeTodo(item)}
                >
                  <Trash2 size={16} />
                </button>
              </div>
            </article>
          );
        })}

        {ready && (
          <div className={styles.pagination}>
            <button
              type="button"
              className={styles.secondary}
              disabled={skip === 0 || busy}
              onClick={() =>
                setSkip((value) => Math.max(0, value - PAGE_SIZE))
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
              disabled={busy || skip + PAGE_SIZE >= data.matching}
              onClick={() => setSkip((value) => value + PAGE_SIZE)}
            >
              Next
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
