"""Download HistData.com NAS100 (NSXUSD) 1-minute bid bars and save one clean file.

HistData stamps bars in UTC-5, or UTC-4 while Europe is on summer time (see histdata_to_ny).
We convert to New York time here so the backtest never has to think about it again.
HistData is missing whole hours on some sessions (most of Feb to Jul 2023) and publishes weeks late.
For each such session, and every day after HistData's last bar, the UTC day is taken from Dukascopy
USATECHIDXUSD bid minute bars, the same quotes. Dukascopy throttles its free feed: expect hours, not minutes.
If Dukascopy's ticks from huggingface.co/datasets/CarlosSilva1/ustech-ticks (CC-BY-4.0) are downloaded to
data/raw/ustech-ticks/, a session they cover whole is built from them instead of waiting on the feed.
Output: data/nas100_m1.pkl  (index = New York time, columns open/high/low/close)
        data/sources.json   (which sessions came from Dukascopy, which of those from the ticks, which are short
                             in both feeds, and which UTC days are still pending)
Run: python fetch_data.py             (fetches pending days from the feed, about one a minute)
     python fetch_data.py --no-feed   (no waiting: uses what is cached, lists the rest as pending)
"""
import functools
import io
import json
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
SOURCES = ROOT / "data" / "sources.json"  # which sessions came from Dukascopy (committed, read by verify.py)
PAGE = "https://www.histdata.com/download-free-forex-historical-data/?/ascii/1-minute-bar-quotes/nsxusd/{path}"
TICKS = RAW / "ustech-ticks"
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


def duka_file(day: pd.Timestamp) -> Path:
    return RAW / "dukascopy" / f"USATECHIDXUSD_{day:%Y%m%d}.bi5"


def ny_bounds(day: pd.Timestamp) -> pd.DatetimeIndex:
    """Start and end of one UTC day in New York time."""
    return pd.DatetimeIndex([day, day + pd.Timedelta(days=1)]).tz_localize("UTC").tz_convert("America/New_York").tz_localize(None)


@functools.lru_cache(maxsize=1)  # days are filled in date order, so one month at a time
def tick_month(year: int, month: int) -> pd.DataFrame | None:
    """1-minute bid bars in New York time from one month of the Hugging Face ticks, or None if not downloaded."""
    files = sorted((TICKS / f"year={year}" / f"month={month:02d}").glob("*.parquet"))
    if not files:
        return None
    t = pd.concat([pd.read_parquet(p, columns=["timestamp", "bid_price"]) for p in files]).sort_values("timestamp", kind="stable")
    g = t["bid_price"].groupby(t["timestamp"].dt.floor("min"))
    b = pd.DataFrame({"open": g.first(), "high": g.max(), "low": g.min(), "close": g.last()})
    b.index = b.index.tz_localize("UTC").tz_convert("America/New_York").tz_localize(None).rename("time")
    return b


def ticks_day(day: pd.Timestamp) -> pd.DataFrame | None:
    """One UTC session day from the local ticks, or None if they are not downloaded or miss cash minutes."""
    b = tick_month(day.year, day.month)
    if b is None:
        return None
    lo, hi = ny_bounds(day)
    b = b[(b.index >= lo) & (b.index < hi)]
    return b if cash_minutes(b, pd.DatetimeIndex([day]))[0] >= MIN_CASH_MINUTES else None


def dukascopy_day(day: pd.Timestamp) -> pd.DataFrame:
    """One UTC day of Dukascopy USATECHIDXUSD bid minute bars in New York time, cached in data/raw/."""
    dest = duka_file(day)
    if not dest.exists():
        url = DUKA.format(y=day.year, m=day.month - 1, d=day.day)  # Dukascopy months count from 0
        # the feed allows a short burst, then about one day a minute, and answers 503 when asked too quickly
        for wait in (0, 60, 90, 120, 180, 300, 300, 600, 600):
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
        time.sleep(55.0)  # stay under the feed's rate instead of bouncing off it
    raw = lzma.decompress(dest.read_bytes()) if dest.stat().st_size else b""
    a = np.frombuffer(raw, dtype=[("s", ">u4"), ("o", ">u4"), ("c", ">u4"), ("l", ">u4"), ("h", ">u4"), ("v", ">f4")])
    a = a[a["v"] > 0]  # idle minutes are padded with zero-volume copies of the last price
    t = (day + pd.to_timedelta(a["s"], unit="s")).tz_localize("UTC").tz_convert("America/New_York").tz_localize(None)
    return pd.DataFrame({"open": a["o"] / 1e3, "high": a["h"] / 1e3, "low": a["l"] / 1e3, "close": a["c"] / 1e3},
                        index=t.rename("time"))


