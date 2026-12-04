# SkillBridge AI — Backend API & Frontend Integration Guide

FastAPI backend for **SkillBridge AI** (2-Agent MVP: Academic RAG Assistant + Resume & Job-Fit Analyzer + Shared Student Skill Profile).

---

## 1. Included Modules

- **Academic AI Assistant (`app/agents/academic_rag.py`)** — Parses `.pdf`, `.docx`, `.txt`, and `.md` study materials, chunks with page/section metadata, generates embeddings, indexes vectors locally (FAISS `IndexFlatIP`, with NumPy fallback if native FAISS DLLs are restricted), and answers questions strictly from retrieved passages with citations.
- **Resume & Job-Fit Analyzer (`app/agents/resume_analyzer.py`)** — Runs deterministic ATS structural checks, computes resume-vs-JD embedding similarity, returns structured JSON fit scores, matched/missing skills, ATS warnings, and non-hallucinated bullet rewrites.
- **Shared Student Skill Profile (`app/services/skill_profile.py`)** — Persists student target roles, verified skills, and skill gaps in SQLite, and links open gaps to matching indexed study materials.
- **Dual LLM Support (`app/services/gemini_client.py`)** — Supports both Google Gemini API (`google-genai`) and OmniRoute OpenAI-compatible gateways.

---

## 2. Setup & Run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` and choose **one** provider (OmniRoute is completely optional):
- **Google Gemini API (No OmniRoute needed — Recommended):**
  ```env
  LLM_PROVIDER=gemini
  GEMINI_API_KEY=<your-key-from-aistudio.google.com>
  ```
- **Offline Demo Mode (No API key or OmniRoute needed):**
  ```env
  LLM_PROVIDER=demo
  ```
- **OmniRoute Gateway (Optional, only if running OmniRoute locally):**
  ```env
  LLM_PROVIDER=omniroute
  OMNIROUTE_API_KEY=<your-key>
  OMNIROUTE_BASE_URL=http://localhost:20128/v1
  OMNIROUTE_MODEL=auto/best-fast
  OMNIROUTE_EMBEDDING_MODEL=gemini/gemini-embedding-2
  ```

Start the API server (using `run.py` inside `.venv` avoids global Python package conflicts and `uvicorn.exe` blocks):

```powershell
.\.venv\Scripts\python.exe run.py
```

Running tests:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -v
```

---

## 3. Frontend Connection, CORS & Error Format

- **Default Local Base URL:** `http://127.0.0.1:8000`
- **Interactive Swagger Docs:** `http://127.0.0.1:8000/docs`
- **OpenAPI JSON Spec:** `http://127.0.0.1:8000/openapi.json`
- **CORS:** Configured via `CORS_ORIGINS` in `.env` (default: `http://localhost:5173,http://127.0.0.1:5173`). Add your frontend origin there if running on another port or domain.
- **Vite Proxy Example (`vite.config.js`):**
  ```js
  export default defineConfig({
    server: {
      proxy: {
        "/api": { target: "http://127.0.0.1:8000", changeOrigin: true },
        "/health": { target: "http://127.0.0.1:8000", changeOrigin: true },
      },
    },
  });
  ```

### Standard Error Format
All error responses (`400`, `404`, `503`) return JSON with a `detail` string:
```json
{
  "detail": "Unsupported file type '.png'. Allowed: .docx, .md, .pdf, .txt"
}
```
- `400 Bad Request` — Invalid file extension, empty file, empty JD, or unextractable PDF text.
- `404 Not Found` — Document ID, analysis ID, or skill gap ID does not exist.
- `422 Unprocessable Entity` — Pydantic validation error (missing required field or invalid enum/range).
- `503 Service Unavailable` — LLM/Embedding API key not configured or upstream provider/gateway error.

### Default Student ID
All endpoints default `student_id` to `"default-student"` if omitted. To support multiple users, pass a consistent `student_id` string across upload, ask, analyze, and profile calls.

---

## 4. Authentication & Health Endpoints

### `POST /api/auth/register`
Creates a user account and dedicated `student_id` workspace.
- **Request Body (`application/json`):** `{"name": "Alex Student", "email": "alex@university.edu", "password": "min-6-chars"}`
- **Response (`201 Created`):** `{"access_token": "...", "token_type": "bearer", "user": {"id": "...", "email": "...", "name": "...", "student_id": "student-...", "created_at": "..."}}`

