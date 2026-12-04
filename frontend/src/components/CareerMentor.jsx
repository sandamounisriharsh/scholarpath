import React, { useEffect, useState } from "react";
import { getCareerMentorStatus } from "../api/client.js";

/**
 * Agent 3 Placeholder: AI Career Mentor & Placement Assistant.
 *
 * TODO (Collaborator):
 * - Replace this placeholder UI with role/interest inputs and a roadmap view.
 * - Call `POST /api/career/roadmap` (add helper in `src/api/client.js`).
 */
export default function CareerMentor({ studentId, onNavigateToProfile }) {
  const [status, setStatus] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getCareerMentorStatus()
      .then(setStatus)
      .catch((err) => setError(err.message));
  }, []);

  return (
    <div className="home-wrap stack" style={{ gap: "1.25rem" }}>
      <section className="panel stack">
        <div className="between">
          <div>
            <div className="hero-eyebrow">Coming Soon</div>
            <h1 className="page-heading">Career Mentor &amp; Placement Assistant</h1>
          </div>
          <span className={status?.implemented ? "badge-live" : "badge-soon"}>
            {status?.implemented ? "Ready" : "In Development"}
          </span>
        </div>

        <p className="muted" style={{ margin: 0 }}>
          Soon you&apos;ll be able to turn your Skill Profile and interests into a personalized career roadmap with recommended roles, learning priorities, and practical project ideas.
        </p>

        {error && <div className="notice error">{error}</div>}

        <hr className="divider" />

        <div className="two-col">
          <div className="stack-sm">
            <h2 className="section-title">What you&apos;ll get here</h2>
            <ul className="fmt-list">
              <li>Role suggestions matched to your current skills and projects</li>
              <li>Step-by-step preparation roadmaps for your target roles</li>
              <li>Hands-on project ideas to fill missing resume experience</li>
            </ul>
          </div>

          <div className="stack-sm">
            <h2 className="section-title">Prepare your profile meanwhile</h2>
            <p className="muted" style={{ margin: 0 }}>
              Upload your study notes and run a Resume Review first—your verified skills and gaps will be waiting here automatically.
            </p>
            {onNavigateToProfile && (
              <div style={{ marginTop: "0.35rem" }}>
                <button type="button" className="btn" onClick={onNavigateToProfile}>
                  View Your Skill Profile →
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
              <strong>Backend files:</strong> <code>backend/app/agents/career_mentor.py</code> and <code>backend/app/routers/career.py</code> (<code>/api/career/*</code>)
            </div>
            <div className="citation-item">
              <strong>Frontend file:</strong> <code>frontend/src/components/CareerMentor.jsx</code>
            </div>
          </div>
        </details>
      </section>
    </div>
  );
}
