import React, { useEffect, useState } from "react";
import {
  analyzeResume,
  getResumeAnalysis,
  getResumeHistory,
} from "../api/client.js";
import FormattedText from "./FormattedText.jsx";
import { UploadIcon } from "./Icons.jsx";

const SAMPLE_ROLE = "Backend Software Engineer";
const SAMPLE_JD = `We are looking for a Backend Software Engineer to design and maintain scalable REST APIs and data services.

Required Skills:
- Strong proficiency in Python and FastAPI (or Django/Flask)
- Relational database design with SQL (PostgreSQL or SQLite)
- Experience writing automated unit and integration tests (pytest)
- Familiarity with Docker, CI/CD, and cloud deployments (AWS or GCP)
- Good understanding of REST API security, authentication, and Git workflows`;

function ScoreRing({ score }) {
  const clamped = Math.max(0, Math.min(100, Number(score) || 0));
  const radius = 34;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference * (1 - clamped / 100);
  const strokeColor = clamped >= 80 ? "#166534" : clamped >= 60 ? "#0f5e59" : "#b45309";
  const label = clamped >= 80 ? "Strong match" : clamped >= 60 ? "Moderate match" : "Needs alignment";

  return (
    <div className="score-ring-wrap">
      <svg width="84" height="84" viewBox="0 0 84 84" aria-label={`Job fit score ${clamped} out of 100`}>
        <circle cx="42" cy="42" r={radius} fill="none" stroke="#e4dfd5" strokeWidth="7" />
        <circle
          cx="42"
          cy="42"
          r={radius}
          fill="none"
          stroke={strokeColor}
          strokeWidth="7"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          transform="rotate(-90 42 42)"
        />
        <text x="42" y="47" textAnchor="middle" className="score-ring-text">
          {clamped}
        </text>
      </svg>
      <div>
        <div style={{ fontWeight: 650, color: strokeColor }}>{label}</div>
        <div className="muted">Overall fit out of 100</div>
      </div>
    </div>
  );
}

