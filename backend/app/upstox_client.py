import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import httpx
from app.config import settings
from app.storage import get_cached_avg_volumes, upsert_avg_volumes

IST = ZoneInfo("Asia/Kolkata")
UPSTOX_API_BASE = "https://api.upstox.com/v2"


class UpstoxAuthError(Exception):
    pass


class UpstoxAPIError(Exception):
    pass


def _auth_headers(token: str) -> dict[str, str]:
    return {
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
    }


async def verify_token(token: str) -> dict:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            f"{UPSTOX_API_BASE}/user/profile",
            headers=_auth_headers(token),
        )
        if resp.status_code == 401:
            raise UpstoxAuthError("Invalid or expired Upstox access token.")
        resp.raise_for_status()
        return resp.json().get("data", {})


async def exchange_auth_code(code: str) -> str:
    if not settings.upstox_api_key or not settings.upstox_api_secret:
        raise UpstoxAPIError("UPSTOX_API_KEY and UPSTOX_API_SECRET must be configured in .env")
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            f"{UPSTOX_API_BASE}/login/authorization/token",
            headers={
                "accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={
                "code": code,
                "client_id": settings.upstox_api_key,
                "client_secret": settings.upstox_api_secret,
                "redirect_uri": settings.upstox_redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        if resp.status_code >= 400:
            raise UpstoxAPIError(f"OAuth token exchange failed: {resp.text}")
        return resp.json()["access_token"]


async def fetch_quotes_batch(instrument_keys: list[str], token: str) -> dict[str, dict]:
    """Fetch full market quotes from Upstox v2 in chunks of 500 instruments."""
    if not instrument_keys:
        return {}

    quotes_by_key: dict[str, dict] = {}
    headers = _auth_headers(token)

    async with httpx.AsyncClient(timeout=20.0) as client:
        chunks = [instrument_keys[i : i + 500] for i in range(0, len(instrument_keys), 500)]
        sem = asyncio.Semaphore(5)

        async def _fetch_chunk(chunk: list[str]) -> dict[str, dict]:
            async with sem:
                resp = await client.get(
                    f"{UPSTOX_API_BASE}/market-quote/quotes",
                    params={"instrument_key": ",".join(chunk)},
                    headers=headers,
                )
                if resp.status_code == 401:
                    raise UpstoxAuthError("Upstox access token expired or unauthorized (401).")
                if resp.status_code >= 400:
                    raise UpstoxAPIError(f"Upstox quotes error {resp.status_code}: {resp.text[:300]}")
                payload = resp.json()
                return payload.get("data", {})

        results = await asyncio.gather(*[_fetch_chunk(c) for c in chunks])
        for chunk_data in results:
            for item in chunk_data.values():
                key = item.get("instrument_token")
                if key:
                    quotes_by_key[key] = item

    return quotes_by_key


async def fetch_historical_avg_volumes(
    instruments: list[dict],
    token: str,
    max_fetch: int = 250,
) -> dict[str, dict]:
    """
    Compute 1-week (5 trading days) and 2-week (10 trading days) average volume
    from Upstox daily historical candles, cached per trading day in SQLite.
    """
    today_ist = datetime.now(IST).date()
    trade_date = today_ist.isoformat()
    keys = [inst["instrument_key"] for inst in instruments if inst.get("instrument_key")]

    cached = get_cached_avg_volumes(keys, trade_date)
    missing = [inst for inst in instruments if inst.get("instrument_key") not in cached]
    if not missing:
        return cached

    to_fetch = missing[:max_fetch]
    to_date = (today_ist - timedelta(days=1)).isoformat()
    from_date = (today_ist - timedelta(days=28)).isoformat()
    headers = _auth_headers(token)
    sem = asyncio.Semaphore(settings.historical_refresh_concurrency)

    new_records: list[dict] = []

    async with httpx.AsyncClient(timeout=15.0) as client:
        async def _fetch_one(inst: dict) -> None:
            key = inst["instrument_key"]
            sym = inst["symbol"]
            encoded_key = key.replace("|", "%7C")
            url = f"{UPSTOX_API_BASE}/historical-candle/{encoded_key}/day/{to_date}/{from_date}"
            async with sem:
                resp = await client.get(url, headers=headers)
                if resp.status_code == 401:
                    raise UpstoxAuthError("Upstox access token expired or unauthorized (401).")
                if resp.status_code != 200:
                    return
                candles = resp.json().get("data", {}).get("candles", [])
                # Upstox returns newest candle first: [timestamp, open, high, low, close, volume, oi]
                volumes = [float(c[5]) for c in candles if len(c) >= 6 and c[5] is not None]
                if not volumes:
                    return
                w1 = volumes[:5]
                w2 = volumes[:10]
                rec = {
                    "instrument_key": key,
                    "symbol": sym,
                    "trade_date": trade_date,
                    "avg_1w_volume": round(sum(w1) / len(w1), 2),
                    "avg_2w_volume": round(sum(w2) / len(w2), 2),
                    "sample_days_1w": len(w1),
                    "sample_days_2w": len(w2),
                }
                new_records.append(rec)

        await asyncio.gather(*[_fetch_one(inst) for inst in to_fetch])

    if new_records:
        upsert_avg_volumes(new_records)
        for rec in new_records:
            cached[rec["instrument_key"]] = rec

    return cached
