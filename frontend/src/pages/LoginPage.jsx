import { useState } from "react";
import { login } from "../api/client";
import loginArt from "../assets/login-warm-ivf.png";

function BrandMark() {
  return (
    <div className="brand-mark" aria-hidden>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z" />
      </svg>
    </div>
  );
}

export default function LoginPage({ onLoggedIn }) {
  const [username, setUsername] = useState("indiraivf01");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await login(username, password);
      onLoggedIn();
    } catch (err) {
      setError(err.message || "Login failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-scene">
      <div className="login-scene-bg" style={{ backgroundImage: `url(${loginArt})` }} aria-hidden />
      <div className="login-scene-wash" aria-hidden />
      <div className="login-floaters" aria-hidden>
        <span className="petal petal-1" />
        <span className="petal petal-2" />
        <span className="petal petal-3" />
        <span className="petal petal-4" />
        <span className="petal petal-5" />
      </div>

      <div className="login-scene-inner">
        <div className="login-welcome">
          <div className="login-hero-brand">
            <BrandMark />
            <strong>IVF Intelligence</strong>
          </div>
          <h1>Gentle care for every hopeful journey</h1>
          <p>
            A warm, calm space for fertility teams — visit by visit dose guidance,
            made with mothers and families in mind.
          </p>
        </div>

        <form className="login-float-card" onSubmit={submit}>
          <div className="login-float-heart" aria-hidden>
            <svg viewBox="0 0 24 24" fill="currentColor" width="22" height="22">
              <path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z" />
            </svg>
          </div>
          <h2>Welcome back</h2>
          <p className="login-lead">Sign in to continue caring for your patients.</p>

          <div className="field">
            <label htmlFor="login-user">Username</label>
            <input
              id="login-user"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Your clinic username"
            />
          </div>
          <div className="field">
            <label htmlFor="login-pass">Password</label>
            <input
              id="login-pass"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
            />
          </div>

          {error && <div className="banner err">{error}</div>}

          <button className="primary login-submit" type="submit" disabled={busy}>
            {busy ? (
              <>
                <span className="spinner" aria-hidden />
                Signing in…
              </>
            ) : (
              "Sign in"
            )}
          </button>
          <p className="login-footnote">Secure clinic access · Built for fertility care</p>
        </form>
      </div>
    </div>
  );
}
