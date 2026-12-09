"""NAS100 noise-filtered intraday trend strategy: an independent rebuild from the video's rules.

Rules (from the video):
  Signal  : completed M5 bid candle, overnight history included
            long  = close > EMA16, EMA16 > EMA16 three bars ago, close > prior 8-bar high,
                    ER20 > 0.40, close > upper noise boundary   (shorts mirrored)
  Noise   : m = mean |close(t)/open(09:30) - 1| over the previous 14 full sessions at the same clock time
            upper = max(O, P) * (1 + m), lower = min(O, P) * (1 - m)
  Entry   : market order at the first quote after the signal, window 09:40 <= t < 15:00 New York
  Stops   : initial 2 x ATR14 (simple average TR); trail 3.5 x current ATR14 behind the post-entry
            bid extreme, updated on M5 boundaries, only tightens. Long stops fill on bid, short on ask.
  Exit    : 15:55 New York at the first quote. One position at a time; rearm after a close inside
            the channel while flat, or on a new date. Full NYSE sessions only.
  Costs   : bid/ask spread + 0.25 index points adverse slippage per fill, 1R = initial stop distance.

Our data is HistData M1 *bid* bars, so ask = bid + `spread`: by default the median cash-session
spread measured from HistData's own bid/ask ticks for that year (data/spread_samples.json).
Days missing more than 5 of their 390 cash-session minutes are not traded (data gaps).
"""
from __future__ import annotations

import json

import pickle
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
M1_FILE = ROOT / "data" / "nas100_m1.pkl"
PREP_FILE = ROOT / "data" / "prepared.pkl"
SLOTS = 78  # M5 closes from 09:35 to 16:00
FIRST_SLOT = 9 * 60 + 35  # minute of day of slot 0's close


@dataclass(frozen=True)
class Params:
    ema: int = 16
    ema_slope_bars: int = 3
    breakout: int = 8
    er_period: int = 20
    er_min: float = 0.40
    atr_period: int = 14
    stop_atr: float = 2.0
    trail_atr: float = 3.5        # 0 = no trail (initial stop + session exit)
    breakeven_r: float = 0.0      # 0 = off
    noise_lookback: int = 14
    noise_width: float = 1.0      # multiplier on m
    use_noise: bool = True
    use_er: bool = True
    use_ema: bool = True
    strict_history: bool = False  # True: skip a slot if any of the 14 sessions lacks it (PDF-literal on a gappy feed)
    window_start: str = "09:40"
    window_end: str = "15:00"
    exit_time: str = "15:55"
    spread: float = -1.0          # index points, ask = bid + spread; -1 = measured HistData median for the year
    slippage: float = 0.25        # index points per fill, adverse
    random_seed: int = -1         # >= 0: random direction at each qualifying signal (control run)


