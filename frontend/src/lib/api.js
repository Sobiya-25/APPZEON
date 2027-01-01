
const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const TOKEN_KEY = "appzeon_token";

export function getToken() {
  if (typeof window === "undefined") return null;
  return sessionStorage.getItem(TOKEN_KEY);
}

export function saveToken(token) {
  if (typeof window !== "undefined" && token) {
    sessionStorage.setItem(TOKEN_KEY, token);
  }
}

export function clearToken() {
  if (typeof window !== "undefined") {
    sessionStorage.removeItem(TOKEN_KEY);
  }
}

export async function apiRequest(endpoint, options = {}) {
  const token = getToken();
  const isFormData =
    typeof FormData !== "undefined" && options.body instanceof FormData;

  const headers = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...options.headers,
  };

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    cache: "no-store",
    headers,
  });

  if (response.status === 204) return null;

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    let message = data.detail || data.message || "Request failed";
    if (Array.isArray(message)) {
      message = message.map((item) => item.msg || JSON.stringify(item)).join(", ");
    }
    throw new Error(message);
  }

  return data;
}

// Authentication
export async function loginUser(credentials) {
  const result = await apiRequest("/api/auth/login", {
    method: "POST",
    body: JSON.stringify(credentials),
  });

  const token = result.access_token || result.token || result.accessToken;
  if (token) saveToken(token);

  return result;
}

export function registerUser(userData) {
  return apiRequest("/api/auth/register", {
    method: "POST",
    body: JSON.stringify(userData),
  });
}

