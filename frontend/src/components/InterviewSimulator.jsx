import React, { useEffect, useState } from "react";
import { getInterviewSimulatorStatus } from "../api/client.js";

/**
 * Agent 4 Placeholder: AI Interview Simulator.
 *
 * TODO (Collaborator):
 * - Replace this placeholder UI with role/difficulty setup, live Q&A turn loop, and evaluation summary.
 * - Wire `POST /api/interview/start` and `POST /api/interview/answer` in `src/api/client.js`.
 */
export default function InterviewSimulator({ studentId, onNavigateToResume }) {
  const [status, setStatus] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getInterviewSimulatorStatus()
      .then(setStatus)
      .catch((err) => setError(err.message));
  }, []);

  return (
    <div className="home-wrap stack" style={{ gap: "1.25rem" }}>
      <section className="panel stack">
        <div className="between">
          <div>
            <div className="hero-eyebrow">Coming Soon</div>
            <h1 className="page-heading">AI Interview Simulator</h1>
          </div>
          <span className={status?.implemented ? "badge-live" : "badge-soon"}>
            {status?.implemented ? "Ready" : "In Development"}
          </span>
        </div>

        <p className="muted" style={{ margin: 0 }}>
          Practice realistic mock interviews tailored to your resume and target job role, with instant feedback on clarity, technical depth, and accuracy.
        </p>

        {error && <div className="notice error">{error}</div>}

        <hr className="divider" />

        <div className="two-col">
          <div className="stack-sm">
            <h2 className="section-title">What you&apos;ll get here</h2>
            <ul className="fmt-list">
              <li>Questions tailored directly to your resume projects and target role</li>
              <li>Adaptive follow-ups based on how you answer each question</li>
              <li>End-of-session scorecard and specific improvement tips</li>
            </ul>
          </div>

          <div className="stack-sm">
            <h2 className="section-title">Start with a Resume Review</h2>
            <p className="muted" style={{ margin: 0 }}>
              Reviewing your resume against a job description helps identify the exact skills and topics to practice.
            </p>
            {onNavigateToResume && (
              <div style={{ marginTop: "0.35rem" }}>
                <button type="button" className="btn" onClick={onNavigateToResume}>
                  Go to Resume Review →
                </button>
              </div>
            )}
          </div>
        </div>

        <details className="citations-drawer">
          <summary>Developer integration details (for contributors)</summary>
          <div className="citation-list" style={{ marginTop: "0.6rem" }}>
            <div className="citation-item">
              <strong>Student ID:</strong> <code>{studentId}</code>
            </div>
            <div className="citation-item">
              <strong>Backend files:</strong> <code>backend/app/agents/interview_simulator.py</code> and <code>backend/app/routers/interview.py</code> (<code>/api/interview/*</code>)
            </div>
            <div className="citation-item">
              <strong>Frontend file:</strong> <code>frontend/src/components/InterviewSimulator.jsx</code>
            </div>
          </div>
        </details>
      </section>
    </div>
  );
}
