import csv
import hashlib
import io
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from app.config import settings
from app.instruments import InstrumentUniverse, NIFTY50_SYMBOLS
from app.upstox_client import fetch_historical_avg_volumes, fetch_quotes_batch

IST = ZoneInfo("Asia/Kolkata")

# Short-lived in-memory quote cache: (cache_key) -> (timestamp, quotes_dict)
_quote_cache: dict[str, tuple[float, dict[str, dict]]] = {}


def get_market_session_info() -> dict:
    now_ist = datetime.now(IST)
    hhmm = now_ist.hour * 100 + now_ist.minute
    weekday = now_ist.weekday()  # 0=Mon, 6=Sun

    if weekday >= 5:
        status = "Market Closed (Weekend)"
        pre_open_status = "Pre-Open Order Collection Closed"
    elif 900 <= hhmm < 908:
        status = "Pre-Open Order Collection"
        pre_open_status = "Pre-Open Order Collection Open"
    elif 908 <= hhmm < 915:
        status = "Pre-Open Order Matching"
        pre_open_status = "Pre-Open Order Collection Closed"
    elif 915 <= hhmm <= 1530:
        status = "Market Open"
        pre_open_status = "Pre-Open Order Collection Closed"
    else:
        status = "Market Closed"
        pre_open_status = "Pre-Open Order Collection Closed"

    return {
        "as_on": now_ist.strftime("%d-%b-%Y %H:%M:%S IST"),
        "market_status": status,
        "pre_open_status": pre_open_status,
    }


def _seed_float(key: str, salt: str, low: float, high: float) -> float:
    digest = hashlib.md5(f"{key}:{salt}".encode("utf-8")).hexdigest()
    ratio = int(digest[:8], 16) / 0xFFFFFFFF
    return low + ratio * (high - low)


def _demo_quote_and_avg(inst: dict) -> tuple[dict, dict]:
    sym = inst["symbol"]
    base_price = round(_seed_float(sym, "price", 45.0, 3800.0), 2)
    # Give ~55% advances, ~40% declines, ~5% unchanged for realistic breadth
    roll = _seed_float(sym, "dir", 0.0, 1.0)
    if roll < 0.05:
        pct = 0.0
    elif roll < 0.56:
        pct = round(_seed_float(sym, "chg_up", 0.15, 11.5), 2)
    else:
        pct = -round(_seed_float(sym, "chg_dn", 0.15, 9.8), 2)

    prev_close = base_price
    ltp = round(prev_close * (1.0 + pct / 100.0), 2)
    net_change = round(ltp - prev_close, 2)
    open_p = round(prev_close * (1.0 + (pct * 0.45) / 100.0), 2)
    high_p = round(max(open_p, ltp) * 1.012, 2)
    low_p = round(min(open_p, ltp) * 0.988, 2)

    avg_1w = int(_seed_float(sym, "avg1w", 8_000, 1_800_000))
    avg_2w = int(avg_1w * _seed_float(sym, "avg2w_r", 0.85, 1.25))
    # Create some realistic volume spurts
    spurt_roll = _seed_float(sym, "spurt", 0.0, 1.0)
    if spurt_roll > 0.97:
        mult = _seed_float(sym, "mult_hi", 15.0, 140.0)
    elif spurt_roll > 0.88:
        mult = _seed_float(sym, "mult_md", 3.0, 14.9)
    else:
        mult = _seed_float(sym, "mult_lo", 0.35, 2.8)
    volume = max(100, int(avg_1w * mult))

    quote = {
        "instrument_token": inst["instrument_key"],
        "symbol": sym,
        "last_price": ltp,
        "net_change": net_change,
        "volume": volume,
        "average_price": round((open_p + ltp) / 2.0, 2),
        "ohlc": {
            "open": open_p,
            "high": high_p,
            "low": low_p,
            "close": prev_close,
        },
        "total_buy_quantity": int(volume * 0.18),
        "total_sell_quantity": int(volume * 0.14),
    }
    avg = {
        "avg_1w_volume": float(avg_1w),
        "avg_2w_volume": float(avg_2w),
    }
    return quote, avg


