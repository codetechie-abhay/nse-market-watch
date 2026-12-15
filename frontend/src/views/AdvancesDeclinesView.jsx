import React, { useEffect, useState, useCallback } from "react";
import { Download, RefreshCw } from "lucide-react";
import { apiFetch, downloadCsv, formatIndianNumber, formatCompactVolume } from "../api";
import PaginationBar from "../components/PaginationBar";

export default function AdvancesDeclinesView({ refreshKey, onSessionInfo }) {
  const [universeScope, setUniverseScope] = useState("ALL");
  const [tab, setTab] = useState("ADVANCE");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const qs = new URLSearchParams({
        universe_scope: universeScope,
        tab,
        search,
        page: String(page),
        page_size: "50",
      });
      const res = await apiFetch(`/api/advances-declines?${qs}`);
      setData(res);
      onSessionInfo?.(res.session, res.mode);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [universeScope, tab, search, page, onSessionInfo]);

  useEffect(() => {
    loadData();
  }, [loadData, refreshKey]);

  const summary = data?.summary || { advances: 0, declines: 0, unchanged: 0 };
  const records = data?.records || [];
  const pagination = data?.pagination || { page: 1, page_size: 50, total: 0 };

  return (
    <div className="card">
      <div className="status-strip">
        <div style={{ display: "flex", alignItems: "center", gap: 22, flexWrap: "wrap", fontSize: 16 }}>
          <span>
            Advance - <strong className="num pos">{summary.advances}</strong>
          </span>
          <span>
            Decline - <strong className="num neg">{summary.declines}</strong>
          </span>
          <span>
            Unchanged - <strong className="num">{summary.unchanged}</strong>
          </span>
        </div>
        <span style={{ fontSize: 12.5, color: "var(--text-muted)" }}>
          As on {data?.session?.as_on || "-"}
        </span>
      </div>

      <div className="sub-tabs">
        {[
          { key: "ADVANCE", label: `Advance (${summary.advances})` },
          { key: "DECLINE", label: `Decline (${summary.declines})` },
          { key: "UNCHANGED", label: `Unchanged (${summary.unchanged})` },
          { key: "ALL", label: "All Stocks" },
        ].map((t) => (
          <button
            key={t.key}
            className={`sub-tab ${tab === t.key ? "active" : ""}`}
            onClick={() => {
              setTab(t.key);
              setPage(1);
            }}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="controls-bar">
        <div className="controls-left">
          <select
            className="select"
            value={universeScope}
            onChange={(e) => {
              setUniverseScope(e.target.value);
              setPage(1);
            }}
          >
            <option value="ALL">All NSE Main Board</option>
            <option value="FO">F&amp;O Stocks Only</option>
            <option value="NIFTY50">NIFTY 50</option>
          </select>

          <input
            className="input"
            placeholder="Company Name or Symbol..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            style={{ width: 230 }}
          />

          <button
            className="btn"
            onClick={() => {
              setSearch("");
              setPage(1);
            }}
          >
            Clear
          </button>
        </div>

        <div className="controls-right">
          <button className="btn" onClick={loadData} disabled={loading}>
            <RefreshCw size={14} /> Refresh
          </button>
          <button
            className="btn btn-csv"
            onClick={() =>
              downloadCsv(
                `/api/advances-declines?universe_scope=${universeScope}&tab=${tab}&search=${encodeURIComponent(search)}&format=csv`,
                `nse_advances_declines_${tab.toLowerCase()}.csv`
              )
            }
          >
            <Download size={14} /> Download (.csv)
          </button>
        </div>
      </div>

      {error && (
        <div style={{ padding: 16 }}>
          <div className="alert-err">{error}</div>
        </div>
      )}

      <div className="table-wrap">
        <table className="nse-table">
          <thead>
            <tr>
              <th className="left">Symbol</th>
              <th className="left">Company Name</th>
              <th>Prev. Close</th>
              <th>LTP</th>
              <th>Chng</th>
              <th>% Chng</th>
              <th>Volume</th>
              <th>Turnover (Cr)</th>
            </tr>
          </thead>
          <tbody>
            {loading && records.length === 0 ? (
              <tr>
                <td colSpan={8} className="center" style={{ padding: 32 }}>
                  Loading Advances/Declines...
                </td>
              </tr>
            ) : records.length === 0 ? (
              <tr>
                <td colSpan={8} className="center" style={{ padding: 32 }}>
                  No records found.
                </td>
              </tr>
            ) : (
              records.map((r) => (
                <tr key={r.instrument_key}>
                  <td className="left">
                    <span className="symbol-link">{r.symbol}</span>
                    {r.is_fo && <span className="fo-tag">F&amp;O</span>}
                  </td>
                  <td className="left" style={{ color: "var(--text-muted)", maxWidth: 260, overflow: "hidden", textOverflow: "ellipsis" }}>
                    {r.name}
                  </td>
                  <td className="num">{formatIndianNumber(r.prev_close, 2)}</td>
                  <td className="num" style={{ fontWeight: 700 }}>
                    {formatIndianNumber(r.ltp, 2)}
                  </td>
                  <td className={`num ${r.change > 0 ? "pos" : r.change < 0 ? "neg" : ""}`}>
                    {r.change > 0 ? `+${formatIndianNumber(r.change, 2)}` : formatIndianNumber(r.change, 2)}
                  </td>
                  <td className={`num ${r.p_change > 0 ? "pos" : r.p_change < 0 ? "neg" : ""}`}>
                    {r.p_change > 0 ? `+${r.p_change.toFixed(2)}%` : `${r.p_change.toFixed(2)}%`}
                  </td>
                  <td className="num">{formatCompactVolume(r.volume)}</td>
                  <td className="num">{formatIndianNumber(r.turnover_cr, 2)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <PaginationBar
        page={pagination.page}
        pageSize={pagination.page_size}
        total={pagination.total}
        onPageChange={setPage}
      />
    </div>
  );
}
