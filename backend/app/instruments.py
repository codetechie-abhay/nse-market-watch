import asyncio
import gzip
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
import httpx
from app.config import DATA_DIR

NSE_INSTRUMENTS_URL = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"
CACHE_FILE = DATA_DIR / "nse_instruments_cache.json"
CACHE_MAX_AGE_SECONDS = 12 * 3600  # 12 hours

NIFTY50_SYMBOLS = {
    "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "ASIANPAINT", "AXISBANK",
    "BAJAJ-AUTO", "BAJFINANCE", "BAJAJFINSV", "BEL", "BHARTIARTL",
    "BPCL", "BRITANNIA", "CIPLA", "COALINDIA", "DRREDDY",
    "EICHERMOT", "GRASIM", "HCLTECH", "HDFCBANK", "HDFCLIFE",
    "HEROMOTOCO", "HINDALCO", "HINDUNILVR", "ICICIBANK", "INDUSINDBK",
    "INFY", "ITC", "JSWSTEEL", "KOTAKBANK", "LT",
    "M&M", "MARUTI", "NESTLEIND", "NTPC", "ONGC",
    "POWERGRID", "RELIANCE", "SBILIFE", "SBIN", "SHRIRAMFIN",
    "SUNPHARMA", "TATACONSUM", "TATAMOTORS", "TATASTEEL", "TCS",
    "TECHM", "TITAN", "TRENT", "ULTRACEMCO", "WIPRO",
}


@dataclass
class InstrumentUniverse:
    eq_list: list[dict] = field(default_factory=list)
    sme_list: list[dict] = field(default_factory=list)
    fo_underlyings: list[dict] = field(default_factory=list)
    fo_equity_keys: set[str] = field(default_factory=set)
    by_key: dict[str, dict] = field(default_factory=dict)
    by_symbol: dict[str, dict] = field(default_factory=dict)
    loaded_at: float = 0.0


_universe: InstrumentUniverse | None = None
_lock = asyncio.Lock()


def _parse_instruments(raw_items: list[dict]) -> InstrumentUniverse:
    eq_list: list[dict] = []
    sme_list: list[dict] = []
    by_key: dict[str, dict] = {}
    by_symbol: dict[str, dict] = {}
    fo_map: dict[str, dict] = {}

    for item in raw_items:
        segment = item.get("segment")
        inst_type = item.get("instrument_type")

        if segment == "NSE_EQ" and inst_type in ("EQ", "SM"):
            rec = {
                "instrument_key": item.get("instrument_key", ""),
                "symbol": item.get("trading_symbol", ""),
                "name": item.get("name", ""),
                "isin": item.get("isin", ""),
                "lot_size": item.get("lot_size", 1),
                "tick_size": item.get("tick_size", 0.05),
                "board": "MAIN" if inst_type == "EQ" else "SME",
            }
            if inst_type == "EQ":
                eq_list.append(rec)
            else:
                sme_list.append(rec)
            by_key[rec["instrument_key"]] = rec
            if rec["symbol"]:
                by_symbol[rec["symbol"]] = rec

        elif segment == "NSE_FO" and inst_type in ("FUT", "CE", "PE"):
            u_sym = item.get("underlying_symbol") or ""
            u_key = item.get("underlying_key") or ""
            u_type = item.get("underlying_type") or "EQUITY"
            if not u_sym:
                continue

            entry = fo_map.get(u_sym)
            if entry is None:
                entry = {
                    "symbol": u_sym,
                    "name": item.get("name") or u_sym,
                    "underlying_key": u_key,
                    "underlying_type": u_type,
                    "lot_size": item.get("lot_size") or 0,
                    "freeze_quantity": item.get("freeze_quantity") or 0,
                    "tick_size": item.get("tick_size") or 0.05,
                    "futures_count": 0,
                    "options_count": 0,
                    "nearest_expiry_ms": item.get("expiry"),
                }
                fo_map[u_sym] = entry

            if inst_type == "FUT":
                entry["futures_count"] += 1
                # Prefer FUT contract's name/lot_size if available
                if item.get("name"):
                    entry["name"] = item["name"]
                if item.get("lot_size"):
                    entry["lot_size"] = item["lot_size"]
            else:
                entry["options_count"] += 1

            exp = item.get("expiry")
            if exp and (entry["nearest_expiry_ms"] is None or exp < entry["nearest_expiry_ms"]):
                entry["nearest_expiry_ms"] = exp

    fo_underlyings = sorted(fo_map.values(), key=lambda x: x["symbol"])
    fo_equity_keys = {
        x["underlying_key"]
        for x in fo_underlyings
        if x["underlying_type"] == "EQUITY" and x["underlying_key"]
    }

    eq_list.sort(key=lambda x: x["symbol"])
    sme_list.sort(key=lambda x: x["symbol"])

    return InstrumentUniverse(
        eq_list=eq_list,
        sme_list=sme_list,
        fo_underlyings=fo_underlyings,
        fo_equity_keys=fo_equity_keys,
        by_key=by_key,
        by_symbol=by_symbol,
        loaded_at=time.time(),
    )


async def get_universe(force_refresh: bool = False) -> InstrumentUniverse:
    global _universe
    if (
        not force_refresh
        and _universe is not None
        and (time.time() - _universe.loaded_at) < CACHE_MAX_AGE_SECONDS
    ):
        return _universe

    async with _lock:
        if (
            not force_refresh
            and _universe is not None
            and (time.time() - _universe.loaded_at) < CACHE_MAX_AGE_SECONDS
        ):
            return _universe

        if (
            not force_refresh
            and CACHE_FILE.exists()
            and (time.time() - CACHE_FILE.stat().st_mtime) < CACHE_MAX_AGE_SECONDS
        ):
            raw = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            _universe = _parse_instruments(raw)
            return _universe

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(
                NSE_INSTRUMENTS_URL,
                headers={"User-Agent": "Mozilla/5.0"},
            )
            resp.raise_for_status()
            decompressed = gzip.decompress(resp.content).decode("utf-8")
            CACHE_FILE.write_text(decompressed, encoding="utf-8")
            raw = json.loads(decompressed)
            _universe = _parse_instruments(raw)
            return _universe