def _minute(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


# ---------------------------------------------------------------- data preparation (run once)

def full_sessions(start, end) -> pd.DatetimeIndex:
    import pandas_market_calendars as mcal
    sch = mcal.get_calendar("XNYS").schedule(start_date=start, end_date=end)
    o = sch.market_open.dt.tz_convert("America/New_York")
    c = sch.market_close.dt.tz_convert("America/New_York")
    full = (o.dt.hour == 9) & (o.dt.minute == 30) & (c.dt.hour == 16) & (c.dt.minute == 0)
    return pd.DatetimeIndex(sch.index[full])


def prepare() -> dict:
    m1 = pd.read_pickle(M1_FILE)
    g = m1.resample("5min", label="right", closed="left")
    m5 = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                       "close": g["close"].last(), "n": g["close"].count()})
    m5 = m5[m5["n"] > 0]

    to_min = lambda idx: (idx.values.astype("datetime64[m]").astype(np.int64))
    t1, e5 = to_min(m1.index), to_min(m5.index)

    days = full_sessions(m1.index[0].normalize() + pd.Timedelta(days=1), m1.index[-1].normalize())
    day0 = days.values.astype("datetime64[m]").astype(np.int64)
    slot_end = day0[:, None] + FIRST_SLOT + 5 * np.arange(SLOTS)[None, :]
    pos = np.searchsorted(e5, slot_end).clip(max=len(e5) - 1)
    J = np.where(e5[pos] == slot_end, pos, -1)                       # M5 index per (day, slot)
    C = np.where(J >= 0, m5["close"].values[J.clip(min=0)], np.nan)  # slot closes

    open_t = day0 + 9 * 60 + 30
    p = np.searchsorted(t1, open_t).clip(max=len(t1) - 1)
    O = np.where(t1[p] == open_t, m1["open"].values[p], np.nan)      # today's 09:30 open
    close16 = C[:, -1]                                                # M5 close at 16:00 = cash close
    P = np.r_[np.nan, close16[:-1]]                                   # previous full session's close
    rth_n = np.searchsorted(t1, day0 + 16 * 60) - np.searchsorted(t1, open_t)  # cash-session minutes

    prep = dict(
        days=days, day0=day0, J=J, O=O, P=P, move=np.abs(C / O[:, None] - 1.0), C=C, rth_n=rth_n,
        t1=t1, o1=m1["open"].values, h1=m1["high"].values, l1=m1["low"].values, c1=m1["close"].values,
        e5=e5, o5=m5["open"].values, h5=m5["high"].values, l5=m5["low"].values, c5=m5["close"].values,
        n5=m5["n"].values,
    )
    bucket_end = (t1 // 5) * 5 + 5
    prep["m5_of_m1"] = np.searchsorted(e5, bucket_end)
    with open(PREP_FILE, "wb") as f:
        pickle.dump(prep, f, protocol=pickle.HIGHEST_PROTOCOL)
    return prep


_PREP: dict | None = None  # pickle is safe here: prepared.pkl is only ever written by prepare() above


def load() -> dict:
    global _PREP
    if _PREP is None:
        if not PREP_FILE.exists() or PREP_FILE.stat().st_mtime < Path(__file__).stat().st_mtime \
                or PREP_FILE.stat().st_mtime < M1_FILE.stat().st_mtime:
            _PREP = prepare()
        else:
            with open(PREP_FILE, "rb") as f:
                _PREP = pickle.load(f)
    return _PREP


SPREAD_FILE = ROOT / "data" / "spread_samples.json"


def spread_profiles() -> dict[int, np.ndarray]:
    """Median spread per 5-minute bucket of the cash session (09:30..15:55), measured from one
    month of HistData bid/ask ticks per year. On the corrected clock it is nearly flat through the session."""
    samples = json.loads(SPREAD_FILE.read_text())
    by_year = {int(k[:4]): np.asarray(v["profile_5min"]) for k, v in samples.items()}
    years = sorted(by_year)
    # a year without a sample (2019 warm-up) borrows the nearest sampled year
    return {y: by_year[min(years, key=lambda s: abs(s - y))] for y in range(2019, 2031)}


MIN_CASH_MINUTES = 385  # a session missing more than 5 of its 390 cash minutes is not traded


def clean_day(d: dict) -> np.ndarray:
    return d["rth_n"] >= MIN_CASH_MINUTES


# ---------------------------------------------------------------- indicators

def indicators(d: dict, p: Params) -> dict:
    c = pd.Series(d["c5"])
    h, l = d["h5"], d["l5"]
    ema = c.ewm(span=p.ema, adjust=False).mean().values
    prev_c = np.r_[np.nan, d["c5"][:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - prev_c), np.abs(l - prev_c)]), axis=0)
    atr = pd.Series(tr).rolling(p.atr_period).mean().values
    diff = np.abs(c.diff()).rolling(p.er_period).sum().values
    er = np.abs(c.diff(p.er_period)).values / diff
    hh = pd.Series(h).rolling(p.breakout).max().shift(1).values
    ll = pd.Series(l).rolling(p.breakout).min().shift(1).values
    return dict(ema=ema, ema_prev=np.r_[np.full(p.ema_slope_bars, np.nan), ema[:-p.ema_slope_bars]],
                atr=atr, er=er, hh=hh, ll=ll)


def noise_m(d: dict, lookback: int, strict: bool = False) -> np.ndarray:
    """Mean of the previous `lookback` sessions' moves at each clock slot.
    strict: NaN if any of those sessions is missing the slot. Otherwise the last `lookback` sessions that have it,
    so one hole in the feed (or an exchange halt) does not block that clock time for the next 14 sessions."""
    mv = pd.DataFrame(d["move"])
    if strict:
        return mv.rolling(lookback, min_periods=lookback).mean().shift(1).values
    # shortcut: no limit on how far back the last `lookback` valid sessions reach; fine once gaps are filled
    return np.column_stack([mv[j].dropna().rolling(lookback).mean().reindex(mv.index).ffill().shift(1).values
                            for j in mv])


# ---------------------------------------------------------------- simulation

