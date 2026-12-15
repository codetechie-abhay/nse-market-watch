import React, { useEffect, useState, useCallback } from "react";
import { Download, RefreshCw } from "lucide-react";
import { apiFetch, downloadCsv, formatIndianNumber, formatCompactVolume } from "../api";
import PaginationBar from "../components/PaginationBar";

export default function VolumeSpurtsView({ refreshKey, onSessionInfo }) {
  const [scope, setScope] = useState("MAIN");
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
        scope,
        sort_by: "times_1w",
        search,
        page: String(page),
        page_size: "50",
      });
      const res = await apiFetch(`/api/volume-gainers?${qs}`);
      setData(res);
      onSessionInfo?.(res.session, res.mode);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [scope, search, page, onSessionInfo]);

  useEffect(() => {
    loadData();
  }, [loadData, refreshKey]);

  const records = data?.records || [];
  const pagination = data?.pagination || { page: 1, page_size: 50, total: 0 };

  return (
    <div className="card">
      <div className="sub-tabs">
        {[
          { key: "MAIN", label: "Main Board" },
          { key: "SME", label: "SME" },
          { key: "FO", label: "F&O Stocks" },
        ].map((t) => (
          <button
            key={t.key}
            className={`sub-tab ${scope === t.key ? "active" : ""}`}
            onClick={() => {
              setScope(t.key);
              setPage(1);
            }}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="controls-bar">
        <div className="controls-left">
          <input
            className="input"
            placeholder="Filter Symbol..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            style={{ width: 220 }}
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
                `/api/volume-gainers?scope=${scope}&sort_by=times_1w&search=${encodeURIComponent(search)}&format=csv`,
                `nse_volume_spurts_${scope.toLowerCase()}.csv`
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
              <th className="left">Security Name</th>
              <th>Volume</th>
              <th>1 Wk Avg. Volume</th>
              <th>No. of Times</th>
              <th>LTP</th>
              <th>% Chng</th>
            </tr>
          </thead>
          <tbody>
            {loading && records.length === 0 ? (
              <tr>
                <td colSpan={7} className="center" style={{ padding: 32 }}>
                  Loading Volume Spurts...
                </td>
              </tr>
            ) : records.length === 0 ? (
              <tr>
                <td colSpan={7} className="center" style={{ padding: 32 }}>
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
                  <td className="left" style={{ color: "var(--text-muted)" }}>
                    {r.name}
                  </td>
                  <td className="num" style={{ fontWeight: 600 }}>
                    {formatCompactVolume(r.volume)}
                  </td>
                  <td className="num">{formatIndianNumber(r.avg_1w_volume)}</td>
                  <td className="num">
                    <span className="spurt-badge">{Math.round(r.times_1w)}x</span>
                  </td>
                  <td className="num">{formatIndianNumber(r.ltp, 2)}</td>
                  <td className={`num ${r.p_change > 0 ? "pos" : r.p_change < 0 ? "neg" : ""}`}>
                    {r.p_change > 0 ? `+${r.p_change.toFixed(2)}%` : `${r.p_change.toFixed(2)}%`}
                  </td>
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