def cash_minutes(df: pd.DataFrame, days: pd.DatetimeIndex) -> np.ndarray:
    t = df.index.values
    return np.searchsorted(t, (days + pd.Timedelta("16h")).values) - np.searchsorted(t, (days + pd.Timedelta("9h30min")).values)


def fill_gaps(df: pd.DataFrame, end: pd.Timestamp | None = None, feed: bool = True) -> pd.DataFrame:
    """Replace each session HistData cannot trade by Dukascopy's bars for that UTC day, which hold the
    session and the night before it. HistData's NAS100 bars are Dukascopy's quotes, so the swap leaves no seam.
    HistData also publishes weeks late, so every UTC day from its last bar to `end` (default: yesterday, UTC)
    comes from Dukascopy too. feed=False uses only days already fetched or in the local ticks and lists the
    rest in sources.json as pending_dukascopy, for a later run with the feed."""
    end = end or pd.Timestamp.now("UTC").tz_localize(None).normalize() - pd.Timedelta(days=1)
    last = df.index[-1].tz_localize("America/New_York").tz_convert("UTC").tz_localize(None).normalize()
    days = full_sessions(df.index[0].normalize() + pd.Timedelta(days=1), end)
    bad = days[(cash_minutes(df, days) < MIN_CASH_MINUTES) & (days < last)]
    tail = pd.date_range(last, end)
    tail = tail[tail.dayofweek != 5]  # no quotes on a Saturday (UTC)
    keep, swapped, filled, from_ticks, pending, short = np.ones(len(df), bool), [], [], [], [], []
    for day in bad.append(tail):
        session = day in days
        new = None if duka_file(day).exists() else ticks_day(day)  # a day already fetched keeps Dukascopy's candles
        if new is not None:
            from_ticks.append(f"{day:%Y-%m-%d}")
        elif not feed and not duka_file(day).exists():
            pending.append(f"{day:%Y-%m-%d}")
            continue
        else:
            try:
                new = dukascopy_day(day)
            except Exception as e:
                print(f"  keep HistData for {day:%Y-%m-%d}: {e}", flush=True)
                pending.append(f"{day:%Y-%m-%d}")
                continue
        if session and cash_minutes(new, pd.DatetimeIndex([day]))[0] < MIN_CASH_MINUTES:
            print(f"  {day:%Y-%m-%d}: Dukascopy is missing cash minutes too", flush=True)
            short.append(f"{day:%Y-%m-%d}")
            continue
        lo, hi = ny_bounds(day)
        keep &= (df.index < lo) | (df.index >= hi)
        swapped.append(new)
        if session:
            filled.append(f"{day:%Y-%m-%d}")
    print(f"  Dukascopy filled {len(filled)} of {len(bad) + tail.isin(days).sum()} sessions HistData cannot trade "
          f"({len(bad)} with gaps, {tail.isin(days).sum()} after HistData's last bar on {df.index[-1]:%Y-%m-%d}); "
          f"{len(from_ticks)} of them built from the Hugging Face ticks; {len(short)} short in Dukascopy too; "
          f"{len(pending)} UTC days still to fetch from the feed", flush=True)
    SOURCES.write_text(json.dumps(dict(
        histdata_last_bar=str(df.index[-1]), dukascopy_sessions=filled, tick_sessions=from_ticks,
        histdata_gap_sessions=[f"{d:%Y-%m-%d}" for d in bad],
        dukascopy_short_sessions=short,  # missing cash minutes in both feeds: not traded
        pending_dukascopy=pending,  # UTC days not fetched yet (run python fetch_data.py with the feed)
    ), indent=1))
    return pd.concat([df[keep], *swapped]).sort_index()


def main(last_year: int = 2026, last_month: int = 12, feed: bool = True) -> None:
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
    df = fill_gaps(df, feed=feed).astype("float64")
    df.to_pickle(OUT)
    print(f"saved {len(df):,} bars {df.index[0]} -> {df.index[-1]} to {OUT}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--no-feed"]  # --no-feed: don't wait on Dukascopy's throttled feed
    main(*map(int, args[:2]), feed="--no-feed" not in sys.argv)
