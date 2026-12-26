"use client";

import { useRef, useState } from "react";
import { Sparkles } from "lucide-react";
import { generateTaskDescriptionDraft } from "@/lib/api";
import styles from "./TaskDescriptionAssistant.module.css";

export default function TaskDescriptionAssistant({
  title,
  description,
  onApply,
}) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const lock = useRef(false);

  const normalizedTitle = (title || "").trim();
  const validTitle =
    normalizedTitle.length >= 2 &&
    normalizedTitle.length <= 200;

  const currentDraft =
    result?.title === normalizedTitle ? result.draft : "";

  async function generateDraft() {
    if (!validTitle || lock.current) return;

    const requestedTitle = normalizedTitle;

    lock.current = true;
    setBusy(true);
    setError("");
    setResult(null);

    try {
      const data = await generateTaskDescriptionDraft(requestedTitle);

      if (
        data.title !== requestedTitle ||
        typeof data.draft !== "string" ||
        !data.draft.trim() ||
        data.draft.length > 3000
      ) {
        throw new Error("AI returned an invalid description.");
      }

      setResult({
        title: requestedTitle,
        draft: data.draft.trim(),
      });
    } catch (err) {
      setError(err.message || "Unable to generate AI description.");
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  function applyDraft() {
    if (!currentDraft || busy) return;

    if (
      description?.trim() &&
      !window.confirm("Replace the existing description with this AI draft?")
    ) {
      return;
    }

    onApply(currentDraft, normalizedTitle);
    setResult(null);
  }

  return (
    <section className={styles.panel}>
      <div className={styles.heading}>
        <Sparkles size={19} />
        AI Task Assistant
      </div>

      <p className={styles.hint}>
        Generate an editable task description with requirements
        and acceptance criteria.
      </p>

      <p className={styles.notice}>
        Only the task title is sent to Gemini.
        Do not include confidential information.
      </p>

      <div className={styles.actions}>
        <button
          type="button"
          className={styles.button}
          disabled={!validTitle || busy}
          onClick={generateDraft}
        >
          <Sparkles size={16} />
          {busy ? "Generating..." : "Generate AI Description"}
        </button>
      </div>

      {!validTitle && (
        <p className={styles.hint}>
          Enter a task title to generate a description.
        </p>
      )}

      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}

      {result && !currentDraft && (
        <p className={styles.hint}>
          Task title changed. Generate a new draft.
        </p>
      )}

      {currentDraft && (
        <>
          <div className={styles.preview}>
            {currentDraft}
          </div>

          <button
            type="button"
            className={styles.apply}
            onClick={applyDraft}
            disabled={busy}
          >
            Use Draft
          </button>
        </>
      )}
    </section>
  );
}
