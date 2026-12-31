"use client";

import { useEffect, useRef, useState } from "react";

import {
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Clock,
  RefreshCw,
  Search,
  Users,
  UserCheck,
  CalendarOff,
  CalendarClock,
} from "lucide-react";

import { getAvailabilityCalendar } from "../lib/api";
import styles from "./EmployeeAvailability.module.css";

const PAGE_SIZE = 20;
const IST_OFFSET = 330 * 60000;

const EMPTY_FILTERS = {
  search: "",
  role: "",
  slot_start: "",
  slot_end: "",
};

const STATUSES = {
  available: "No conflict",
  meeting_conflict: "Meeting / interview",
  on_leave: "On leave",
  pending_leave: "Pending leave",
  not_joined: "Not joined",
};

const ATTENDANCE = {
  checked_in: "Check-in recorded",
  checked_out: "Check-in and check-out recorded",
  not_recorded: "No attendance recorded",
  future_date: "Future date",
};

const SCOPE = {
  company: "Company-wide availability",
  managed_team: "My team's availability",
  personal: "My personal availability",
};

function todayKey() {
  return new Date(
    Date.now() + IST_OFFSET
  ).toISOString().slice(0, 10);
}

function shiftDay(value, amount) {
  const day = new Date(`${value}T00:00:00Z`);

  day.setUTCDate(day.getUTCDate() + amount);

  return day.toISOString().slice(0, 10);
}

function dateObject(value) {
  return new Date(`${value}T00:00:00Z`);
}

function formatDate(value) {
  return dateObject(value).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

function formatTime(value) {
  return new Date(value).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
    timeZone: "Asia/Kolkata",
  });
}

function roleLabel(value) {
  return String(value || "").replaceAll("_", " ");
}

function rangeFor(view, cursor) {
  if (view === "day") {
    return {
      start: cursor,
      end: cursor,
    };
  }

  const day = dateObject(cursor);

  if (view === "week") {
    const offset = (day.getUTCDay() + 6) % 7;
    const start = shiftDay(cursor, -offset);

    return {
      start: start < "2000-01-01" ? "2000-01-01" : start,
      end: shiftDay(start, 6) > "2100-12-31"
        ? "2100-12-31"
        : shiftDay(start, 6),
    };
  }

  const year = day.getUTCFullYear();
  const month = day.getUTCMonth();

  return {
    start: new Date(
      Date.UTC(year, month, 1)
    ).toISOString().slice(0, 10),

    end: new Date(
      Date.UTC(year, month + 1, 0)
    ).toISOString().slice(0, 10),
  };
}

function Status({ value }) {
  return (
    <span className={`${styles.badge} ${styles[value] || ""}`}>
      {STATUSES[value] || value}
    </span>
  );
}

