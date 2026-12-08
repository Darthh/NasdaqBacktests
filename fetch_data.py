"""Download HistData.com NAS100 (NSXUSD) 1-minute bid bars and save one clean file.

HistData stamps bars in UTC-5, or UTC-4 while Europe is on summer time (see histdata_to_ny).
We convert to New York time here so the backtest never has to think about it again.
HistData is missing whole hours on some sessions (most of Feb to Jul 2023). For each such
session, the UTC day is taken from Dukascopy USATECHIDXUSD bid minute bars, the same quotes.
Output: data/nas100_m1.pkl  (index = New York time, columns open/high/low/close)
"""
import io
import lzma
import re
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from backtest import MIN_CASH_MINUTES, full_sessions

ROOT = Path(__file__).parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "nas100_m1.pkl"
PAGE = "https://www.histdata.com/download-free-forex-historical-data/?/ascii/1-minute-bar-quotes/nsxusd/{path}"
DUKA = "https://datafeed.dukascopy.com/datafeed/USATECHIDXUSD/{y}/{m:02d}/{d:02d}/BID_candles_min_1.bi5"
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
    out = pd.DataFrame({"open": df["open"], "high": df["high"], "low": df["low"], "close": df["close"]}
                       ).set_index(histdata_to_ny(t).rename("time"))
    return out[out.index.notna()]


def histdata_to_ny(t: pd.Series) -> pd.Series:
    """HistData's NAS100 stamps are UTC-5, but UTC-4 while Europe is on summer time (from the last
    Sunday of March to the last Sunday of October): London clock time minus 5 hours. Checked bar for
    bar against Dukascopy's UTC feed. Returns tz-naive New York time; the weekend switch hours give NaT."""
    london = (t + pd.Timedelta(hours=5)).dt.tz_localize("Europe/London", ambiguous="NaT", nonexistent="NaT")
    return london.dt.tz_convert("America/New_York").dt.tz_localize(None)


def dukascopy_day(day: pd.Timestamp) -> pd.DataFrame:
    """One UTC day of Dukascopy USATECHIDXUSD bid minute bars in New York time, cached in data/raw/."""
    dest = RAW / "dukascopy" / f"USATECHIDXUSD_{day:%Y%m%d}.bi5"
    if not dest.exists():
        url = DUKA.format(y=day.year, m=day.month - 1, d=day.day)  # Dukascopy months count from 0
        for wait in (0, 5, 15, 30, 60, 120, 240, 300):  # the feed answers 503 or times out when asked too quickly
            time.sleep(wait)
            try:
                r = requests.get(url, headers=UA, timeout=30)
            except requests.RequestException as e:
                err = e
                continue
            if r.status_code == 200:
                break
            err = f"HTTP {r.status_code}"
        else:
            raise RuntimeError(f"{url}: {err}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(r.content)
        time.sleep(3.0)  # be polite to a free service
    raw = lzma.decompress(dest.read_bytes()) if dest.stat().st_size else b""
    a = np.frombuffer(raw, dtype=[("s", ">u4"), ("o", ">u4"), ("c", ">u4"), ("l", ">u4"), ("h", ">u4"), ("v", ">f4")])
    a = a[a["v"] > 0]  # idle minutes are padded with zero-volume copies of the last price
    t = (day + pd.to_timedelta(a["s"], unit="s")).tz_localize("UTC").tz_convert("America/New_York").tz_localize(None)
    return pd.DataFrame({"open": a["o"] / 1e3, "high": a["h"] / 1e3, "low": a["l"] / 1e3, "close": a["c"] / 1e3},
                        index=t.rename("time"))


def cash_minutes(df: pd.DataFrame, days: pd.DatetimeIndex) -> np.ndarray:
    t = df.index.values
    return np.searchsorted(t, (days + pd.Timedelta("16h")).values) - np.searchsorted(t, (days + pd.Timedelta("9h30min")).values)


def fill_gaps(df: pd.DataFrame) -> pd.DataFrame:
    """Replace each session HistData cannot trade by Dukascopy's bars for that UTC day, which hold the
    session and the night before it. HistData's NAS100 bars are Dukascopy's quotes, so the swap leaves no seam."""
    days = full_sessions(df.index[0].normalize() + pd.Timedelta(days=1), df.index[-1].normalize())
    bad = days[cash_minutes(df, days) < MIN_CASH_MINUTES]
    keep, swapped = np.ones(len(df), bool), []
    for day in bad:
        try:
            new = dukascopy_day(day)
        except Exception as e:
            print(f"  keep HistData for {day:%Y-%m-%d}: {e}", flush=True)
            continue
        if cash_minutes(new, pd.DatetimeIndex([day]))[0] < MIN_CASH_MINUTES:
            print(f"  {day:%Y-%m-%d}: Dukascopy is missing cash minutes too", flush=True)
            continue
        lo, hi = pd.DatetimeIndex([day, day + pd.Timedelta(days=1)]).tz_localize("UTC") \
            .tz_convert("America/New_York").tz_localize(None)
        keep &= (df.index < lo) | (df.index >= hi)
        swapped.append(new)
    print(f"  Dukascopy filled {len(swapped)} of {len(bad)} sessions HistData cannot trade", flush=True)
    return pd.concat([df[keep], *swapped]).sort_index()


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
    df = df[~df.index.duplicated(keep="last")]
    df = fill_gaps(df).astype("float64")
    df.to_pickle(OUT)
    print(f"saved {len(df):,} bars {df.index[0]} -> {df.index[-1]} to {OUT}")


if __name__ == "__main__":
    main(*map(int, sys.argv[1:3]))
