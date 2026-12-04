import React from "react";
import { BookIcon, CompassIcon, FileCheckIcon, MicIcon } from "./Icons.jsx";
import SkillProfile from "./SkillProfile.jsx";

export default function HomePage({
  user,
  isDemo,
  studentId,
  profileRefreshCount,
  onNavigate,
  onEnterDemo,
}) {
  const signedIn = Boolean(user || isDemo);
  const greetingName = user ? user.name.split(" ")[0] : "there";

  return (
    <div className="home-wrap stack" style={{ gap: "1.75rem" }}>
      <section className="hero-panel">
        <div className="hero-eyebrow">
          {signedIn ? `Welcome back, ${greetingName}` : "Academic & Career Workspace"}
        </div>
        <h1 className="hero-title">
          Connect your study notes with real job requirements.
        </h1>
        <p className="hero-subtitle">
          Upload study materials for cited answers, compare your resume honestly against any job description, and track what to learn next in one place.
        </p>

        <div className="row" style={{ marginTop: "1.25rem", gap: "0.75rem" }}>
          {signedIn ? (
            <>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => onNavigate("academic")}
              >
                Ask Study Assistant
              </button>
              <button
                type="button"
                className="btn"
                onClick={() => onNavigate("resume")}
              >
                Check a Resume
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => onNavigate("login")}
              >
                Sign in or Create Account
              </button>
              <button
                type="button"
                className="btn"
                onClick={onEnterDemo}
              >
                Try Demo Workspace
              </button>
            </>
          )}
        </div>
      </section>

      {signedIn ? (
        <section id="skill-profile-section" className="stack-sm" aria-label="Your Skill Profile">
          <div className="between">
            <div>
              <h2 className="page-heading">Your Skill Profile</h2>
              <p className="muted" style={{ margin: "0.15rem 0 0" }}>
                Automatically updates whenever you upload notes or run a resume review.
              </p>
            </div>
          </div>
          <SkillProfile
            studentId={studentId}
            refreshTrigger={profileRefreshCount}
            onNavigateToAcademic={() => onNavigate("academic")}
            onNavigateToResume={() => onNavigate("resume")}
          />
        </section>
      ) : (
        <section className="panel workflow-strip" aria-label="How SkillBridge works">
          <div className="between" style={{ marginBottom: "0.75rem" }}>
            <h2 className="section-title">How it works in 3 simple steps</h2>
            <button
              type="button"
              className="btn-link"
              onClick={() => onNavigate("login")}
            >
              Sign in to get started →
            </button>
          </div>
          <div className="workflow-steps">
            <div>
              <strong>1. Upload your study files</strong>
              <div className="muted">PDFs, Word docs, or notes become searchable with exact page citations.</div>
            </div>
            <div>
              <strong>2. Compare resume vs. job description</strong>
              <div className="muted">See your fit score, formatting issues, and missing skills clearly.</div>
            </div>
            <div>
              <strong>3. Follow your Skill Profile</strong>
              <div className="muted">See which missing skills are already covered by your uploaded notes.</div>
            </div>
          </div>
        </section>
      )}

      <section className="stack-sm" aria-label="All Modules">
        <div className="between">
          <h2 className="section-title">Workspace Tools</h2>
          <span className="muted">2 active tools · 2 upcoming modules</span>
        </div>

        <div className="feature-grid">
          <div className="panel module-card">
            <div className="between">
              <span className="module-icon">
                <BookIcon size={17} />
              </span>
              <span className="badge-live">Ready to use</span>
            </div>
            <h3 className="section-title">Study Assistant</h3>
            <p className="muted" style={{ margin: 0 }}>
              Upload lecture notes or textbooks and ask questions. Every answer cites the exact page or section it came from.
            </p>
            <div style={{ marginTop: "auto", paddingTop: "0.35rem" }}>
              <button
                type="button"
                className="btn-link"
                onClick={() => onNavigate(signedIn ? "academic" : "login")}
              >
                {signedIn ? "Open Study Assistant →" : "Sign in to use →"}
              </button>
            </div>
          </div>

          <div className="panel module-card">
            <div className="between">
              <span className="module-icon">
                <FileCheckIcon size={17} />
              </span>
              <span className="badge-live">Ready to use</span>
            </div>
            <h3 className="section-title">Resume Review</h3>
            <p className="muted" style={{ margin: 0 }}>
              Check how well your resume fits a job posting, catch ATS formatting issues, and get clearer wording without made-up claims.
            </p>
            <div style={{ marginTop: "auto", paddingTop: "0.35rem" }}>
              <button
                type="button"
                className="btn-link"
                onClick={() => onNavigate(signedIn ? "resume" : "login")}
              >
                {signedIn ? "Open Resume Review →" : "Sign in to use →"}
              </button>
            </div>
          </div>

          <div className="panel module-card">
            <div className="between">
              <span className="module-icon soon">
                <CompassIcon size={17} />
              </span>
              <span className="badge-soon">Coming soon</span>
            </div>
            <h3 className="section-title">Career Mentor</h3>
            <p className="muted" style={{ margin: 0 }}>
              Personalized career path suggestions, learning roadmaps, and practical project ideas tailored to your profile.
            </p>
            <div style={{ marginTop: "auto", paddingTop: "0.35rem" }}>
              <button
                type="button"
                className="btn-link"
                onClick={() => onNavigate(signedIn ? "career" : "login")}
              >
                {signedIn ? "Preview Career Mentor →" : "Sign in to preview →"}
              </button>
            </div>
          </div>

          <div className="panel module-card">
            <div className="between">
              <span className="module-icon soon">
                <MicIcon size={17} />
              </span>
              <span className="badge-soon">Coming soon</span>
            </div>
            <h3 className="section-title">Interview Simulator</h3>
            <p className="muted" style={{ margin: 0 }}>
              Practice role-specific mock interviews based on your resume with adaptive follow-up questions and feedback.
            </p>
            <div style={{ marginTop: "auto", paddingTop: "0.35rem" }}>
              <button
                type="button"
                className="btn-link"
                onClick={() => onNavigate(signedIn ? "interview" : "login")}
              >
                {signedIn ? "Preview Interview Prep →" : "Sign in to preview →"}
              </button>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