async def get_quotes_for_instruments(
    instruments: list[dict],
    token: str,
    cache_namespace: str,
) -> tuple[dict[str, dict], str]:
    if not token:
        demo_quotes = {}
        for inst in instruments:
            q, _ = _demo_quote_and_avg(inst)
            demo_quotes[inst["instrument_key"]] = q
        return demo_quotes, "demo"

    cache_key = f"{cache_namespace}:{token[-8:]}"
    cached = _quote_cache.get(cache_key)
    if cached and (time.time() - cached[0]) < settings.cache_ttl_seconds:
        return cached[1], "upstox"

    keys = [inst["instrument_key"] for inst in instruments if inst.get("instrument_key")]
    quotes = await fetch_quotes_batch(keys, token)
    _quote_cache[cache_key] = (time.time(), quotes)
    return quotes, "upstox"


async def get_avg_volumes_for_instruments(
    instruments: list[dict],
    token: str,
    max_fetch: int = 250,
) -> dict[str, dict]:
    if not token:
        return {inst["instrument_key"]: _demo_quote_and_avg(inst)[1] for inst in instruments}
    return await fetch_historical_avg_volumes(instruments, token, max_fetch=max_fetch)


def normalize_quote_row(
    inst: dict,
    quote: dict | None,
    avg: dict | None = None,
    is_fo: bool = False,
) -> dict:
    q = quote or {}
    ohlc = q.get("ohlc") or {}
    ltp = float(q.get("last_price") or 0.0)
    prev_close = float(ohlc.get("close") or 0.0)
    net_change = float(q.get("net_change") or 0.0)

    # Fallback calculation if prev_close is missing or net_change is zero when ltp != prev_close
    if prev_close == 0.0 and ltp and net_change:
        prev_close = round(ltp - net_change, 2)
    elif net_change == 0.0 and ltp and prev_close:
        net_change = round(ltp - prev_close, 2)

    p_change = round((net_change / prev_close) * 100.0, 2) if prev_close > 0 else 0.0
    volume = int(q.get("volume") or 0)
    avg_price = float(q.get("average_price") or ltp or 0.0)
    turnover_inr = round(volume * avg_price, 2)

    avg_1w = float((avg or {}).get("avg_1w_volume") or 0.0)
    avg_2w = float((avg or {}).get("avg_2w_volume") or 0.0)
    times_1w = round(volume / avg_1w, 2) if avg_1w > 0 else 0.0
    times_2w = round(volume / avg_2w, 2) if avg_2w > 0 else 0.0

    direction = "UNCHANGED"
    if net_change > 0:
        direction = "ADVANCE"
    elif net_change < 0:
        direction = "DECLINE"

    return {
        "symbol": inst["symbol"],
        "name": inst["name"],
        "instrument_key": inst["instrument_key"],
        "board": inst.get("board", "MAIN"),
        "is_fo": is_fo,
        "ltp": round(ltp, 2),
        "prev_close": round(prev_close, 2),
        "open": round(float(ohlc.get("open") or 0.0), 2),
        "high": round(float(ohlc.get("high") or 0.0), 2),
        "low": round(float(ohlc.get("low") or 0.0), 2),
        "change": round(net_change, 2),
        "p_change": p_change,
        "direction": direction,
        "volume": volume,
        "turnover_inr": turnover_inr,
        "turnover_lakhs": round(turnover_inr / 100_000, 2),
        "turnover_cr": round(turnover_inr / 10_000_000, 2),
        "avg_1w_volume": round(avg_1w, 0),
        "times_1w": times_1w,
        "avg_2w_volume": round(avg_2w, 0),
        "times_2w": times_2w,
        "buy_qty": int(q.get("total_buy_quantity") or 0),
        "sell_qty": int(q.get("total_sell_quantity") or 0),
    }


def select_universe_instruments(universe: InstrumentUniverse, category: str) -> list[dict]:
    cat = category.upper()
    if cat == "NIFTY50":
        return [inst for inst in universe.eq_list if inst["symbol"] in NIFTY50_SYMBOLS]
    if cat == "FO":
        return [inst for inst in universe.eq_list if inst["instrument_key"] in universe.fo_equity_keys]
    if cat == "SME":
        return universe.sme_list
    return universe.eq_list


def rows_to_csv_bytes(rows: list[dict], columns: list[tuple[str, str]]) -> bytes:
    """Serialize rows to CSV using (header_label, dict_key) pairs."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([label for label, _ in columns])
    for row in rows:
        writer.writerow([row.get(key, "") for _, key in columns])
    return buf.getvalue().encode("utf-8")
