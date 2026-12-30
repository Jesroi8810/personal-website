#!/usr/bin/env python3
"""Fetch daily open/high/low/close for the website watchlist and save it to prices.json.

Runs on GitHub Actions (see .github/workflows/update-prices.yml). The Twelve Data API key is
read from the TWELVE_DATA_KEY secret, so it never appears on the public website.
Uses only the Python standard library.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

KEY = os.environ.get("TWELVE_DATA_KEY", "").strip()
PAUSE = int(os.environ.get("PAUSE", "8"))  # free plan allows 8 requests per minute
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "prices.json")

# Website ticker -> Twelve Data symbol. To add or remove a ticker, edit here AND in the LIST in index.html.
SYMBOLS = {
    "SPY": "SPY", "QQQ": "QQQ", "AMD": "AMD", "NVDA": "NVDA", "TSLA": "TSLA",
    "ASML": "ASML", "TSM": "TSM", "XAUUSD": "XAU/USD", "BTC": "BTC/USD",
    "ETH": "ETH/USD", "XRP": "XRP/USD", "SOL": "SOL/USD", "XMR": "XMR/USD",
}


def fetch(symbol):
    query = urllib.parse.urlencode(
        {"symbol": symbol, "interval": "1day", "outputsize": 60, "apikey": KEY}
    )
    with urllib.request.urlopen("https://api.twelvedata.com/time_series?" + query, timeout=30) as resp:
        return json.load(resp)


def parse(data):
    values = data.get("values") or []
    if data.get("status") == "error" or not values:
        return None
    last = values[0]  # newest bar first
    return {
        "o": float(last["open"]), "h": float(last["high"]),
        "l": float(last["low"]), "c": float(last["close"]),
        "d": last["datetime"],
        "cl": [float(v["close"]) for v in reversed(values)],
    }


def main():
    if not KEY:
        sys.exit("TWELVE_DATA_KEY is not set (add it under Settings > Secrets and variables > Actions).")
    try:
        with open(OUT) as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}
    symbols = dict(old.get("symbols") or {})  # keep the last good data if a ticker fails
    ok = 0
    for i, (ticker, sym) in enumerate(SYMBOLS.items()):
        if i:
            time.sleep(PAUSE)
        for attempt in (1, 2):
            try:
                data = fetch(sym)
            except (urllib.error.URLError, ValueError, OSError) as exc:
                print(f"{ticker}: request failed ({type(exc).__name__})")
                break
            if data.get("code") == 429 and attempt == 1:
                print(f"{ticker}: rate limited, waiting 60s")
                time.sleep(60)
                continue
            row = parse(data)
            if row:
                symbols[ticker] = row
                ok += 1
                print(f"{ticker}: ok")
            else:
                print(f"{ticker}: no data ({data.get('code')})")
            break
    if not ok:
        sys.exit("No prices were updated.")
    if symbols != old.get("symbols"):  # only touch the file when something changed
        out = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "source": "Twelve Data", "symbols": symbols}
        with open(OUT, "w") as f:
            json.dump(out, f, separators=(",", ":"))
        print("prices.json updated")
    else:
        print("No changes")


if __name__ == "__main__":
    main()
