"use client";

import { useEffect, useRef, useState } from "react";
import { Users, Eye, Pencil, RefreshCw } from "lucide-react";

import {
  getEmployeeProfiles,
  getEmployeeProfile,
  initializeEmployeeProfile,
  updateEmployeeProfile,
} from "@/lib/api";

import styles from "./EmployeePerformance.module.css";
import directory from "./EmployeeDirectory.module.css";
import { EmployeeAvatar, EmployeePhotoManager } from "./EmployeeAvatar";

const PAGE_SIZE = 20;

const fields = [
  ["department", "Department", "text"],
  ["designation", "Designation", "text"],
  ["phone", "Phone number", "tel"],
  ["joining_date", "Joining date", "date"],
  ["work_location", "Work location", "text"],
  ["qualification", "Qualification", "text"],
  ["experience_months", "Experience in months", "number"],
];

const choices = {
  employment_type: [
    "full_time", "part_time", "contract", "internship", "temporary"
  ],
  employment_status: [
    "onboarding", "active", "notice_period",
    "resigned", "terminated", "inactive"
  ],
  work_mode: ["remote", "hybrid", "on_site"],
};

function label(value) {
  if (!value) return "Not set";

  return String(value)
    .replaceAll("_", " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function makeForm(profile) {
  return {
    department: profile.department ?? "",
    designation: profile.designation ?? "",
    phone: profile.phone ?? "",
    emergency_contact_name: profile.emergency_contact_name ?? "",
    emergency_contact_relationship: profile.emergency_contact_relationship ?? "",
    emergency_contact_phone: profile.emergency_contact_phone ?? "",
    joining_date: profile.joining_date ?? "",
    work_location: profile.work_location ?? "",
    qualification: profile.qualification ?? "",
    experience_months: profile.experience_months ?? "",
    employment_type: profile.employment_type ?? "",
    employment_status: profile.employment_status ?? "",
    work_mode: profile.work_mode ?? "",
    reporting_manager_id: profile.reporting_manager_id ?? "",
    skills: (profile.skills || []).join(", "),
  };
}

function normalize(form) {
  return Object.fromEntries(
    Object.entries(form).map(([key, value]) => {
      if (key === "skills") {
        return [
          key,
          value.split(",").map((item) => item.trim()).filter(Boolean),
        ];
      }

      if (key === "experience_months") {
        return [key, value === "" ? null : Number(value)];
      }

      return [key, String(value).trim() || null];
    })
  );
}

function Info({ title, value }) {
  return (
    <div className={directory.info}>
      <span>{title}</span>
      <strong>{value ?? "Not set"}</strong>
    </div>
  );
}

function formatExperience(months) {
  if (months == null) return "Not set";

  const years = Math.floor(months / 12);
  const remaining = months % 12;

  if (years === 0) {
    return `${remaining} month${remaining === 1 ? "" : "s"}`;
  }

  return `${years} year${years === 1 ? "" : "s"}${
    remaining ? ` ${remaining} month${remaining === 1 ? "" : "s"}` : ""
  }`;
}

function AccountBadge({ active }) {
  return (
    <span className={`${directory.badge} ${
      active ? directory.activeBadge : directory.inactiveBadge
    }`}>
      {active ? "Active" : "Inactive"}
    </span>
  );
}

function EmployeeCard({ employee, busy, onView, photoRevision }) {
  return (
    <article className={directory.employeeCard}>
      <div className={directory.cardHeader}>
        <EmployeeAvatar
          userId={employee.user_id}
          name={employee.full_name}
          hasPhoto={employee.has_photo}
          revision={photoRevision}
        />

        <div>
          <h3>{employee.full_name}</h3>
          <p>{employee.designation || label(employee.role)}</p>
        </div>
      </div>

      <div className={directory.employeeCode}>
        {employee.employee_code || "Profile not initialized"}
      </div>

      <div className={directory.cardDetails}>
        <Info title="Email address" value={employee.email} />
        <Info title="Phone number" value={employee.phone || "Not provided"} />
        <Info title="Department" value={employee.department} />
        <Info title="Employment status" value={label(employee.employment_status)} />
      </div>

      <div className={directory.cardFooter}>
        <AccountBadge active={employee.is_active} />
        <button
          type="button"
          className={styles.secondary}
          disabled={busy}
          onClick={() => onView(employee)}
        >
          <Eye size={16} /> View Profile
        </button>
      </div>
    </article>
  );
}

async function getManagers(signal) {
  const results = await Promise.all(
    ["admin", "project_manager"].map(async (role) => {
      const items = [];
      let skip = 0;

      while (!signal.aborted) {
        const result = await getEmployeeProfiles(
          { role, include_inactive: false, skip, limit: 100 },
          { signal }
        );

        items.push(...result.items);
        skip += result.items.length;

        if (!result.items.length || skip >= result.total) break;
      }

      return items;
    })
  );

  return results.flat();
}

export default function EmployeeDirectory({ user }) {
  const [list, setList] = useState(null);
  const [viewMode, setViewMode] = useState("table");
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("");
  const [page, setPage] = useState(0);
  const [includeInactive, setIncludeInactive] = useState(true);
  const [reload, setReload] = useState(0);
  const [listError, setListError] = useState("");

  const [selected, setSelected] = useState(null);
  const [profile, setProfile] = useState(null);
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState({});
  const [managers, setManagers] = useState([]);
  const [managerError, setManagerError] = useState("");
  const [busy, setBusy] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [notice, setNotice] = useState("");

  const detailRef = useRef(null);

  useEffect(() => {
    if (user.role !== "admin") return;

    const controller = new AbortController();
    setList(null);
    setListError("");

    getEmployeeProfiles(
      {
        ...(search ? { search } : {}),
        ...(role ? { role } : {}),
        include_inactive: includeInactive,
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
  }, [user.id, user.role, search, role, page, includeInactive, reload]);

  useEffect(() => {
    if (!selected || user.role !== "admin") return;

    const controller = new AbortController();

    setProfile(null);
    setDetailError("");

    detailRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });

    const timer = setTimeout(() => {
      setDetailError("Profile request timed out. Click View to retry.");
      controller.abort();
    }, 20000);

    getEmployeeProfile(selected.user_id, {
      signal: controller.signal,
    })
      .then((data) => {
        if (!controller.signal.aborted) setProfile(data);
      })
      .catch((error) => {
        if (!controller.signal.aborted) setDetailError(error.message);
      })
      .finally(() => clearTimeout(timer));

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [selected, user.id, user.role]);

  useEffect(() => {
    if (!editing) return;

    const controller = new AbortController();
    setManagerError("");

    getManagers(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setManagers(data);
      })
      .catch((error) => {
        if (!controller.signal.aborted) {
          setManagerError("Manager list unavailable: " + error.message);
        }
      });

    return () => controller.abort();
  }, [editing]);

  function viewEmployee(employee) {
    if (busy) return;

    if (editing && !window.confirm("Discard unsaved profile changes?")) {
      return;
    }

    setEditing(false);
    setNotice("");
    setProfile(null);
    setSelected({ ...employee });
  }

  function photoChanged(userId, hasPhoto) {
    setProfile((current) =>
      current?.user_id === userId
        ? { ...current, has_photo: hasPhoto }
        : current
    );

    setReload((value) => value + 1);
  }

  function startEditing() {
    setForm(makeForm(profile));
    setDetailError("");
    setNotice("");
    setEditing(true);
  }

  async function initialize() {
    setBusy(true);
    setDetailError("");

    try {
      const updated = await initializeEmployeeProfile(selected.user_id);
      setProfile(updated);
      setReload((value) => value + 1);
      setNotice("Employee profile initialized.");
    } catch (error) {
      setDetailError(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function save(event) {
    event.preventDefault();

    if (busy) return;

    setBusy(true);
    setDetailError("");
    setNotice("");

    try {
      const previous = normalize(makeForm(profile));
      const current = normalize(form);

      const changes = {
        version: profile.version,
      };

      for (const key of Object.keys(current)) {
        if (JSON.stringify(current[key]) !== JSON.stringify(previous[key])) {
          changes[key] = current[key];
        }
      }

      const updated = await updateEmployeeProfile(
        profile.user_id,
        changes
      );

      setProfile(updated);
      setEditing(false);
      setNotice("Employee profile saved successfully.");
      setReload((value) => value + 1);
    } catch (error) {
      setDetailError(error.message);
    } finally {
      setBusy(false);
    }
  }

  if (user.role !== "admin") return null;

  return (
    <div className={styles.workspace}>
      <header className={styles.header}>
        <div>
          <h2><Users size={24} /> Employee Directory</h2>
          <p>Manage employee information and employment records.</p>
        </div>

        <button
          className={styles.secondary}
          onClick={() => setReload((value) => value + 1)}
        >
          <RefreshCw size={16} /> Refresh
        </button>
      </header>

      <section className={styles.panel}>
        <h3>Employees</h3>

        <form
          className={styles.filters}
          onSubmit={(event) => {
            event.preventDefault();
            setSearch(searchInput.trim());
            setPage(0);
            setReload((value) => value + 1);
          }}
        >
          <label className={directory.search}>
            Search employees
            <input
              value={searchInput}
              placeholder="Name, employee ID, email or department"
              onChange={(event) => setSearchInput(event.target.value)}
            />
          </label>

          <label>
            Role
            <select
              value={role}
              onChange={(event) => {
                setRole(event.target.value);
                setPage(0);
              }}
            >
              <option value="">All roles</option>
              <option value="admin">Admin</option>
              <option value="project_manager">Project Manager</option>
              <option value="hr">Human Resources</option>
              <option value="developer">Developer</option>
            </select>
          </label>

          <label className={styles.checkbox}>
            <input
              type="checkbox"
              checked={includeInactive}
              onChange={(event) => {
                setIncludeInactive(event.target.checked);
                setPage(0);
              }}
            />
            Include inactive accounts
          </label>

          <button className={styles.primary} type="submit">
            Search
          </button>
        </form>

        {listError && <p className={styles.error}>{listError}</p>}
        {!list && !listError && <p>Loading employee directory...</p>}

        {list && (
          <>
            <div className={directory.listToolbar}>
              <p className={styles.muted}>
                {list.total} matching employees
              </p>

              <div className={directory.viewSwitch}>
                <button
                  type="button"
                  aria-pressed={viewMode === "table"}
                  className={viewMode === "table" ? directory.selectedView : ""}
                  onClick={() => setViewMode("table")}
                >
                  Table View
                </button>

                <button
                  type="button"
                  aria-pressed={viewMode === "cards"}
                  className={viewMode === "cards" ? directory.selectedView : ""}
                  onClick={() => setViewMode("cards")}
                >
                  Card View
                </button>
              </div>
            </div>

            {!list.items.length && (
              <p className={directory.empty}>No employees found.</p>
            )}

            {viewMode === "table" && list.items.length > 0 && (
              <div className={`${styles.tableWrap} ${directory.scrollTable}`}>
                <table className={`${styles.table} ${directory.employeeTable}`}>
                  <thead>
                    <tr>
                      <th>Employee ID</th>
                      <th>Employee</th>
                      <th>Email Address</th>
                      <th>Phone Number</th>
                      <th>Department</th>
                      <th>Designation</th>
                      <th>Employment Status</th>
                      <th>Account</th>
                      <th>Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {list.items.map((employee) => (
                      <tr key={employee.user_id}>
                        <td>
                          <span className={directory.employeeCode}>
                            {employee.employee_code || "Not initialized"}
                          </span>
                        </td>

                        <td>
                          <div className={directory.tableIdentity}>
                            <EmployeeAvatar
                              userId={employee.user_id}
                              name={employee.full_name}
                              hasPhoto={employee.has_photo}
                              revision={reload}
                              size={38}
                            />

                            <div>
                              <strong>{employee.full_name}</strong>
                              <small>{label(employee.role)}</small>
                            </div>
                          </div>
                        </td>

                        <td>{employee.email}</td>
                        <td>{employee.phone || "Not provided"}</td>
                        <td>{employee.department || "Not set"}</td>
                        <td>{employee.designation || "Not set"}</td>
                        <td>{label(employee.employment_status)}</td>

                        <td>
                          <AccountBadge active={employee.is_active} />
                        </td>

                        <td>
                          <button
                            type="button"
                            className={styles.secondary}
                            disabled={busy}
                            onClick={() => viewEmployee(employee)}
                          >
                            <Eye size={16} /> View
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {viewMode === "cards" && (
              <div className={directory.cardGrid}>
                {list.items.map((employee) => (
                  <EmployeeCard
                    key={employee.user_id}
                    employee={employee}
                    busy={busy}
                    onView={viewEmployee}
                    photoRevision={reload}
                  />
                ))}
              </div>
            )}

            <div className={styles.pagination}>
              <button
                className={styles.secondary}
                disabled={page === 0}
                onClick={() => setPage(page - 1)}
              >
                Previous
              </button>
              <span>Page {page + 1}</span>
              <button
                className={styles.secondary}
                disabled={(page + 1) * PAGE_SIZE >= list.total}
                onClick={() => setPage(page + 1)}
              >
                Next
              </button>
            </div>
          </>
        )}
      </section>

      {selected && (
        <section
          className={styles.panel}
          ref={detailRef}
          style={{ scrollMarginTop: "120px" }}
        >
          <div className={directory.profileHeader}>
            <EmployeeAvatar
              userId={selected.user_id}
              name={selected.full_name}
              hasPhoto={
                profile ? profile.has_photo : selected.has_photo
              }
              revision={reload}
              size={76}
            />
            <div>
              <h3>{selected.full_name}</h3>
              <p className={styles.muted}>
                {profile?.employee_code || "Employee profile"}
              </p>
            </div>
            {profile?.profile_created && !editing && (
              <button className={styles.primary} onClick={startEditing}>
                <Pencil size={16} /> Edit Employee
              </button>
            )}
          </div>

          {notice && <p className={directory.success}>{notice}</p>}
          {detailError && <p className={styles.error}>{detailError}</p>}
          {!profile && !detailError && <p>Loading employee profile...</p>}

          {profile && !profile.profile_created && (
            <button
              className={styles.primary}
              disabled={busy}
              onClick={initialize}
            >
              {busy ? "Creating..." : "Initialize Employee Profile"}
            </button>
          )}

          {profile?.profile_created && !editing && (
            <EmployeePhotoManager
              key={profile.user_id}
              userId={profile.user_id}
              hasPhoto={profile.has_photo}
              onChange={photoChanged}
            />
          )}

          {profile && !editing && (
            <>
              <section className={directory.profileSection}>
                <h3>Personal Information</h3>

                <div className={directory.grid}>
                  <Info title="Employee ID" value={profile.employee_code} />
                  <Info title="Full name" value={profile.full_name} />
                  <Info title="Email address" value={profile.email} />
                  <Info title="Phone number" value={profile.phone || "Not provided"} />
                </div>
              </section>

              <section className={directory.profileSection}>
                <h3>Employment Information</h3>

                <div className={directory.grid}>
                  <Info title="Department" value={profile.department} />
                  <Info title="Designation" value={profile.designation} />
                  <Info title="Employment type" value={label(profile.employment_type)} />
                  <Info title="Employment status" value={label(profile.employment_status)} />
                  <Info title="Joining date" value={profile.joining_date} />
                  <Info title="Reporting manager" value={profile.reporting_manager_name} />
                  <Info title="Work mode" value={label(profile.work_mode)} />
                  <Info title="Work location" value={profile.work_location} />
                </div>
              </section>

              <section className={directory.profileSection}>
                <h3>Education and Professional Skills</h3>

                <div className={directory.grid}>
                  <Info title="Qualification" value={profile.qualification} />
                  <Info title="Total experience" value={formatExperience(profile.experience_months)} />
                </div>

                <div className={directory.skills}>
                  {(profile.skills || []).map((skill, index) => (
                    <span key={index} className={directory.skillChip}>
                      {skill}
                    </span>
                  ))}

                  {!profile.skills?.length && <span>No skills added.</span>}
                </div>
              </section>

              <section className={directory.profileSection}>
                <h3>Emergency Contact Information</h3>

                <p className={styles.muted}>
                  Private employee information.
                </p>

                <div className={directory.grid}>
                  <Info
                    title="Contact name"
                    value={profile.emergency_contact_name || "Not provided"}
                  />

                  <Info
                    title="Relationship"
                    value={profile.emergency_contact_relationship || "Not provided"}
                  />

                  <Info
                    title="Emergency phone number"
                    value={profile.emergency_contact_phone || "Not provided"}
                  />
                </div>
              </section>

              <section className={directory.profileSection}>
                <h3>System Account</h3>

                <div className={directory.grid}>
                  <Info title="System role" value={label(profile.role)} />
                  <Info title="Account status" value={profile.is_active ? "Active" : "Inactive"} />
                </div>
              </section>
            </>
          )}

          {editing && (
            <form onSubmit={save}>
              <section className={directory.profileSection}>
                <h3>Employee Identification</h3>

                <div className={directory.grid}>
                  <Info title="Employee ID" value={profile.employee_code} />
                  <Info title="Full name" value={profile.full_name} />
                  <Info title="Registered email" value={profile.email} />
                </div>
              </section>

              <section className={directory.profileSection}>
                <h3>Update Employee Information</h3>
              </section>
              <div className={directory.grid}>
                {fields.map(([key, title, type]) => (
                  <label className={directory.field} key={key}>
                    {title}
                    <input
                      type={type}
                      value={form[key]}
                      min={type === "number" ? 0 : undefined}
                      max={type === "number" ? 1200 : undefined}
                      step={type === "number" ? 1 : undefined}
                      disabled={busy}
                      onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                    />
                  </label>
                ))}

                {Object.entries(choices).map(([key, values]) => (
                  <label className={directory.field} key={key}>
                    {label(key)}
                    <select
                      value={form[key]}
                      disabled={busy}
                      onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                    >
                      <option value="">Not set</option>
                      {values.map((value) => (
                        <option key={value} value={value}>{label(value)}</option>
                      ))}
                    </select>
                  </label>
                ))}

                <label className={directory.field}>
                  Reporting manager
                  <select
                    value={form.reporting_manager_id}
                    disabled={busy || !!managerError}
                    onChange={(e) => setForm({
                      ...form,
                      reporting_manager_id: e.target.value,
                    })}
                  >
                    <option value="">Not set</option>

                    {form.reporting_manager_id &&
                      !managers.some((m) => m.user_id === form.reporting_manager_id) && (
                      <option value={form.reporting_manager_id}>
                        {profile.reporting_manager_name || "Current manager"}
                      </option>
                    )}

                    {managers
                      .filter((manager) => manager.user_id !== profile.user_id)
                      .map((manager) => (
                        <option key={manager.user_id} value={manager.user_id}>
                          {manager.full_name}
                        </option>
                      ))}
                  </select>
                </label>

                <label className={directory.field}>
                  Technical skills (comma separated)
                  <textarea
                    rows={3}
                    value={form.skills}
                    disabled={busy}
                    onChange={(e) => setForm({ ...form, skills: e.target.value })}
                  />
                </label>
              </div>

              <section className={directory.profileSection}>
                <h3>Emergency Contact Information</h3>

                <p className={styles.muted}>
                  Only provide contact information with the person's permission.
                </p>

                <div className={directory.grid}>
                  <label className={directory.field}>
                    Contact name

                    <input
                      type="text"
                      maxLength={100}
                      value={form.emergency_contact_name}
                      disabled={busy}
                      placeholder="Emergency contact name"
                      onChange={(e) => setForm({
                        ...form,
                        emergency_contact_name: e.target.value,
                      })}
                    />
                  </label>

                  <label className={directory.field}>
                    Relationship

                    <input
                      type="text"
                      maxLength={50}
                      value={form.emergency_contact_relationship}
                      disabled={busy}
                      placeholder="Parent, spouse, sibling or other"
                      onChange={(e) => setForm({
                        ...form,
                        emergency_contact_relationship: e.target.value,
                      })}
                    />
                  </label>

                  <label className={directory.field}>
                    Emergency phone number

                    <input
                      type="tel"
                      maxLength={30}
                      value={form.emergency_contact_phone}
                      disabled={busy}
                      placeholder="Include country code"
                      onChange={(e) => setForm({
                        ...form,
                        emergency_contact_phone: e.target.value,
                      })}
                    />
                  </label>
                </div>
              </section>

              {managerError && <p className={styles.error}>{managerError}</p>}

              <div className={directory.actions}>
                <button
                  type="button"
                  className={styles.secondary}
                  disabled={busy}
                  onClick={() => {
                    setEditing(false);
                    setDetailError("");
                  }}
                >
                  Cancel
                </button>

                <button className={styles.primary} disabled={busy} type="submit">
                  {busy ? "Saving..." : "Save Employee"}
                </button>
              </div>
            </form>
          )}
        </section>
      )}
    </div>
  );
}
