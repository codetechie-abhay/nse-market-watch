import React, { useEffect, useState, useCallback } from "react";
import { Download, RefreshCw } from "lucide-react";
import { apiFetch, downloadCsv, formatIndianNumber } from "../api";
import PaginationBar from "../components/PaginationBar";

export default function FnoStocksView({ refreshKey, onSessionInfo }) {
  const [underlyingType, setUnderlyingType] = useState("ALL");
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
        underlying_type: underlyingType,
        search,
        page: String(page),
        page_size: "50",
      });
      const res = await apiFetch(`/api/fno-stocks?${qs}`);
      setData(res);
      onSessionInfo?.(res.session, res.mode);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [underlyingType, search, page, onSessionInfo]);

  useEffect(() => {
    loadData();
  }, [loadData, refreshKey]);

  const counts = data?.counts || { total: 0, equity: 0, index: 0 };
  const records = data?.records || [];
  const pagination = data?.pagination || { page: 1, page_size: 50, total: 0 };

  return (
    <div className="card">
      <div className="status-strip">
        <div className="breadth-pills">
          <span className="pill pill-neutral">
            Total F&amp;O Underlyings <strong className="num">{counts.total}</strong>
          </span>
          <span className="pill pill-green">
            Equity F&amp;O <strong className="num">{counts.equity}</strong>
          </span>
          <span className="pill pill-neutral">
            Index F&amp;O <strong className="num">{counts.index}</strong>
          </span>
        </div>
        <span style={{ fontSize: 12.5, color: "var(--text-muted)" }}>
          Source: Live Upstox NSE_FO Instrument Master
        </span>
      </div>

      <div className="controls-bar">
        <div className="controls-left">
          <select
            className="select"
            value={underlyingType}
            onChange={(e) => {
              setUnderlyingType(e.target.value);
              setPage(1);
            }}
          >
            <option value="ALL">All Underlyings ({counts.total})</option>
            <option value="EQUITY">Equity Stocks ({counts.equity})</option>
            <option value="INDEX">Indices ({counts.index})</option>
          </select>

          <input
            className="input"
            placeholder="Search F&O Symbol or Company..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            style={{ width: 240 }}
          />

          <button
            className="btn"
            onClick={() => {
              setSearch("");
              setUnderlyingType("ALL");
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
                `/api/fno-stocks?underlying_type=${underlyingType}&search=${encodeURIComponent(search)}&format=csv`,
                "nse_fno_stocks_list.csv"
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
              <th className="left">Underlying Name</th>
              <th className="center">Type</th>
              <th>Lot Size</th>
              <th>Freeze Qty</th>
              <th>Tick Size</th>
              <th>Futures</th>
              <th>Options</th>
              <th>Nearest Expiry</th>
              <th>Spot LTP</th>
              <th>% Chng</th>
            </tr>
          </thead>
          <tbody>
            {loading && records.length === 0 ? (
              <tr>
                <td colSpan={11} className="center" style={{ padding: 32 }}>
                  Loading F&amp;O Underlyings...
                </td>
              </tr>
            ) : records.length === 0 ? (
              <tr>
                <td colSpan={11} className="center" style={{ padding: 32 }}>
                  No F&amp;O underlyings match your search.
                </td>
              </tr>
            ) : (
              records.map((r) => (
                <tr key={r.symbol}>
                  <td className="left">
                    <span className="symbol-link">{r.symbol}</span>
                  </td>
                  <td className="left" style={{ color: "var(--text-muted)" }}>
                    {r.name}
                  </td>
                  <td className="center">
                    <span className="fo-tag">{r.underlying_type}</span>
                  </td>
                  <td className="num">{formatIndianNumber(r.lot_size)}</td>
                  <td className="num">{formatIndianNumber(r.freeze_quantity)}</td>
                  <td className="num">{r.tick_size}</td>
                  <td className="num">{r.futures_count}</td>
                  <td className="num">{r.options_count}</td>
                  <td className="num">{r.nearest_expiry}</td>
                  <td className="num">{r.ltp ? formatIndianNumber(r.ltp, 2) : "—"}</td>
                  <td
                    className={`num ${
                      r.p_change > 0 ? "pos" : r.p_change < 0 ? "neg" : ""
                    }`}
                  >
                    {r.p_change !== null && r.p_change !== undefined
                      ? `${r.p_change > 0 ? "+" : ""}${r.p_change.toFixed(2)}%`
                      : "—"}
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
