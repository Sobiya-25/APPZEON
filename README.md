# APPZEON – Project and Team Management Platform

## Overview
APPZEON is a role-based project and team management application.

### Technology Stack
- Frontend: Next.js, React, JavaScript, HTML5, CSS3
- Backend: Python, FastAPI, REST APIs
- Database: PostgreSQL
- Authentication: JWT
- Version Control: Git and GitHub

## User Roles

### Admin
- Manage users.
- Create, update and delete projects.
- Assign project managers.
- View projects, tasks and overall statistics.

### Project Manager
- View assigned projects.
- Create and assign tasks to developers.
- Set priorities and deadlines.
- Review submitted tasks.
- Collaborate through task comments.

### Developer
- View assigned projects and tasks.
- Update task status and progress.
- Add comments.
- Submit tasks for review.
- View personal statistics.

## Requirements
- Python 3.10 or later
- Node.js and npm
- PostgreSQL
- Git

## Environment Configuration
1. Configure PostgreSQL and create the application database.
2. Use `.env.example` as the reference for required environment variables.
3. Configure the backend environment using the variables expected by the backend application.
4. Configure `frontend/.env.local` with:

   `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000`

5. Never commit real passwords, database credentials or JWT secrets.

## Installation and Startup

On Linux or macOS, from the project root:

```bash
chmod +x start.sh stop.sh
./start.sh
```

The startup script checks prerequisites, installs dependencies when needed, builds the frontend and starts both services.

## Application URLs
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- Swagger documentation: http://localhost:8000/docs
- Health check: http://localhost:8000/health

## Stop Services

From the project root:

```bash
./stop.sh
```

The stop script stops the application process groups started by `start.sh` and removes their PID files.

## Backend Tests

From the project root:

```bash
cd backend
.venv/bin/python -m pytest -v
```

## Frontend Production Build

```bash
cd frontend
npm ci
npm run build
```

## Database Design
The application uses PostgreSQL relational tables for users, projects, project memberships, tasks, task comments and activity logs.

Foreign-key relationships connect projects to managers, tasks to projects and developers, and comments and activity records to their associated users and tasks.

Use appropriate indexes on frequently queried relationship and filtering columns, including project manager IDs, project membership IDs, task project IDs, assigned developer IDs, task status, priority and due dates. Confirm the actual indexes in the database schema before documenting them as implemented.

## Security
- Password hashing.
- JWT authentication.
- Backend role-based authorization.
- Request validation.
- Protected API endpoints.
- Authorization checks for private task access.

## Submission
Include the frontend and backend source code, dependency files, environment example, screenshots, test results and application demonstration video.