export default function ResumeAnalyzer({ studentId, onAnalysisComplete }) {
  const [resumeFile, setResumeFile] = useState(null);
  const [dragging, setDragging] = useState(false);
  const [jobTitle, setJobTitle] = useState("");
  const [jdText, setJdText] = useState("");
  const [analyzing, setAnalyzing] = useState(false);
  const [report, setReport] = useState(null);
  const [history, setHistory] = useState([]);
  const [copiedIdx, setCopiedIdx] = useState(null);
  const [error, setError] = useState("");

  async function refreshHistory() {
    try {
      const items = await getResumeHistory(studentId);
      setHistory(items);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    refreshHistory();
  }, [studentId]);

  async function handleAnalyze(e) {
    e.preventDefault();
    if (!resumeFile || !jdText.trim()) return;
    setError("");
    setAnalyzing(true);
    try {
      const result = await analyzeResume({
        file: resumeFile,
        jobTitle: jobTitle.trim() || "Target Role",
        jdText,
        studentId,
      });
      setReport(result);
      await refreshHistory();
      if (onAnalysisComplete) onAnalysisComplete();
    } catch (err) {
      setError(err.message);
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleLoadHistoryItem(analysisId) {
    setError("");
    try {
      const loaded = await getResumeAnalysis(analysisId);
      setReport(loaded);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCopyRewrite(text, idx) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedIdx(idx);
      setTimeout(() => setCopiedIdx(null), 1500);
    } catch {
      // Clipboard may not be available in non-HTTPS contexts
    }
  }

  function handleFillSample() {
    if (!jobTitle.trim()) setJobTitle(SAMPLE_ROLE);
    setJdText(SAMPLE_JD);
  }

  const breakdownBars = report
    ? [
        { label: "Skills Match", value: report.score_breakdown.skills_match },
        { label: "Experience Fit", value: report.score_breakdown.experience_relevance },
        { label: "ATS Readability", value: report.score_breakdown.ats_readiness },
        { label: "Semantic Similarity", value: Math.round(report.semantic_similarity * 100) },
      ]
    : [];

  return (
    <div className="two-pane wide-form">
      <aside className="panel stack" aria-label="Resume Review Form">
        <div>
          <h2 className="section-title">Check Resume Fit</h2>
          <p className="muted" style={{ margin: "0.15rem 0 0" }}>
            Upload your resume and paste a job description to compare skills and ATS readiness.
          </p>
        </div>

        <form className="stack-sm" onSubmit={handleAnalyze}>
          <div className="field">
            <label htmlFor="resume-file-input">1. Your Resume</label>
            <label
              htmlFor="resume-file-input"
              className={`dropzone ${dragging ? "dragging" : ""} ${resumeFile ? "has-file" : ""}`}
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragging(false);
                const file = e.dataTransfer.files?.[0];
                if (file) setResumeFile(file);
              }}
            >
              <UploadIcon size={18} />
              <span className="dropzone-title">
                {resumeFile ? resumeFile.name : "Choose or drop your resume"}
              </span>
              <span className="dropzone-sub">
                {resumeFile ? "Ready to review" : "PDF, DOCX, or TXT"}
              </span>
              <input
                id="resume-file-input"
                type="file"
                accept=".pdf,.docx,.txt"
                onChange={(e) => setResumeFile(e.target.files?.[0] || null)}
              />
            </label>
          </div>

          <div className="field">
            <label htmlFor="job-title-input">2. Target Role Title</label>
            <input
              id="job-title-input"
              className="input"
              type="text"
              placeholder="e.g. Backend Software Engineer"
              value={jobTitle}
              onChange={(e) => setJobTitle(e.target.value)}
            />
          </div>

          <div className="field">
            <div className="between">
              <label htmlFor="jd-textarea">3. Job Description</label>
              <button type="button" className="btn-link" onClick={handleFillSample}>
                Fill sample JD
              </button>
            </div>
            <textarea
              id="jd-textarea"
              className="textarea"
              placeholder="Paste the role responsibilities and required skills here..."
              value={jdText}
              onChange={(e) => setJdText(e.target.value)}
            />
          </div>

          <button
            className="btn btn-primary"
            type="submit"
            disabled={!resumeFile || !jdText.trim() || analyzing}
          >
            {analyzing ? "Reviewing Resume..." : "Run Resume Review"}
          </button>
        </form>

        {history.length > 0 && (
          <>
            <hr className="divider" />
            <div className="stack-sm">
              <div className="between">
                <h3 className="section-title">Past Reviews</h3>
                <span className="tag">{history.length}</span>
              </div>
              <ul className="flat-list">
                {history.map((item) => (
                  <li key={item.id}>
                    <div className="file-row">
                      <span className="file-name">{item.job_title}</span>
                      <button
                        type="button"
                        className="btn-link"
                        onClick={() => handleLoadHistoryItem(item.id)}
                      >
                        Open
                      </button>
                    </div>
                    <div className="muted">
                      {item.resume_filename} · Score {Math.round(item.fit_score)}/100
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </>
        )}
      </aside>

      <section className="panel stack" aria-label="Resume Review Report">
        {error && (
          <div className="notice error" role="alert">
            {error}
          </div>
        )}

        {!report ? (
          <div className="stack" style={{ paddingBlock: "0.5rem" }}>
            <div>
              <h1 className="page-heading">Resume Review Report</h1>
              <p className="muted" style={{ margin: "0.2rem 0 0" }}>
                Your evaluation will appear here after uploading a resume and job description.
              </p>
            </div>
            <div className="two-col">
              <div className="notice">
                <strong>Honest feedback</strong>
                <div className="muted" style={{ marginTop: "0.2rem" }}>
                  Suggested bullet rewrites keep strictly to your real projects and never invent numbers or tools.
                </div>
              </div>
              <div className="notice">
                <strong>Connected to your profile</strong>
                <div className="muted" style={{ marginTop: "0.2rem" }}>
                  Missing skills are automatically added to your Skill Profile on the Home page.
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="stack">
            <div className="score-header">
              <div>
                <div className="hero-eyebrow">Review Complete</div>
                <h1 className="page-heading">{report.job_title}</h1>
                <div className="muted">{report.resume_filename}</div>
              </div>
              <ScoreRing score={report.job_fit_score} />
            </div>

            <div className="mini-bars">
              {breakdownBars.map((bar) => (
                <div key={bar.label} className="mini-bar-item">
                  <div className="mini-bar-head">
                    <span>{bar.label}</span>
                    <strong>{bar.value}%</strong>
                  </div>
                  <div className="bar-track">
                    <div className="bar-fill" style={{ width: `${bar.value}%` }} />
                  </div>
                </div>
              ))}
            </div>

            <FormattedText text={report.summary} />

            <hr className="divider" />

            <div className="two-col">
              <div className="stack-sm">
                <h2 className="section-title">
                  What Matched ({report.matched_skills.length})
                </h2>
                {report.matched_skills.length === 0 ? (
                  <p className="muted">No direct skill matches identified.</p>
                ) : (
                  <ul className="flat-list">
                    {report.matched_skills.map((item, idx) => (
                      <li key={idx}>
                        <div className="between">
                          <strong style={{ fontSize: "0.9rem" }}>{item.skill}</strong>
                          <span className={`label-dot ${item.importance}`}>{item.importance}</span>
                        </div>
                        <div className="muted">{item.evidence_or_note}</div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="stack-sm">
                <h2 className="section-title">
                  Skills to Build ({report.missing_skills.length})
                </h2>
                {report.missing_skills.length === 0 ? (
                  <p className="muted">No missing skills flagged for this role.</p>
                ) : (
                  <ul className="flat-list">
                    {report.missing_skills.map((item, idx) => (
                      <li key={idx}>
                        <div className="between">
                          <strong style={{ fontSize: "0.9rem" }}>{item.skill}</strong>
                          <span className={`label-dot ${item.importance}`}>{item.importance}</span>
                        </div>
                        <div className="muted">{item.evidence_or_note}</div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>

            <hr className="divider" />

            <div className="two-col">
              <div className="stack-sm">
                <h2 className="section-title">ATS Formatting &amp; Readability Tips</h2>
                {report.ats_warnings.length === 0 ? (
                  <div className="notice">No structural ATS issues detected.</div>
                ) : (
                  <ul className="fmt-list">
                    {report.ats_warnings.map((warn, idx) => (
                      <li key={idx} style={{ fontSize: "0.88rem" }}>
                        {warn}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="stack-sm">
                <h2 className="section-title">Helpful Keywords to Include</h2>
                {report.keyword_recommendations.length === 0 ? (
                  <p className="muted">None suggested.</p>
                ) : (
                  <div className="tag-row">
                    {report.keyword_recommendations.map((kw, idx) => (
                      <span key={idx} className="tag accent">
                        {kw}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <hr className="divider" />

            <div className="stack-sm">
              <div className="between">
                <h2 className="section-title">Clearer Bullet Suggestions</h2>
                <span className="tag ok">True to your actual experience</span>
              </div>
              {report.bullet_rewrites.length === 0 ? (
                <p className="muted">No bullet rewrites needed.</p>
              ) : (
                report.bullet_rewrites.map((rw, idx) => (
                  <div key={idx} className="rewrite-item">
                    <div className="rewrite-old">Original: {rw.original_bullet}</div>
                    <div className="between" style={{ alignItems: "flex-start" }}>
                      <div className="rewrite-new" style={{ flex: 1 }}>
                        {rw.suggested_rewrite}
                      </div>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => handleCopyRewrite(rw.suggested_rewrite, idx)}
                      >
                        {copiedIdx === idx ? "Copied!" : "Copy"}
                      </button>
                    </div>
                    <div className="muted">Why: {rw.reason}</div>
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