def run(p: Params, start: str = "2020-01-01", end: str = "2026-12-31", keep_paths: bool = True) -> dict:
    d = load()
    ind = indicators(d, p)
    days = d["days"]
    lo, hi = np.searchsorted(days, pd.Timestamp(start)), np.searchsorted(days, pd.Timestamp(end), "right")

    J, Jc = d["J"], d["J"].clip(min=0)
    close = np.where(J >= 0, d["c5"][Jc], np.nan)
    m = noise_m(d, p.noise_lookback, p.strict_history) * p.noise_width
    O, P = d["O"][:, None], d["P"][:, None]
    upper, lower = np.fmax(O, P) * (1 + m), np.fmin(O, P) * (1 - m)
    if not p.use_noise:  # without the band, a missing history no longer blocks anything
        upper, lower = np.full_like(close, -np.inf), np.full_like(close, np.inf)

    g = lambda a: np.where(J >= 0, a[Jc], np.nan)
    ema, ema_prev, er, hh, ll, atr = (g(ind[k]) for k in ("ema", "ema_prev", "er", "hh", "ll", "atr"))
    with np.errstate(invalid="ignore"):
        slot_min = FIRST_SLOT + 5 * np.arange(SLOTS)
        in_window = (slot_min >= _minute(p.window_start)) & (slot_min < _minute(p.window_end))
        ok = (J >= 0) & (d["n5"][Jc] == 5) & in_window[None, :] & ~np.isnan(atr) & (atr > 0)
        er_ok = (er > p.er_min) if p.use_er else np.ones_like(ok)
        long_ok = ok & er_ok & (close > upper) & (close > hh)
        short_ok = ok & er_ok & (close < lower) & (close < ll)
        if p.use_ema:
            long_ok &= (close > ema) & (ema > ema_prev)
            short_ok &= (close < ema) & (ema < ema_prev)
        inside = (J >= 0) & (close >= lower) & (close <= upper) if p.use_noise else (J >= 0)

    rng = np.random.default_rng(p.random_seed) if p.random_seed >= 0 else None
    t1, o1, h1, l1, c1, m5_of_m1 = d["t1"], d["o1"], d["h1"], d["l1"], d["c1"], d["m5_of_m1"]
    atr5 = ind["atr"]
    slip = p.slippage
    profiles = spread_profiles() if p.spread < 0 else None
    exit_min = _minute(p.exit_time)
    tradable = clean_day(d)
    trades, paths = [], []

    for i in range(lo, hi):
        if not tradable[i]:
            continue
        S = profiles[days[i].year] if profiles else np.full(SLOTS, p.spread)
        cand = np.flatnonzero(long_ok[i] | short_ok[i])
        if cand.size == 0:
            continue
        ins = np.flatnonzero(inside[i])
        day0 = d["day0"][i]
        k, armed = 0, True
        while True:
            if armed:
                nxt = cand[cand >= k]
                if nxt.size == 0:
                    break
                k = nxt[0]
                T = day0 + FIRST_SLOT + 5 * k
                q0 = np.searchsorted(t1, T)
                if q0 >= len(t1) or t1[q0] != T:  # no quote within 60 s of the signal: skip it
                    k += 1
                    continue
                side = 1 if long_ok[i, k] else -1
                if rng is not None:
                    side = 1 if rng.random() < 0.5 else -1
                tr = _trade(side, q0, atr[i, k], day0, day0 + exit_min, p, t1, o1, h1, l1, c1, m5_of_m1,
                            atr5, S, slip, keep_paths)
                tr["day"] = i
                tr["signal_close"] = close[i, k]
                tr["upper"], tr["lower"] = upper[i, k], lower[i, k]
                trades.append(tr)
                paths.append(tr.pop("path"))
                armed = False
                # resume at the first slot that closes after the exit
                k = int(np.ceil((tr["exit_t"] + 1 - day0 - FIRST_SLOT) / 5))
                if k >= SLOTS:
                    break
                if not p.use_noise:
                    armed = True
            else:
                nxt = ins[ins >= k]
                if nxt.size == 0:
                    break
                armed, k = True, nxt[0] + 1
    return dict(params=asdict(p), trades=trades, paths=paths)