export function getCurrentUser(token) {
  return apiRequest("/api/auth/me", {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
}

// Dashboard
export function getDashboard() {
  return apiRequest("/api/dashboard/summary");
}

// Admin users
export function getUsers(params = {}) {
  const query = new URLSearchParams(params).toString();
  return apiRequest(`/api/admin/users${query ? `?${query}` : ""}`);
}

export function createUser(userData) {
  return apiRequest("/api/admin/users", {
    method: "POST",
    body: JSON.stringify(userData),
  });
}

export function updateUser(userId, userData) {
  return apiRequest(`/api/admin/users/${userId}`, {
    method: "PATCH",
    body: JSON.stringify(userData),
  });
}

export function deleteUser(userId) {
  return apiRequest(`/api/admin/users/${encodeURIComponent(userId)}`, {
    method: "DELETE",
  });
}

// Projects
export function getProjects(params = {}) {
  const query = new URLSearchParams(params).toString();
  return apiRequest(`/api/projects/${query ? `?${query}` : ""}`);
}
export function getProjectDevelopers(projectId) {
  return apiRequest(`/api/projects/${projectId}/developers`);
}

export function createProject(projectData) {
  return apiRequest("/api/projects/", {
    method: "POST",
    body: JSON.stringify(projectData),
  });
}

export function updateProject(projectId, projectData) {
  return apiRequest(`/api/projects/${projectId}`, {
    method: "PATCH",
    body: JSON.stringify(projectData),
  });
}

export function deleteProject(projectId) {
  return apiRequest(`/api/projects/${projectId}`, {
    method: "DELETE",
  });
}

// Tasks
export function getTasks(params = {}) {
  const query = new URLSearchParams(params).toString();
  return apiRequest(`/api/tasks/${query ? `?${query}` : ""}`);
}

export function createTask(taskData) {
  return apiRequest("/api/tasks/", {
    method: "POST",
    body: JSON.stringify(taskData),
  });
}

export function updateTask(taskId, taskData) {
  return apiRequest(`/api/tasks/${taskId}`, {
    method: "PATCH",
    body: JSON.stringify(taskData),
  });
}

export function deleteTask(taskId) {
  return apiRequest(`/api/tasks/${taskId}`, {
    method: "DELETE",
  });
}

export function submitTaskForReview(taskId, data) {
  return apiRequest(`/api/tasks/${taskId}/submit-review`, {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function getTaskSubmissions(taskId, skip = 0, limit = 20) {
  const query = new URLSearchParams({ skip, limit });

  return apiRequest(
    `/api/tasks/${taskId}/submissions?${query}`
  );
}

// Comments
export function getComments(taskId) {
  return apiRequest(`/api/tasks/${taskId}/comments`);
}

export function addComment(taskId, content) {
  return apiRequest(`/api/tasks/${taskId}/comments`, {
    method: "POST",
    body: JSON.stringify(
      typeof content === "string" ? { content } : content
    ),
  });
}

// Activity
export function getActivity(params = {}) {
  const query = new URLSearchParams(params).toString();
  return apiRequest(`/api/activity/${query ? `?${query}` : ""}`);
}

export { API_BASE_URL };
// Notifications

export function getNotifications(params = {}) {
  const query = new URLSearchParams(params).toString();

  return apiRequest(
    `/api/notifications${query ? `?${query}` : ""}`
  );
}

export function getNotificationRecipients(projectId = "") {
  const query = projectId
    ? `?project_id=${encodeURIComponent(projectId)}`
    : "";

  return apiRequest(`/api/notifications/recipients${query}`);
}

export function sendNotification(data) {
  return apiRequest("/api/notifications/send", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function markNotificationRead(notificationId) {
  return apiRequest(
    `/api/notifications/${notificationId}/read`,
    {
      method: "PATCH",
    }
  );
}

export function markAllNotificationsRead() {
  return apiRequest("/api/notifications/read-all", {
    method: "PATCH",
  });
}
// Attendance and Leave Management

function employeeQuery(params = {}) {
  const query = new URLSearchParams(
    Object.entries(params).filter(
      ([key, value]) =>
        value !== "" &&
        value !== null &&
        value !== undefined
    )
  ).toString();

  return query ? `?${query}` : "";
}

// Attendance

export function checkInAttendance() {
  return apiRequest("/api/attendance/check-in", {
    method: "POST",
  });
}

export function checkOutAttendance() {
  return apiRequest("/api/attendance/check-out", {
    method: "POST",
  });
}

export function getTodayAttendance() {
  return apiRequest("/api/attendance/today");
}

export function getAttendanceHistory(params = {}) {
  return apiRequest(
    `/api/attendance/history${employeeQuery(params)}`
  );
}

export function getTeamAttendance(params = {}) {
  return apiRequest(
    `/api/attendance/team${employeeQuery(params)}`
  );
}

// Leave Management

export function applyLeave(data) {
  return apiRequest("/api/leave/apply", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function getMyLeaveRequests(params = {}) {
  return apiRequest(
    `/api/leave/my-requests${employeeQuery(params)}`
  );
}

export function getLeaveRequests(params = {}) {
  return apiRequest(
    `/api/leave/requests${employeeQuery(params)}`
  );
}

export function reviewLeave(leaveId, data) {
  return apiRequest(`/api/leave/${leaveId}/decision`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}

export function cancelLeave(leaveId) {
  return apiRequest(`/api/leave/${leaveId}/cancel`, {
    method: "PATCH",
  });
}

// Task Attachments

export function getTaskAttachments(taskId) {
  return apiRequest(`/api/tasks/${taskId}/attachments`);
}

export function uploadTaskAttachment(taskId, file) {
  const formData = new FormData();

  formData.append("file", file);

  return apiRequest(`/api/tasks/${taskId}/attachments`, {
    method: "POST",
    body: formData,
  });
}

export function deleteTaskAttachment(taskId, attachmentId) {
  return apiRequest(
    `/api/tasks/${taskId}/attachments/${attachmentId}`,
    {
      method: "DELETE",
    }
  );
}

export async function downloadTaskAttachment(
  taskId,
  attachmentId
) {
  const token = getToken();

  const response = await fetch(
    `${API_BASE_URL}/api/tasks/${taskId}/attachments/${attachmentId}/download`,
    {
      headers: token
        ? { Authorization: `Bearer ${token}` }
        : {},
    }
  );

  if (!response.ok) {
    const data = await response.json().catch(() => ({}));

    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Unable to download attachment."
    );
  }

  return response.blob();
}

export function generateLeaveDraft(leaveId, decision) {
  return apiRequest(`/api/leave/${encodeURIComponent(leaveId)}/draft`, {
    method: "POST",
    body: JSON.stringify({ decision }),
  });
}

export function generateLeaveApplicationDraft(leaveType) {
  return apiRequest("/api/leave/application-draft", {
    method: "POST",
    body: JSON.stringify({ leave_type: leaveType }),
  });
}

export function generateTaskDescriptionDraft(title) {
  return apiRequest("/api/tasks/description-draft", {
    method: "POST",
    body: JSON.stringify({ title }),
  });
}

export function getAdminVerificationQueue(skip = 0, limit = 10) {
  return apiRequest(
    `/api/tasks/admin-verification/queue?skip=${skip}&limit=${limit}`
  );
}

export function reviewAdminVerification(taskId, data) {
  return apiRequest(
    `/api/tasks/${encodeURIComponent(taskId)}/admin-verification`,
    {
      method: "PATCH",
      body: JSON.stringify(data),
    }
  );
}

export function getTaskVerificationHistory(taskId, skip = 0, limit = 20) {
  return apiRequest(
    `/api/tasks/${encodeURIComponent(taskId)}/admin-verification/history?skip=${skip}&limit=${limit}`
  );
}

// Daily Work Reports

export function getDailyReports(params = {}, signal) {
  const query = new URLSearchParams(
    Object.entries(params).filter(
      ([, value]) => value !== "" && value != null
    )
  ).toString();

  return apiRequest(
    `/api/daily-reports/${query ? `?${query}` : ""}`,
    { signal }
  );
}

export function generateDailyReportDraft(data) {
  return apiRequest("/api/daily-reports/draft", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function saveDailyReport(data) {
  return apiRequest("/api/daily-reports/save", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function submitDailyReport(reportId, version) {
  return apiRequest(
    `/api/daily-reports/${encodeURIComponent(reportId)}/submit`,
    {
      method: "POST",
      body: JSON.stringify({ version }),
    }
  );
}

// Task Time Tracking

export function getActiveTaskTimer(signal) {
  return apiRequest("/api/task-time/me/active", { signal });
}

export function startTaskTimer(taskId) {
  return apiRequest(
    `/api/task-time/tasks/${encodeURIComponent(taskId)}/start`,
    { method: "POST" }
  );
}

export function changeTaskTimer(sessionId, action, version) {
  return apiRequest(
    `/api/task-time/sessions/${encodeURIComponent(sessionId)}/${action}`,
    {
      method: "POST",
      body: JSON.stringify({ version }),
    }
  );
}

export function getTaskTimeSummary(taskId, signal) {
  return apiRequest(
    `/api/task-time/tasks/${encodeURIComponent(taskId)}/summary`,
    { signal }
  );
}

export function getTaskTimeSessions(taskId, params = {}, signal) {
  const query = new URLSearchParams(params).toString();

  return apiRequest(
    `/api/task-time/tasks/${encodeURIComponent(taskId)}/sessions${query ? `?${query}` : ""}`,
    { signal }
  );
}

export function updateTaskTimeEstimate(taskId, estimatedMinutes) {
  return apiRequest(
    `/api/task-time/tasks/${encodeURIComponent(taskId)}/estimate`,
    {
      method: "PATCH",
      body: JSON.stringify({
        estimated_minutes: estimatedMinutes,
      }),
    }
  );
}

export function getProjectTimeSummary(projectId, signal) {
  return apiRequest(
    `/api/task-time/projects/${encodeURIComponent(projectId)}/summary`,
    { signal }
  );
}

// Private Personal To-Do List

export function getPersonalTodos(params = {}, signal) {
  const query = new URLSearchParams(
    Object.entries(params).filter(
      ([, value]) => value !== "" && value != null
    )
  ).toString();

  return apiRequest(
    `/api/personal-todos/${query ? `?${query}` : ""}`,
    { signal, cache: "no-store" }
  );
}

export function createPersonalTodo(data) {
  return apiRequest("/api/personal-todos/", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function updatePersonalTodo(id, data) {
  return apiRequest(`/api/personal-todos/${id}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}

export function deletePersonalTodo(id, version) {
  return apiRequest(
    `/api/personal-todos/${id}?version=${version}`,
    { method: "DELETE" }
  );
}


// Employee Performance Analytics
export function getEmployeePerformance(params = {}, options = {}) {
  const query = new URLSearchParams(params).toString();

  return apiRequest(
    `/api/dashboard/employee-performance${query ? `?${query}` : ""}`,
    { ...options, cache: "no-store" }
  );
}

export function getEmployeePerformanceDetails(
  employeeId,
  params = {},
  options = {}
) {
  const query = new URLSearchParams(params).toString();

  return apiRequest(
    `/api/dashboard/employee-performance/${encodeURIComponent(employeeId)}/details${query ? `?${query}` : ""}`,
    { ...options, cache: "no-store" }
  );
}


export function getEmployeeProfiles(params = {}, options = {}) {
  const query = new URLSearchParams(params).toString();

  return apiRequest(
    `/api/employee-profiles/${query ? `?${query}` : ""}`,
    { ...options, cache: "no-store" }
  );
}

export function getEmployeeProfile(userId, options = {}) {
  return apiRequest(
    `/api/employee-profiles/${encodeURIComponent(userId)}`,
    { ...options, cache: "no-store" }
  );
}

export function getMyEmployeeProfile(options = {}) {
  return apiRequest("/api/employee-profiles/me", {
    ...options,
    cache: "no-store",
  });
}

export function initializeEmployeeProfile(userId) {
  return apiRequest(
    `/api/employee-profiles/${encodeURIComponent(userId)}/initialize`,
    { method: "POST" }
  );
}

export function updateEmployeeProfile(userId, data) {
  return apiRequest(
    `/api/employee-profiles/${encodeURIComponent(userId)}`,
    {
      method: "PATCH",
      body: JSON.stringify(data),
    }
  );
}




// Employee profile photos

export async function getEmployeePhoto(userId, options = {}) {
  const token = getToken();

  if (!token) {
    throw new Error("Please sign in again.");
  }

  const response = await fetch(
    `${API_BASE_URL}/api/employee-profiles/${encodeURIComponent(userId)}/photo`,
    {
      method: "GET",
      signal: options.signal,
      cache: "no-store",
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "image/jpeg",
      },
    }
  );

  if (!response.ok) {
    const data = await response.json().catch(() => ({}));

    throw new Error(
      data.detail || "Unable to load employee photo."
    );
  }

  return response.blob();
}

export function uploadEmployeePhoto(userId, file) {
  const formData = new FormData();
  formData.append("file", file);

  return apiRequest(
    `/api/employee-profiles/${encodeURIComponent(userId)}/photo`,
    {
      method: "PUT",
      body: formData,
    }
  );
}

export function deleteEmployeePhoto(userId) {
  return apiRequest(
    `/api/employee-profiles/${encodeURIComponent(userId)}/photo`,
    {
      method: "DELETE",
    }
  );
}


// Client Management

export function getClients(params = {}, options = {}) {
  const query = new URLSearchParams();

  Object.entries(params).forEach(([key, value]) => {
    if (value !== null && value !== undefined && value !== "") {
      query.set(key, String(value));
    }
  });

  return apiRequest(`/api/clients/?${query}`, {
    ...options,
    cache: "no-store",
  });
}

export function getClient(clientId, options = {}) {
  return apiRequest(`/api/clients/${encodeURIComponent(clientId)}`, {
    ...options,
    cache: "no-store",
  });
}

export function createClient(data) {
  return apiRequest("/api/clients/", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function updateClient(clientId, data) {
  return apiRequest(`/api/clients/${encodeURIComponent(clientId)}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}

export function getClientProjects(clientId, options = {}) {
  return apiRequest(
    `/api/clients/${encodeURIComponent(clientId)}/projects`,
    { ...options, cache: "no-store" }
  );
}

export function linkClientProject(clientId, projectId) {
  return apiRequest(
    `/api/clients/${encodeURIComponent(clientId)}/projects/${encodeURIComponent(projectId)}`,
    { method: "PUT" }
  );
}

export function unlinkClientProject(clientId, projectId) {
  return apiRequest(
    `/api/clients/${encodeURIComponent(clientId)}/projects/${encodeURIComponent(projectId)}`,
    { method: "DELETE" }
  );
}



// Client Project Requirements

export function getClientRequirements(
  clientId,
  { skip = 0, limit = 20, signal } = {}
) {
  return apiRequest(
    `/api/clients/${clientId}/requirements?skip=${skip}&limit=${limit}`,
    { signal }
  );
}

export function createClientRequirement(clientId, data) {
  return apiRequest(
    `/api/clients/${clientId}/requirements`,
    {
      method: "POST",
      body: JSON.stringify(data),
    }
  );
}

export function updateClientRequirement(
  clientId,
  requirementId,
  data
) {
  return apiRequest(
    `/api/clients/${clientId}/requirements/${requirementId}`,
    {
      method: "PATCH",
      body: JSON.stringify(data),
    }
  );
}


// Role-based meeting scheduler

function meetingQuery(params = {}) {
  const query = new URLSearchParams();

  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      query.set(key, String(value));
    }
  });

  const result = query.toString();
  return result ? `?${result}` : "";
}

export function getMeetings(params = {}) {
  return apiRequest(`/api/meetings/${meetingQuery(params)}`);
}

export function getMeeting(meetingId) {
  return apiRequest(`/api/meetings/${meetingId}`);
}

export function getMeetingOptions(params = {}) {
  return apiRequest(`/api/meetings/options${meetingQuery(params)}`);
}

export function createMeeting(payload) {
  return apiRequest("/api/meetings/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateMeeting(meetingId, payload) {
  return apiRequest(`/api/meetings/${meetingId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function changeMeetingStatus(meetingId, payload) {
  return apiRequest(`/api/meetings/${meetingId}/status`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function respondToMeeting(meetingId, payload) {
  return apiRequest(`/api/meetings/${meetingId}/rsvp`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}


// Employee availability calendar

export function getAvailabilityCalendar(params = {}) {
  const query = new URLSearchParams();

  Object.entries(params).forEach(([key, value]) => {
    if (value !== null && value !== undefined && value !== "") {
      query.set(key, String(value));
    }
  });

  const suffix = query.toString();

  return apiRequest(
    `/api/availability/calendar${suffix ? `?${suffix}` : ""}`
  );
}


// Admin Daily Planner API

export function taskoraPlannerCalendar(
  startDate,
  endDate,
  skip = 0,
  limit = 50
) {
  const query = new URLSearchParams({
    start_date: startDate,
    end_date: endDate,
    skip: String(skip),
    limit: String(limit),
  });

  return apiRequest(
    `/api/admin/planner/calendar?${query.toString()}`
  );
}

export function taskoraPlannerCreate(payload) {
  return apiRequest("/api/admin/planner/items", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function taskoraPlannerUpdate(id, payload) {
  return apiRequest(`/api/admin/planner/items/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function taskoraPlannerStatus(id, payload) {
  return apiRequest(`/api/admin/planner/items/${id}/status`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