### `POST /api/auth/login`
Authenticates an existing account.
- **Request Body (`application/json`):** `{"email": "alex@university.edu", "password": "..."}`
- **Response (`200 OK`):** Same `AuthResponse` payload as `/api/auth/register`.

### `GET /api/auth/me`
Validates a `Bearer` token passed in the `Authorization` header and returns `UserOut`.

### `GET /health`
Returns backend status, active LLM provider (`gemini` or `omniroute`), configured models, and vector index stats.

**Response (`200 OK`):**
```json
{
  "status": "ok",
  "provider": "omniroute",
  "api_configured": true,
  "gemini_configured": true,
  "model": "auto/best-fast",
  "embedding_model": "gemini/gemini-embedding-2",
  "faiss_index": {
    "indexed_vectors": 12,
    "dimension": 768,
    "backend": "faiss"
  }
}
```

---

## 5. Agent 1 — Academic AI Assistant (`/api/academic/*`)

### `POST /api/academic/upload`
Uploads a study document, extracts text with page/section metadata, chunks it, generates embeddings, and indexes vectors.

- **Content-Type:** `multipart/form-data`
- **Form Fields:**
  - `file` *(required, file)* — Allowed extensions: `.pdf`, `.docx`, `.txt`, `.md`
  - `student_id` *(optional, string, default `"default-student"`)*

```js
const form = new FormData();
form.append("file", file);
form.append("student_id", "default-student");

const res = await fetch("/api/academic/upload", { method: "POST", body: form });
const data = await res.json();
```

**Response (`200 OK`):**
```json
{
  "document": {
    "id": "7c9d17a7-e517-4bfc-b256-c1265b83b528",
    "student_id": "default-student",
    "filename": "os_notes.pdf",
    "file_type": "pdf",
    "chunk_count": 14,
    "created_at": "2026-12-04T08:30:28.752425+00:00"
  },
  "message": "Indexed 14 searchable chunks from 'os_notes.pdf'."
}
```

### `GET /api/academic/documents`
Lists all uploaded study documents for a student (newest first).

- **Query Parameters:** `student_id` *(optional, string, default `"default-student"`)*

**Response (`200 OK`):** Array of `document` objects.

### `DELETE /api/academic/documents/{doc_id}`
Deletes a study document, removes its chunks from SQLite, and rebuilds the student's vector index.

- **Path Parameters:** `doc_id` *(required, string)*

**Response (`200 OK`):**
```json
{
  "deleted": true,
  "doc_id": "7c9d17a7-e517-4bfc-b256-c1265b83b528"
}
```

### `POST /api/academic/ask`
Retrieves top-$k$ matching chunks and returns a strictly grounded answer (formatted in Markdown with inline `[filename, page_or_section]` citations) plus source metadata.

- **Content-Type:** `application/json`
- **Request Body:**
  - `question` *(required, string, min length 1)*
  - `student_id` *(optional, string, default `"default-student"`)*
  - `top_k` *(optional, integer, `1..15`, default `5`)*
  - `previous_interaction_id` *(optional, string | null)* — Pass `interaction_id` from the previous turn for multi-turn follow-ups.

```js
const res = await fetch("/api/academic/ask", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    question: "How does virtual memory work?",
    student_id: "default-student",
    top_k: 5,
    previous_interaction_id: null,
  }),
});
const data = await res.json();
```

**Response (`200 OK`):**
```json
{
  "answer": "### Direct Answer\nVirtual memory separates logical addresses from physical frames using page tables [os_notes.pdf, p. 4].\n\n### Key Details\n- **Paging:** Maps fixed-size pages to physical frames [os_notes.pdf, p. 4].",
  "citations": [
    {
      "doc_id": "7c9d17a7-e517-4bfc-b256-c1265b83b528",
      "filename": "os_notes.pdf",
      "chunk_index": 3,
      "page_or_section": "p. 4",
      "score": 0.8421,
      "excerpt": "Virtual memory maps logical addresses to physical frames using page tables..."
    }
  ],
  "interaction_id": "omni-a1b2c3d4e5f6",
  "covered_in_materials": true
}
```
> **Note:** When no documents are uploaded or the answer is outside uploaded materials, `covered_in_materials` is `false`.

