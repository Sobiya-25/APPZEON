"use client";

import { useEffect, useRef, useState } from "react";
import { Plus, Pencil, RefreshCw } from "lucide-react";

import {
  getClientRequirements,
  createClientRequirement,
  updateClientRequirement,
} from "@/lib/api";

import styles from "./ClientRequirements.module.css";

const SERVICES = {
  website: "Website Development",
  application: "Application Development",
  maintenance: "Maintenance & Support",
  redesign: "Website Redesign",
  api_integration: "API Integration",
  testing: "Software Testing",
  deployment: "Cloud Deployment",
  consulting: "Technical Consulting",
  other: "Other",
};

const PLATFORMS = {
  web: "Web",
  android: "Android",
  ios: "iOS",
  mobile: "Android & iOS",
  web_and_mobile: "Web & Mobile",
  desktop: "Desktop",
  api: "API / Backend",
  other: "Other",
};

const REQUIREMENTS = {
  pending: "Pending",
  in_discussion: "In Discussion",
  finalized: "Finalized",
  cancelled: "Cancelled",
};

const PROPOSALS = {
  not_sent: "Not Sent",
  sent: "Sent",
  negotiating: "Negotiating",
  approved: "Approved",
  rejected: "Rejected",
};

const CURRENCIES = [
  "INR", "USD", "EUR", "GBP", "AED", "SGD"
];

const EMPTY = {
  title: "",
  service_type: "website",
  platform: "",
  requirements: "",
  proposal_notes: "",
  estimated_budget: "",
  budget_currency: "INR",
  delivery_date: "",
  requirement_status: "pending",
  proposal_status: "not_sent",
  project_id: "",
};

const PAGE_SIZE = 20;

function options(values) {
  return Object.entries(values).map(([key, label]) => (
    <option key={key} value={key}>
      {label}
    </option>
  ));
}

function formatBudget(item) {
  if (item.estimated_budget == null) {
    return "Not estimated";
  }

  return new Intl.NumberFormat(
    item.budget_currency === "INR" ? "en-IN" : "en-US",
    {
      style: "currency",
      currency: item.budget_currency,
    }
  ).format(Number(item.estimated_budget));
}

function formatDate(value) {
  if (!value) return "Not set";

  return new Date(
    `${value}T00:00:00Z`
  ).toLocaleDateString("en-IN", {
    timeZone: "UTC",
  });
}

function Info({ label, children }) {
  return (
    <div className={styles.info}>
      <span>{label}</span>
      <strong>{children}</strong>
    </div>
  );
}

