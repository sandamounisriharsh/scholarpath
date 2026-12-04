import React, { useState } from "react";
import { loginUser, registerUser } from "../api/client.js";

export default function AuthPage({ onAuthSuccess, onDemoLogin, onBackHome }) {
  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const res =
        mode === "register"
          ? await registerUser({ name, email, password })
          : await loginUser({ email, password });
      onAuthSuccess(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  function switchMode(nextMode) {
    setMode(nextMode);
    setError("");
  }

  return (
    <div className="auth-wrap">
      <section className="panel stack" aria-label={mode === "login" ? "Sign in" : "Create account"}>
        <div>
          <h1 className="page-heading">
            {mode === "login" ? "Welcome back" : "Create your account"}
          </h1>
          <p className="muted" style={{ margin: "0.2rem 0 0" }}>
            {mode === "login"
              ? "Sign in to open your study notes, resume checks, and skill profile."
              : "Set up your personal workspace in a few seconds."}
          </p>
        </div>

        <div className="auth-switch" role="tablist" aria-label="Authentication mode">
          <button
            type="button"
            role="tab"
            aria-selected={mode === "login"}
            className={`auth-switch-btn ${mode === "login" ? "active" : ""}`}
            onClick={() => switchMode("login")}
          >
            Sign in
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === "register"}
            className={`auth-switch-btn ${mode === "register" ? "active" : ""}`}
            onClick={() => switchMode("register")}
          >
            Create account
          </button>
        </div>

        {error && (
          <div className="notice error" role="alert">
            {error}
          </div>
        )}

        <form className="stack-sm" onSubmit={handleSubmit}>
          {mode === "register" && (
            <div className="field">
              <label htmlFor="auth-name">Your Name</label>
              <input
                id="auth-name"
                className="input"
                type="text"
                required
                placeholder="e.g. Alex Student"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </div>
          )}

          <div className="field">
            <label htmlFor="auth-email">Email Address</label>
            <input
              id="auth-email"
              className="input"
              type="email"
              required
              autoComplete="email"
              placeholder="you@university.edu"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <div className="field">
            <label htmlFor="auth-password">Password</label>
            <div className="password-row">
              <input
                id="auth-password"
                className="input"
                type={showPassword ? "text" : "password"}
                required
                minLength={mode === "register" ? 6 : 1}
                autoComplete={mode === "register" ? "new-password" : "current-password"}
                placeholder={mode === "register" ? "Choose at least 6 characters" : "Enter your password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <button
                type="button"
                className="password-toggle"
                onClick={() => setShowPassword((s) => !s)}
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
          </div>

          <button
            type="submit"
            className="btn btn-primary"
            style={{ marginTop: "0.35rem" }}
            disabled={submitting}
          >
            {submitting
              ? mode === "register"
                ? "Creating account..."
                : "Signing in..."
              : mode === "register"
                ? "Create Account"
                : "Sign in"}
          </button>
        </form>

        <hr className="divider" />

        <div className="stack-sm">
          <button type="button" className="btn" onClick={onDemoLogin}>
            Explore Demo Workspace (No sign-up needed)
          </button>
          <div>
            <button type="button" className="btn-link" onClick={onBackHome}>
              ← Back to Home
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
