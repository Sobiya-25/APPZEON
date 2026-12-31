"use client";

import { useEffect, useRef, useState } from "react";

import {
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Clock,
  Plus,
  RefreshCw,
  Video,
  Users,
  MapPin,
  CheckCircle2,
  XCircle,
} from "lucide-react";

import {
  getMeetings,
  getMeeting,
  getMeetingOptions,
  createMeeting,
  updateMeeting,
  changeMeetingStatus,
  respondToMeeting,
} from "../lib/api";

import styles from "./MeetingScheduler.module.css";

const TYPES = {
  client_meeting: "Client Meeting",
  project_meeting: "Project Meeting",
  internal: "Internal Meeting",
  company_wide: "Company-wide Meeting",
};

const WEEKDAYS = [
  "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"
];

const IST_OFFSET = 330 * 60000;

function dateKey(value = Date.now()) {
  return new Date(
    new Date(value).getTime() + IST_OFFSET
  ).toISOString().slice(0, 10);
}

function dateInput(value) {
  return new Date(
    new Date(value).getTime() + IST_OFFSET
  ).toISOString().slice(0, 16);
}

function shiftDay(value, amount) {
  const date = new Date(`${value}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + amount);
  return date.toISOString().slice(0, 10);
}

function rangeFor(view, cursor) {
  const date = new Date(`${cursor}T00:00:00Z`);

  if (view === "day") {
    return { start: cursor, end: cursor };
  }

  if (view === "week") {
    const offset = (date.getUTCDay() + 6) % 7;
    const start = shiftDay(cursor, -offset);

    return {
      start,
      end: shiftDay(start, 6),
    };
  }

  const year = date.getUTCFullYear();
  const month = date.getUTCMonth();

  return {
    start: new Date(Date.UTC(year, month, 1))
      .toISOString().slice(0, 10),
    end: new Date(Date.UTC(year, month + 1, 0))
      .toISOString().slice(0, 10),
  };
}

function displayDate(value) {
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

function displayTime(value) {
  return new Date(value).toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
    timeZone: "Asia/Kolkata",
  });
}

function dateTime(value) {
  return `${displayDate(dateKey(value))}, ${displayTime(value)}`;
}

function label(value) {
  return String(value || "").replaceAll("_", " ");
}

function statusClass(value) {
  return ["accepted", "completed"].includes(value)
    ? styles.green
    : ["cancelled", "declined"].includes(value)
      ? styles.red
      : styles.purple;
}

function blankDraft() {
  const start = new Date(Date.now() + 60 * 60000);
  start.setUTCSeconds(0, 0);

  return {
    title: "",
    meeting_type: "internal",
    client_id: "",
    project_id: "",
    starts_at: dateInput(start),
    ends_at: dateInput(start.getTime() + 60 * 60000),
    agenda: "",
    location: "",
    meeting_url: "",
    participant_ids: [],
  };
}

function safeUrl(value) {
  try {
    const url = new URL(value);

    return url.protocol === "https:" &&
      !url.username && !url.password
      ? url.href
      : null;
  } catch {
    return null;
  }
}

async function loadAllMeetings(params) {
  let items = [];
  let skip = 0;

  while (true) {
    const data = await getMeetings({
      ...params,
      skip,
      limit: 100,
    });

    const batch = data.items || [];
    items = items.concat(batch);
    skip += batch.length;

    if (!batch.length || skip >= data.total || batch.length < 100) {
      return items;
    }
  }
}

export default function MeetingScheduler({ user }) {
  const isAdmin = user.role === "admin";
  const isManager = user.role === "project_manager";
  const isHR = user.role === "hr";
  const canCreate = isAdmin || isManager || isHR;

  const [today, setToday] = useState(dateKey());
  const [cursor, setCursor] = useState(dateKey());
  const [view, setView] = useState("week");
  const [selectedDay, setSelectedDay] = useState("");
  const [mine, setMine] = useState(false);
  const [status, setStatus] = useState("");

  const [meetings, setMeetings] = useState([]);
  const [todayMeetings, setTodayMeetings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [todayLoading, setTodayLoading] = useState(true);
  const [todayError, setTodayError] = useState("");
  const [listError, setListError] = useState("");
  const [refresh, setRefresh] = useState(0);

  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");

  const [draft, setDraft] = useState(null);
  const [editing, setEditing] = useState(null);
  const [options, setOptions] = useState(null);
  const [optionError, setOptionError] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [responseNote, setResponseNote] = useState("");

  const actionLock = useRef(false);
  const detailRef = useRef(null);
  const formRef = useRef(null);

  const range = rangeFor(view, cursor);

  useEffect(() => {
    const timer = setInterval(() => setToday(dateKey()), 60000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    let active = true;

    setLoading(true);
    setListError("");
    setMeetings([]);

    loadAllMeetings({
      start_date: range.start,
      end_date: range.end,
      status,
      mine: isAdmin ? mine : true,
    })
      .then((data) => {
        if (active) setMeetings(data);
      })
      .catch((err) => {
        if (active) setListError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => { active = false; };
  }, [range.start, range.end, status, mine, isAdmin, refresh]);

  useEffect(() => {
    let active = true;

    setTodayLoading(true);
    setTodayError("");

    loadAllMeetings({
      start_date: today,
      end_date: today,
      mine: true,
    })
      .then((data) => {
        if (active) setTodayMeetings(data);
      })
      .catch((err) => {
        if (active) {
          setTodayMeetings([]);
          setTodayError(err.message);
        }
      })
      .finally(() => {
        if (active) setTodayLoading(false);
      });

    return () => { active = false; };
  }, [today, refresh]);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      return;
    }

    let active = true;

    setDetail(null);
    setDetailError("");
    setDetailLoading(true);
    setResponseNote("");

    getMeeting(selectedId)
      .then((data) => {
        if (active) setDetail(data);
      })
      .catch((err) => {
        if (active) setDetailError(err.message);
      })
      .finally(() => {
        if (active) setDetailLoading(false);
      });

    return () => { active = false; };
  }, [selectedId, refresh]);

  useEffect(() => {
    if (detail) {
      detailRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "nearest",
      });
    }
  }, [detail]);

  const formOpen = Boolean(draft);
  const clientId = draft?.client_id || "";
  const projectId = draft?.project_id || "";
  const draftType = draft?.meeting_type || "";

  useEffect(() => {
    if (!formOpen || !canCreate) return;

    let active = true;

    setOptions(null);
    setOptionError("");

    getMeetingOptions({
      client_id: clientId || undefined,
      project_id: projectId || undefined,
    })
      .then((data) => {
        if (active) setOptions(data);
      })
      .catch((err) => {
        if (active) setOptionError(err.message);
      });

    return () => { active = false; };
  }, [formOpen, clientId, projectId, draftType, canCreate]);

  useEffect(() => {
    if (formOpen) {
      formRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    }
  }, [formOpen]);

  function reload() {
    setRefresh((value) => value + 1);
  }

  function movePeriod(direction) {
    setSelectedDay("");
    setSelectedId(null);

    if (view === "month") {
      const value = new Date(`${range.start}T00:00:00Z`);
      value.setUTCMonth(value.getUTCMonth() + direction);
      setCursor(value.toISOString().slice(0, 10));
    } else {
      setCursor(shiftDay(
        cursor,
        direction * (view === "week" ? 7 : 1)
      ));
    }
  }

  function openMeeting(meeting, fromToday = false) {
    if (fromToday) {
      setCursor(today);
      setView("day");
      setSelectedDay("");
      setStatus("");
    }

    setSelectedId(meeting.id);
    setError("");
    setSuccess("");

    if (selectedId === meeting.id) {
      reload();
    }
  }

  function openCreate() {
    setEditing(null);
    setDraft(blankDraft());
    setError("");
    setSuccess("");
  }

  function openEdit(meeting) {
    setEditing(meeting);

    setDraft({
      title: meeting.title,
      meeting_type: meeting.meeting_type,
      client_id: meeting.client_id
        ? String(meeting.client_id)
        : "",
      project_id: meeting.project_id || "",
      starts_at: dateInput(meeting.starts_at),
      ends_at: dateInput(meeting.ends_at),
      agenda: meeting.agenda || "",
      location: meeting.location || "",
      meeting_url: meeting.meeting_url || "",
      participant_ids: (meeting.participants || [])
        .filter((p) => p.user_id !== meeting.organizer_id)
        .map((p) => p.user_id),
    });

    setError("");
    setSuccess("");
  }

  function field(name, value) {
    setDraft((previous) => ({
      ...previous,
      [name]: value,
    }));
  }

  function changeScope(name, value) {
    setDraft((previous) => {
      let next = {
        ...previous,
        [name]: value,
        participant_ids: [],
      };

      if (name === "meeting_type") {
        next.client_id = "";
        next.project_id = "";
      }

      if (name === "client_id") {
        next.project_id = "";
      }

      return next;
    });

    setOptions(null);
  }

  function toggleParticipant(id) {
    setDraft((previous) => ({
      ...previous,
      participant_ids: previous.participant_ids.includes(id)
        ? previous.participant_ids.filter((value) => value !== id)
        : [...previous.participant_ids, id],
    }));
  }

  const organizerId = editing?.organizer_id || user.id;

  const requiredIds = options?.required_participant_ids || [];

  const allowedIds = new Set(
    (options?.participants || []).map((person) => person.id)
  );

  const unavailableIds = options && draft
    && draft.meeting_type !== "company_wide"
    ? draft.participant_ids.filter(
        (id) => !allowedIds.has(id) && !requiredIds.includes(id)
      )
    : [];

  async function runAction(action, message) {
    if (actionLock.current) return;

    actionLock.current = true;
    setBusy(true);
    setError("");
    setSuccess("");

    try {
      const result = await action();
      setSuccess(message);
      reload();
      return result;
    } catch (err) {
      setError(err.message || "Unable to complete the request.");
      return null;
    } finally {
      actionLock.current = false;
      setBusy(false);
    }
  }

  async function saveMeeting(event) {
    event.preventDefault();

    if (!draft || !options || unavailableIds.length) return;

    if (!draft.title.trim()) {
      setError("Please enter a meeting title.");
      return;
    }

    if (draft.ends_at <= draft.starts_at) {
      setError("The end time must be after the start time.");
      return;
    }

    if (draft.meeting_url && !safeUrl(draft.meeting_url.trim())) {
      setError("Use a valid HTTPS meeting link.");
      return;
    }

    if (editing && !window.confirm(
      "Saving changes will reset invited participants' responses. Continue?"
    )) return;

    const payload = {
      title: draft.title.trim(),
      meeting_type: draft.meeting_type,
      client_id: draft.client_id ? Number(draft.client_id) : null,
      project_id: draft.project_id || null,
      starts_at: `${draft.starts_at}:00+05:30`,
      ends_at: `${draft.ends_at}:00+05:30`,
      agenda: draft.agenda.trim() || null,
      location: draft.location.trim() || null,
      meeting_url: draft.meeting_url.trim() || null,
      participant_ids: draft.meeting_type === "company_wide"
        ? []
        : [...new Set([...draft.participant_ids, ...requiredIds])]
            .filter((id) => id !== organizerId),
    };

    if (editing) payload.version = editing.version;

    const result = await runAction(
      () => editing
        ? updateMeeting(editing.id, payload)
        : createMeeting(payload),
      editing
        ? "Meeting updated successfully."
        : "Meeting scheduled successfully."
    );

    if (result) {
      setDraft(null);
      setEditing(null);
      setSelectedDay("");
      setCursor(dateKey(result.starts_at || payload.starts_at));
      setStatus("");
      setMine(false);
      setSelectedId(result.id);
    }
  }

  async function respond(value) {
    if (!detail?.can_respond) return;

    await runAction(
      () => respondToMeeting(detail.id, {
        rsvp_status: value,
        response_note: responseNote.trim() || null,
        version: detail.version,
      }),
      `Meeting invitation ${value}.`
    );
  }

  async function changeStatus(value) {
    if (!detail?.can_manage) return;

    if (!window.confirm(
      value === "cancelled"
        ? "Cancel this meeting?"
        : "Mark this meeting as completed?"
    )) return;

    await runAction(
      () => changeMeetingStatus(detail.id, {
        status: value,
        version: detail.version,
      }),
      `Meeting ${value} successfully.`
    );
  }

  const days = [];

  for (
    let day = range.start;
    day <= range.end;
    day = shiftDay(day, 1)
  ) {
    days.push(day);
  }

  const leadingBlanks = view === "month"
    ? (new Date(`${range.start}T00:00:00Z`).getUTCDay() + 6) % 7
    : 0;

  function meetingsForDay(day) {
    return meetings.filter(
      (meeting) =>
        dateKey(meeting.starts_at) <= day &&
        dateKey(meeting.ends_at) >= day &&
        new Date(meeting.ends_at).getTime() >
          new Date(`${day}T00:00:00+05:30`).getTime()
    );
  }

  const visibleMeetings = (
    selectedDay ? meetingsForDay(selectedDay) : meetings
  ).slice().sort(
    (a, b) => Date.parse(a.starts_at) - Date.parse(b.starts_at)
  );

  const upcomingToday = todayMeetings.filter(
    (meeting) =>
      meeting.status === "scheduled" &&
      meeting.my_rsvp_status !== "declined" &&
      Date.parse(meeting.ends_at) > Date.now()
  ).length;

  return (
    <div className={styles.wrapper}>
      <header className={styles.heading}>
        <div>
          <h1>Meeting Scheduler</h1>
          <p>Manage meetings, invitations and your daily schedule.</p>
        </div>

        <div className={styles.actions}>
          <button className={styles.secondary} onClick={reload}>
            <RefreshCw size={17} /> Refresh
          </button>

          {canCreate && (
            <button className={styles.primary} onClick={openCreate}>
              <Plus size={18} /> Schedule Meeting
            </button>
          )}
        </div>
      </header>

      {success && (
        <div className={styles.success} role="status">
          {success}
        </div>
      )}

      {error && (
        <div className={styles.error} role="alert">{error}</div>
      )}

      <div className={styles.stats}>
        <div>
          <span>Today's meetings</span>
          <strong>{todayLoading ? "-" : todayError ? "-" : todayMeetings.length}</strong>
        </div>

        <div>
          <span>Upcoming today</span>
          <strong>{todayLoading || todayError ? "-" : upcomingToday}</strong>
        </div>

        <div>
          <span>Pending invitations today</span>
          <strong>
            {todayLoading || todayError ? "-" : todayMeetings.filter(
              (m) => m.status === "scheduled" &&
                m.my_rsvp_status === "pending" &&
                Date.parse(m.ends_at) > Date.now()
            ).length}
          </strong>
        </div>
      </div>

      <section className={styles.card}>
        <h2><CheckCircle2 size={21} /> Today's Meeting Checklist</h2>
        <p>{displayDate(today)} ? IST</p>

        {todayLoading ? (
          <p>Loading today's schedule...</p>
        ) : todayError ? (
          <p className={styles.error}>{todayError}</p>
        ) : todayMeetings.length === 0 ? (
          <div className={styles.empty}>No meetings scheduled for today.</div>
        ) : (
          todayMeetings
            .slice()
            .sort((a, b) => Date.parse(a.starts_at) - Date.parse(b.starts_at))
            .map((meeting) => (
              <button
                key={meeting.id}
                className={styles.checklistRow}
                onClick={() => openMeeting(meeting, true)}
              >
                <div>
                  <strong>{meeting.title}</strong>
                  <p>
                    {displayTime(meeting.starts_at)} ? {displayTime(meeting.ends_at)}
                  </p>
                </div>

                <span className={statusClass(meeting.status === "scheduled"
                  ? meeting.my_rsvp_status : meeting.status)}>
                  {label(meeting.status === "scheduled"
                    ? meeting.my_rsvp_status : meeting.status)}
                </span>
              </button>
            ))
        )}
      </section>

      {draft && (
        <section className={styles.card} ref={formRef}>
          <h2>{editing ? "Edit Meeting" : "Schedule New Meeting"}</h2>

          {error && <p className={styles.error}>{error}</p>}

          <form onSubmit={saveMeeting}>
            <div className={styles.formGrid}>
              <label>
                Meeting title *
                <input
                  required
                  maxLength={150}
                  value={draft.title}
                  onChange={(e) => field("title", e.target.value)}
                />
              </label>

              <label>
                Meeting type *
                <select
                  value={draft.meeting_type}
                  onChange={(e) => changeScope("meeting_type", e.target.value)}
                >
                  {Object.entries(TYPES)
                    .filter(([key]) => isHR ? key === "internal" : isAdmin || key !== "company_wide")
                    .map(([key, value]) => (
                      <option key={key} value={key}>{value}</option>
                    ))}
                </select>
              </label>

              {draft.meeting_type === "client_meeting" && (
                <label>
                  Client *
                  <select
                    required
                    value={draft.client_id}
                    onChange={(e) => changeScope("client_id", e.target.value)}
                  >
                    <option value="">Select client</option>
                    {(options?.clients || []).map((client) => (
                      <option key={client.id} value={client.id}>
                        {client.name}
                      </option>
                    ))}
                  </select>
                </label>
              )}

              {!isHR && draft.meeting_type !== "company_wide" && (
                <label>
                  Project
                  {(draft.meeting_type === "project_meeting" ||
                    (isManager && draft.meeting_type === "internal")) && " *"}
                  <select
                    required={
                      draft.meeting_type === "project_meeting" ||
                      (isManager && draft.meeting_type === "internal")
                    }
                    value={draft.project_id}
                    onChange={(e) => changeScope("project_id", e.target.value)}
                  >
                    <option value="">Select project</option>
                    {(options?.projects || []).map((project) => (
                      <option key={project.id} value={project.id}>
                        {project.name}
                      </option>
                    ))}
                  </select>
                </label>
              )}

              <label>
                Start date and time (IST) *
                <input
                  type="datetime-local"
                  required
                  value={draft.starts_at}
                  onChange={(e) => field("starts_at", e.target.value)}
                />
              </label>

              <label>
                End date and time (IST) *
                <input
                  type="datetime-local"
                  required
                  value={draft.ends_at}
                  onChange={(e) => field("ends_at", e.target.value)}
                />
              </label>

              <label>
                Location
                <input
                  maxLength={250}
                  placeholder="Office / Online"
                  value={draft.location}
                  onChange={(e) => field("location", e.target.value)}
                />
              </label>

              <label>
                Meeting link
                <input
                  type="url"
                  maxLength={2048}
                  placeholder="https://meet.google.com/..."
                  value={draft.meeting_url}
                  onChange={(e) => field("meeting_url", e.target.value)}
                />
              </label>

              <label className={styles.fullWidth}>
                Meeting agenda
                <textarea
                  rows={4}
                  maxLength={5000}
                  value={draft.agenda}
                  onChange={(e) => field("agenda", e.target.value)}
                />
              </label>
            </div>

            <h3><Users size={19} /> Invite Participants</h3>

            {optionError && (
              <div className={styles.error}>
                {optionError}
                <button type="button" onClick={() => {
                  setDraft((previous) => ({ ...previous }));
                  setDraft(null);
                  setEditing(null);
                }}>Close form and retry</button>
              </div>
            )}

            {!options && !optionError && <p>Loading participants...</p>}

            {options && draft.meeting_type === "company_wide" && (
              <div className={styles.notice}>
                All active accounts will be invited automatically.
              </div>
            )}

            {options && draft.meeting_type !== "company_wide" && (
              <>
                <p>The organizer and required participants are added automatically.</p>

                <div className={styles.participants}>
                  {(options.participants || []).map((person) => {
                    const required =
                      person.id === organizerId ||
                      requiredIds.includes(person.id);

                    return (
                      <label key={person.id} className={styles.person}>
                        <input
                          type="checkbox"
                          checked={required ||
                            draft.participant_ids.includes(person.id)}
                          disabled={required || busy}
                          onChange={() => toggleParticipant(person.id)}
                        />

                        <div>
                          <strong>{person.full_name}</strong>
                          <small>
                            {label(person.role)}
                            {required ? " ? Automatically included" : ""}
                          </small>
                        </div>
                      </label>
                    );
                  })}
                </div>

                {unavailableIds.length > 0 && (
                  <div className={styles.notice}>
                    Some previous participants are no longer eligible.

                    <button
                      type="button"
                      className={styles.secondary}
                      onClick={() => field(
                        "participant_ids",
                        draft.participant_ids.filter(
                          (id) => !unavailableIds.includes(id)
                        )
                      )}
                    >
                      Remove unavailable participants
                    </button>
                  </div>
                )}
              </>
            )}

            <div className={styles.formActions}>
              <button
                type="button"
                disabled={busy}
                className={styles.secondary}
                onClick={() => {
                  setDraft(null);
                  setEditing(null);
                }}
              >
                Cancel
              </button>

              <button
                type="submit"
                className={styles.primary}
                disabled={busy || !options || unavailableIds.length > 0}
              >
                {busy ? "Saving..." : editing ? "Save Changes" : "Schedule Meeting"}
              </button>
            </div>
          </form>
        </section>
      )}

      <section className={styles.card}>
        <div className={styles.heading}>
          <h2><CalendarDays size={22} /> Meeting Calendar</h2>

          <div className={styles.switcher}>
            {["day", "week", "month"].map((value) => (
              <button
                key={value}
                className={view === value ? styles.active : ""}
                onClick={() => {
                  setView(value);
                  setSelectedDay("");
                  setSelectedId(null);
                }}
              >
                {label(value)}
              </button>
            ))}
          </div>
        </div>

        <div className={styles.toolbar}>
          <div className={styles.actions}>
            <button
              aria-label="Previous period"
              className={styles.secondary}
              onClick={() => movePeriod(-1)}
            >
              <ChevronLeft size={18} />
            </button>

            <button
              aria-label="Next period"
              className={styles.secondary}
              onClick={() => movePeriod(1)}
            >
              <ChevronRight size={18} />
            </button>

            <button className={styles.secondary} onClick={() => {
              setCursor(today);
              setSelectedDay("");
              setSelectedId(null);
            }}>
              Today
            </button>

            <input
              aria-label="Calendar date"
              type="date"
              value={cursor}
              onChange={(e) => {
                if (e.target.value) {
                  setCursor(e.target.value);
                  setSelectedDay("");
                  setSelectedId(null);
                }
              }}
            />
          </div>

          <strong>
            {displayDate(range.start)}
            {range.start !== range.end
              ? ` ? ${displayDate(range.end)}` : ""}
          </strong>
        </div>

        <div className={styles.filters}>
          <label>
            Status
            <select
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                setSelectedId(null);
              }}
            >
              <option value="">All statuses</option>
              <option value="scheduled">Scheduled</option>
              <option value="completed">Completed</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </label>

          {isAdmin && (
            <label>
              Meeting scope
              <select
                value={mine ? "mine" : "all"}
                onChange={(e) => {
                  setMine(e.target.value === "mine");
                  setSelectedId(null);
                }}
              >
                <option value="all">All company meetings</option>
                <option value="mine">My meetings</option>
              </select>
            </label>
          )}
        </div>

        {listError && <p className={styles.error}>{listError}</p>}

        {loading ? (
          <p>Loading meeting calendar...</p>
        ) : !listError && (
          <>
            {view !== "day" && (
              <div className={styles.calendarScroll}>
                <div className={styles.calendar}>
                  {WEEKDAYS.map((day) => (
                    <div className={styles.weekday} key={day}>{day}</div>
                  ))}

                  {Array.from({ length: leadingBlanks }).map((_, i) => (
                    <div key={`blank-${i}`} className={styles.blank} />
                  ))}

                  {days.map((day) => {
                    const entries = meetingsForDay(day);

                    return (
                      <button
                        key={day}
                        className={[
                          styles.day,
                          day === today ? styles.today : "",
                          day === selectedDay ? styles.selected : "",
                        ].join(" ")}
                        aria-label={`${displayDate(day)}, ${entries.length} meetings`}
                        onClick={() => {
                          setSelectedDay(day === selectedDay ? "" : day);
                          setSelectedId(null);
                        }}
                      >
                        <strong>{Number(day.slice(-2))}</strong>

                        {entries.slice(0, 2).map((meeting) => (
                          <span className={styles.calendarEvent} key={meeting.id}>
                            {displayTime(meeting.starts_at)} {meeting.title}
                          </span>
                        ))}

                        {entries.length > 2 && (
                          <small>+{entries.length - 2} more</small>
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            <div className={styles.heading}>
              <h3>
                {selectedDay
                  ? `Meetings on ${displayDate(selectedDay)}`
                  : "Scheduled Meetings"}
              </h3>

              {selectedDay && (
                <button
                  className={styles.secondary}
                  onClick={() => setSelectedDay("")}
                >
                  Show all dates
                </button>
              )}
            </div>

            {!visibleMeetings.length ? (
              <div className={styles.empty}>No matching meetings.</div>
            ) : (
              <div className={styles.meetingGrid}>
                {visibleMeetings.map((meeting) => (
                  <button
                    key={meeting.id}
                    className={styles.meetingCard}
                    onClick={() => openMeeting(meeting)}
                  >
                    <div className={styles.heading}>
                      <span className={styles.purple}>
                        {TYPES[meeting.meeting_type]}
                      </span>

                      <span className={statusClass(meeting.status)}>
                        {label(meeting.status)}
                      </span>
                    </div>

                    <strong>{meeting.title}</strong>

                    <span>
                      <Clock size={16} /> {dateTime(meeting.starts_at)}
                    </span>

                    <span>
                      <Users size={16} /> {meeting.organizer_name}
                    </span>

                    {meeting.client_name && (
                      <span>Client: {meeting.client_name}</span>
                    )}

                    <span className={styles.detailLink}>View meeting details</span>
                  </button>
                ))}
              </div>
            )}
          </>
        )}
      </section>

      {selectedId && (
        <section className={styles.card} ref={detailRef}>
          {detailLoading ? (
            <p>Loading meeting details...</p>
          ) : detailError ? (
            <p className={styles.error}>{detailError}</p>
          ) : detail && (
            <>
              <div className={styles.heading}>
                <h2>{detail.title}</h2>

                <button
                  className={styles.secondary}
                  onClick={() => setSelectedId(null)}
                >
                  Close
                </button>
              </div>

              <div className={styles.detailGrid}>
                <div><small>Meeting type</small><strong>{TYPES[detail.meeting_type]}</strong></div>
                <div><small>Organizer</small><strong>{detail.organizer_name}</strong></div>
                <div><small>Start time (IST)</small><strong>{dateTime(detail.starts_at)}</strong></div>
                <div><small>End time (IST)</small><strong>{dateTime(detail.ends_at)}</strong></div>
                <div><small>Client</small><strong>{detail.client_name || "Not linked"}</strong></div>
                <div><small>Project</small><strong>{detail.project_name || "Not linked"}</strong></div>
                <div><small>Location</small><strong>{detail.location || "Not specified"}</strong></div>
                <div><small>Status</small><strong>{label(detail.status)}</strong></div>
              </div>

              <h3>Meeting Agenda</h3>
              <div className={styles.notice}>
                {detail.agenda || "No agenda added."}
              </div>

              {detail.status === "scheduled" && safeUrl(detail.meeting_url) && (
                <a
                  className={styles.primary}
                  href={safeUrl(detail.meeting_url)}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <Video size={18} /> Join Meeting
                </a>
              )}


              {detail.can_manage ? (
                <>
              <h3>Participants</h3>

              <div className={styles.tableScroll}>
                <table className={styles.table}>
                  <thead>
                    <tr>
                      <th>Employee</th>
                      <th>Role</th>
                      <th>Invitation status</th>
                      <th>Response note</th>
                    </tr>
                  </thead>

                  <tbody>
                    {(detail.participants || []).map((person) => (
                      <tr key={person.user_id}>
                        <td>{person.full_name}</td>
                        <td>{label(person.role)}</td>
                        <td>
                          <span className={statusClass(person.rsvp_status)}>
                            {label(person.rsvp_status)}
                          </span>
                        </td>
                        <td>{person.response_note || "-"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
                </>
              ) : (
                <div className={styles.responseBox}>
                  <h3>My Invitation Status</h3>

                  <span
                    className={statusClass(
                      detail.my_rsvp_status
                    )}
                  >
                    {label(
                      detail.my_rsvp_status || "Not invited"
                    )}
                  </span>
                </div>
              )}

              {error && (
                <p className={styles.error} role="alert">{error}</p>
              )}

              {detail.can_respond && (
                <div className={styles.responseBox}>
                  <h3>Respond to Invitation</h3>

                  <label>
                    Response note (optional)
                    <textarea
                      rows={2}
                      maxLength={1000}
                      value={responseNote}
                      onChange={(e) => setResponseNote(e.target.value)}
                    />
                  </label>

                  <div className={styles.actions}>
                    <button
                      disabled={busy}
                      className={styles.acceptButton}
                      onClick={() => respond("accepted")}
                    >
                      <CheckCircle2 size={18} /> Accept
                    </button>

                    <button
                      disabled={busy}
                      className={styles.danger}
                      onClick={() => respond("declined")}
                    >
                      <XCircle size={18} /> Decline
                    </button>
                  </div>
                </div>
              )}

              {detail.can_manage && detail.status === "scheduled" && (
                <div className={styles.formActions}>
                  <button
                    disabled={busy || Boolean(draft)}
                    className={styles.secondary}
                    onClick={() => openEdit(detail)}
                  >
                    Edit Meeting
                  </button>

                  <button
                    disabled={busy || Date.parse(detail.starts_at) > Date.now()}
                    className={styles.acceptButton}
                    onClick={() => changeStatus("completed")}
                  >
                    Mark Completed
                  </button>

                  <button
                    disabled={busy}
                    className={styles.danger}
                    onClick={() => changeStatus("cancelled")}
                  >
                    Cancel Meeting
                  </button>
                </div>
              )}
            </>
          )}
        </section>
      )}
    </div>
  );
}
