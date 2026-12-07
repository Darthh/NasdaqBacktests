"""Measure NAS100 bid/ask spread through the cash session from HistData tick files.

HistData's minute bars are bid-only, so the backtest builds the ask as bid + spread. This script
downloads one month of NSXUSD ticks per year (each about 45-60 MB), records the median spread in
every 5-minute slot from 09:30 to 15:55 New York, deletes the zip, and writes
data/spread_samples.json. Run: python fetch_spreads.py
"""
import io
import json
import re
import zipfile
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "spread_samples.json"
# September of each year; March 2023 was skipped because its ticks are missing whole cash-session hours
MONTHS = ["202009", "202109", "202209", "202309", "202409", "202509", "202609"]
PAGE = "https://www.histdata.com/download-free-forex-historical-data/?/ascii/tick-data-quotes/nsxusd/{y}/{m}"


def download(ym: str) -> Path:
    dest = RAW / f"NSXUSD_T_{ym}.zip"
    if dest.exists():
        return dest
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    url = PAGE.format(y=ym[:4], m=int(ym[4:]))
    fields = dict(re.findall(r'name="(tk|date|datemonth|platform|timeframe|fxpair)" id="\w+" value="([^"]*)"',
                             s.get(url, timeout=60).text))
    r = s.post("https://www.histdata.com/get.php", data=fields, headers={"Referer": url}, timeout=600)
    if not r.content.startswith(b"PK"):
        raise RuntimeError(f"{ym}: not a zip (HTTP {r.status_code}, {len(r.content)} bytes)")
    dest.write_bytes(r.content)
    return dest


def profile(zip_path: Path) -> dict:
    with zipfile.ZipFile(zip_path) as z:
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        df = pd.read_csv(io.BytesIO(z.read(name)), header=None, names=["ts", "bid", "ask", "v"])
    t = pd.to_datetime(df["ts"], format="%Y%m%d %H%M%S%f")
    # HistData stamps EST without daylight saving (UTC-5)
    df.index = (t + pd.Timedelta(hours=5)).dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)
    rth = df.between_time("09:30", "15:59")
    spread = rth["ask"] - rth["bid"]
    slot = (rth.index.hour * 60 + rth.index.minute - 570) // 5
    prof = spread.groupby(slot).median().reindex(range(78)).ffill().bfill()
    return dict(median=round(float(spread.median()), 3), price=round(float(rth["bid"].median()), 1),
                profile_5min=[round(float(v), 3) for v in prof.values])


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    out = json.loads(OUT.read_text()) if OUT.exists() else {}
    for ym in MONTHS:
        if ym in out:
            continue
        zp = download(ym)
        out[ym] = profile(zp)
        zp.unlink()
        OUT.write_text(json.dumps(out, indent=1))
        p = out[ym]["profile_5min"]
        print(f"{ym}: median {out[ym]['median']} pts, 09:30 slot {p[0]}, 15:55 slot {p[-1]}", flush=True)


if __name__ == "__main__":
    main()
