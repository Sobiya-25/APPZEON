
# Taskora

### AI-Powered Project and Workforce Management Platform

[![Frontend](https://img.shields.io/badge/Frontend-Next.js%20%2B%20React-171717)](https://nextjs.org/)
[![Backend](https://img.shields.io/badge/Backend-FastAPI-009688)](https://fastapi.tiangolo.com/)
[![Database](https://img.shields.io/badge/Database-PostgreSQL-4169E1)](https://www.postgresql.org/)
[![Language](https://img.shields.io/badge/Language-Python-3776AB)](https://www.python.org/)
[![AI](https://img.shields.io/badge/AI-Google%20Gemini-7553B5)](https://ai.google.dev/)
![Status](https://img.shields.io/badge/Status-Active%20Development-green)

Taskora is an AI-powered project and workforce management platform designed to streamline project planning, task execution, employee management, workplace collaboration and performance monitoring within a unified role-based workspace.

The platform combines modern full-stack development, AI-assisted workflows, secure REST APIs and relational database management to address practical workplace management requirements.

> Taskora is the current application name. The GitHub repository retains its original name, `APPZEON`.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [User Roles](#user-roles)
- [Admin Dashboard](#admin-dashboard)
- [Project Manager Dashboard](#project-manager-dashboard)
- [Developer Dashboard](#developer-dashboard)
- [Task Management Workflow](#task-management-workflow)
- [AI Integration](#ai-integration)
- [Employee Performance Analytics](#employee-performance-analytics)
- [Upcoming HR Management System](#upcoming-hr-management-system)
- [Technology Stack](#technology-stack)
- [System Architecture](#system-architecture)
- [Project Structure](#project-structure)
- [Installation and Setup](#installation-and-setup)
- [API Documentation](#api-documentation)
- [Testing and Validation](#testing-and-validation)
- [Security and Privacy](#security-and-privacy)
- [Development Roadmap](#development-roadmap)
- [Author](#author)

---

## Project Overview

Taskora addresses the coordination challenges involved in managing projects, employees, developers and daily business operations.

The application provides a centralized platform where:

- Administrators monitor organizational progress and verify completed work.
- Project Managers plan projects, assign tasks and review developer submissions.
- Developers manage assigned tasks, record working time and submit completed work.
- AI assistants help users prepare professional descriptions, leave applications and work reports.

The project integrates Next.js, FastAPI, PostgreSQL and Google Gemini to provide a structured, full-stack workforce management experience.

Taskora is currently under active development as a personal full-stack portfolio project.

---

## Key Features

### Authentication and User Management

- JWT-based authentication.
- Secure password hashing.
- Role-based access control.
- User account administration.
- Employee profile management.
- Protected API endpoints.
- Account activation and deactivation.
- Password recovery workflow, with final email integration verification pending.

### Project Management

- Project creation and management.
- Project Manager assignment.
- Developer allocation.
- Project start and end dates.
- Project status management.
- Project-wise completion percentages.
- Pending, completed and overdue task statistics.
- Project verification analytics.

### Task Management

- Task creation and developer assignment.
- Task descriptions and acceptance criteria.
- Priority management.
- Task start dates and deadlines.
- Task progress tracking.
- Task status updates.
- List and Kanban board views.
- Task comments.
- File attachments.
- Work submission history.

### GitHub Work Submissions

Developers can submit completed work with:

- Completion description.
- GitHub repository URL.
- Branch name.
- Pull request URL.
- Testing notes.
- Supporting task attachments.

Project Managers and Admins can access authorized submission records for review.

GitHub integration currently supports storing and opening submitted links. It does not automatically create, merge or approve GitHub pull requests.

### Final Admin Verification

- Project Manager review and approval.
- Final Admin verification.
- Admin review remarks.
- Change requests.
- Task resubmission workflow.
- Verification version tracking.
- Verification history.
- Pending verification queue.
- Separate task completion and verification percentages.

### Attendance Management

- Employee attendance records.
- Check-in and check-out tracking.
- Attendance monitoring.
- Employee attendance history.

### Leave Management

- Employee leave applications.
- Leave start and end dates.
- Leave reasons.
- Admin-based approval and rejection.
- Leave application history.
- AI-assisted leave application writing.
- AI-assisted leave response drafting.

### Notifications and Activity Tracking

- Role-based notifications.
- Task assignment notifications.
- Work submission notifications.
- Review notifications.
- Admin verification updates.
- Leave-related notifications.
- Application activity history.

### Time Tracking

- Task-based working timers.
- Start, pause, resume and stop controls.
- Server-based time tracking.
- Persistent timer sessions.
- Estimated task duration.
- Actual recorded working time.
- Task session history.
- Project-wise time analytics.
- Developer time tracking.
- Project Manager and Admin monitoring.

### Daily Work Reports

- Activity-based report generation.
- AI-assisted daily report drafting.
- Recorded task activity.
- Developer work submission summaries.
- Editable report content.
- Save draft functionality.
- Final report submission.
- Report history.
- Project-based report visibility.

### Private Personal To-Do Lists

Available to every existing user role.

- Create personal tasks.
- Add private notes.
- Set task priorities.
- Set due dates.
- Mark tasks as completed.
- Edit and delete personal tasks.
- Filter tasks by priority and status.
- Owner-scoped API authorization.

Personal to-do items are private to the authenticated account and cannot be accessed by other Taskora users, including Admin, through the application APIs.

---

## User Roles

Taskora currently supports three user roles.

| Role | Responsibilities |
|---|---|
| Admin | Company-wide administration, employee management, project monitoring and final task verification |
| Project Manager | Project management, task assignment, developer coordination and work review |
| Developer | Task execution, progress updates, work submissions, time tracking and daily reporting |

### Planned Role

| Role | Responsibilities |
|---|---|
| Human Resources (HR) | Employee management, recruitment, interviews, onboarding and HR reporting |

The HR role will be integrated into the existing application without replacing current workflows.

---

## Admin Dashboard

The Admin dashboard provides a centralized overview of workspace operations.

### Features

- Total projects.
- Total assigned tasks.
- Completed tasks.
- Pending tasks.
- Tasks in progress.
- Overdue tasks.
- Project-wise completion analytics.
- Admin verification statistics.
- Task priority distribution.
- Employee management.
- Project monitoring.
- Final task verification.
- Attendance management.
- Leave approval and rejection.
- Daily work report monitoring.
- Time tracking analytics.
- Activity logs.
- Private personal to-do list.

### Features in Development

- Individual employee performance analytics.
- Role-specific progress tracking.
- Weekly and monthly activity trends.
- Employee workload analytics.
- Employee availability calendar.
- Upcoming onboarding information.
- Recruitment monitoring.

---

## Project Manager Dashboard

The Project Manager dashboard focuses on project execution and team coordination.

### Features

- Manage assigned projects.
- Allocate developers to projects.
- Create and assign tasks.
- Define task priorities and deadlines.
- Generate task descriptions using AI.
- Monitor developer progress.
- Review submitted work.
- Request corrections.
- Review GitHub submission links.
- View attachments and testing notes.
- Set estimated working time.
- Monitor actual recorded working time.
- View developer daily work reports.
- Track project completion and verification status.
- Personal attendance and leave management.
- Private personal to-do list.

### Planned Improvements

- Developer workload distribution.
- Employee availability monitoring.
- Hiring requests for additional developers.
- Recruitment progress for managed projects.
- Team performance insights.

---

## Developer Dashboard

The Developer dashboard provides tools for managing assigned work and personal productivity.

### Features

- View assigned projects.
- View assigned tasks.
- List and Kanban task views.
- Update task progress and status.
- Add comments and attachments.
- Submit completed work.
- Add completion descriptions.
- Add GitHub repository and pull request links.
- Add testing notes.
- View review remarks.
- View final Admin verification history.
- Correct and resubmit work.
- Track working time.
- Generate daily work reports.
- Save and submit daily reports.
- Manage attendance.
- Apply for leave using AI assistance.
- Maintain a private personal to-do list.

---

## Task Management Workflow

```mermaid
flowchart TD
    A[Project Manager assigns task] --> B[Developer starts work]
    B --> C[Developer updates progress]
    C --> D[Submit completed work and evidence]
    D --> E[Project Manager reviews work]
    E -->|Corrections required| B
    E -->|Approved| F[Completed - awaiting Admin verification]
    F --> G[Admin performs final review]
    G -->|Changes requested| B
    G -->|Verified| H[Final verified completion]
```

Task completion and final Admin verification are tracked independently.

This ensures that work approved by the Project Manager can still be reviewed by Admin before receiving final verification.

---

## AI Integration

Taskora integrates the Google Gemini API to improve productivity through AI-assisted content drafting.

| AI Assistant | Purpose |
|---|---|
| AI Leave Request Writer | Generate professional leave application drafts |
| AI Leave Review Assistant | Help authorized reviewers draft leave responses |
| AI Task Description Generator | Generate objectives, requirements and acceptance criteria |
| AI Daily Report Assistant | Generate editable daily work report drafts using recorded activity |

### Responsible AI Usage

- AI-generated content remains editable.
- Users review AI-generated drafts before submission.
- AI does not independently approve or reject leave requests.
- AI does not independently verify completed work.
- AI does not control authentication or authorization.
- Daily report generation uses aggregate activity counts.
- Private personal to-do content is not sent to the AI assistant.
- Confidential information should not be submitted to external AI services without authorization.

### Planned AI Enhancements

- AI employee performance summaries.
- AI project progress summaries.
- AI weekly work reports.
- AI job description generation.
- AI interview question generation.
- AI recruitment report generation.
- AI-assisted workload insights.

---

## Employee Performance Analytics

**Status: In Development**

The Employee Performance module extends the existing dashboard with individual and role-specific progress analytics.

The initial backend endpoints have been implemented and successfully tested locally through Swagger UI. Frontend integration and complete authorization testing are pending.

### Performance Metrics

- Employee-wise total tasks.
- Completed tasks.
- Pending tasks.
- Tasks in progress.
- Tasks awaiting review.
- Admin-verified tasks.
- Tasks awaiting final verification.
- Changes requested.
- Overdue tasks.
- Task completion percentage.
- Final verification percentage.
- Estimated working time.
- Finalized recorded working time.
- Work submission statistics.
- On-time and late submission counts.
- Daily report submission counts.
- Weekly and monthly recorded activity trends.

### Role-Specific Analytics

Developer statistics represent personally assigned tasks and recorded work.

Project Manager statistics represent currently managed projects and team tasks rather than tasks personally completed by the Project Manager.

The performance system provides descriptive insights instead of assigning arbitrary employee scores.

Missing activity does not automatically indicate poor performance, and working hours alone do not determine employee productivity.

---

## Upcoming HR Management System

**Status: Planned**

Taskora will introduce a dedicated Human Resources role to support employee management, recruitment and onboarding.

The HR module will share the existing frontend, backend and database architecture.

### Employee Management

- Employee directory.
- Employee IDs.
- Department management.
- Designation management.
- Joining dates.
- Employment types.
- Reporting managers.
- Employee status.
- Employee onboarding.

### Hiring Requisition Management

Admin and Project Managers will be able to request new employees based on organizational and project requirements.

Hiring requests will include:

- Job title.
- Department.
- Associated project.
- Required technical skills.
- Required experience.
- Number of vacancies.
- Employment type.
- Work mode.
- Hiring priority.
- Reason for recruitment.
- Expected joining date.

Admin will approve hiring requests raised by Project Managers before HR begins recruitment.

### Applicant Tracking System

- Candidate profiles.
- Candidate contact information.
- Resume uploads.
- Application tracking.
- Resume screening.
- Candidate shortlisting.
- Interview scheduling.
- Technical interview feedback.
- HR interview feedback.
- Candidate selection and rejection.
- Offer management.
- Joining date tracking.
- Onboarding checklists.

### Recruitment Workflow

```mermaid
flowchart TD
    A[Admin or PM raises hiring request] --> B[Admin approval]
    B --> C[HR opens job position]
    C --> D[Candidate applications]
    D --> E[Screening and shortlisting]
    E --> F[Interview scheduling]
    F --> G[Human evaluation and selection]
    G --> H[Offer and acceptance]
    H --> I[Employee onboarding]
    I --> J[Taskora employee account]
```

### HR Daily Reports

HR will be able to report:

- New applications.
- Resumes screened.
- Candidates shortlisted.
- Interviews scheduled.
- Interviews conducted.
- Selected candidates.
- Rejected candidates.
- Offers released.
- Offers accepted.
- Employees onboarded.
- Upcoming joining dates.

Company-wide recruitment reports will be available to authorized Admin users, while Project Managers will receive updates related to their own hiring requests.

### Employee Availability Calendar

- Employee availability based on schedules.
- Approved leave.
- Pending leave requests.
- Company holidays.
- Upcoming leave.
- Upcoming joining dates.
- Workload visibility.

Existing Admin-based leave approval workflows will remain unchanged, including leave applications submitted by HR employees.

---

## Technology Stack

### Frontend

- Next.js
- React.js
- JavaScript
- HTML
- CSS Modules
- Lucide React Icons

### Backend

- Python
- FastAPI
- Uvicorn
- REST APIs
- Pydantic
- SQLAlchemy

### Database

- PostgreSQL
- Alembic migrations

### Authentication and Security

- JSON Web Tokens (JWT)
- Password hashing
- Role-based authorization
- Protected REST APIs
- Input validation

### Artificial Intelligence

- Google Gemini API
- AI-assisted content generation
- Human-reviewed AI workflows

### Development Tools

- Git
- GitHub
- VS Code
- Swagger UI
- npm

---

## System Architecture

```mermaid
flowchart LR
    A[Admin] --> UI[Next.js Frontend]
    P[Project Manager] --> UI
    D[Developer] --> UI

    UI -->|REST API and JWT| API[FastAPI Backend]

    API --> AUTH[Authentication and Authorization]
    AUTH --> BL[Business Logic]

    BL --> DB[(PostgreSQL Database)]
    BL --> AI[Google Gemini API]

    MIG[Alembic Migrations] --> DB
```

Taskora follows a layered architecture that separates frontend presentation, backend business logic, database management and AI services.

Role-based dashboards operate through a shared frontend, backend and database.

---

## Project Structure

```text
APPZEON/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── database.py
│   │   ├── core/
│   │   ├── models/
│   │   ├── routes/
│   │   ├── schemas/
│   │   └── services/
│   │
│   └── migrations/
│
├── frontend/
│   └── src/
│       ├── app/
│       └── lib/
│           └── api.js
│
├── screenshots/
├── .env.example
├── .gitignore
└── README.md
```

Application screenshots are available in the [screenshots directory](screenshots/). Some screenshots may represent earlier application versions.

---

## Installation and Setup

### Prerequisites

Make sure the following are installed:

- Git
- Python
- Node.js
- npm
- PostgreSQL

Use Python and Node.js versions compatible with the dependency requirements on the checked-out branch.

A Google Gemini API key is required to use Gemini-powered drafting features.

### Step 1: Clone the Repository

```bash
git clone https://github.com/Sobiya-25/APPZEON.git
```

```bash
cd APPZEON
```

### Step 2: Configure Environment Variables

Use the provided `.env.example` file as a starting point.

For Windows PowerShell:

```powershell
if (!(Test-Path .env)) {
    Copy-Item .env.example .env
}
```

Configure the environment settings required by the repository.

| Setting | Purpose |
|---|---|
| PostgreSQL connection configuration | Connect the application to your database |
| `APPZEON_SECRET_KEY` | Private JWT signing secret |
| `GEMINI_API_KEY` | Google Gemini API integration |
| Frontend API base URL | Connect the frontend to the FastAPI backend |
| Email or SMTP configuration | Email-related functionality, when enabled |

Use the exact variable names and environment file locations read by the checked-out application.

Never commit real environment variables, API keys, database passwords or authentication tokens to GitHub.

### Step 3: Backend Setup

```powershell
cd backend
```

Create a Python virtual environment:

```powershell
python -m venv .venv
```

Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install backend dependencies using the dependency manifest in the repository.

If the branch uses `requirements.txt`:

```powershell
python -m pip install -r requirements.txt
```

### Step 4: Database Setup

Create a PostgreSQL database and configure its connection settings.

Confirm that the application is connected to the intended development database before applying migrations.

```powershell
python -m alembic heads
```

```powershell
python -m alembic upgrade head
```

```powershell
python -m alembic current
```

### Step 5: Start the Backend

```powershell
python -m uvicorn app.main:app --reload --port 8000
```

Backend URL:

```text
http://127.0.0.1:8000
```

Swagger documentation:

```text
http://127.0.0.1:8000/docs
```

### Step 6: Frontend Setup

Open another terminal from the project root.

```powershell
cd frontend
```

Install dependencies:

```powershell
npm install
```

Start the frontend:

```powershell
npm run dev
```

Open:

```text
http://localhost:3000
```

### Step 7: Production Build Check

```powershell
npm run build
```

Use authorized Admin, Project Manager and Developer accounts to test role-specific functionality.

Real login credentials are intentionally not included in this public README.

---

## API Documentation

The backend provides REST APIs with automatic OpenAPI documentation through FastAPI.

Swagger UI:

```text
http://127.0.0.1:8000/docs
```

### Core API Modules

| API | Purpose |
|---|---|
| `/api/auth` | Authentication and current-user information |
| `/api/admin` | User administration |
| `/api/projects` | Project management |
| `/api/tasks` | Task management |
| `/api/dashboard/summary` | Dashboard analytics |
| `/api/leave` | Leave management |
| `/api/notifications` | Notifications |
| `/api/activity` | Activity history |

### AI Assistant APIs

| Endpoint | Purpose |
|---|---|
| `/api/leave/application-draft` | Generate leave application drafts |
| `/api/leave/{leave_id}/draft` | Generate leave review drafts |
| `/api/tasks/description-draft` | Generate task descriptions |
| `/api/daily-reports/draft` | Generate daily work report drafts |

### Work Submission and Verification APIs

| Method | Endpoint |
|---|---|
| POST | `/api/tasks/{task_id}/submit-review` |
| GET | `/api/tasks/{task_id}/submissions` |
| PATCH | `/api/tasks/{task_id}/admin-verification` |
| GET | `/api/tasks/{task_id}/admin-verification/history` |
| GET | `/api/tasks/admin-verification/queue` |

### Daily Report APIs

| Endpoint | Purpose |
|---|---|
| `/api/daily-reports/draft` | Generate a report draft |
| `/api/daily-reports/save` | Save a report |
| `/api/daily-reports/` | Retrieve authorized reports |
| `/api/daily-reports/{report_id}/submit` | Submit a saved report |

### Time Tracking APIs

| Endpoint | Purpose |
|---|---|
| `/api/task-time/me/active` | Retrieve active timer |
| `/api/task-time/tasks/{task_id}/start` | Start a task timer |
| `/api/task-time/sessions/{session_id}/{action}` | Pause, resume or stop a timer |
| `/api/task-time/tasks/{task_id}/summary` | Retrieve task time summary |
| `/api/task-time/tasks/{task_id}/sessions` | Retrieve session history |
| `/api/task-time/tasks/{task_id}/estimate` | Manage estimated time |
| `/api/task-time/projects/{project_id}/summary` | Retrieve project time analytics |

### Personal To-Do APIs

| Endpoint | Purpose |
|---|---|
| `/api/personal-todos/` | Create and list personal to-dos |
| `/api/personal-todos/{todo_id}` | Retrieve, update or delete an owned item |

### Employee Performance APIs

Available on the performance development branch.

| Method | Endpoint |
|---|---|
| GET | `/api/dashboard/employee-performance` |
| GET | `/api/dashboard/employee-performance/{employee_id}/details` |

Performance APIs support role filtering, employee filtering, pagination and date-range analytics.

Swagger UI is the authoritative reference for the endpoints available in the currently running application.

---

## Testing and Validation

Taskora is being developed using incremental testing and validation.

### Successfully Tested During Development

- Backend Python compilation.
- FastAPI endpoint registration.
- Swagger API testing.
- PostgreSQL database migrations.
- Next.js production builds for merged modules.
- Role-based dashboards.
- Project-wise progress calculations.
- Task description generation using Gemini.
- AI daily report generation.
- Developer work submissions.
- GitHub submission link history.
- Final Admin verification.
- Admin correction requests.
- Verification history.
- Report saving and submission.
- Timer start, pause, resume and stop.
- Project and task time analytics.
- Personal to-do functionality.
- Unauthorized personal to-do read-access rejection.
- Employee performance backend analytics.

### Backend Validation

```powershell
python -m compileall -q app
```

```powershell
python -m alembic current
```

```powershell
python -c "from app.main import app; print(len(app.openapi()['paths']))"
```

### Frontend Validation

```powershell
npm run build
```

### Upcoming Testing Improvements

- Fresh-clone setup verification.
- Automated unit testing.
- API integration testing.
- End-to-end browser testing.
- Complete role-based authorization testing.
- Concurrent timer and task update testing.
- Database consistency testing.
- Accessibility testing.
- Performance optimization.
- Production deployment validation.

The documented development checks do not represent comprehensive production certification or complete automated test coverage.

---

## Security and Privacy

Taskora incorporates security measures throughout its application architecture.

- JWT-based authentication.
- Role-based backend authorization.
- Password hashing.
- Input validation.
- Database constraints.
- Owner-scoped personal to-do APIs.
- Restricted project and task visibility.
- Private server-side AI credentials.
- Activity logging.
- Separate Admin verification permissions.
- Version-aware updates for selected workflows.

Personal to-do privacy is enforced at the application level. It is not a claim of end-to-end encryption or protection from authorized database operators.

### Security Guidelines

- Never commit `.env` files.
- Never expose JWT signing secrets.
- Never include access tokens in GitHub submission links.
- Never expose Gemini API keys to the browser.
- Protect employee and candidate information.
- Review AI-generated content before submission.
- Revoke exposed tokens and rotate exposed credentials.
- Validate all role-based API permissions before deployment.

Further security hardening and production-readiness testing are planned.

---

## Development Roadmap

### Completed Modules

- [x] Authentication and authorization
- [x] Role-based dashboards
- [x] User management
- [x] Project management
- [x] Task management
- [x] Task comments
- [x] Task attachments
- [x] Kanban task board
- [x] Attendance management
- [x] Leave management
- [x] Role-based notifications
- [x] Activity history
- [x] AI leave assistance
- [x] AI task description generation
- [x] Project-wise progress analytics
- [x] GitHub work submissions
- [x] Final Admin verification
- [x] Verification history
- [x] AI daily work reports
- [x] Task time tracking
- [x] Private personal to-do lists

### In Development

- [x] Employee performance summary API
- [x] Advanced employee performance details API
- [ ] Employee performance frontend validation
- [ ] Employee-wise activity charts
- [ ] Employee workload analytics
- [ ] AI-assisted performance insights

### Upcoming Workforce Management Features

- [ ] HR role and dashboard
- [ ] Employee directory
- [ ] Department and designation management
- [ ] Employee availability calendar
- [ ] Company holiday management
- [ ] Attendance correction workflow
- [ ] Hiring requisition management
- [ ] Applicant tracking system
- [ ] Candidate resume management
- [ ] Interview scheduling
- [ ] Interview feedback
- [ ] Candidate selection management
- [ ] Employee onboarding
- [ ] Daily HR reports
- [ ] AI recruitment assistants

### Future Enhancements

- [ ] Weekly and monthly reports
- [ ] PDF and Excel report exports
- [ ] Team announcements
- [ ] Meeting management
- [ ] Employee calendar
- [ ] Global search
- [ ] Dark mode
- [ ] Automated testing
- [ ] GitHub Actions CI/CD
- [ ] Production deployment

---

## Project Vision

Taskora aims to demonstrate a unified workplace management platform capable of supporting the employee lifecycle from recruitment and onboarding to project execution, progress monitoring and final work verification.

The project's focus is on:

- Practical business workflows.
- Full-stack software development.
- Maintainable architecture.
- Secure role-based access.
- Responsible AI integration.
- Accurate and transparent reporting.
- Continuous improvement.

---

## Author

### Sobiya M

**Full Stack Developer**

Interested in building scalable web applications, REST APIs, database-driven systems, AI-integrated platforms and practical business management solutions.

- GitHub: [Sobiya-25](https://github.com/Sobiya-25)
- LinkedIn: [Sobiya Murugesan](https://www.linkedin.com/in/sobiya-murugesan/)
- Project Repository: [Taskora / APPZEON](https://github.com/Sobiya-25/APPZEON)

---

## Support

If you find this project interesting, consider starring the repository on GitHub.

Feedback and constructive suggestions are welcome.

---

**Taskora — Manage projects, empower teams and improve workplace productivity.**

Developed by **Sobiya M**.

*Built with a focus on practical workflows, reliable data, responsible AI assistance and continuous improvement.*
