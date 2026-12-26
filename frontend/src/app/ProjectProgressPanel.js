"use client";

import {
  FolderKanban,
  CalendarDays,
  UserRound,
  AlertCircle,
} from "lucide-react";

import styles from "./ProjectProgressPanel.module.css";

const statusLabels = {
  planned: "Planned",
  active: "Active",
  on_hold: "On hold",
  completed: "Completed",
};

function formatDate(value) {
  if (!value) return "Not scheduled";

  const date = new Date(value + "T00:00:00Z");

  if (Number.isNaN(date.getTime())) return value;

  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(date);
}

export default function ProjectProgressPanel({ projects }) {
  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <h3>Project-wise progress</h3>
          <p>Track task completion across accessible projects</p>
        </div>
        <FolderKanban size={21} />
      </div>

      {!Array.isArray(projects) ? (
        <p className={styles.empty}>
          Project progress is not available yet. Refresh the workspace.
        </p>
      ) : projects.length === 0 ? (
        <p className={styles.empty}>No projects available.</p>
      ) : (
        <div className={styles.grid}>
          {projects.map((project) => {
            const percentage = Math.max(
              0,
              Math.min(
                100,
                Number(project.completion_percentage) || 0
              )
            );

            const verifiedPercentage = Math.max(
              0,
              Math.min(100, Number(project.verification_percentage) || 0)
            );

            return (
              <article
                key={project.project_id}
                className={styles.card}
              >
                <div className={styles.header}>
                  <div className={styles.projectIcon}>
                    <FolderKanban size={23} />
                  </div>

                  <span
                    className={styles.status}
                    data-state={project.project_status}
                  >
                    {statusLabels[project.project_status]
                      || project.project_status}
                  </span>
                </div>

                <h4 className={styles.name}>
                  {project.project_name}
                </h4>

                <div className={styles.details}>
                  <span>
                    <UserRound size={15} />
                    {project.manager_name || "No manager"}
                  </span>

                  <span>
                    <CalendarDays size={15} />
                    Deadline: {formatDate(project.end_date)}
                  </span>
                </div>

                <div className={styles.progressHeading}>
                  <span>Task completion</span>

                  <strong
                    className={
                      percentage === 100
                        ? styles.complete
                        : styles.percentage
                    }
                  >
                    {percentage.toFixed(2).replace(/\.00$/, "")}%
                  </strong>
                </div>

                <div
                  className={styles.track}
                  role="progressbar"
                  aria-label={project.project_name + " task completion"}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={percentage}
                >
                  <div
                    className={
                      percentage === 100
                        ? styles.completedFill
                        : styles.fill
                    }
                    style={{ width: `${percentage}%` }}
                  />
                </div>

                <p className={styles.caption}>
                  {project.total_tasks === 0
                    ? "No tasks assigned yet"
                    : `${project.completed_tasks} of ${project.total_tasks} tasks completed`}
                </p>

                {project.verification_percentage != null && (
                  <>
                    <div className={styles.progressHeading}>
                      <span>Final admin verification</span>
                      <strong className={styles.complete}>
                        {Number(verifiedPercentage.toFixed(2))}%
                      </strong>
                    </div>

                    <div
                      className={styles.track}
                      role="progressbar"
                      aria-label={project.project_name + " admin verification"}
                      aria-valuemin={0}
                      aria-valuemax={100}
                      aria-valuenow={verifiedPercentage}
                    >
                      <div
                        className={styles.completedFill}
                        style={{ width: `${verifiedPercentage}%` }}
                      />
                    </div>

                    <p className={styles.caption}>
                      {project.verified_tasks} verified |
                      {" "}{project.awaiting_verification_tasks} awaiting verification
                      {" "}| {project.changes_requested_tasks} need changes
                    </p>
                  </>
                )}

                <div className={styles.stats}>
                  <div>
                    <strong>{project.total_tasks}</strong>
                    <span>Total tasks</span>
                  </div>

                  <div>
                    <strong className={styles.complete}>
                      {project.completed_tasks}
                    </strong>
                    <span>Completed</span>
                  </div>

                  <div>
                    <strong>{project.pending_tasks}</strong>
                    <span>Pending</span>
                  </div>

                  <div>
                    <strong>{project.in_progress_tasks}</strong>
                    <span>In progress</span>
                  </div>

                  <div>
                    <strong>{project.in_review_tasks}</strong>
                    <span>In review</span>
                  </div>

                  <div>
                    <strong className={
                      project.overdue_tasks > 0
                        ? styles.danger
                        : ""
                    }>
                      {project.overdue_tasks}
                    </strong>
                    <span>Overdue</span>
                  </div>
                </div>

                {project.overdue_tasks > 0 && (
                  <div className={styles.warning}>
                    <AlertCircle size={17} />
                    {project.overdue_tasks} overdue task(s)
                    require attention.
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
