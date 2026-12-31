"use client";

import ClientRequirements from "./ClientRequirements";

import { useEffect, useRef, useState } from "react";
import { Users, Eye, Pencil, Plus, RefreshCw } from "lucide-react";

import {
  getClients,
  getClient,
  createClient,
  updateClient,
  getClientProjects,
  linkClientProject,
  unlinkClientProject,
  getEmployeeProfiles,
} from "@/lib/api";

import styles from "./EmployeePerformance.module.css";
import crm from "./ClientManagement.module.css";

const PAGE_SIZE = 15;

const STATUS = {
  new: "New Client",
  in_discussion: "In Discussion",
  proposal: "Proposal",
  negotiating: "Negotiating",
  confirmed: "Confirmed",
  inactive: "Inactive",
};

const EMPTY_FORM = {
  name: "",
  company: "",
  email: "",
  phone: "",
  industry: "",
  requirements: "",
  notes: "",
  status: "new",
  follow_up_date: "",
  assigned_manager_id: "",
};

const INPUTS = [
  ["name", "Contact person", "text", 150],
  ["company", "Company name", "text", 200],
  ["email", "Email address", "email", 255],
  ["phone", "Phone number", "tel", 30],
  ["industry", "Industry", "text", 100],
  ["follow_up_date", "Next follow-up", "date", undefined],
];

function prepareForm(client) {
  return Object.fromEntries(
    Object.keys(EMPTY_FORM).map((key) => [
      key,
      client?.[key] ?? EMPTY_FORM[key],
    ])
  );
}

function normalize(form) {
  return Object.fromEntries(
    Object.entries(form).map(([key, value]) => [
      key,
      String(value).trim() || null,
    ])
  );
}

