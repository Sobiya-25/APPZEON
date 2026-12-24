"use client";

import { useEffect, useRef, useState } from "react";

import {
  Paperclip,
  Upload,
  Download,
  Trash2,
  FileText,
  RefreshCw,
  Lock,
} from "lucide-react";

import {
  getTaskAttachments,
  uploadTaskAttachment,
  downloadTaskAttachment,
  deleteTaskAttachment,
} from "@/lib/api";

import styles from "./TaskAttachments.module.css";


const MAX_SIZE = 10 * 1024 * 1024;

const ALLOWED_EXTENSIONS = [
  "pdf",
  "png",
  "jpg",
  "jpeg",
  "txt",
  "zip",
  "docx",
  "xlsx",
];


function formatSize(bytes) {
  if (bytes < 1024) {
    return `${bytes} B`;
  }

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(2)} KiB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(2)} MiB`;
}


function formatTime(value) {
  return new Date(value).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  });
}


export default function TaskAttachments({ task, user }) {
  const [attachments, setAttachments] = useState([]);
  const [file, setFile] = useState(null);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  const fileInput = useRef(null);

  const canModify =
    user.role === "developer" &&
    String(task.assigned_to) === String(user.id) &&
    ["pending", "in_progress"].includes(task.status);

  const limitReached = attachments.length >= 10;


  function refresh() {
    setRefreshKey((value) => value + 1);
  }


  useEffect(() => {
    let active = true;

    async function loadAttachments() {
      setLoading(true);
      setError("");

      try {
        const result = await getTaskAttachments(task.id);

        if (!Array.isArray(result)) {
          throw new Error("Unexpected attachment response.");
        }

        if (active) {
          setAttachments(result);
        }
      } catch (err) {
        if (active) {
          setError(err.message);
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    loadAttachments();

    return () => {
      active = false;
    };
  }, [task.id, refreshKey]);


  function selectFile(event) {
    const selected = event.target.files?.[0];

    setError("");
    setMessage("");
    setFile(null);

    if (!selected) return;

    const extension = selected.name
      .split(".")
      .pop()
      .toLowerCase();

    if (!ALLOWED_EXTENSIONS.includes(extension)) {
      setError("Unsupported file type.");
      event.target.value = "";
      return;
    }

    if (selected.size === 0) {
      setError("Empty files cannot be uploaded.");
      event.target.value = "";
      return;
    }

    if (selected.size > MAX_SIZE) {
      setError("Maximum file size is 10 MiB.");
      event.target.value = "";
      return;
    }

    setFile(selected);
  }


  async function handleUpload() {
    if (!file || !canModify || limitReached) return;

    setBusy(true);
    setError("");
    setMessage("");

    try {
      await uploadTaskAttachment(task.id, file);

      setMessage("Attachment uploaded successfully.");
      setFile(null);

      if (fileInput.current) {
        fileInput.current.value = "";
      }

      refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }


  async function handleDownload(attachment) {
    setBusy(true);
    setError("");

    try {
      const blob = await downloadTaskAttachment(
        task.id,
        attachment.id
      );

      const url = URL.createObjectURL(blob);

      const link = document.createElement("a");

      link.href = url;
      link.download = attachment.original_name;

      document.body.appendChild(link);
      link.click();
      link.remove();

      setTimeout(() => {
        URL.revokeObjectURL(url);
      }, 30000);

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }


  async function handleDelete(attachment) {
    if (
      !canModify ||
      attachment.uploaded_by !== user.id
    ) {
      return;
    }

    if (!window.confirm(
      `Remove "${attachment.original_name}"?`
    )) {
      return;
    }

    setBusy(true);
    setError("");
    setMessage("");

    try {
      await deleteTaskAttachment(
        task.id,
        attachment.id
      );

      setMessage("Attachment removed successfully.");
      refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }


  return (
    <section className={styles.container}>
      <div className={styles.header}>
        <div className={styles.title}>
          <Paperclip size={20} />
          <h3>Task Attachments</h3>

          <span className={styles.count}>
            {attachments.length}/10
          </span>
        </div>

        <button
          type="button"
          className={styles.iconButton}
          onClick={refresh}
          disabled={loading || busy}
          aria-label="Refresh attachments"
          title="Refresh attachments"
        >
          <RefreshCw size={16} />
        </button>
      </div>

      {error && (
        <div className={styles.error} role="alert">
          {error}
        </div>
      )}

      {message && (
        <div className={styles.success} role="status">
          {message}
        </div>
      )}

      {canModify ? (
        <div className={styles.uploadBox}>
          <Upload size={25} />

          <strong>Upload completed work</strong>

          <p>
            PDF, Word, Excel, PNG, JPEG, TXT or ZIP.
            Maximum 10 MiB per file.
          </p>

          <input
            ref={fileInput}
            className={styles.fileInput}
            type="file"
            aria-label="Choose task attachment"
            accept=".pdf,.png,.jpg,.jpeg,.txt,.zip,.docx,.xlsx"
            onChange={selectFile}
            disabled={busy || loading || limitReached}
          />

          {file && (
            <span className={styles.fileInfo}>
              {file.name} | {formatSize(file.size)}
            </span>
          )}

          {limitReached && (
            <p>Maximum attachment limit reached.</p>
          )}

          <button
            type="button"
            className={styles.primary}
            onClick={handleUpload}
            disabled={!file || busy || loading || limitReached}
          >
            <Upload size={16} />
            {busy ? "Please wait..." : "Upload Attachment"}
          </button>
        </div>
      ) : (
        <div className={styles.readOnly}>
          <Lock size={16} />

          {user.role === "developer"
            ? "Attachments are read-only for this task."
            : "Review and download submitted task files."}
        </div>
      )}

      <div className={styles.list}>
        {loading ? (
          <p className={styles.empty}>Loading attachments...</p>
        ) : attachments.length === 0 ? (
          <p className={styles.empty}>No attachments uploaded yet.</p>
        ) : (
          attachments.map((attachment) => (
            <article
              key={attachment.id}
              className={styles.fileItem}
            >
              <div className={styles.fileIcon}>
                <FileText size={22} />
              </div>

              <div className={styles.fileDetails}>
                <strong>
                  {attachment.original_name}
                </strong>

                <span>
                  {formatSize(attachment.size_bytes)}
                  {" | "}
                  {formatTime(attachment.created_at)}
                </span>
              </div>

              <div className={styles.actions}>
                <button
                  type="button"
                  className={styles.iconButton}
                  title="Download attachment"
                  aria-label={`Download ${attachment.original_name}`}
                  disabled={busy}
                  onClick={() => handleDownload(attachment)}
                >
                  <Download size={18} />
                </button>

                {canModify &&
                  attachment.uploaded_by === user.id && (
                    <button
                      type="button"
                      className={styles.deleteButton}
                      title="Remove attachment"
                      aria-label={`Remove ${attachment.original_name}`}
                      disabled={busy || loading}
                      onClick={() => handleDelete(attachment)}
                    >
                      <Trash2 size={18} />
                    </button>
                  )}
              </div>
            </article>
          ))
        )}
      </div>
    </section>
  );
}
