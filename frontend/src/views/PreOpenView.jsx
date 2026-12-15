import React, { useEffect, useState, useCallback } from "react";
import { Download, RefreshCw, TrendingUp, TrendingDown, Minus } from "lucide-react";
import { apiFetch, downloadCsv, formatIndianNumber, formatCompactVolume } from "../api";
import PaginationBar from "../components/PaginationBar";

export default function PreOpenView({ refreshKey, onSessionInfo }) {
  const [category, setCategory] = useState("FO");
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
        category,
        search,
        page: String(page),
        page_size: "50",
      });
      const res = await apiFetch(`/api/pre-open?${qs}`);
      setData(res);
      onSessionInfo?.(res.session, res.mode);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [category, search, page, onSessionInfo]);

  useEffect(() => {
    loadData();
  }, [loadData, refreshKey]);

  const summary = data?.summary || { advances: 0, declines: 0, unchanged: 0 };
  const records = data?.records || [];
  const pagination = data?.pagination || { page: 1, page_size: 50, total: 0 };

  return (
    <div className="card">
      <div className="status-strip">
        <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
          <span style={{ color: "var(--red)", fontWeight: 700, fontSize: 13.5 }}>
            {data?.session?.pre_open_status || "Pre-Open Market"}
          </span>
          <span style={{ fontSize: 12.5, color: "var(--text-muted)" }}>
            As on {data?.session?.as_on || "-"}
          </span>
        </div>

        <div className="breadth-pills">
          <span className="pill pill-green">
            <TrendingUp size={15} /> Advances <strong className="num">{summary.advances}</strong>
          </span>
          <span className="pill pill-red">
            <TrendingDown size={15} /> Declines <strong className="num">{summary.declines}</strong>
          </span>
          <span className="pill pill-neutral">
            <Minus size={15} /> Unchanged <strong className="num">{summary.unchanged}</strong>
          </span>
        </div>
      </div>

      <div className="controls-bar">
        <div className="controls-left">
          <select
            className="select"
            value={category}
            onChange={(e) => {
              setCategory(e.target.value);
              setPage(1);
            }}
          >
            <option value="FO">F&amp;O Securities</option>
            <option value="NIFTY50">NIFTY 50</option>
            <option value="ALL">ALL Equities</option>
          </select>

          <input
            className="input"
            placeholder="Enter Symbol or Name..."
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
              setCategory("FO");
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
                `/api/pre-open?category=${category}&search=${encodeURIComponent(search)}&format=csv`,
                `nse_pre_open_${category.toLowerCase()}.csv`
              )
            }
          >
            <Download size={14} /> Download CSV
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
              <th>Prev. Close</th>
              <th>IEP / LTP</th>
              <th>Chng</th>
              <th>% Chng</th>
              <th>Volume</th>
              <th>Turnover (L)</th>
              <th>Buy Qty</th>
              <th>Sell Qty</th>
            </tr>
          </thead>
          <tbody>
            {loading && records.length === 0 ? (
              <tr>
                <td colSpan={10} className="center" style={{ padding: 32 }}>
                  Loading pre-open market data...
                </td>
              </tr>
            ) : records.length === 0 ? (
              <tr>
                <td colSpan={10} className="center" style={{ padding: 32 }}>
                  No records match your filter.
                </td>
              </tr>
            ) : (
              records.map((r) => (
                <tr key={r.instrument_key}>
                  <td className="left">
                    <span className="symbol-link">{r.symbol}</span>
                    {r.is_fo && <span className="fo-tag">F&amp;O</span>}
                  </td>
                  <td className="left" style={{ color: "var(--text-muted)", maxWidth: 240, overflow: "hidden", textOverflow: "ellipsis" }}>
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
                  <td className="num">{formatIndianNumber(r.turnover_lakhs, 2)}</td>
                  <td className="num">{formatIndianNumber(r.buy_qty)}</td>
                  <td className="num">{formatIndianNumber(r.sell_qty)}</td>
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
