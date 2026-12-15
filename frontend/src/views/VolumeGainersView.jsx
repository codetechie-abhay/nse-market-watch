import React, { useEffect, useState, useCallback } from "react";
import { Download, RefreshCw } from "lucide-react";
import { apiFetch, downloadCsv, formatIndianNumber, formatCompactVolume } from "../api";
import PaginationBar from "../components/PaginationBar";

export default function VolumeGainersView({ refreshKey, onSessionInfo }) {
  const [scope, setScope] = useState("FO");
  const [sortBy, setSortBy] = useState("times_1w");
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
        sort_by: sortBy,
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
  }, [scope, sortBy, search, page, onSessionInfo]);

  useEffect(() => {
    loadData();
  }, [loadData, refreshKey]);

  const records = data?.records || [];
  const pagination = data?.pagination || { page: 1, page_size: 50, total: 0 };

  return (
    <div className="card">
      <div className="controls-bar">
        <div className="controls-left">
          <select
            className="select"
            value={scope}
            onChange={(e) => {
              setScope(e.target.value);
              setPage(1);
            }}
          >
            <option value="FO">F&amp;O Stocks (Fast Live Avg)</option>
            <option value="MAIN">Main Board Equities</option>
            <option value="SME">SME Equities</option>
          </select>

          <select
            className="select"
            value={sortBy}
            onChange={(e) => {
              setSortBy(e.target.value);
              setPage(1);
            }}
          >
            <option value="times_1w">Sort: 1 Week Multiple</option>
            <option value="times_2w">Sort: 2 Week Multiple</option>
            <option value="volume">Sort: Today Volume</option>
            <option value="turnover">Sort: Turnover</option>
            <option value="p_change">Sort: % Change</option>
          </select>

          <input
            className="input"
            placeholder="Search Symbol or Security..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            style={{ width: 220 }}
          />
        </div>

        <div className="controls-right">
          <button className="btn" onClick={loadData} disabled={loading}>
            <RefreshCw size={14} /> Refresh
          </button>
          <button
            className="btn btn-csv"
            onClick={() =>
              downloadCsv(
                `/api/volume-gainers?scope=${scope}&sort_by=${sortBy}&search=${encodeURIComponent(search)}&format=csv`,
                `nse_volume_gainers_${scope.toLowerCase()}.csv`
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
              <th colSpan={2} className="left">
                Security
              </th>
              <th colSpan={4} className="center">
                Today
              </th>
              <th colSpan={2} className="center">
                1 Week
              </th>
              <th colSpan={2} className="center">
                2 Week
              </th>
            </tr>
            <tr>
              <th className="left">Symbol</th>
              <th className="left">Security Name</th>
              <th>Volume</th>
              <th>LTP</th>
              <th>% Chng</th>
              <th>Turnover</th>
              <th>Avg. Volume</th>
              <th>Change (No. of times)</th>
              <th>Average Volume</th>
              <th>Change (No. of times)</th>
            </tr>
          </thead>
          <tbody>
            {loading && records.length === 0 ? (
              <tr>
                <td colSpan={10} className="center" style={{ padding: 32 }}>
                  Loading Volume Gainers...
                </td>
              </tr>
            ) : records.length === 0 ? (
              <tr>
                <td colSpan={10} className="center" style={{ padding: 32 }}>
                  No records found.
                </td>
              </tr>
            ) : (
              records.map((r) => (
                <tr key={r.instrument_key}>
                  <td className="left">
                    <span className="symbol-link">{r.symbol}</span>
                  </td>
                  <td className="left" style={{ color: "var(--text-muted)", maxWidth: 220, overflow: "hidden", textOverflow: "ellipsis" }}>
                    {r.name}
                  </td>
                  <td className="num">{formatCompactVolume(r.volume)}</td>
                  <td className="num" style={{ fontWeight: 700 }}>
                    {formatIndianNumber(r.ltp, 2)}
                  </td>
                  <td className={`num ${r.p_change > 0 ? "pos" : r.p_change < 0 ? "neg" : ""}`}>
                    {r.p_change > 0 ? `+${r.p_change.toFixed(2)}` : r.p_change.toFixed(2)}
                  </td>
                  <td className="num">
                    {r.turnover_cr >= 1
                      ? `${formatIndianNumber(r.turnover_cr, 2)} Cr`
                      : `${formatIndianNumber(r.turnover_lakhs, 2)} L`}
                  </td>
                  <td className="num">{formatIndianNumber(r.avg_1w_volume)}</td>
                  <td className="num">
                    <span className="spurt-badge">{r.times_1w.toFixed(2)}</span>
                  </td>
                  <td className="num">{formatIndianNumber(r.avg_2w_volume)}</td>
                  <td className="num">{r.times_2w.toFixed(2)}</td>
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
