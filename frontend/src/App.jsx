import React, { useEffect, useState, useCallback } from "react";
import { KeyRound, Activity, Clock } from "lucide-react";
import { apiFetch } from "./api";
import TokenModal from "./components/TokenModal";
import PreOpenView from "./views/PreOpenView";
import AdvancesDeclinesView from "./views/AdvancesDeclinesView";
import VolumeGainersView from "./views/VolumeGainersView";
import VolumeSpurtsView from "./views/VolumeSpurtsView";
import FnoStocksView from "./views/FnoStocksView";

const TABS = [
  {
    id: "pre-open",
    label: "Pre-Open Market",
    title: "Market Watch - Pre-Open Market",
    breadcrumb: "Home > Market Data > Pre-Open Market",
  },
  {
    id: "adv-dec",
    label: "Advances / Declines",
    title: "Market Watch - Advances / Declines",
    breadcrumb: "Home > Market Data > Advances / Declines",
  },
  {
    id: "vol-gainers",
    label: "Volume Gainers",
    title: "Volume Gainers (Today vs 1W & 2W Avg)",
    breadcrumb: "Home > Market Data > Volume Gainers",
  },
  {
    id: "vol-spurts",
    label: "Volume Spurts",
    title: "Most Active Equities - Volume Spurts",
    breadcrumb: "Home > Market Data > Most Active Equities > Volume Spurts",
  },
  {
    id: "fno-list",
    label: "List of F&O Stocks",
    title: "List of Underlyings and Information",
    breadcrumb:
      "Home > Products & Services > Derivatives > Equity Derivatives > Contract Information > List of Underlyings and Information",
  },
];

export default function App() {
  const [activeTab, setActiveTab] = useState("pre-open");
  const [authStatus, setAuthStatus] = useState({ connected: false, mode: "demo" });
  const [showTokenModal, setShowTokenModal] = useState(false);
  const [sessionInfo, setSessionInfo] = useState(null);
  const [dataMode, setDataMode] = useState("demo");
  const [autoRefreshSec, setAutoRefreshSec] = useState(0);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    apiFetch("/api/auth/status")
      .then(setAuthStatus)
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!autoRefreshSec) return undefined;
    const id = setInterval(() => setRefreshKey((k) => k + 1), autoRefreshSec * 1000);
    return () => clearInterval(id);
  }, [autoRefreshSec]);

  const handleSessionInfo = useCallback((session, mode) => {
    if (session) setSessionInfo(session);
    if (mode) setDataMode(mode);
  }, []);

  const currentTab = TABS.find((t) => t.id === activeTab) || TABS[0];
  const isLive = authStatus.connected || dataMode === "upstox";

  return (
    <div>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <div className="brand-mark">NSE</div>
            <div>
              <div className="brand-title">Market Watch</div>
              <div className="brand-sub">Personal Upstox Terminal</div>
            </div>
          </div>

          <nav className="nav-tabs" aria-label="Market sections">
            {TABS.map((t) => (
              <button
                key={t.id}
                className={`nav-tab ${activeTab === t.id ? "active" : ""}`}
                onClick={() => setActiveTab(t.id)}
              >
                {t.label}
              </button>
            ))}
          </nav>

          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <select
              className="select"
              style={{ height: 32, fontSize: 12 }}
              value={autoRefreshSec}
              onChange={(e) => setAutoRefreshSec(Number(e.target.value))}
              title="Auto Refresh Interval"
            >
              <option value={0}>Auto: Off</option>
              <option value={15}>Auto: 15s</option>
              <option value={30}>Auto: 30s</option>
              <option value={60}>Auto: 60s</option>
            </select>

            <button
              className={`conn-pill ${isLive ? "conn-live" : "conn-demo"}`}
              onClick={() => setShowTokenModal(true)}
            >
              <KeyRound size={14} />
              {isLive
                ? `Live Upstox${authStatus.user?.user_name ? ` (${authStatus.user.user_name})` : ""}`
                : "Demo Mode • Connect Upstox"}
            </button>
          </div>
        </div>
      </header>

      <section className="banner">
        <div className="banner-inner">
          <div>
            <div className="banner-breadcrumb">{currentTab.breadcrumb}</div>
            <h1 className="banner-title">{currentTab.title}</h1>
          </div>
          <div className="banner-meta">
            <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
              <Activity size={14} /> {sessionInfo?.market_status || "NSE Equity & Derivatives"}
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
              <Clock size={14} /> {sessionInfo?.as_on || "IST"}
            </span>
          </div>
        </div>
      </section>

      <main className="main-container">
        {!isLive && activeTab !== "fno-list" && (
          <div className="alert-info" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
            <span>
              <strong>Preview / Demo Mode:</strong> Instrument symbols &amp; F&amp;O list real NSE
              data se aa rahe hain, jabki live prices/volumes demo hain. Live market data dekhne ke
              liye apna free <strong>Upstox Access Token</strong> connect karein.
            </span>
            <button className="btn btn-primary" style={{ height: 30, fontSize: 12 }} onClick={() => setShowTokenModal(true)}>
              Connect Upstox Token
            </button>
          </div>
        )}

        {activeTab === "pre-open" && (
          <PreOpenView refreshKey={refreshKey} onSessionInfo={handleSessionInfo} />
        )}
        {activeTab === "adv-dec" && (
          <AdvancesDeclinesView refreshKey={refreshKey} onSessionInfo={handleSessionInfo} />
        )}
        {activeTab === "vol-gainers" && (
          <VolumeGainersView refreshKey={refreshKey} onSessionInfo={handleSessionInfo} />
        )}
        {activeTab === "vol-spurts" && (
          <VolumeSpurtsView refreshKey={refreshKey} onSessionInfo={handleSessionInfo} />
        )}
        {activeTab === "fno-list" && (
          <FnoStocksView refreshKey={refreshKey} onSessionInfo={handleSessionInfo} />
        )}
      </main>

      {showTokenModal && (
        <TokenModal
          authStatus={authStatus}
          onClose={() => setShowTokenModal(false)}
          onUpdated={(res) => {
            setAuthStatus(res);
            setRefreshKey((k) => k + 1);
          }}
        />
      )}
    </div>
  );
}