export default function ClientRequirements({
  client,
  linkedProjects = [],
}) {
  const [list, setList] = useState(null);
  const [page, setPage] = useState(0);
  const [reload, setReload] = useState(0);

  const [draft, setDraft] = useState(null);
  const [editing, setEditing] = useState(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [loadError, setLoadError] = useState("");
  const [notice, setNotice] = useState("");

  const formRef = useRef(null);
  const saving = useRef(false);

  useEffect(() => {
    const controller = new AbortController();

    setList(null);
    setLoadError("");

    getClientRequirements(client.id, {
      skip: page * PAGE_SIZE,
      limit: PAGE_SIZE,
      signal: controller.signal,
    })
      .then((data) => {
        if (!controller.signal.aborted) {
          setList(data);
        }
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setLoadError(err.message);
        }
      });

    return () => controller.abort();
  }, [client.id, page, reload]);

  const formOpen = draft !== null;

  useEffect(() => {
    if (formOpen) {
      formRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "nearest",
      });
    }
  }, [formOpen]);

  function openForm(item = null) {
    if (busy) return;

    setError("");
    setNotice("");
    setEditing(item);

    if (item) {
      setDraft(
        Object.fromEntries(
          Object.keys(EMPTY).map((key) => [
            key,
            item[key] == null
              ? ""
              : String(item[key]),
          ])
        )
      );
    } else {
      setDraft({ ...EMPTY });
    }
  }

  function changeField(key, value) {
    setDraft((previous) => {
      const next = {
        ...previous,
        [key]: value,
      };

      if (
        next.requirement_status !== "finalized" ||
        next.proposal_status !== "approved"
      ) {
        next.project_id = "";
      }

      return next;
    });
  }

  function closeForm() {
    setDraft(null);
    setEditing(null);
    setError("");
  }

  async function saveRequest(event) {
    event.preventDefault();

    if (!draft || saving.current) return;

    const payload = {
      ...draft,
      title: draft.title.trim(),
      platform: draft.platform || null,
      requirements: draft.requirements.trim() || null,
      proposal_notes: draft.proposal_notes.trim() || null,
      estimated_budget:
        draft.estimated_budget === ""
          ? null
          : draft.estimated_budget,
      delivery_date: draft.delivery_date || null,
      project_id: draft.project_id || null,
    };

    setError("");
    setNotice("");

    if (payload.title.length < 2) {
      setError("Enter a valid project name.");
      return;
    }

    if (
      payload.estimated_budget !== null &&
      !/^\d{1,12}(\.\d{1,2})?$/.test(
        payload.estimated_budget
      )
    ) {
      setError(
        "Enter a valid non-negative budget with up to two decimal places."
      );
      return;
    }

    saving.current = true;
    setBusy(true);

    try {
      if (editing) {
        await updateClientRequirement(
          client.id,
          editing.id,
          {
            ...payload,
            version: editing.version,
          }
        );
      } else {
        await createClientRequirement(
          client.id,
          payload
        );

        setPage(0);
      }

      setNotice(
        editing
          ? "Project request updated successfully."
          : "Project request created successfully."
      );

      closeForm();
      setReload((value) => value + 1);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
      saving.current = false;
    }
  }

  const canLink =
    draft?.requirement_status === "finalized" &&
    draft?.proposal_status === "approved";

  return (
    <section className={styles.section}>
      <div className={styles.header}>
        <div>
          <h3>Project Requests</h3>

          <p>
            Manage project requirements, proposals,
            budgets and delivery dates for this client.
          </p>
        </div>

        <div className={styles.actions}>
          <button
            type="button"
            disabled={busy}
            onClick={() => setReload((n) => n + 1)}
          >
            <RefreshCw size={16} />
            Refresh
          </button>

          <button
            type="button"
            className={styles.primary}
            disabled={
              busy ||
              !!draft ||
              client.status === "inactive"
            }
            onClick={() => openForm()}
          >
            <Plus size={18} />
            New Request
          </button>
        </div>
      </div>

      {notice && (
        <div className={styles.success} role="status">
          {notice}
        </div>
      )}

      {client.status === "inactive" && (
        <p>Reactivate the client to create new requests.</p>
      )}

      {draft && (
        <form
          ref={formRef}
          className={styles.form}
          onSubmit={saveRequest}
        >
          <h4>
            {editing
              ? "Edit Project Request"
              : "Create Project Request"}
          </h4>

          <fieldset
            className={styles.fields}
            disabled={busy}
          >
            <label>
              Project / Service Name *

              <input
                required
                maxLength={180}
                minLength={2}
                value={draft.title}
                placeholder="Corporate Website"
                onChange={(e) =>
                  changeField("title", e.target.value)
                }
              />
            </label>

            <label>
              Service Type

              <select
                value={draft.service_type}
                onChange={(e) =>
                  changeField("service_type", e.target.value)
                }
              >
                {options(SERVICES)}
              </select>
            </label>

            <label>
              Platform

              <select
                value={draft.platform}
                onChange={(e) =>
                  changeField("platform", e.target.value)
                }
              >
                <option value="">Select platform</option>
                {options(PLATFORMS)}
              </select>
            </label>

            <label>
              Budget Currency

              <select
                value={draft.budget_currency}
                onChange={(e) =>
                  changeField("budget_currency", e.target.value)
                }
              >
                {CURRENCIES.map((currency) => (
                  <option key={currency} value={currency}>
                    {currency}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Estimated Budget

              <input
                inputMode="decimal"
                maxLength={15}
                value={draft.estimated_budget}
                placeholder="150000.00"
                onChange={(e) =>
                  changeField("estimated_budget", e.target.value)
                }
              />
            </label>

            <label>
              Expected Delivery Date

              <input
                type="date"
                value={draft.delivery_date}
                onChange={(e) =>
                  changeField("delivery_date", e.target.value)
                }
              />
            </label>

            <label>
              Requirement Status

              <select
                value={draft.requirement_status}
                onChange={(e) =>
                  changeField(
                    "requirement_status",
                    e.target.value
                  )
                }
              >
                {options(REQUIREMENTS)}
              </select>
            </label>

            <label>
              Proposal Status

              <select
                value={draft.proposal_status}
                onChange={(e) =>
                  changeField("proposal_status", e.target.value)
                }
              >
                {options(PROPOSALS)}
              </select>
            </label>

            <label>
              Linked Project

              <select
                disabled={!canLink}
                value={draft.project_id}
                onChange={(e) =>
                  changeField("project_id", e.target.value)
                }
              >
                <option value="">No project linked</option>

                {linkedProjects.map((project) => (
                  <option
                    key={project.project_id}
                    value={project.project_id}
                  >
                    {project.project_name}
                  </option>
                ))}
              </select>

              <small>
                Finalize requirements and approve the
                proposal before linking a project. Use the
                Linked Projects section below to associate
                an existing project with this client.
              </small>
            </label>

            <label className={styles.full}>
              Business Requirements

              <textarea
                rows={4}
                maxLength={5000}
                value={draft.requirements}
                onChange={(e) =>
                  changeField("requirements", e.target.value)
                }
              />
            </label>

            <label className={styles.full}>
              Proposal & Negotiation Notes

              <textarea
                rows={3}
                maxLength={5000}
                value={draft.proposal_notes}
                onChange={(e) =>
                  changeField("proposal_notes", e.target.value)
                }
              />
            </label>
          </fieldset>

          {error && (
            <div className={styles.error} role="alert">
              {error}
            </div>
          )}

          <div className={styles.actions}>
            <button
              type="button"
              disabled={busy}
              onClick={closeForm}
            >
              Cancel
            </button>

            <button
              type="submit"
              disabled={busy}
              className={styles.primary}
            >
              {busy ? "Saving..." : "Save Request"}
            </button>
          </div>
        </form>
      )}

      {loadError && (
        <div className={styles.error} role="alert">
          {loadError}
        </div>
      )}

      {!list && !loadError && (
        <p>Loading project requests...</p>
      )}

      {list && (
        <>
          <p className={styles.muted}>
            {list.total} project request
            {list.total === 1 ? "" : "s"}
          </p>

          {list.items.length === 0 && (
            <p>No project requests created yet.</p>
          )}

          <div className={styles.cards}>
            {list.items.map((item) => (
              <article
                key={item.id}
                className={styles.card}
              >
                <div className={styles.header}>
                  <div>
                    <span className={styles.badge}>
                      {item.request_code}
                    </span>

                    <h4>{item.title}</h4>
                  </div>

                  <button
                    type="button"
                    disabled={busy || !!draft}
                    onClick={() => openForm(item)}
                  >
                    <Pencil size={16} />
                    Edit Request
                  </button>
                </div>

                <div className={styles.grid}>
                  <Info label="Service Type">
                    {SERVICES[item.service_type]}
                  </Info>

                  <Info label="Platform">
                    {PLATFORMS[item.platform] || "Not set"}
                  </Info>

                  <Info label="Estimated Budget">
                    {formatBudget(item)}
                  </Info>

                  <Info label="Expected Delivery">
                    {formatDate(item.delivery_date)}
                  </Info>

                  <Info label="Requirement Status">
                    {REQUIREMENTS[item.requirement_status]}
                  </Info>

                  <Info label="Proposal Status">
                    <span
                      className={
                        item.proposal_status === "approved"
                          ? styles.approved
                          : styles.badge
                      }
                    >
                      {PROPOSALS[item.proposal_status]}
                    </span>
                  </Info>

                  <Info label="Linked Project">
                    {item.project_name || "Not linked"}
                  </Info>
                </div>

                {item.requirements && (
                  <div className={styles.notes}>
                    <strong>Business Requirements</strong>
                    <p>{item.requirements}</p>
                  </div>
                )}

                {item.proposal_notes && (
                  <div className={styles.notes}>
                    <strong>Proposal Notes</strong>
                    <p>{item.proposal_notes}</p>
                  </div>
                )}
              </article>
            ))}
          </div>

          <div className={styles.pagination}>
            <button
              type="button"
              disabled={page === 0 || busy || !!draft}
              onClick={() => setPage((n) => n - 1)}
            >
              Previous
            </button>

            <span>Page {page + 1}</span>

            <button
              type="button"
              disabled={
                (page + 1) * PAGE_SIZE >= list.total ||
                busy ||
                !!draft
              }
              onClick={() => setPage((n) => n + 1)}
            >
              Next
            </button>
          </div>
        </>
      )}
    </section>
  );
}
