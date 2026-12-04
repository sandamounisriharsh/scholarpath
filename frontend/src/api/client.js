const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, options);
  const contentType = response.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");
  const payload = isJson ? await response.json() : await response.text();

  if (!response.ok) {
    const message =
      (isJson && payload && (payload.detail || payload.message)) ||
      (typeof payload === "string" && payload) ||
      `Request failed (${response.status})`;
    throw new Error(message);
  }
  return payload;
}

export function getHealth() {
  return request("/health");
}

// Auth API
export function registerUser({ name, email, password }) {
  return request("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, email, password }),
  });
}

export function loginUser({ email, password }) {
  return request("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
}

export function getCurrentUser(token) {
  return request("/api/auth/me", {
    headers: { Authorization: `Bearer ${token}` },
  });
}

// Academic Assistant API
export function listAcademicDocuments(studentId = "default-student") {
  return request(`/api/academic/documents?student_id=${encodeURIComponent(studentId)}`);
}

export function uploadAcademicDocument(file, studentId = "default-student") {
  const form = new FormData();
  form.append("file", file);
  form.append("student_id", studentId);
  return request("/api/academic/upload", {
    method: "POST",
    body: form,
  });
}

export function deleteAcademicDocument(docId) {
  return request(`/api/academic/documents/${encodeURIComponent(docId)}`, {
    method: "DELETE",
  });
}

export function askAcademicAssistant({
  question,
  studentId = "default-student",
  topK = 5,
  previousInteractionId = null,
}) {
  return request("/api/academic/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      student_id: studentId,
      top_k: topK,
      previous_interaction_id: previousInteractionId,
    }),
  });
}

// Resume & Job-Fit Analyzer API
export function analyzeResume({
  file,
  jobTitle,
  jdText,
  studentId = "default-student",
}) {
  const form = new FormData();
  form.append("file", file);
  form.append("job_title", jobTitle);
  form.append("jd_text", jdText);
  form.append("student_id", studentId);
  return request("/api/resume/analyze", {
    method: "POST",
    body: form,
  });
}

export function getResumeHistory(studentId = "default-student") {
  return request(`/api/resume/history?student_id=${encodeURIComponent(studentId)}`);
}

export function getResumeAnalysis(analysisId) {
  return request(`/api/resume/${encodeURIComponent(analysisId)}`);
}

// Shared Skill Profile API
export function getSkillProfile(studentId = "default-student") {
  return request(`/api/profile?student_id=${encodeURIComponent(studentId)}`);
}

export function updateSkillProfile(payload, studentId = "default-student") {
  return request(`/api/profile?student_id=${encodeURIComponent(studentId)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function updateSkillGapStatus(gapId, status) {
  return request(`/api/profile/gaps/${encodeURIComponent(gapId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  });
}

// Agent 3 (Career Mentor) & Agent 4 (Interview Simulator) Scaffolds
export function getCareerMentorStatus() {
  return request("/api/career/status");
}

export function getInterviewSimulatorStatus() {
  return request("/api/interview/status");
}