---

## 6. Agent 2 — Resume & Job-Fit Analyzer (`/api/resume/*`)

### `POST /api/resume/analyze`
Parses an uploaded resume, runs deterministic ATS structural checks, computes resume-vs-JD embedding similarity, generates a structured job-fit report (preserving only actual resume experience in bullet rewrites), saves history, and automatically updates the Shared Student Skill Profile.

- **Content-Type:** `multipart/form-data`
- **Form Fields:**
  - `file` *(required, file)* — Allowed extensions: `.pdf`, `.docx`, `.txt`
  - `job_title` *(optional, string, default `"Target Role"`)*
  - `jd_text` *(required, string)* — Target job description text
  - `student_id` *(optional, string, default `"default-student"`)*

```js
const form = new FormData();
form.append("file", resumeFile);
form.append("job_title", "Backend Engineer");
form.append("jd_text", jobDescriptionText);
form.append("student_id", "default-student");

const res = await fetch("/api/resume/analyze", { method: "POST", body: form });
const report = await res.json();
```

**Response (`200 OK`):**
```json
{
  "id": "9f12c4e1-8b70-4c9a-9a3d-112233445566",
  "student_id": "default-student",
  "resume_filename": "alex_resume.docx",
  "job_title": "Backend Engineer",
  "semantic_similarity": 0.7842,
  "job_fit_score": 78,
  "score_breakdown": {
    "skills_match": 76,
    "experience_relevance": 82,
    "ats_readiness": 75
  },
  "matched_skills": [
    {
      "skill": "Python",
      "importance": "high",
      "evidence_or_note": "Built FastAPI microservices in Python."
    }
  ],
  "missing_skills": [
    {
      "skill": "Kubernetes",
      "importance": "high",
      "evidence_or_note": "Required for container orchestration in the JD."
    }
  ],
  "keyword_recommendations": ["Kubernetes", "CI/CD", "FastAPI"],
  "ats_warnings": [
    "No phone number detected in extracted resume text."
  ],
  "bullet_rewrites": [
    {
      "original_bullet": "Worked on backend APIs with Python.",
      "suggested_rewrite": "Developed backend REST APIs using Python for service endpoints.",
      "reason": "Replaces passive phrasing with a clear action verb without inventing metrics."
    }
  ],
  "summary": "Strong Python and SQL foundation. The main gap is container orchestration with Kubernetes. Adding Kubernetes study notes or hands-on deployment practice will improve alignment.",
  "created_at": "2026-12-04T09:10:00+00:00"
}
```

### `GET /api/resume/history`
Lists past resume analyses for a student (newest first).

- **Query Parameters:** `student_id` *(optional, string, default `"default-student"`)*

**Response (`200 OK`):**
```json
[
  {
    "id": "9f12c4e1-8b70-4c9a-9a3d-112233445566",
    "resume_filename": "alex_resume.docx",
    "job_title": "Backend Engineer",
    "fit_score": 78.0,
    "created_at": "2026-12-04T09:10:00+00:00"
  }
]
```

### `GET /api/resume/{analysis_id}`
Retrieves the full saved report for a past analysis (same schema as `POST /api/resume/analyze`).

- **Path Parameters:** `analysis_id` *(required, string)*

---

## 7. Shared Student Skill Profile (`/api/profile/*`)

### `GET /api/profile`
Returns the student's target roles, verified skills, skill gaps (sorted by status and priority), indexed academic documents, and cross-agent study recommendations linking open/in-progress skill gaps to indexed academic chunks.

- **Query Parameters:** `student_id` *(optional, string, default `"default-student"`)*

