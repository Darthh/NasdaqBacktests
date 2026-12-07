"""Download HistData.com NAS100 (NSXUSD) 1-minute bid bars and save one clean file.

HistData stamps bars in EST without daylight saving (fixed UTC-5). We convert to
New York time here so the backtest never has to think about it again.
Output: data/nas100_m1.pkl  (index = New York time, columns open/high/low/close)
"""
import io
import re
import sys
import time
import zipfile
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "nas100_m1.pkl"
PAGE = "https://www.histdata.com/download-free-forex-historical-data/?/ascii/1-minute-bar-quotes/nsxusd/{path}"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def download(year: int, month: int | None) -> Path:
    name = f"NSXUSD_{year}" + (f"{month:02d}" if month else "") + ".zip"
    dest = RAW / name
    if dest.exists() and dest.stat().st_size > 1000:
        return dest
    path = f"{year}/{month}" if month else f"{year}"
    page_url = PAGE.format(path=path)
    s = requests.Session()
    s.headers.update(UA)
    html = s.get(page_url, timeout=60).text
    fields = dict(re.findall(r'name="(tk|date|datemonth|platform|timeframe|fxpair)" id="\w+" value="([^"]*)"', html))
    if "tk" not in fields:
        raise RuntimeError(f"no download form on {page_url}")
    r = s.post("https://www.histdata.com/get.php", data=fields, headers={"Referer": page_url}, timeout=180)
    if r.status_code != 200 or not r.content.startswith(b"PK"):
        raise RuntimeError(f"{name}: HTTP {r.status_code}, {len(r.content)} bytes, not a zip")
    dest.write_bytes(r.content)
    print(f"  {name}: {len(r.content) / 1e6:.1f} MB", flush=True)
    time.sleep(1.0)  # be polite to a free service
    return dest


def parse(zip_path: Path) -> pd.DataFrame:
    with zipfile.ZipFile(zip_path) as z:
        csv = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        df = pd.read_csv(io.BytesIO(z.read(csv)), sep=";", header=None,
                         names=["ts", "open", "high", "low", "close", "vol"])
    t = pd.to_datetime(df["ts"], format="%Y%m%d %H%M%S")
    # EST fixed offset (UTC-5, no DST) -> UTC -> New York local time (tz-naive for speed)
    ny = (t + pd.Timedelta(hours=5)).dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)
    return pd.DataFrame({"open": df["open"], "high": df["high"], "low": df["low"], "close": df["close"]}
                        ).set_index(ny.rename("time"))


def main(last_year: int = 2026, last_month: int = 12) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    jobs = [(y, None) for y in range(2019, last_year)] + [(last_year, m) for m in range(1, last_month + 1)]
    frames = []
    for y, m in jobs:
        try:
            frames.append(parse(download(y, m)))
        except Exception as e:  # the current month may not be published yet
            print(f"  skip {y}{'-%02d' % m if m else ''}: {e}", flush=True)
    df = pd.concat(frames).sort_index()
    df = df[~df.index.duplicated(keep="last")].astype("float64")
    df.to_pickle(OUT)
    print(f"saved {len(df):,} bars {df.index[0]} -> {df.index[-1]} to {OUT}")


if __name__ == "__main__":
    main(*map(int, sys.argv[1:3]))
