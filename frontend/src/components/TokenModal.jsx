import React, { useState } from "react";
import { X, KeyRound, ExternalLink, CheckCircle2 } from "lucide-react";
import { apiFetch, getSavedToken, saveTokenLocal } from "../api";

export default function TokenModal({ authStatus, onClose, onUpdated }) {
  const [tokenInput, setTokenInput] = useState(getSavedToken());
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function handleSave(e) {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      const res = await apiFetch("/api/auth/token", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ access_token: tokenInput }),
      });
      saveTokenLocal(tokenInput);
      onUpdated(res);
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleClear() {
    setSaving(true);
    setError("");
    try {
      const res = await apiFetch("/api/auth/token", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ access_token: "" }),
      });
      saveTokenLocal("");
      setTokenInput("");
      onUpdated(res);
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleOAuthLogin() {
    try {
      const data = await apiFetch("/api/auth/upstox/login-url");
      window.location.href = data.url;
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 700 }}>
            <KeyRound size={18} />
            Upstox API Connection
          </div>
          <button
            onClick={onClose}
            style={{
              background: "transparent",
              border: "none",
              color: "#fff",
              cursor: "pointer",
            }}
          >
            <X size={18} />
          </button>
        </div>

        <form className="modal-body" onSubmit={handleSave}>
          <div className="alert-info">
            Upstox ka <strong>Access Token</strong> daily expire hota hai. Aap apna daily token{" "}
            <a
              href="https://account.upstox.com/developer/apps"
              target="_blank"
              rel="noreferrer"
              style={{ color: "#1d4ed8", fontWeight: 600 }}
            >
              Upstox Developer Apps <ExternalLink size={12} style={{ verticalAlign: "middle" }} />
            </a>{" "}
            se generate karke yahan paste kar sakte hain — ya <code>backend/.env</code> me{" "}
            <code>UPSTOX_API_KEY</code> aur <code>UPSTOX_API_SECRET</code> daalkar OAuth Login
            use karein.
          </div>

          {authStatus?.connected && authStatus?.user && (
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                padding: "8px 12px",
                background: "#e7f6ee",
                color: "#0a8748",
                borderRadius: 8,
                marginBottom: 12,
                fontWeight: 600,
              }}
            >
              <CheckCircle2 size={16} />
              Connected as {authStatus.user.user_name || authStatus.user.user_id}
            </div>
          )}

          {error && <div className="alert-err">{error}</div>}

          <label style={{ display: "block", fontWeight: 600, marginBottom: 6 }}>
            Upstox Access Token (Bearer)
          </label>
          <textarea
            className="input"
            rows={4}
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            placeholder="eyJ0eXAiOiJKV1QiLCJhbGciOiJSUzI1NiJ9..."
            style={{ width: "100%", height: "auto", padding: 10, fontFamily: "monospace", fontSize: 12 }}
          />

          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 8,
              marginTop: 16,
              flexWrap: "wrap",
            }}
          >
            <div style={{ display: "flex", gap: 8 }}>
              {authStatus?.oauth_configured && (
                <button type="button" className="btn" onClick={handleOAuthLogin}>
                  OAuth Login
                </button>
              )}
              <button type="button" className="btn" onClick={handleClear} disabled={saving}>
                Use Demo Mode
              </button>
            </div>
            <div style={{ display: "flex", gap: 8 }}>
              <button type="button" className="btn" onClick={onClose}>
                Cancel
              </button>
              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? "Verifying..." : "Verify & Connect"}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
