import React, { useEffect, useState } from "react";
import {
  getSkillProfile,
  updateSkillGapStatus,
  updateSkillProfile,
} from "../api/client.js";

export default function SkillProfile({
  studentId,
  refreshTrigger,
  onNavigateToAcademic,
  onNavigateToResume,
}) {
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [editingName, setEditingName] = useState("");
  const [savingName, setSavingName] = useState(false);
  const [error, setError] = useState("");

  async function loadProfile() {
    setLoading(true);
    setError("");
    try {
      const data = await getSkillProfile(studentId);
      setProfile(data);
      setEditingName(data.name);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadProfile();
  }, [studentId, refreshTrigger]);

  async function handleSaveName(e) {
    e.preventDefault();
    if (!editingName.trim()) return;
    setSavingName(true);
    setError("");
    try {
      const updated = await updateSkillProfile({ name: editingName.trim() }, studentId);
      setProfile(updated);
      setEditing(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingName(false);
    }
  }

  async function handleStatusChange(gapId, nextStatus) {
    setError("");
    try {
      await updateSkillGapStatus(gapId, nextStatus);
      await loadProfile();
    } catch (err) {
      setError(err.message);
    }
  }

  if (loading && !profile) {
    return (
      <div className="panel">
        <p className="muted" style={{ margin: 0 }}>Loading your skill profile...</p>
      </div>
    );
  }

  if (!profile) {
    return <div className="notice error">{error || "Unable to load profile."}</div>;
  }

  const openCount = profile.skill_gaps.filter((g) => g.status === "open").length;
  const inProgressCount = profile.skill_gaps.filter((g) => g.status === "in_progress").length;
  const resolvedCount = profile.skill_gaps.filter((g) => g.status === "resolved").length;

  return (
    <div className="stack" style={{ gap: "1.15rem" }}>
      {error && (
        <div className="notice error" role="alert">
          {error}
        </div>
      )}

      <section className="panel stack">
        <div className="between">
          <div>
            {editing ? (
              <form className="row" onSubmit={handleSaveName}>
                <input
                  aria-label="Student display name"
                  className="input"
                  style={{ width: "220px" }}
                  value={editingName}
                  onChange={(e) => setEditingName(e.target.value)}
                />
                <button className="btn btn-primary btn-sm" type="submit" disabled={savingName}>
                  {savingName ? "Saving..." : "Save"}
                </button>
                <button
                  type="button"
                  className="btn-link"
                  onClick={() => {
                    setEditingName(profile.name);
                    setEditing(false);
                  }}
                >
                  Cancel
                </button>
              </form>
            ) : (
              <div className="row">
                <h3 className="section-title" style={{ fontSize: "1.12rem" }}>
                  {profile.name}
                </h3>
                <button type="button" className="btn-link" onClick={() => setEditing(true)}>
                  Edit name
                </button>
              </div>
            )}
          </div>
          <span className="muted">
            {profile.academic_documents.length} study file(s) indexed
          </span>
        </div>

        <div className="stat-strip">
          <div className="stat-tile teal">
            <div className="muted">Verified Skills</div>
            <div className="stat-num">{profile.known_skills.length}</div>
          </div>
          <div className="stat-tile amber">
            <div className="muted">To Learn (Open)</div>
            <div className="stat-num">{openCount}</div>
          </div>
          <div className="stat-tile">
            <div className="muted">In Progress</div>
            <div className="stat-num">{inProgressCount}</div>
          </div>
          <div className="stat-tile green">
            <div className="muted">Completed</div>
            <div className="stat-num">{resolvedCount}</div>
          </div>
        </div>

        <div className="two-col">
          <div className="stack-sm">
            <h4 className="section-title">Target Roles</h4>
            {profile.target_roles.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>
                Your target roles appear automatically after your first Resume Review.
              </p>
            ) : (
              <div className="tag-row">
                {profile.target_roles.map((role, idx) => (
                  <span key={idx} className="tag accent">
                    {role}
                  </span>
                ))}
              </div>
            )}
          </div>

          <div className="stack-sm">
            <h4 className="section-title">Verified Skills</h4>
            {profile.known_skills.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>
                Skills matched in your resume appear here automatically.
              </p>
            ) : (
              <div className="tag-row">
                {profile.known_skills.map((skill, idx) => (
                  <span key={idx} className="tag ok">
                    {skill}
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      </section>

      <div className="two-col">
        <section className="panel stack-sm" aria-label="Skills to Build">
          <div className="between">
            <h3 className="section-title">Skills to Build</h3>
            <span className="muted">{profile.skill_gaps.length} total</span>
          </div>

          {profile.skill_gaps.length === 0 ? (
            <div className="stack-sm">
              <p className="muted" style={{ margin: 0 }}>
                No skill gaps recorded yet. Compare your resume against a job description to see what skills to focus on.
              </p>
              {onNavigateToResume && (
                <div>
                  <button type="button" className="btn btn-sm" onClick={onNavigateToResume}>
                    Run a Resume Review →
                  </button>
                </div>
              )}
            </div>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Skill</th>
                  <th>Importance</th>
                  <th>Progress</th>
                </tr>
              </thead>
              <tbody>
                {profile.skill_gaps.map((gap) => (
                  <tr key={gap.id}>
                    <td>{gap.skill_name}</td>
                    <td>
                      <span className={`label-dot ${gap.priority}`}>{gap.priority}</span>
                    </td>
                    <td>
                      <select
                        aria-label={`Progress for ${gap.skill_name}`}
                        className="select"
                        style={{ width: "auto", padding: "0.28rem 0.5rem", fontSize: "0.85rem" }}
                        value={gap.status}
                        onChange={(e) => handleStatusChange(gap.id, e.target.value)}
                      >
                        <option value="open">To learn</option>
                        <option value="in_progress">Studying</option>
                        <option value="resolved">Done</option>
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <section className="panel stack-sm" aria-label="Study Suggestions">
          <div className="between">
            <h3 className="section-title">What to Study Next</h3>
            {onNavigateToAcademic && (
              <button type="button" className="btn-link" onClick={onNavigateToAcademic}>
                Open Study Assistant →
              </button>
            )}
          </div>

          {profile.recommendations.length === 0 ? (
            <div className="stack-sm">
              <p className="muted" style={{ margin: 0 }}>
                Once you have open skill gaps, SkillBridge automatically checks if your uploaded study notes already cover them.
              </p>
              {onNavigateToAcademic && (
                <div>
                  <button type="button" className="btn btn-sm" onClick={onNavigateToAcademic}>
                    Upload Study Notes →
                  </button>
                </div>
              )}
            </div>
          ) : (
            <ul className="flat-list">
              {profile.recommendations.map((rec, idx) => (
                <li key={idx}>
                  <div className="between">
                    <strong style={{ fontSize: "0.92rem" }}>{rec.skill_name}</strong>
                    <span className={rec.matched_documents.length > 0 ? "badge-live" : "badge-soon"}>
                      {rec.matched_documents.length > 0
                        ? `Found in ${rec.matched_documents.length} note(s)`
                        : "Needs study notes"}
                    </span>
                  </div>
                  <p style={{ margin: "0.3rem 0 0", fontSize: "0.87rem" }}>{rec.recommendation}</p>
                  {rec.matched_excerpts.length > 0 && (
                    <div className="citation-list">
                      {rec.matched_excerpts.map((ex, eIdx) => (
                        <div key={eIdx} className="citation-item muted">
                          {ex}
                        </div>
                      ))}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
