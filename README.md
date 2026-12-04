# SkillBridge AI — 2-Agent MVP

A unified academic and career readiness prototype implementing the first two modules of **SkillBridge AI**:

1. **Academic AI Assistant (RAG)** — Upload study materials (`.pdf`, `.docx`, `.txt`, `.md`), chunk with page/section metadata, embed via Google Gemini `gemini-embedding-2`, index locally with FAISS (`IndexFlatIP`), and answer student questions strictly from retrieved passages with inline citations.
2. **AI Resume & Job-Fit Analyzer** — Upload a resume (`.pdf`, `.docx`, `.txt`) + target job description, run deterministic ATS structural checks + semantic embedding similarity + `gemini-3.8-flash` structured JSON analysis (`job_fit_score`, `matched_skills`, `missing_skills`, `ats_warnings`, and non-hallucinated `bullet_rewrites`).
3. **Shared Student Skill Profile** — Persists student target roles, verified skills, open/in-progress/resolved skill gaps, and cross-agent study recommendations linking job-fit gaps back to indexed study materials.

---

## Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── dependencies.py
│   │   ├── db/
│   │   │   ├── database.py
│   │   │   └── models.py
│   │   ├── services/
│   │   │   ├── document_parser.py
│   │   │   ├── gemini_client.py
│   │   │   └── skill_profile.py
│   │   ├── agents/
│   │   │   ├── academic_rag.py
│   │   │   └── resume_analyzer.py
│   │   └── routers/
│   │       ├── academic.py
│   │       ├── resume.py
│   │       └── profile.py
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx
        ├── api/client.js
        └── components/
            ├── AcademicAssistant.jsx
            ├── ResumeAnalyzer.jsx
            └── SkillProfile.jsx
```

---

## Quick Start (Recommended — One Command)

On **Windows** (creates `backend\.venv`, installs dependencies, creates `backend\.env`, and launches both servers):

```powershell
.\start.bat
```
*(Or in PowerShell: `.\start.ps1`. On **macOS/Linux**: `chmod +x start.sh && ./start.sh`.)*

Then edit `backend/.env` with **one** of these options (OmniRoute is **not** required):
- **Option A — Direct Gemini API (Recommended):** Set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY=<key from https://aistudio.google.com/api-keys>`
- **Option B — Offline Demo Mode (No key or OmniRoute needed):** Set `LLM_PROVIDER=demo`
- **Option C — OmniRoute Gateway (Optional):** Set `LLM_PROVIDER=omniroute` and `OMNIROUTE_API_KEY=<key>`

Then open `http://localhost:5173`.

---

### Manual Setup

#### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
# Edit .env and set either GEMINI_API_KEY=... OR OMNIROUTE_API_KEY=...
.\.venv\Scripts\python.exe run.py
```

API docs will be available at `http://127.0.0.1:8000/docs`.

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` and `/health` to `http://127.0.0.1:8000`.

### 3. Running Automated Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests -v
```
