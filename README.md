# Taskora – Employee, Project and Team Management Platform

## Overview

Taskora is a full-stack, role-based employee and project
management application designed to help teams manage projects,
assign tasks, monitor progress, collaborate and communicate
through role-based notifications.

## Technology Stack

| Layer | Technologies |
|-------|--------------|
| Frontend | Next.js, React, JavaScript, HTML5, CSS3 |
| Backend | Python, FastAPI, REST APIs |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| Validation | Pydantic |
| Authentication | JWT, PBKDF2 Password Hashing |
| API Documentation | Swagger UI |
| Testing | Pytest |
| Version Control | Git and GitHub |

## Key Features

- Animated Taskora welcome screen.
- User registration and login.
- JWT-based authentication.
- Role-based authorization.
- Employee management.
- Project creation and management.
- Task assignment and progress tracking.
- Task priorities and deadlines.
- Task review and approval workflow.
- Task comments and collaboration.
- Role-based dashboard analytics.
- Activity history.
- Targeted notifications and announcements.
- Notification unread counter and read status.

## User Roles

### Admin

- Manage employee accounts.
- Activate and deactivate users.
- Create, update and delete projects.
- Assign project managers.
- View projects, tasks and overall statistics.
- Send notifications to selected team members.
- Broadcast announcements to project managers and developers.

### Project Manager

- View assigned projects.
- Create and assign tasks to developers.
- Set task priorities and deadlines.
- Monitor developer progress.
- Review and approve submitted tasks.
- Collaborate through task comments.
- Send notifications to developers in assigned projects.
- Receive developer progress and task review notifications.

### Developer

- View assigned projects and tasks.
- Update permitted task status and progress.
- Add task comments.
- Submit tasks for project manager review.
- View personal dashboard statistics.
- Receive task assignments, announcements and review feedback.
- Mark personal notifications as read.

## Notification System

Taskora includes database-backed, role-based notifications.

- Admin to selected employees or the entire eligible team.
- Project manager to developers within assigned projects.
- Developer task progress updates to the responsible manager.
- Task assignment and review feedback to the assigned developer.

The frontend automatically refreshes notifications every
15 seconds. Backend authorization restricts access to
the appropriate notification recipients.

## Application Architecture

```mermaid
flowchart TD
    A[Next.js Frontend] --> B[FastAPI REST API]
    B --> C[JWT Authentication and RBAC]
    C --> D[Business Logic]
    D --> E[SQLAlchemy ORM]
    E --> F[(PostgreSQL)]
```

## Requirements

- Compatible Python version
- Node.js and npm
- PostgreSQL
- Git

## Environment Configuration

1. Create the PostgreSQL application database.
2. Use the repository's `.env.example` as the configuration
   reference.
3. Configure the database connection.
4. Configure a secure `APPZEON_SECRET_KEY` in the project
   root `.env` file.
5. Create `frontend/.env.local` with:

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

Never commit real passwords, API keys, database credentials
or JWT secrets.

## Database Migration

From the backend directory, with the virtual environment
activated:

```bash
python -m alembic upgrade head
```

## Installation and Startup

### Windows

Open two separate terminals.

Backend:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --port 8000
```

Frontend:

```powershell
cd frontend
npm ci
npm run dev
```

### Linux or macOS

From the project root:

```bash
chmod +x start.sh stop.sh
./start.sh
```

To stop the application:

```bash
./stop.sh
```

## Application URLs

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| Health Check | http://localhost:8000/health |

## Database Design

The PostgreSQL database contains tables for:

- Users
- Projects
- Project memberships
- Tasks
- Task comments
- Activity logs
- Notifications
- Password reset records (reserved for future password recovery)

SQLAlchemy manages relational entities, and Alembic manages
database schema migrations.

## Security

- PBKDF2-HMAC-SHA256 password hashing with random salts.
- JWT authentication with expiration.
- Token version support.
- Backend role-based authorization.
- Pydantic request validation.
- Protected task and project access.
- Recipient-specific notification access.
- Environment-based secret configuration.

## Testing

Run backend tests using an appropriately configured
test database:

```bash
cd backend
python -m pytest -v
```

Create a frontend production build:

```bash
cd frontend
npm ci
npm run build
```

## Future Enhancements

- Secure task file attachments.
- Kanban task board.
- Employee attendance management.
- Real-time notifications using WebSockets.
- Email-based password recovery.
- Employee performance analytics.
- Docker and CI/CD deployment.

## Author

**Sobiya M**

Computer Science and Engineering Graduate |
Full Stack Developer

GitHub: https://github.com/Sobiya-25
LinkedIn: https://linkedin.com/in/sobiya-murugesan
