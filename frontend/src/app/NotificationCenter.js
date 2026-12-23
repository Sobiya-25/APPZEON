"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";

import { Bell, X, Send, CheckCheck } from "lucide-react";

import {
  getNotifications,
  getNotificationRecipients,
  sendNotification,
  markNotificationRead,
  markAllNotificationsRead,
} from "@/lib/api";

import styles from "./NotificationCenter.module.css";

export default function NotificationCenter({
  user,
  projects = [],
}) {
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState("inbox");

  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const [inboxError, setInboxError] = useState("");
  const [formError, setFormError] = useState("");
  const [success, setSuccess] = useState("");

  const [recipients, setRecipients] = useState([]);
  const [selected, setSelected] = useState([]);
  const [recipientLoading, setRecipientLoading] =
    useState(false);

  const [projectId, setProjectId] = useState("");
  const [sendToAll, setSendToAll] = useState(false);
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");

  const requestId = useRef(0);

  const isAdmin = user.role === "admin";
  const isManager = user.role === "project_manager";
  const canSend = isAdmin || isManager;

  const loadNotifications = useCallback(async () => {
    const id = ++requestId.current;

    try {
      const result = await getNotifications({
        limit: 50,
      });

      if (id !== requestId.current) return;

      setNotifications(result.items || []);
      setUnreadCount(result.unread_count || 0);
      setInboxError("");
    } catch (error) {
      if (id === requestId.current) {
        setInboxError(error.message);
      }
    } finally {
      if (id === requestId.current) {
        setLoading(false);
      }
    }
  }, []);

  // Refresh notifications every 15 seconds.

  useEffect(() => {
    loadNotifications();

    const timer = setInterval(
      loadNotifications,
      15000
    );

    return () => {
      clearInterval(timer);
      requestId.current += 1;
    };
  }, [loadNotifications]);

  // Retrieve permitted recipients from the backend.

  useEffect(() => {
    if (
      !open ||
      tab !== "compose" ||
      !canSend
    ) {
      return;
    }

    if (isManager && !projectId) {
      setRecipients([]);
      return;
    }

    let active = true;

    setRecipientLoading(true);
    setRecipients([]);
    setFormError("");

    getNotificationRecipients(projectId)
      .then((data) => {
        if (active) {
          setRecipients(data || []);
        }
      })
      .catch((error) => {
        if (active) {
          setFormError(error.message);
        }
      })
      .finally(() => {
        if (active) {
          setRecipientLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [open, tab, canSend, isManager, projectId]);

  function toggleRecipient(id) {
    setSelected((previous) =>
      previous.includes(id)
        ? previous.filter((item) => item !== id)
        : [...previous, id]
    );
  }

  async function handleSend(event) {
    event.preventDefault();

    setFormError("");
    setSuccess("");

    if (isManager && !projectId) {
      setFormError("Please select a project.");
      return;
    }

    if (!sendToAll && selected.length === 0) {
      setFormError("Select at least one recipient.");
      return;
    }

    setBusy(true);

    try {
      const result = await sendNotification({
        recipient_ids: sendToAll ? [] : selected,
        send_to_all: sendToAll,
        project_id: projectId || null,
        title: title.trim(),
        message: message.trim(),
      });

      setSuccess(
        `Notification sent to ${result.sent_count} member(s).`
      );

      setTitle("");
      setMessage("");
      setSelected([]);
      setSendToAll(false);
    } catch (error) {
      setFormError(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleRead(notificationId) {
    setBusy(true);

    try {
      await markNotificationRead(notificationId);
      await loadNotifications();
    } catch (error) {
      setInboxError(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleReadAll() {
    setBusy(true);

    try {
      await markAllNotificationsRead();
      await loadNotifications();
    } catch (error) {
      setInboxError(error.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.center}>
      <button
        type="button"
        className={`icon-button ${styles.bell}`}
        aria-label={`Notifications, ${unreadCount} unread`}
        aria-expanded={open}
        onClick={() => {
          setOpen(!open);

          if (!open) {
            setTab("inbox");
            loadNotifications();
          }
        }}
      >
        <Bell size={21} />

        {unreadCount > 0 && (
          <span className={styles.badge}>
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <section
          className={styles.panel}
          role="dialog"
          aria-label="Notifications"
          onKeyDown={(event) => {
            if (event.key === "Escape") {
              setOpen(false);
            }
          }}
        >
          <div className={styles.header}>
            <h3>Notifications</h3>

            <button
              className="icon-button"
              type="button"
              aria-label="Close notifications"
              onClick={() => setOpen(false)}
            >
              <X size={20} />
            </button>
          </div>

          <div className={styles.tabs}>
            <button
              type="button"
              className={
                tab === "inbox" ? styles.active : ""
              }
              onClick={() => setTab("inbox")}
            >
              Inbox ({unreadCount})
            </button>

            {canSend && (
              <button
                type="button"
                className={
                  tab === "compose" ? styles.active : ""
                }
                onClick={() => setTab("compose")}
              >
                Send notification
              </button>
            )}
          </div>

          {tab === "inbox" && (
            <div className={styles.inbox}>
              <button
                type="button"
                className={styles.markAll}
                disabled={busy || unreadCount === 0}
                onClick={handleReadAll}
              >
                <CheckCheck size={16} />
                Mark all as read
              </button>

              {inboxError && (
                <p className={styles.error} role="alert">
                  {inboxError}
                </p>
              )}

              {loading ? (
                <p className={styles.empty}>
                  Loading notifications...
                </p>
              ) : notifications.length === 0 ? (
                <p className={styles.empty}>
                  No notifications yet.
                </p>
              ) : (
                notifications.map((item) => (
                  <article
                    key={item.id}
                    className={`${styles.item} ${
                      !item.read_at ? styles.unread : ""
                    }`}
                  >
                    <strong>{item.title}</strong>

                    <p>{item.message}</p>

                    <small>
                      {item.sender_name || "Taskora"} ·{" "}
                      {new Date(
                        item.created_at
                      ).toLocaleString("en-IN")}
                    </small>

                    {!item.read_at && (
                      <button
                        type="button"
                        disabled={busy}
                        className={styles.readButton}
                        onClick={() => handleRead(item.id)}
                      >
                        Mark as read
                      </button>
                    )}
                  </article>
                ))
              )}
            </div>
          )}

          {tab === "compose" && canSend && (
            <form
              className={styles.form}
              onSubmit={handleSend}
            >
              <label>
                Project {isManager ? "(required)" : "(optional)"}

                <select
                  value={projectId}
                  required={isManager}
                  onChange={(event) => {
                    setProjectId(event.target.value);
                    setSelected([]);
                    setRecipients([]);
                    setSendToAll(false);
                  }}
                >
                  <option value="">
                    {isManager
                      ? "Select project"
                      : "All workspace projects"}
                  </option>

                  {projects.map((project) => (
                    <option
                      key={project.id}
                      value={project.id}
                    >
                      {project.name}
                    </option>
                  ))}
                </select>
              </label>

              {isAdmin && (
                <label className={styles.check}>
                  <input
                    type="checkbox"
                    checked={sendToAll}
                    onChange={(event) => {
                      setSendToAll(event.target.checked);
                      setSelected([]);
                    }}
                  />
                  Send to all eligible members
                </label>
              )}

              {!sendToAll && (
                <div className={styles.recipients}>
                  <strong>Select recipients</strong>

                  {recipientLoading && (
                    <p>Loading members...</p>
                  )}

                  {!recipientLoading &&
                    recipients.length === 0 && (
                      <p>No eligible members selected.</p>
                    )}

                  {recipients.map((person) => (
                    <label
                      key={person.id}
                      className={styles.check}
                    >
                      <input
                        type="checkbox"
                        checked={selected.includes(person.id)}
                        disabled={
                          selected.length >= 100 &&
                          !selected.includes(person.id)
                        }
                        onChange={() =>
                          toggleRecipient(person.id)
                        }
                      />

                      <div>
                        <strong>{person.full_name}</strong>

                        <small>
                          {person.role.replaceAll("_", " ")}
                        </small>
                      </div>
                    </label>
                  ))}
                </div>
              )}

              <label>
                Title
                <input
                  value={title}
                  onChange={(event) =>
                    setTitle(event.target.value)
                  }
                  maxLength={150}
                  required
                />
              </label>

              <label>
                Message
                <textarea
                  value={message}
                  onChange={(event) =>
                    setMessage(event.target.value)
                  }
                  maxLength={2000}
                  rows={4}
                  required
                />
              </label>

              {formError && (
                <p className={styles.error} role="alert">
                  {formError}
                </p>
              )}

              {success && (
                <p className={styles.success} role="status">
                  {success}
                </p>
              )}

              <button
                type="submit"
                className={styles.send}
                disabled={
                  busy ||
                  recipientLoading ||
                  !title.trim() ||
                  !message.trim()
                }
              >
                <Send size={16} />
                {busy ? "Sending..." : "Send notification"}
              </button>
            </form>
          )}
        </section>
      )}
    </div>
  );
}