from datetime import datetime
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import BaseModel

from app.config import get_active_token, set_runtime_token, settings
from app.instruments import get_universe
from app.market_service import (
    get_avg_volumes_for_instruments,
    get_market_session_info,
    get_quotes_for_instruments,
    normalize_quote_row,
    rows_to_csv_bytes,
    select_universe_instruments,
)
from app.storage import init_db
from app.upstox_client import (
    UpstoxAPIError,
    UpstoxAuthError,
    exchange_auth_code,
    fetch_historical_avg_volumes,
    verify_token,
)

IST = ZoneInfo("Asia/Kolkata")

app = FastAPI(
    title="NSE Market Watch (Upstox Powered)",
    description="Personal NSE Market Data Dashboard API powered by Upstox API v2",
    version="1.0.0",
)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
allow_all_origins = origins == ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=not allow_all_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup() -> None:
    init_db()
    # Warm up NSE instrument universe cache in background-safe startup
    try:
        await get_universe()
    except Exception:
        pass


class TokenPayload(BaseModel):
    access_token: str = ""


def _csv_response(data: bytes, filename: str) -> Response:
    return Response(
        content=data,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _handle_upstox_error(exc: Exception) -> None:
    if isinstance(exc, UpstoxAuthError):
        raise HTTPException(status_code=401, detail=str(exc))
    if isinstance(exc, UpstoxAPIError):
        raise HTTPException(status_code=502, detail=str(exc))
    raise HTTPException(status_code=500, detail=str(exc))


@app.get("/", response_class=HTMLResponse)
async def root() -> str:
    session = get_market_session_info()
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>NSE Market Watch API</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; background:#f5f6fa; color:#182032; margin:0; padding:32px 16px; }}
    .card {{ max-width:640px; margin:0 auto; background:#fff; border:1px solid #e2e6f0; border-radius:12px; padding:24px 28px; box-shadow:0 2px 10px rgba(16,24,40,.06); }}
    h1 {{ margin:0 0 6px; color:#19154a; font-size:22px; }}
    .badge {{ display:inline-block; background:#e7f6ee; color:#0a8748; font-weight:600; font-size:12px; padding:4px 10px; border-radius:999px; margin-bottom:14px; }}
    ul {{ padding-left:18px; line-height:1.9; }}
    a {{ color:#164ea6; font-weight:600; text-decoration:none; }}
    a:hover {{ text-decoration:underline; }}
    code {{ background:#f1f4fc; padding:2px 6px; border-radius:4px; font-size:12.5px; }}
  </style>
</head>
<body>
  <div class="card">
    <span class="badge">API Live • {session["market_status"]}</span>
    <h1>NSE Market Watch — Backend API</h1>
    <p style="color:#5d677a;font-size:14px;">As on {session["as_on"]}. Yeh backend FastAPI server hai; visual dashboard UI ke liye <code>frontend</code> ko Vercel par deploy karke <code>VITE_API_BASE_URL</code> is URL par point karein.</p>
    <ul>
      <li><a href="/docs">/docs</a> — Interactive Swagger API Docs</li>
      <li><a href="/api/health">/api/health</a> — Health &amp; NSE Instrument Counts</li>
      <li><a href="/api/pre-open?category=FO">/api/pre-open?category=FO</a> — Pre-Open Market JSON</li>
      <li><a href="/api/advances-declines?universe_scope=ALL&tab=ADVANCE">/api/advances-declines</a> — Advances / Declines JSON</li>
      <li><a href="/api/volume-gainers?scope=FO">/api/volume-gainers?scope=FO</a> — Volume Gainers &amp; Spurts JSON</li>
      <li><a href="/api/fno-stocks?underlying_type=ALL">/api/fno-stocks</a> — List of F&amp;O Stocks JSON</li>
    </ul>
  </div>
</body>
</html>"""


@app.get("/api/health")
async def health() -> dict:
    universe = await get_universe()
    return {
        "status": "ok",
        "eq_count": len(universe.eq_list),
        "sme_count": len(universe.sme_list),
        "fo_underlyings_count": len(universe.fo_underlyings),
        "session": get_market_session_info(),
    }


@app.get("/api/auth/status")
async def auth_status(x_upstox_token: str | None = Header(default=None)) -> dict:
    token = get_active_token(x_upstox_token)
    oauth_ready = bool(settings.upstox_api_key and settings.upstox_api_secret)
    if not token:
        return {
            "connected": False,
            "mode": "demo",
            "oauth_configured": oauth_ready,
            "user": None,
        }
    try:
        profile = await verify_token(token)
        return {
            "connected": True,
            "mode": "upstox",
            "oauth_configured": oauth_ready,
            "user": {
                "user_name": profile.get("user_name"),
                "email": profile.get("email"),
                "user_id": profile.get("user_id"),
            },
        }
    except UpstoxAuthError as exc:
        return {
            "connected": False,
            "mode": "demo",
            "oauth_configured": oauth_ready,
            "error": str(exc),
            "user": None,
        }


@app.post("/api/auth/token")
async def update_token(payload: TokenPayload) -> dict:
    token = payload.access_token.strip()
    if not token:
        set_runtime_token("")
        return {"connected": False, "mode": "demo", "message": "Token cleared; switched to Demo mode."}

    try:
        profile = await verify_token(token)
    except UpstoxAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not verify token with Upstox: {exc}")

    set_runtime_token(token)
    return {
        "connected": True,
        "mode": "upstox",
        "user": {
            "user_name": profile.get("user_name"),
            "email": profile.get("email"),
            "user_id": profile.get("user_id"),
        },
    }


@app.get("/api/auth/upstox/login-url")
async def upstox_login_url() -> dict:
    if not settings.upstox_api_key:
        raise HTTPException(status_code=400, detail="UPSTOX_API_KEY is not configured in backend .env")
    qs = urlencode(
        {
            "response_type": "code",
            "client_id": settings.upstox_api_key,
            "redirect_uri": settings.upstox_redirect_uri,
        }
    )
    return {"url": f"https://api.upstox.com/v2/login/authorization/dialog?{qs}"}


@app.get("/api/auth/upstox/callback")
async def upstox_callback(code: str = Query(...)) -> RedirectResponse:
    try:
        token = await exchange_auth_code(code)
        set_runtime_token(token)
        frontend_origin = origins[0] if origins else "http://localhost:5173"
        return RedirectResponse(url=f"{frontend_origin}/?auth=connected")
    except Exception as exc:
        frontend_origin = origins[0] if origins else "http://localhost:5173"
        return RedirectResponse(url=f"{frontend_origin}/?auth=error&msg={str(exc)}")


@app.get("/api/pre-open")
async def get_pre_open(
    category: str = Query("FO", pattern="^(ALL|FO|NIFTY50)$"),
    search: str = Query(""),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=10, le=200),
    format: str = Query("json", pattern="^(json|csv)$"),
    x_upstox_token: str | None = Header(default=None),
):
    token = get_active_token(x_upstox_token)
    universe = await get_universe()
    instruments = select_universe_instruments(universe, category)

    try:
        quotes, mode = await get_quotes_for_instruments(instruments, token, f"preopen:{category}")
    except Exception as exc:
        _handle_upstox_error(exc)

    rows = [
        normalize_quote_row(
            inst,
            quotes.get(inst["instrument_key"]),
            is_fo=inst["instrument_key"] in universe.fo_equity_keys,
        )
        for inst in instruments
    ]

    advances = sum(1 for r in rows if r["direction"] == "ADVANCE")
    declines = sum(1 for r in rows if r["direction"] == "DECLINE")
    unchanged = sum(1 for r in rows if r["direction"] == "UNCHANGED")

    q = search.strip().upper()
    if q:
        rows = [r for r in rows if q in r["symbol"].upper() or q in r["name"].upper()]

    rows.sort(key=lambda r: r["volume"], reverse=True)

    if format == "csv":
        csv_bytes = rows_to_csv_bytes(
            rows,
            [
                ("SYMBOL", "symbol"),
                ("NAME", "name"),
                ("PREV. CLOSE", "prev_close"),
                ("IEP / LTP", "ltp"),
                ("CHNG", "change"),
                ("% CHNG", "p_change"),
                ("VOLUME", "volume"),
                ("TURNOVER (LAKHS)", "turnover_lakhs"),
                ("BUY QTY", "buy_qty"),
                ("SELL QTY", "sell_qty"),
            ],
        )
        return _csv_response(csv_bytes, f"nse_pre_open_{category.lower()}.csv")

    total = len(rows)
    start = (page - 1) * page_size
    return {
        "mode": mode,
        "category": category,
        "session": get_market_session_info(),
        "summary": {
            "advances": advances,
            "declines": declines,
            "unchanged": unchanged,
            "total": advances + declines + unchanged,
        },
        "pagination": {"page": page, "page_size": page_size, "total": total},
        "records": rows[start : start + page_size],
    }


@app.get("/api/advances-declines")
async def get_advances_declines(
    universe_scope: str = Query("ALL", pattern="^(ALL|FO|NIFTY50)$"),
    tab: str = Query("ADVANCE", pattern="^(ALL|ADVANCE|DECLINE|UNCHANGED)$"),
    search: str = Query(""),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=10, le=200),
    format: str = Query("json", pattern="^(json|csv)$"),
    x_upstox_token: str | None = Header(default=None),
):
    token = get_active_token(x_upstox_token)
    universe = await get_universe()
    instruments = select_universe_instruments(universe, universe_scope)

    try:
        quotes, mode = await get_quotes_for_instruments(instruments, token, f"advdec:{universe_scope}")
    except Exception as exc:
        _handle_upstox_error(exc)

    all_rows = [
        normalize_quote_row(
            inst,
            quotes.get(inst["instrument_key"]),
            is_fo=inst["instrument_key"] in universe.fo_equity_keys,
        )
        for inst in instruments
    ]

    adv_count = sum(1 for r in all_rows if r["direction"] == "ADVANCE")
    dec_count = sum(1 for r in all_rows if r["direction"] == "DECLINE")
    unc_count = sum(1 for r in all_rows if r["direction"] == "UNCHANGED")

    filtered = all_rows if tab == "ALL" else [r for r in all_rows if r["direction"] == tab]

    q = search.strip().upper()
    if q:
        filtered = [r for r in filtered if q in r["symbol"].upper() or q in r["name"].upper()]

    if tab == "DECLINE":
        filtered.sort(key=lambda r: r["p_change"])
    else:
        filtered.sort(key=lambda r: r["p_change"], reverse=True)

    if format == "csv":
        csv_bytes = rows_to_csv_bytes(
            filtered,
            [
                ("SYMBOL", "symbol"),
                ("COMPANY NAME", "name"),
                ("LTP", "ltp"),
                ("PREV. CLOSE", "prev_close"),
                ("CHNG", "change"),
                ("% CHNG", "p_change"),
                ("VOLUME", "volume"),
                ("TURNOVER (CR)", "turnover_cr"),
                ("STATUS", "direction"),
            ],
        )
        return _csv_response(csv_bytes, f"nse_advances_declines_{tab.lower()}.csv")

    total = len(filtered)
    start = (page - 1) * page_size
    return {
        "mode": mode,
        "universe": universe_scope,
        "tab": tab,
        "session": get_market_session_info(),
        "summary": {
            "advances": adv_count,
            "declines": dec_count,
            "unchanged": unc_count,
            "total": len(all_rows),
        },
        "pagination": {"page": page, "page_size": page_size, "total": total},
        "records": filtered[start : start + page_size],
    }


@app.get("/api/volume-gainers")
async def get_volume_gainers(
    scope: str = Query("FO", pattern="^(FO|MAIN|SME)$"),
    search: str = Query(""),
    sort_by: str = Query("times_1w", pattern="^(times_1w|times_2w|volume|turnover|p_change)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=10, le=200),
    format: str = Query("json", pattern="^(json|csv)$"),
    x_upstox_token: str | None = Header(default=None),
):
    """
    Powers both Volume Gainers (Today + 1 Week Avg + 2 Week Avg) and Volume Spurts.
    For MAIN/SME scopes with thousands of equities, average volumes are fetched for
    F&O and top active instruments so Upstox rate limits are respected.
    """
    token = get_active_token(x_upstox_token)
    universe = await get_universe()
    instruments = select_universe_instruments(universe, "ALL" if scope == "MAIN" else scope)

    try:
        quotes, mode = await get_quotes_for_instruments(instruments, token, f"vol:{scope}")
        # Prioritize instruments with highest live volume when fetching historical candles
        sorted_insts = sorted(
            instruments,
            key=lambda inst: float((quotes.get(inst["instrument_key"]) or {}).get("volume") or 0),
            reverse=True,
        )
        avg_map = await get_avg_volumes_for_instruments(sorted_insts, token, max_fetch=220)
    except Exception as exc:
        _handle_upstox_error(exc)

    rows = [
        normalize_quote_row(
            inst,
            quotes.get(inst["instrument_key"]),
            avg=avg_map.get(inst["instrument_key"]),
            is_fo=inst["instrument_key"] in universe.fo_equity_keys,
        )
        for inst in instruments
    ]

    # When in live mode, keep rows with volume > 0 or matching search
    q = search.strip().upper()
    if q:
        rows = [r for r in rows if q in r["symbol"].upper() or q in r["name"].upper()]

    sort_key_map = {
        "times_1w": lambda r: (r["times_1w"], r["volume"]),
        "times_2w": lambda r: (r["times_2w"], r["volume"]),
        "volume": lambda r: r["volume"],
        "turnover": lambda r: r["turnover_inr"],
        "p_change": lambda r: r["p_change"],
    }
    rows.sort(key=sort_key_map[sort_by], reverse=True)

    if format == "csv":
        csv_bytes = rows_to_csv_bytes(
            rows,
            [
                ("SYMBOL", "symbol"),
                ("SECURITY NAME", "name"),
                ("TODAY VOLUME", "volume"),
                ("LTP", "ltp"),
                ("% CHNG", "p_change"),
                ("TURNOVER (LAKHS)", "turnover_lakhs"),
                ("1 WK AVG VOLUME", "avg_1w_volume"),
                ("1 WK CHANGE (TIMES)", "times_1w"),
                ("2 WK AVG VOLUME", "avg_2w_volume"),
                ("2 WK CHANGE (TIMES)", "times_2w"),
            ],
        )
        return _csv_response(csv_bytes, f"nse_volume_gainers_{scope.lower()}.csv")

    total = len(rows)
    start = (page - 1) * page_size
    return {
        "mode": mode,
        "scope": scope,
        "session": get_market_session_info(),
        "avg_coverage_count": len(avg_map),
        "pagination": {"page": page, "page_size": page_size, "total": total},
        "records": rows[start : start + page_size],
    }


@app.get("/api/fno-stocks")
async def get_fno_stocks(
    underlying_type: str = Query("ALL", pattern="^(ALL|EQUITY|INDEX)$"),
    search: str = Query(""),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=10, le=300),
    format: str = Query("json", pattern="^(json|csv)$"),
    x_upstox_token: str | None = Header(default=None),
):
    token = get_active_token(x_upstox_token)
    universe = await get_universe()

    items = universe.fo_underlyings
    if underlying_type != "ALL":
        items = [x for x in items if x["underlying_type"] == underlying_type]

    q = search.strip().upper()
    if q:
        items = [x for x in items if q in x["symbol"].upper() or q in x["name"].upper()]

    # Optionally enrich equity underlyings with live LTP if token is configured
    equity_insts = [
        {"instrument_key": x["underlying_key"], "symbol": x["symbol"], "name": x["name"]}
        for x in items
        if x["underlying_type"] == "EQUITY" and x["underlying_key"]
    ]
    quotes: dict[str, dict] = {}
    mode = "master_list"
    if token and equity_insts:
        try:
            quotes, mode = await get_quotes_for_instruments(equity_insts, token, "fno_ltp")
        except Exception:
            mode = "master_list"

    enriched = []
    for item in items:
        qt = quotes.get(item["underlying_key"]) or {}
        ohlc = qt.get("ohlc") or {}
        ltp = float(qt.get("last_price") or 0.0)
        prev_close = float(ohlc.get("close") or 0.0)
        net_chg = float(qt.get("net_change") or (ltp - prev_close if ltp and prev_close else 0.0))
        p_chg = round((net_chg / prev_close) * 100.0, 2) if prev_close > 0 else 0.0

        exp_ms = item.get("nearest_expiry_ms")
        nearest_expiry = (
            datetime.fromtimestamp(exp_ms / 1000.0, tz=IST).strftime("%d-%b-%Y")
            if exp_ms
            else "-"
        )
        enriched.append(
            {
                "symbol": item["symbol"],
                "name": item["name"],
                "underlying_type": item["underlying_type"],
                "underlying_key": item["underlying_key"],
                "lot_size": item["lot_size"],
                "freeze_quantity": item["freeze_quantity"],
                "tick_size": item["tick_size"],
                "futures_count": item["futures_count"],
                "options_count": item["options_count"],
                "nearest_expiry": nearest_expiry,
                "ltp": round(ltp, 2) if ltp else None,
                "p_change": p_chg if ltp else None,
            }
        )

    if format == "csv":
        csv_bytes = rows_to_csv_bytes(
            enriched,
            [
                ("SYMBOL", "symbol"),
                ("UNDERLYING NAME", "name"),
                ("TYPE", "underlying_type"),
                ("LOT SIZE", "lot_size"),
                ("FREEZE QTY", "freeze_quantity"),
                ("TICK SIZE", "tick_size"),
                ("FUTURES CONTRACTS", "futures_count"),
                ("OPTIONS CONTRACTS", "options_count"),
                ("NEAREST EXPIRY", "nearest_expiry"),
                ("SPOT LTP", "ltp"),
                ("% CHNG", "p_change"),
            ],
        )
        return _csv_response(csv_bytes, "nse_fno_stocks_list.csv")

    total = len(enriched)
    start = (page - 1) * page_size
    return {
        "mode": mode,
        "session": get_market_session_info(),
        "counts": {
            "total": len(universe.fo_underlyings),
            "equity": sum(1 for x in universe.fo_underlyings if x["underlying_type"] == "EQUITY"),
            "index": sum(1 for x in universe.fo_underlyings if x["underlying_type"] == "INDEX"),
        },
        "pagination": {"page": page, "page_size": page_size, "total": total},
        "records": enriched[start : start + page_size],
    }


@app.post("/api/cache/refresh-avg-volumes")
async def refresh_avg_volumes(
    scope: str = Query("FO", pattern="^(FO|NIFTY50)$"),
    x_upstox_token: str | None = Header(default=None),
) -> dict:
    token = get_active_token(x_upstox_token)
    if not token:
        raise HTTPException(status_code=400, detail="Upstox access token is required to refresh live historical averages.")
    universe = await get_universe()
    instruments = select_universe_instruments(universe, scope)
    try:
        avg_map = await fetch_historical_avg_volumes(instruments, token, max_fetch=len(instruments))
        return {"refreshed": len(avg_map), "scope": scope}
    except Exception as exc:
        _handle_upstox_error(exc)
