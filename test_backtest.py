"""Self-check: rebuild a sample of trades' signals from raw minute bars with a separate, naive
implementation (plain loops, no shared code) and check the engine's invariants. Run: python test_backtest.py"""
import numpy as np
import pandas as pd

import backtest as bt
from backtest import Params


def naive_signal(m1: pd.DataFrame, sessions: pd.DatetimeIndex, T: pd.Timestamp) -> dict:
    hist = m1.loc[T - pd.Timedelta(days=6): T - pd.Timedelta(minutes=1)]
    bars = {}  # M5 bars keyed by close time
    for t, row in hist.iterrows():
        end = t.floor("5min") + pd.Timedelta(minutes=5)
        b = bars.setdefault(end, [row.open, row.high, row.low, row.close, 0])
        b[1], b[2], b[3], b[4] = max(b[1], row.high), min(b[2], row.low), row.close, b[4] + 1
    ends = sorted(bars)
    c = [bars[e][3] for e in ends]
    h = [bars[e][1] for e in ends]
    lo = [bars[e][2] for e in ends]
    a, ema = 2 / 17, [c[0]]
    for x in c[1:]:
        ema.append(a * x + (1 - a) * ema[-1])
    tr = [max(h[i] - lo[i], abs(h[i] - c[i - 1]), abs(lo[i] - c[i - 1])) for i in range(1, len(c))]
    er = abs(c[-1] - c[-21]) / sum(abs(c[i] - c[i - 1]) for i in range(len(c) - 20, len(c)))
    day = T.normalize()
    prev = [s for s in sessions if s < day][-14:]
    clock = T - day
    moves = [abs(m1.loc[s + clock - pd.Timedelta(minutes=1), "close"] / m1.loc[s + pd.Timedelta(hours=9, minutes=30), "open"] - 1)
             for s in prev]
    O = m1.loc[day + pd.Timedelta(hours=9, minutes=30), "open"]
    P = m1.loc[prev[-1] + pd.Timedelta(hours=15, minutes=59), "close"]
    mm = float(np.mean(moves))
    return dict(close=c[-1], ema=ema[-1], ema3=ema[-4], hh=max(h[-9:-1]), ll=min(lo[-9:-1]), er=er,
                atr=float(np.mean(tr[-14:])), upper=max(O, P) * (1 + mm), lower=min(O, P) * (1 - mm),
                complete=bars[ends[-1]][4] == 5)


def main():
    p = Params()
    res = bt.run(p)
    df = bt.to_frame(res)
    d = bt.load()
    m1 = pd.read_pickle(bt.M1_FILE)
    sessions = d["days"]
    prof = bt.spread_profiles()

    # invariants
    assert len(df) > 500, "suspiciously few trades"
    assert (df["entry_t"].iloc[1:].values >= df["exit_t"].iloc[:-1].values).all(), "overlapping positions"
    tod = df["entry_t"].dt.hour * 60 + df["entry_t"].dt.minute
    assert tod.between(9 * 60 + 40, 15 * 60 - 1).all(), "entry outside 09:40-15:00"
    assert df["entry_t"].dt.normalize().isin(sessions).all(), "trade on a non-full session"
    ex = df["exit_t"].dt.hour * 60 + df["exit_t"].dt.minute
    assert (ex[df.reason == "time"] == 15 * 60 + 55).all(), "time exit not at 15:55"
    assert (df["r"] >= -1.6).all(), "a loss far beyond 1R"

    # clock: in every month with 5+ traded sessions, the 09:30 bar must be wider than the 08:30 and 10:30 bars
    # (medians; one session can be an 08:30 news day)
    traded = sessions[bt.clean_day(d)]
    rng_ = (m1["high"] - m1["low"])[m1.index.normalize().isin(traded)]
    clock = rng_.groupby([rng_.index.to_period("M"), rng_.index.hour * 60 + rng_.index.minute]).median().unstack()
    clock = clock[clock.index.map(pd.Series(traded.to_period("M")).value_counts()) >= 5]
    late = clock.index[clock[570] <= clock[[510, 630]].max(axis=1)]
    assert late.empty, f"the cash-open spike is not on the 09:30 bar in {list(map(str, late))}"

    # independent recomputation of 25 random trades
    rng = np.random.default_rng(0)
    for i in rng.choice(len(df), 25, replace=False):
        t = df.iloc[i]
        s = naive_signal(m1, sessions, t.entry_t)
        side = 1 if t.side == 1 else -1
        assert s["complete"], f"{t.entry_t}: incomplete signal candle"
        assert s["er"] > 0.40 - 1e-9, f"{t.entry_t}: ER {s['er']:.3f}"
        if side == 1:
            assert s["close"] > s["ema"] and s["ema"] > s["ema3"], f"{t.entry_t}: EMA rule"
            assert s["close"] > s["hh"] and s["close"] > s["upper"] * (1 - 1e-6), f"{t.entry_t}: breakout/noise"
        else:
            assert s["close"] < s["ema"] and s["ema"] < s["ema3"], f"{t.entry_t}: EMA rule"
            assert s["close"] < s["ll"] and s["close"] < s["lower"] * (1 + 1e-6), f"{t.entry_t}: breakout/noise"
        assert abs(t.stop_dist - 2 * s["atr"]) < 1e-6 * t.entry, f"{t.entry_t}: stop distance"
        bid_open = m1.loc[t.entry_t, "open"]
        slot = (t.entry_t.hour * 60 + t.entry_t.minute - 570) // 5
        expect = bid_open + prof[t.entry_t.year][slot] + 0.25 if side == 1 else bid_open - 0.25
        assert abs(t.entry - expect) < 1e-6, f"{t.entry_t}: entry fill {t.entry} vs {expect}"
    print(f"OK: {len(df)} trades, invariants hold, 09:30 spike on time in all {len(clock)} months, "
          "25 trades re-derived independently")


if __name__ == "__main__":
    main()