**Response (`200 OK`):**
```json
{
  "student_id": "default-student",
  "name": "Alex Student",
  "target_roles": ["Backend Engineer"],
  "known_skills": ["Python", "SQL"],
  "skill_gaps": [
    {
      "id": "gap-uuid-1",
      "student_id": "default-student",
      "skill_name": "Kubernetes",
      "priority": "high",
      "source_analysis_id": "9f12c4e1-8b70-4c9a-9a3d-112233445566",
      "status": "open",
      "created_at": "2026-12-04T09:10:00+00:00"
    }
  ],
  "academic_documents": [
    {
      "id": "7c9d17a7-e517-4bfc-b256-c1265b83b528",
      "student_id": "default-student",
      "filename": "k8s_notes.md",
      "file_type": "md",
      "chunk_count": 3,
      "created_at": "2026-12-04T08:30:28.752425+00:00"
    }
  ],
  "recommendations": [
    {
      "skill_name": "Kubernetes",
      "priority": "high",
      "status": "open",
      "matched_documents": ["k8s_notes.md (Container Orchestration)"],
      "matched_excerpts": [
        "[k8s_notes.md (Container Orchestration)] Kubernetes manages containerized workloads..."
      ],
      "recommendation": "Study materials covering 'Kubernetes' are already indexed in k8s_notes.md (Container Orchestration). Ask the Academic Assistant targeted questions on these passages to close this high-priority gap."
    }
  ],
  "updated_at": "2026-12-04T09:10:00+00:00"
}
```

### `PUT /api/profile`
Updates the student's display name, target roles, or known skills (only fields provided are updated).

- **Query Parameters:** `student_id` *(optional, string, default `"default-student"`)*
- **Request Body (`application/json`):**
  ```json
  {
    "name": "Priya Verma",
    "target_roles": ["Backend Engineer", "Platform Engineer"],
    "known_skills": ["Python", "SQL", "FastAPI"]
  }
  ```
- **Response (`200 OK`):** Full `SkillProfileOut` object (same schema as `GET /api/profile`).

### `PATCH /api/profile/gaps/{gap_id}`
Updates a skill gap's learning status.

- **Path Parameters:** `gap_id` *(required, string)*
- **Request Body (`application/json`):**
  ```json
  {
    "status": "in_progress"
  }
  ```
  Allowed `status` values: `"open"`, `"in_progress"`, `"resolved"`.

**Response (`200 OK`):**
```json
{
  "id": "gap-uuid-1",
  "student_id": "default-student",
  "skill_name": "Kubernetes",
  "priority": "high",
  "source_analysis_id": "9f12c4e1-8b70-4c9a-9a3d-112233445566",
  "status": "in_progress",
  "created_at": "2026-12-04T09:10:00+00:00"
}
```

---

## 8. Recommended Frontend Integration Flow

1. Call `GET /health` on app load to confirm the backend is online and whether an LLM key is configured (`api_configured === true`).
2. When `POST /api/academic/upload` or `DELETE /api/academic/documents/{doc_id}` succeeds, refresh `GET /api/academic/documents` and `GET /api/profile` (cross-agent recommendations update automatically).
3. In the Academic Q&A chat UI, store `interaction_id` from `POST /api/academic/ask` and send it as `previous_interaction_id` on follow-up turns; clear it when the user starts a new thread.
4. When `POST /api/resume/analyze` succeeds, refresh `GET /api/resume/history` and `GET /api/profile` so newly discovered skill gaps and matched skills appear immediately.

---

## 9. Collaborator Extension Slots (Agents 3 & 4)

The codebase already wires placeholder agents, FastAPI routers, dependency injection (`app/dependencies.py`), and frontend tabs for the remaining two SkillBridge AI modules:

### Agent 3 — AI Career Mentor & Placement Assistant
- **Agent Logic:** `app/agents/career_mentor.py` (`CareerMentorAgent`)
- **Router:** `app/routers/career.py` (`/api/career/*`)
- **Starter Endpoints:**
  - `GET /api/career/status` — returns scaffold status (`200 OK`)
  - `POST /api/career/roadmap` — placeholder returning `501` until implemented
- **Frontend Slot:** `frontend/src/components/CareerMentor.jsx`

### Agent 4 — AI Interview Simulator
- **Agent Logic:** `app/agents/interview_simulator.py` (`InterviewSimulatorAgent`)
- **Router:** `app/routers/interview.py` (`/api/interview/*`)
- **Starter Endpoints:**
  - `GET /api/interview/status` — returns scaffold status (`200 OK`)
  - `POST /api/interview/start` & `POST /api/interview/answer` — placeholders returning `501` until implemented
- **Frontend Slot:** `frontend/src/components/InterviewSimulator.jsx`

Both agents receive `db` (`Database`), `gemini` (active `GeminiClientWrapper` or `OmniRouteClientWrapper` with `generate_text`, `generate_structured`, `embed_text`), and `skill_profile` (`SkillProfileService`) automatically via `AppContainer`.
