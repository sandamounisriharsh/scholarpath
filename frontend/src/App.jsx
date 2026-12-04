import React, { useEffect, useState } from "react";
import { getCurrentUser, getHealth } from "./api/client.js";
import AcademicAssistant from "./components/AcademicAssistant.jsx";
import AuthPage from "./components/AuthPage.jsx";
import CareerMentor from "./components/CareerMentor.jsx";
import HomePage from "./components/HomePage.jsx";
import {
  BookIcon,
  BrandMark,
  CompassIcon,
  FileCheckIcon,
  HomeIcon,
  MicIcon,
} from "./components/Icons.jsx";
import InterviewSimulator from "./components/InterviewSimulator.jsx";
import ResumeAnalyzer from "./components/ResumeAnalyzer.jsx";

const TOKEN_STORAGE_KEY = "skillbridge_token";
const DEMO_STORAGE_KEY = "skillbridge_demo";
const DEFAULT_STUDENT_ID = "default-student";

const WORKSPACE_TABS = [
  { id: "home", label: "Home", Icon: HomeIcon },
  { id: "academic", label: "Study Assistant", Icon: BookIcon },
  { id: "resume", label: "Resume Review", Icon: FileCheckIcon },
  { id: "career", label: "Career Mentor", Icon: CompassIcon },
  { id: "interview", label: "Interview Prep", Icon: MicIcon },
];

export default function App() {
  const [activePage, setActivePage] = useState("home");
  const [user, setUser] = useState(null);
  const [isDemo, setIsDemo] = useState(() => localStorage.getItem(DEMO_STORAGE_KEY) === "true");
  const [authChecked, setAuthChecked] = useState(false);
  const [health, setHealth] = useState(null);
  const [healthError, setHealthError] = useState("");
  const [profileRefreshCount, setProfileRefreshCount] = useState(0);

  async function refreshHealth() {
    try {
      const data = await getHealth();
      setHealth(data);
      setHealthError("");
    } catch (err) {
      setHealthError(err.message);
    }
  }

  useEffect(() => {
    refreshHealth();
    const savedToken = localStorage.getItem(TOKEN_STORAGE_KEY);
    if (!savedToken) {
      setAuthChecked(true);
      return;
    }
    getCurrentUser(savedToken)
      .then((me) => {
        setUser(me);
        setIsDemo(false);
      })
      .catch(() => {
        localStorage.removeItem(TOKEN_STORAGE_KEY);
      })
      .finally(() => setAuthChecked(true));
  }, []);

  function handleAuthSuccess(authRes) {
    localStorage.setItem(TOKEN_STORAGE_KEY, authRes.access_token);
    localStorage.removeItem(DEMO_STORAGE_KEY);
    setUser(authRes.user);
    setIsDemo(false);
    setActivePage("home");
    refreshHealth();
  }

  function handleDemoLogin() {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    localStorage.setItem(DEMO_STORAGE_KEY, "true");
    setUser(null);
    setIsDemo(true);
    setActivePage("home");
  }

  function handleSignOut() {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    localStorage.removeItem(DEMO_STORAGE_KEY);
    setUser(null);
    setIsDemo(false);
    setActivePage("home");
  }

  function handleNavigate(target) {
    if (["academic", "resume", "career", "interview", "profile"].includes(target) && !user && !isDemo) {
      setActivePage("login");
      return;
    }
    if (target === "profile") {
      setActivePage("home");
      setTimeout(() => {
        document.getElementById("skill-profile-section")?.scrollIntoView({ behavior: "smooth" });
      }, 50);
      return;
    }
    setActivePage(target);
  }

  function handleDataUpdated() {
    setProfileRefreshCount((c) => c + 1);
    refreshHealth();
  }

  const configured = Boolean(health?.api_configured ?? health?.gemini_configured);
  const activeStudentId = user?.student_id || DEFAULT_STUDENT_ID;
  const signedIn = Boolean(user || isDemo);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand-nav">
            <button
              type="button"
              className="brand-btn"
              onClick={() => setActivePage("home")}
            >
              <BrandMark size={20} />
              <span>SkillBridge</span>
            </button>

            <nav className="tabs" role="tablist" aria-label="Navigation">
              {(signedIn
                ? WORKSPACE_TABS
                : [
                    { id: "home", label: "Home", Icon: HomeIcon },
                    { id: "login", label: "Sign in", Icon: null },
                  ]
              ).map(({ id, label, Icon }) => (
                <button
                  key={id}
                  id={`tab-${id}`}
                  role="tab"
                  type="button"
                  className="tab-btn"
                  aria-selected={activePage === id}
                  onClick={() => handleNavigate(id)}
                >
                  {Icon && <Icon size={15} />}
                  <span>{label}</span>
                </button>
              ))}
            </nav>
          </div>

          <div className="row" style={{ gap: "0.9rem" }}>
            <div
              className="conn-status"
              title={
                health
                  ? `Provider: ${health.provider || "gemini"} (${health.model}) · ${health.faiss_index?.indexed_vectors ?? 0} chunks indexed`
                  : healthError || "Connecting to backend"
              }
            >
              {health ? (
                <>
                  <span className={`status-dot ${configured ? "ok" : "warn"}`} />
                  <span>{configured ? "AI Ready" : "API Key Needed"}</span>
                </>
              ) : (
                <>
                  <span className="status-dot warn" />
                  <span>{healthError ? "Server Offline" : "Connecting..."}</span>
                </>
              )}
            </div>

            {signedIn && (
              <div className="row" style={{ gap: "0.55rem" }}>
                <span className="nav-user">
                  {user ? user.name : "Demo Student"}
                </span>
                <button type="button" className="nav-signout" onClick={handleSignOut}>
                  Sign out
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      <main className="page-main">
        {!authChecked ? (
          <p className="muted">Loading your workspace...</p>
        ) : (
          <>
            {activePage === "home" && (
              <HomePage
                user={user}
                isDemo={isDemo}
                studentId={activeStudentId}
                profileRefreshCount={profileRefreshCount}
                onNavigate={handleNavigate}
                onEnterDemo={handleDemoLogin}
              />
            )}

            {activePage === "login" && (
              <AuthPage
                onAuthSuccess={handleAuthSuccess}
                onDemoLogin={handleDemoLogin}
                onBackHome={() => setActivePage("home")}
              />
            )}

            {activePage === "academic" && signedIn && (
              <AcademicAssistant
                studentId={activeStudentId}
                onDocumentsChanged={handleDataUpdated}
              />
            )}

            {activePage === "resume" && signedIn && (
              <ResumeAnalyzer
                studentId={activeStudentId}
                onAnalysisComplete={handleDataUpdated}
              />
            )}

            {activePage === "career" && signedIn && (
              <CareerMentor
                studentId={activeStudentId}
                onNavigateToProfile={() => handleNavigate("profile")}
              />
            )}

            {activePage === "interview" && signedIn && (
              <InterviewSimulator
                studentId={activeStudentId}
                onNavigateToResume={() => setActivePage("resume")}
              />
            )}
          </>
        )}
      </main>
    </div>
  );
}