function formatDate(value) {
  if (!value) return "Not scheduled";

  return new Date(`${value}T00:00:00Z`).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

function StatusBadge({ value }) {
  return (
    <span className={`${crm.badge} ${crm[value] || ""}`}>
      {STATUS[value] || value}
    </span>
  );
}

function Info({ label, value }) {
  return (
    <div className={crm.info}>
      <span>{label}</span>
      <strong>{value ?? "Not provided"}</strong>
    </div>
  );
}

async function loadManagers(signal) {
  const managers = [];
  let skip = 0;

  while (!signal.aborted) {
    const result = await getEmployeeProfiles(
      {
        role: "project_manager",
        include_inactive: false,
        skip,
        limit: 100,
      },
      { signal }
    );

    managers.push(...result.items);
    skip += result.items.length;

    if (!result.items.length || skip >= result.total) break;
  }

  return managers;
}

export default function ClientManagement({ user, projects = [] }) {
  const [list, setList] = useState(null);
  const [searchText, setSearchText] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(0);
  const [reload, setReload] = useState(0);
  const [listError, setListError] = useState("");

  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [linked, setLinked] = useState([]);
  const [detailError, setDetailError] = useState("");
  const [projectId, setProjectId] = useState("");

  const [form, setForm] = useState(null);
  const [editBase, setEditBase] = useState(null);
  const [formError, setFormError] = useState("");
  const [managers, setManagers] = useState([]);
  const [managerError, setManagerError] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  const detailRef = useRef(null);
  const formRef = useRef(null);

  useEffect(() => {
    if (user.role !== "admin") return;

    const controller = new AbortController();

    setList(null);
    setListError("");

    getClients(
      {
        search,
        status: statusFilter,
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
      },
      { signal: controller.signal }
    )
      .then((data) => {
        if (!controller.signal.aborted) setList(data);
      })
      .catch((error) => {
        if (!controller.signal.aborted) setListError(error.message);
      });

    return () => controller.abort();
  }, [user.id, user.role, search, statusFilter, page, reload]);

  useEffect(() => {
    if (user.role !== "admin" || selectedId === null) return;

    const controller = new AbortController();

    setDetail(null);
    setLinked([]);
    setDetailError("");

    Promise.all([
      getClient(selectedId, { signal: controller.signal }),
      getClientProjects(selectedId, { signal: controller.signal }),
    ])
      .then(([client, links]) => {
        if (!controller.signal.aborted) {
          setDetail(client);
          setLinked(links);
        }
      })
      .catch((error) => {
        if (!controller.signal.aborted) setDetailError(error.message);
      });

    return () => controller.abort();
  }, [selectedId, reload, user.id, user.role]);

  useEffect(() => {
    if (user.role !== "admin") return;

    const controller = new AbortController();

    loadManagers(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setManagers(data);
      })
      .catch((error) => {
        if (!controller.signal.aborted) {
          setManagerError(error.message);
        }
      });

    return () => controller.abort();
  }, [user.id, user.role]);

  useEffect(() => {
    if (selectedId !== null) {
      detailRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    }
  }, [selectedId]);

  const editing = form !== null;

  useEffect(() => {
    if (editing) {
      formRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    }
  }, [editing]);

  function openForm(client = null) {
    setEditBase(client);
    setForm(prepareForm(client));
    setFormError("");
    setNotice("");
  }

  function changeField(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function viewClient(id) {
    setSelectedId(id);
    setProjectId("");
    setNotice("");
    setReload((value) => value + 1);
  }

  async function saveClient(event) {
    event.preventDefault();

    if (busy || !form) return;

    const current = normalize(form);

    if (!current.name || current.name.length < 2) {
      setFormError("Enter a valid client name.");
      return;
    }

    setBusy(true);
    setFormError("");

    try {
      let saved;

      if (editBase) {
        const previous = normalize(prepareForm(editBase));
        const changes = { version: editBase.version };

        for (const key of Object.keys(current)) {
          if (current[key] !== previous[key]) {
            changes[key] = current[key];
          }
        }

        saved = await updateClient(editBase.id, changes);
      } else {
        saved = await createClient(current);
        setPage(0);
      }

      setNotice("Client details saved successfully.");
      setForm(null);
      setEditBase(null);
      setSelectedId(saved.id);
      setReload((value) => value + 1);
    } catch (error) {
      setFormError(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function changeProject(action, id) {
    if (busy || !detail || !id) return;

    if (
      action === "unlink" &&
      !window.confirm("Remove this client-project association?")
    ) {
      return;
    }

    setBusy(true);
    setDetailError("");
    setNotice("");

    try {
      if (action === "link") {
        await linkClientProject(detail.id, id);
      } else {
        await unlinkClientProject(detail.id, id);
      }

      setProjectId("");

      setNotice(
        action === "link"
          ? "Project linked successfully."
          : "Project unlinked successfully."
      );

      setReload((value) => value + 1);
    } catch (error) {
      setDetailError(error.message);
    } finally {
      setBusy(false);
    }
  }

  if (user.role !== "admin") return null;

  const availableProjects = projects.filter(
    (project) => !linked.some(
      (item) => item.project_id === project.id
    )
  );

  return (
    <div className={styles.workspace}>
      <header className={styles.header}>
        <div>
          <h2><Users size={24} /> Client Management</h2>
          <p>Manage clients, business requirements and follow-ups.</p>
        </div>

        <div className={crm.actions}>
          <button
            type="button"
            className={styles.secondary}
            disabled={busy || editing}
            onClick={() => setReload((value) => value + 1)}
          >
            <RefreshCw size={16} /> Refresh
          </button>

          <button
            type="button"
            className={styles.primary}
            disabled={busy || editing}
            onClick={() => openForm()}
          >
            <Plus size={18} /> New Client
          </button>
        </div>
      </header>

      {notice && <p className={crm.success}>{notice}</p>}

      {form && (
        <section className={styles.panel} ref={formRef}>
          <h3>{editBase ? "Edit Client" : "Register New Client"}</h3>

          <form onSubmit={saveClient}>
            <div className={crm.grid}>
              {INPUTS.map(([key, title, type, maxLength]) => (
                <label className={crm.field} key={key}>
                  {title}{key === "name" ? " *" : ""}

                  <input
                    type={type}
                    value={form[key]}
                    required={key === "name"}
                    maxLength={maxLength}
                    disabled={busy}
                    onChange={(event) =>
                      changeField(key, event.target.value)
                    }
                  />
                </label>
              ))}

              <label className={crm.field}>
                Client status

                <select
                  value={form.status}
                  disabled={busy}
                  onChange={(event) =>
                    changeField("status", event.target.value)
                  }
                >
                  {Object.entries(STATUS).map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </label>

              <label className={crm.field}>
                Assigned Project Manager

                <select
                  value={form.assigned_manager_id}
                  disabled={busy || Boolean(managerError)}
                  onChange={(event) =>
                    changeField("assigned_manager_id", event.target.value)
                  }
                >
                  <option value="">Not assigned</option>

                  {form.assigned_manager_id &&
                    !managers.some(
                      (manager) => manager.user_id === form.assigned_manager_id
                    ) && (
                    <option value={form.assigned_manager_id}>
                      {editBase?.assigned_manager_name || "Current manager"}
                    </option>
                  )}

                  {managers.map((manager) => (
                    <option key={manager.user_id} value={manager.user_id}>
                      {manager.full_name}
                    </option>
                  ))}
                </select>
              </label>

              {[
                ["requirements", "Business requirements"],
                ["notes", "Follow-up notes"],
              ].map(([key, title]) => (
                <label className={`${crm.field} ${crm.wide}`} key={key}>
                  {title}

                  <textarea
                    rows={4}
                    maxLength={5000}
                    value={form[key]}
                    disabled={busy}
                    onChange={(event) =>
                      changeField(key, event.target.value)
                    }
                  />
                </label>
              ))}
            </div>

            {managerError && (
              <p className={styles.error}>Manager list: {managerError}</p>
            )}

            {formError && (
              <p className={styles.error}>{formError}</p>
            )}

            <div className={crm.actions}>
              <button
                type="button"
                className={styles.secondary}
                disabled={busy}
                onClick={() => setForm(null)}
              >
                Cancel
              </button>

              <button
                type="submit"
                className={styles.primary}
                disabled={busy}
              >
                {busy ? "Saving..." : "Save Client"}
              </button>
            </div>
          </form>
        </section>
      )}

      <section className={styles.panel}>
        <h3>Client Directory</h3>

        <form
          className={crm.filters}
          onSubmit={(event) => {
            event.preventDefault();
            setPage(0);
            setSearch(searchText.trim());
            setReload((value) => value + 1);
          }}
        >
          <label className={crm.field}>
            Search clients

            <input
              placeholder="Client ID, name, company or email"
              value={searchText}
              onChange={(event) => setSearchText(event.target.value)}
            />
          </label>

          <label className={crm.field}>
            Status

            <select
              value={statusFilter}
              onChange={(event) => {
                setStatusFilter(event.target.value);
                setPage(0);
              }}
            >
              <option value="">All statuses</option>

              {Object.entries(STATUS).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
          </label>

          <button type="submit" className={styles.primary}>
            Search
          </button>
        </form>

        {listError && <p className={styles.error}>{listError}</p>}

        {!list && !listError && <p>Loading clients...</p>}

        {list && (
          <>
            <p className={styles.muted}>{list.total} matching clients</p>

            <div className={crm.tableWrap}>
              <table className={`${styles.table} ${crm.table}`}>
                <thead>
                  <tr>
                    <th>Client ID</th>
                    <th>Client / Company</th>
                    <th>Status</th>
                    <th>Project Manager</th>
                    <th>Projects</th>
                    <th>Follow-up</th>
                    <th>Actions</th>
                  </tr>
                </thead>

                <tbody>
                  {list.items.map((client) => (
                    <tr key={client.id}>
                      <td><span className={crm.code}>{client.client_code}</span></td>

                      <td>
                        <strong>{client.name}</strong>
                        <small>{client.company || client.email || ""}</small>
                      </td>

                      <td><StatusBadge value={client.status} /></td>
                      <td>{client.assigned_manager_name || "Not assigned"}</td>
                      <td>{client.project_count}</td>
                      <td>{formatDate(client.follow_up_date)}</td>

                      <td>
                        <button
                          type="button"
                          className={styles.secondary}
                          disabled={busy || editing}
                          onClick={() => viewClient(client.id)}
                        >
                          <Eye size={16} /> View
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>

              {!list.items.length && <p>No clients found.</p>}
            </div>

            <div className={styles.pagination}>
              <button
                className={styles.secondary}
                disabled={page === 0}
                onClick={() => setPage((value) => value - 1)}
              >
                Previous
              </button>

              <span>Page {page + 1}</span>

              <button
                className={styles.secondary}
                disabled={(page + 1) * PAGE_SIZE >= list.total}
                onClick={() => setPage((value) => value + 1)}
              >
                Next
              </button>
            </div>
          </>
        )}
      </section>

      {selectedId !== null && (
        <section className={styles.panel} ref={detailRef}>
          {detailError && <p className={styles.error}>{detailError}</p>}

          {!detail && !detailError && <p>Loading client details...</p>}

          {detail?.id === selectedId && (
            <>
              <div className={crm.detailHeader}>
                <div>
                  <h3>{detail.company || detail.name}</h3>
                  <span className={crm.code}>{detail.client_code}</span>
                  <StatusBadge value={detail.status} />
                </div>

                <button
                  type="button"
                  className={styles.primary}
                  disabled={busy || editing}
                  onClick={() => openForm(detail)}
                >
                  <Pencil size={16} /> Edit Client
                </button>
              </div>

              <div className={crm.grid}>
                <Info label="Contact person" value={detail.name} />
                <Info label="Company" value={detail.company} />
                <Info label="Email" value={detail.email} />
                <Info label="Phone" value={detail.phone} />
                <Info label="Industry" value={detail.industry} />
                <Info label="Project Manager" value={detail.assigned_manager_name} />
                <Info label="Next follow-up" value={formatDate(detail.follow_up_date)} />
                <Info label="Linked projects" value={detail.project_count} />
              </div>

              <section className={crm.section}>
                <h3>Business Requirements</h3>
                <p className={crm.longText}>
                  {detail.requirements || "Not provided"}
                </p>

                <h3>Follow-up Notes</h3>
                <p className={crm.longText}>
                  {detail.notes || "No notes added."}
                </p>
              </section>

              <ClientRequirements
                key={detail.id}
                client={detail}
                linkedProjects={linked}
              />

              <section className={crm.section}>
                <h3>Linked Projects</h3>

                {!linked.length && <p>No projects linked yet.</p>}

                {linked.map((project) => (
                  <div className={crm.projectRow} key={project.project_id}>
                    <strong>{project.project_name}</strong>

                    <button
                      type="button"
                      className={crm.danger}
                      disabled={busy || editing}
                      onClick={() => changeProject("unlink", project.project_id)}
                    >
                      Unlink
                    </button>
                  </div>
                ))}

                <div className={crm.filters}>
                  <label className={crm.field}>
                    Link existing project

                    <select
                      value={projectId}
                      disabled={busy || editing}
                      onChange={(event) => setProjectId(event.target.value)}
                    >
                      <option value="">Select project</option>

                      {availableProjects.map((project) => (
                        <option key={project.id} value={project.id}>
                          {project.name}
                        </option>
                      ))}
                    </select>
                  </label>

                  <button
                    type="button"
                    className={styles.primary}
                    disabled={busy || editing || !projectId}
                    onClick={() => changeProject("link", projectId)}
                  >
                    Link Project
                  </button>
                </div>
              </section>
            </>
          )}
        </section>
      )}
    </div>
  );
}