def _trade(side, q0, atr0, day0, exit_t, p, t1, o1, h1, l1, c1, m5_of_m1, atr5, Sprof, slip, keep_paths):
    long = side == 1
    spread_at = lambda q: Sprof[min(SLOTS - 1, max(0, (t1[q] - day0 - 570) // 5))]  # ask = bid + this
    entry = o1[q0] + spread_at(q0) + slip if long else o1[q0] - slip
    dist = p.stop_atr * atr0
    stop = entry - side * dist
    extreme = -np.inf if long else np.inf
    path, reason, q = [], "time", q0
    while True:
        if q > q0 and m5_of_m1[q] != m5_of_m1[q - 1]:  # an M5 candle just completed: update the stop
            j5 = m5_of_m1[q - 1]
            if p.trail_atr > 0:
                new = extreme - side * p.trail_atr * atr5[j5]
                if (long and new > stop) or (not long and new < stop):
                    stop, reason = new, "trail"
            if p.breakeven_r > 0 and side * (extreme - entry) >= p.breakeven_r * dist:
                if (long and entry > stop) or (not long and entry < stop):
                    stop, reason = entry, "breakeven"
        S = spread_at(q)
        if t1[q] >= exit_t or q + 1 >= len(t1):
            fill = o1[q] - slip if long else o1[q] + S + slip
            reason = "time"
            break
        if long and l1[q] <= stop:
            fill = min(stop, o1[q]) - slip
            reason = "stop" if reason == "time" else reason
            break
        if not long and h1[q] + S >= stop:
            fill = max(stop, o1[q] + S) + slip
            reason = "stop" if reason == "time" else reason
            break
        if keep_paths:
            path.append(((c1[q] - entry) if long else (entry - c1[q] - S)) / dist)
        extreme = max(extreme, h1[q]) if long else min(extreme, l1[q])
        q += 1
    r = side * (fill - entry) / dist
    return dict(side=side, entry_t=int(t1[q0]), exit_t=int(t1[q]), entry=float(entry), exit=float(fill),
                stop_dist=float(dist), r=float(r), reason=reason,
                path=np.asarray(path, dtype=np.float32) if keep_paths else None)


# ---------------------------------------------------------------- statistics

def to_frame(res: dict) -> pd.DataFrame:
    df = pd.DataFrame(res["trades"])
    if df.empty:
        return df
    for c in ("entry_t", "exit_t"):
        df[c] = pd.to_datetime(df[c].values.astype("datetime64[m]"))
    return df


def stats(res: dict, start: str | None = None, end: str | None = None) -> dict:
    df = to_frame(res)
    if df.empty:
        return dict(trades=0, net_r=0.0, pf=None, max_dd=0.0, win_rate=None, avg_win=None, avg_loss=None,
                    expectancy=None)
    sel = np.ones(len(df), bool)
    if start:
        sel &= df["entry_t"] >= pd.Timestamp(start)
    if end:
        sel &= df["entry_t"] < pd.Timestamp(end) + pd.Timedelta(days=1)
    r = df.loc[sel, "r"].values
    if r.size == 0:
        return dict(trades=0, net_r=0.0, pf=None, max_dd=0.0, win_rate=None, avg_win=None, avg_loss=None,
                    expectancy=None)
    wins, losses = r[r > 0], r[r <= 0]
    out = dict(trades=int(r.size), net_r=float(r.sum()),
               pf=float(wins.sum() / -losses.sum()) if losses.sum() < 0 else None,
               win_rate=float(wins.size / r.size), avg_win=float(wins.mean()) if wins.size else None,
               avg_loss=float(-losses.mean()) if losses.size else None, expectancy=float(r.mean()))
    out["max_dd"] = max_drawdown([res["paths"][i] for i in np.flatnonzero(sel)], r)
    return out


def max_drawdown(paths, r) -> float:
    """Peak-to-trough of equity marked at minute closes (open trades included)."""
    eq, chunks = 0.0, [np.zeros(1)]
    for path, ri in zip(paths, r):
        if path is not None and len(path):
            chunks.append(eq + path.astype(np.float64))
        eq += ri
        chunks.append(np.array([eq]))
    e = np.concatenate(chunks)
    return float(np.max(np.maximum.accumulate(e) - e))


def yearly(res: dict) -> dict:
    df = to_frame(res)
    if df.empty:
        return {}
    return {int(y): float(v) for y, v in df.groupby(df["entry_t"].dt.year)["r"].sum().items()}


if __name__ == "__main__":
    import time
    t = time.time()
    res = run(Params())
    print(f"run took {time.time() - t:.1f}s")
    for name, a, b in [("2020-2023", "2020-01-01", "2023-12-31"), ("2024-2025", "2024-01-01", "2025-12-31"),
                       ("2020-2025", "2020-01-01", "2025-12-31"), ("2026 OOS", "2026-01-01", "2026-11-25")]:
        s = stats(res, a, b)
        print(f"{name}: {s['trades']} trades, {s['net_r']:+.2f}R, PF {s['pf']:.3f}, maxDD {s['max_dd']:.2f}R, "
              f"win {s['win_rate']:.1%}, avgW {s['avg_win']:.2f} avgL {s['avg_loss']:.2f}")
    print(yearly(res))