export default function EmployeeAvailability({ user }) {
  const isAdmin = user.role === "admin";
  const isManager = user.role === "project_manager";
  const isHR = user.role === "hr";
  const teamAccess = isAdmin || isManager || isHR;

  const [today, setToday] = useState(todayKey());
  const [cursor, setCursor] = useState(todayKey());
  const [view, setView] = useState("week");

  const [selectedDate, setSelectedDate] = useState(todayKey());
  const [selectedUser, setSelectedUser] = useState(null);

  const [draft, setDraft] = useState({ ...EMPTY_FILTERS });
  const [filters, setFilters] = useState({ ...EMPTY_FILTERS });

  const [data, setData] = useState(null);
  const [page, setPage] = useState(0);
  const [refresh, setRefresh] = useState(0);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filterError, setFilterError] = useState("");

  const detailRef = useRef(null);

  const range = rangeFor(view, cursor);

  useEffect(() => {
    const timer = setInterval(
      () => setToday(todayKey()),
      60000
    );

    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    let active = true;

    setLoading(true);
    setError("");
    setData(null);

    getAvailabilityCalendar({
      start_date: range.start,
      end_date: range.end,
      slot_start: filters.slot_start,
      slot_end: filters.slot_end,

      search: teamAccess ? filters.search : "",
      role: teamAccess ? filters.role : "",

      skip: page * PAGE_SIZE,
      limit: PAGE_SIZE,
    })
      .then((result) => {
        if (!active) return;

        if (!result.employees.length && page > 0) {
          setPage(0);
          return;
        }

        setData(result);
      })
      .catch((err) => {
        if (active) {
          setError(err.message || "Unable to load availability.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [
    range.start,
    range.end,
    filters,
    page,
    refresh,
    teamAccess,
  ]);

  function updateFilter(field, value) {
    setDraft((previous) => ({
      ...previous,
      [field]: value,
    }));
  }

  function applyFilters(event) {
    event.preventDefault();
    setFilterError("");

    if (Boolean(draft.slot_start) !== Boolean(draft.slot_end)) {
      setFilterError("Select both start and end times.");
      return;
    }

    if (
      draft.slot_start &&
      draft.slot_end <= draft.slot_start
    ) {
      setFilterError("End time must be after start time.");
      return;
    }

    setSelectedUser(null);
    setPage(0);

    setFilters({
      ...draft,
      search: draft.search.trim(),
    });
  }

  function clearFilters() {
    setDraft({ ...EMPTY_FILTERS });
    setFilters({ ...EMPTY_FILTERS });
    setFilterError("");
    setSelectedUser(null);
    setPage(0);
  }

  function chooseDate(value) {
    if (
      !value ||
      value < "2000-01-01" ||
      value > "2100-12-31"
    ) return;

    setCursor(value);
    setSelectedDate(value);
    setSelectedUser(null);
    setPage(0);
  }

  function movePeriod(amount) {
    if (view === "month") {
      const day = dateObject(range.start);

      day.setUTCMonth(day.getUTCMonth() + amount);

      chooseDate(day.toISOString().slice(0, 10));
    } else {
      chooseDate(
        shiftDay(cursor, amount * (view === "week" ? 7 : 1))
      );
    }
  }

  function chooseView(value) {
    setView(value);
    setSelectedDate(cursor);
    setSelectedUser(null);
    setPage(0);
  }

  const dates = [];

  for (
    let day = range.start;
    day <= range.end;
    day = shiftDay(day, 1)
  ) {
    dates.push(day);
  }

  const focusDate =
    selectedDate >= range.start &&
    selectedDate <= range.end
      ? selectedDate
      : range.start;

  const employees = data?.employees || [];

  const personalEmployee = !teamAccess
    ? employees[0]
    : null;

  const personalDay = personalEmployee?.days.find(
    (day) => day.date === focusDate
  );


  const summary = {
    available: 0,
    meeting_conflict: 0,
    on_leave: 0,
    pending_leave: 0,
    not_joined: 0,
  };

  employees.forEach((employee) => {
    const day = employee.days.find(
      (value) => value.date === focusDate
    );

    if (
      day &&
      Object.prototype.hasOwnProperty.call(
        summary,
        day.availability_status
      )
    ) {
      summary[day.availability_status] += 1;
    }
  });

  const detailEmployee = employees.find(
    (employee) => employee.user_id === selectedUser
  );

  const detailDay = detailEmployee?.days.find(
    (day) => day.date === focusDate
  );

  useEffect(() => {
    if (detailDay) {
      detailRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "nearest",
      });
    }
  }, [selectedUser, focusDate, Boolean(detailDay)]);

  const totalPages = Math.max(
    1,
    Math.ceil((data?.total || 0) / PAGE_SIZE)
  );

  return (
    <div className={styles.wrapper}>

      <header className={styles.heading}>
        <div>
          <h1>
            {teamAccess
              ? "Employee Availability"
              : "My Availability"}
          </h1>

          <p>
            {data
              ? SCOPE[data.scope]
              : "View scheduled meetings, interviews, leave and attendance."}
          </p>
        </div>

        <button
          className={styles.secondary}
          disabled={loading}
          onClick={() => setRefresh((value) => value + 1)}
        >
          <RefreshCw size={17} />
          Refresh
        </button>
      </header>

      <section className={styles.card}>
        <h2><Search size={20} /> Availability Filters</h2>

        <form onSubmit={applyFilters}>
          <div className={styles.formGrid}>

            {teamAccess && (
              <>
                <label>
                  Search employees

                  <input
                    maxLength={100}
                    placeholder="Name, department or designation"
                    value={draft.search}
                    onChange={(e) =>
                      updateFilter("search", e.target.value)
                    }
                  />
                </label>

                <label>
                  Role

                  <select
                    value={draft.role}
                    onChange={(e) =>
                      updateFilter("role", e.target.value)
                    }
                  >
                    <option value="">All roles</option>

                    {(isAdmin || isHR) && (
                      <>
                        <option value="admin">Admin</option>
                        <option value="hr">Human Resources</option>
                      </>
                    )}

                    <option value="project_manager">
                      Project Manager
                    </option>

                    <option value="developer">
                      Developer
                    </option>
                  </select>
                </label>
              </>
            )}

            <label>
              Slot start (IST)

              <input
                type="time"
                value={draft.slot_start}
                onChange={(e) =>
                  updateFilter("slot_start", e.target.value)
                }
              />
            </label>

            <label>
              Slot end (IST)

              <input
                type="time"
                value={draft.slot_end}
                onChange={(e) =>
                  updateFilter("slot_end", e.target.value)
                }
              />
            </label>
          </div>

          {filterError && (
            <div className={styles.error} role="alert">
              {filterError}
            </div>
          )}

          <p>
            Leave the time fields empty to check the whole day.
            Otherwise choose a specific same-day time slot.
          </p>

          <div className={styles.actions}>
            <button
              type="submit"
              className={styles.primary}
            >
              <Search size={17} />
              Apply Filters
            </button>

            <button
              type="button"
              className={styles.secondary}
              onClick={clearFilters}
            >
              Clear Filters
            </button>
          </div>
        </form>
      </section>

      <section className={styles.card}>
        <div className={styles.heading}>
          <h2><CalendarDays size={21} /> Availability Calendar</h2>

          <div className={styles.switcher}>
            {["day", "week", "month"].map((value) => (
              <button
                key={value}
                aria-pressed={view === value}
                className={view === value ? styles.active : ""}
                onClick={() => chooseView(value)}
              >
                {value}
              </button>
            ))}
          </div>
        </div>

        <div className={styles.toolbar}>
          <div className={styles.actions}>
            <button
              className={styles.secondary}
              aria-label="Previous period"
              onClick={() => movePeriod(-1)}
            >
              <ChevronLeft size={18} />
            </button>

            <button
              className={styles.secondary}
              aria-label="Next period"
              onClick={() => movePeriod(1)}
            >
              <ChevronRight size={18} />
            </button>

            <button
              className={styles.secondary}
              onClick={() => chooseDate(today)}
            >
              Today
            </button>

            <input
              type="date"
              aria-label="Calendar date"
              min="2000-01-01"
              max="2100-12-31"
              value={cursor}
              onChange={(e) => chooseDate(e.target.value)}
            />
          </div>

          <strong>
            {formatDate(range.start)}
            {range.start !== range.end &&
              ` - ${formatDate(range.end)}`}
          </strong>
        </div>

        {filters.slot_start && (
          <div className={styles.notice}>
            <Clock size={17} />
            Checking {filters.slot_start} ? {filters.slot_end} IST
            on each selected date.
          </div>
        )}

        <div className={styles.legend}>
          {Object.keys(STATUSES).map((value) => (
            <Status key={value} value={value} />
          ))}
        </div>

        {loading ? (
          <div className={styles.empty}>
            Loading employee availability...
          </div>
        ) : error ? (
          <div className={styles.error} role="alert">
            {error}

            <button
              className={styles.secondary}
              onClick={() => setRefresh((value) => value + 1)}
            >
              Retry
            </button>
          </div>
        ) : employees.length === 0 ? (
          <div className={styles.empty}>
            No matching employees found.
          </div>
        ) : (
          <>
            {teamAccess ? (
<>
<div className={styles.heading}>
              <h3>Daily summary - {formatDate(focusDate)}</h3>

              <span className={styles.muted}>
                Based on employees on this page
              </span>
            </div>

            <div className={styles.stats}>
              {Object.entries(summary).map(([key, value]) => (
                <div
                  key={key}
                  className={`${styles.statCard} ${styles[key]}`}
                >
                  <strong>{value}</strong>
                  <span>{STATUSES[key]}</span>
                </div>
              ))}
            </div>

            <div className={styles.tableScroll}>
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th className={styles.stickyEmployee}>
                      <Users size={16} /> Employee
                    </th>

                    {dates.map((date) => (
                      <th
                        key={date}
                        className={
                          date === focusDate
                            ? styles.selectedColumn
                            : ""
                        }
                      >
                        <button
                          aria-pressed={date === focusDate}
                          className={styles.dateButton}
                          onClick={() => {
                            setSelectedDate(date);
                            setSelectedUser(null);
                          }}
                        >
                          <span>
                            {dateObject(date).toLocaleDateString(
                              "en-IN",
                              {
                                weekday: "short",
                                timeZone: "UTC",
                              }
                            )}
                          </span>

                          <strong>
                            {dateObject(date).toLocaleDateString(
                              "en-IN",
                              {
                                day: "numeric",
                                month: "short",
                                timeZone: "UTC",
                              }
                            )}
                          </strong>

                          {date === today && <small>Today</small>}
                        </button>
                      </th>
                    ))}
                  </tr>
                </thead>

                <tbody>
                  {employees.map((employee) => (
                    <tr key={employee.user_id}>
                      <td className={styles.stickyEmployee}>
                        <div className={styles.person}>
                          <div className={styles.avatar}>
                            {employee.full_name
                              .slice(0, 1)
                              .toUpperCase()}
                          </div>

                          <div>
                            <strong>{employee.full_name}</strong>

                            <small>
                              {employee.designation ||
                                roleLabel(employee.role)}
                            </small>

                            {employee.department && (
                              <small>{employee.department}</small>
                            )}
                          </div>
                        </div>
                      </td>

                      {dates.map((date) => {
                        const day = employee.days.find(
                          (value) => value.date === date
                        );

                        const isSelected =
                          date === focusDate &&
                          employee.user_id === selectedUser;

                        return (
                          <td
                            key={date}
                            className={
                              date === focusDate
                                ? styles.selectedColumn
                                : ""
                            }
                          >
                            {day ? (
                              <button
                                className={[
                                  styles.cellButton,
                                  isSelected
                                    ? styles.selectedCell
                                    : "",
                                ].join(" ")}
                                onClick={() => {
                                  setSelectedUser(employee.user_id);
                                  setSelectedDate(date);
                                }}
                                aria-label={
                                  `${employee.full_name}, ` +
                                  `${formatDate(date)}, ` +
                                  `${STATUSES[day.availability_status]}`
                                }
                              >
                                <Status
                                  value={day.availability_status}
                                />

                                {day.meeting_count > 0 && (
                                  <small>
                                    {day.meeting_count} meeting/interview(s)
                                  </small>
                                )}

                                {filters.slot_start &&
                                  day.slot_conflict_count > 0 && (
                                    <small>
                                      {day.slot_conflict_count}
                                      {" "}slot conflict(s)
                                    </small>
                                  )}

                                {view === "day" && (
                                  <small>
                                    {ATTENDANCE[day.attendance_status]}
                                  </small>
                                )}
                              </button>
                            ) : (
                              <span className={styles.muted}>
                                No data
                              </span>
                            )}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className={styles.heading}>
              <span className={styles.muted}>
                Showing {page * PAGE_SIZE + 1}-
                {page * PAGE_SIZE + employees.length}
                {" "}of {data.total} employees
              </span>

              <div className={styles.actions}>
                <button
                  className={styles.secondary}
                  disabled={page === 0}
                  onClick={() => {
                    setSelectedUser(null);
                    setPage((value) => value - 1);
                  }}
                >
                  Previous
                </button>

                <span>Page {page + 1} of {totalPages}</span>

                <button
                  className={styles.secondary}
                  disabled={page + 1 >= totalPages}
                  onClick={() => {
                    setSelectedUser(null);
                    setPage((value) => value + 1);
                  }}
                >
                  Next
                </button>
              </div>
            </div>
</>
) : (
<>

              <div className={styles.heading}>
                <h3>
                  My Schedule - {formatDate(focusDate)}
                </h3>

                {personalDay && (
                  <Status
                    value={personalDay.availability_status}
                  />
                )}
              </div>

              {personalDay ? (
                <>
                  <div className={styles.personalSummary}>

                    <div className={styles.personalInfoCard}>
                      <span>
                        <UserCheck size={20} />
                        My Availability
                      </span>

                      <Status
                        value={personalDay.availability_status}
                      />
                    </div>

                    <div className={styles.personalInfoCard}>
                      <span>
                        <Clock size={20} />
                        Attendance
                      </span>

                      <strong>
                        {ATTENDANCE[personalDay.attendance_status]}
                      </strong>
                    </div>

                    <div className={styles.personalInfoCard}>
                      <span>
                        <CalendarClock size={20} />
                        Scheduled meetings / interviews
                      </span>

                      <strong className={styles.personalNumber}>
                        {personalDay.meeting_count}
                      </strong>
                    </div>

                    <div className={styles.personalInfoCard}>
                      <span>
                        <CalendarOff size={20} />
                        Leave Status
                      </span>

                      <strong>
                        {personalDay.approved_leave
                          ? "Approved leave"
                          : personalDay.pending_leave
                            ? "Pending leave"
                            : "No recorded leave"}
                      </strong>
                    </div>

                  </div>

                  {filters.slot_start && (
                    <div className={styles.notice}>
                      {personalDay.slot_conflict_count} meeting
                      conflict(s) during the selected time slot.
                    </div>
                  )}

                  {view !== "day" && (
                    <>
                      <h3>My Calendar</h3>

                      <div className={styles.personalDayGrid}>
                        {personalEmployee.days.map((day) => (
                          <button
                            key={day.date}
                            aria-pressed={day.date === focusDate}
                            className={[
                              styles.personalDay,
                              day.date === focusDate
                                ? styles.personalDaySelected
                                : "",
                            ].join(" ")}
                            onClick={() => {
                              setSelectedDate(day.date);
                              setSelectedUser(null);
                            }}
                          >
                            <strong>
                              {formatDate(day.date)}
                            </strong>

                            <Status
                              value={day.availability_status}
                            />

                            <small>
                              {day.meeting_count} scheduled
                              meeting/interview(s)
                            </small>
                          </button>
                        ))}
                      </div>
                    </>
                  )}

                  <h3>My Scheduled Busy Periods</h3>

                  {personalDay.busy_periods.length > 0 ? (
                    <div className={styles.busyList}>

                      {personalDay.busy_periods.map(
                        (period, index) => (
                          <div
                            key={`${period.starts_at}-${index}`}
                            className={styles.busyRow}
                          >
                            <Clock size={19} />

                            <div>
                              <strong>
                                {formatTime(period.starts_at)}
                                {" - "}
                                {formatTime(period.ends_at)}
                              </strong>

                              <small>Reserved calendar time - IST</small>
                            </div>
                          </div>
                        )
                      )}

                    </div>
                  ) : (
                    <div className={styles.empty}>
                      No scheduled meetings or interviews on this date.
                    </div>
                  )}
                </>
              ) : (
                <div className={styles.empty}>
                  No personal availability record found.
                </div>
              )}

</>
)}
          </>
        )}

        <p className={styles.muted}>
          No conflict means no recorded approved leave or
          overlapping scheduled meeting or interview. It does not guarantee
          working hours or employee presence.
        </p>
      </section>

      {detailEmployee && detailDay && (
        <section
          className={styles.card}
          ref={detailRef}
        >
          <div className={styles.heading}>
            <div>
              <h2>{detailEmployee.full_name}</h2>
              <p>
                {formatDate(focusDate)}
                {" - "}
                {roleLabel(detailEmployee.role)}
              </p>
            </div>

            <button
              className={styles.secondary}
              onClick={() => setSelectedUser(null)}
            >
              Close
            </button>
          </div>

          <div className={styles.detailGrid}>

            <div>
              <span><UserCheck size={19} /> Availability</span>

              <Status value={detailDay.availability_status} />
            </div>

            <div>
              <span><Clock size={19} /> Attendance</span>

              <strong>
                {ATTENDANCE[detailDay.attendance_status]}
              </strong>
            </div>

            <div>
              <span><CalendarOff size={19} /> Leave status</span>

              <strong>
                {detailDay.approved_leave
                  ? "Approved leave"
                  : detailDay.pending_leave
                    ? "Pending leave request"
                    : "No recorded leave"}
              </strong>
            </div>

            <div>
              <span>
                <CalendarClock size={19} /> Scheduled meetings / interviews
              </span>

              <strong>{detailDay.meeting_count}</strong>
            </div>
          </div>

          <h3>Scheduled Busy Periods (Whole Day)</h3>

          {detailDay.busy_periods.length ? (
            <div className={styles.busyList}>
              {detailDay.busy_periods.map((period, index) => (
                <div
                  className={styles.busyRow}
                  key={`${period.starts_at}-${index}`}
                >
                  <Clock size={18} />

                  <div>
                    <strong>
                      {formatTime(period.starts_at)}
                      {" - "}
                      {formatTime(period.ends_at)}
                    </strong>

                    <small>Reserved calendar time - IST</small>
                  </div>

                  <Status value="meeting_conflict" />
                </div>
              ))}
            </div>
          ) : (
            <div className={styles.empty}>
              No scheduled meeting or interview periods on this date.
            </div>
          )}

          <div className={styles.notice}>
            Confidential leave reasons, meeting agendas,
            participant lists and invitation responses
            are not displayed.
          </div>
        </section>
      )}
    </div>
  );
}
