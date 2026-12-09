"""Re-run every check from the video on independent data and write results/results.json for the UI."""
from __future__ import annotations

import itertools
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pandas as pd

import backtest as bt
import search
from backtest import Params

OUT = Path(__file__).parent / "results" / "results.json"
PERIODS = {"sel": ("2020-01-01", "2023-12-31"), "val": ("2024-01-01", "2025-12-31"),
           "dev": ("2020-01-01", "2025-12-31"), "oos": ("2026-01-01", "2026-11-25"),
           "post": ("2026-11-26", "2026-12-31")}  # after the video's last day: data nobody had seen
SOURCES = Path(__file__).parent / "data" / "sources.json"

# Everything the viewer's PDF (and the video) claimed, so the UI can put it beside our number.
CLAIMS = {
    "periods": {"sel": dict(trades=642, net_r=108.80, pf=1.345, max_dd=16.30),
                "val": dict(trades=298, net_r=45.48, pf=1.298, max_dd=14.71),
                "dev": dict(trades=940, net_r=154.28, pf=1.329, max_dd=16.30, win_rate=0.39, avg_win=1.70,
                            avg_loss=0.82),
                "oos": dict(trades=131, net_r=32.96, pf=1.567, max_dd=11.03)},
    "random": dict(median=37.92, p5=-26.13, p95=99.01, n_ge=1, n=200),
    "bootstrap": dict(lo=0.075, hi=0.251),
    "neighborhood": dict(profitable_sel=243, profitable_val=243, weakest_sel=80.14, weakest_val=18.38),
    "search": dict(n=3750, walk_forward={2022: 30.95, 2023: 25.69, 2024: 39.75, 2025: 5.73}, pbo=0.343,
                   dsr_lo=0.697, dsr_hi=0.999, losing_val=47, profitable_2025="about two-thirds"),
    "youtuber_futures": dict(trail=197, session_exit=270, slip_1pt=157, random_beaten="100 of 100",
                             without_top5=-48, loss_streak=12, dd_days=304),
}

# Robustness families: (label, overrides, claimed dev result dict or None)
FAMILIES = {
    "slippage": [("0.25 pt per fill (base)", {}, dict(trades=940, net_r=154.28, pf=1.329, max_dd=16.30)),
                 ("0.5 pt per fill", dict(slippage=0.5), dict(trades=944, net_r=135.59, pf=1.284, max_dd=17.56)),
                 ("1 pt per fill", dict(slippage=1.0), dict(trades=948, net_r=107.43, pf=1.219, max_dd=20.49))],
    "spread": [("Measured profile (base)", {}, None),
               ("Fixed 1.0 pt all day", dict(spread=1.0), None),
               ("Fixed 2.0 pt all day", dict(spread=2.0), None),
               ("Fixed 3.0 pt all day", dict(spread=3.0), None)],
    "window": [("09:35 to 15:00", dict(window_start="09:35"), dict(trades=985, net_r=178.05, pf=1.357, max_dd=17.69)),
               ("09:40 to 15:00 (base)", {}, dict(trades=940, net_r=154.28, pf=1.329, max_dd=16.30)),
               ("09:45 to 15:00", dict(window_start="09:45"), dict(trades=899, net_r=149.97, pf=1.343, max_dd=18.32)),
               ("09:50 to 15:00", dict(window_start="09:50"), dict(trades=869, net_r=119.91, pf=1.285, max_dd=17.54)),
               ("09:40 to 14:55", dict(window_end="14:55"), dict(trades=933, net_r=152.63, pf=1.328, max_dd=16.30)),
               ("09:40 to 15:05", dict(window_end="15:05"), dict(trades=950, net_r=151.04, pf=1.318, max_dd=15.85))],
    "atr": [("ATR 10", dict(atr_period=10), dict(net_r=140.62)), ("ATR 14 (base)", {}, dict(net_r=154.28)),
            ("ATR 20", dict(atr_period=20), dict(net_r=187.51))],
    "er": [("ER 14", dict(er_period=14), dict(net_r=158.26)), ("ER 20 (base)", {}, dict(net_r=154.28)),
           ("ER 28", dict(er_period=28), dict(net_r=135.82))],
    "breakeven": [("Off (base)", {}, dict(trades=940, net_r=154.28, pf=1.329, max_dd=16.30)),
                  ("At +1R", dict(breakeven_r=1.0), dict(trades=959, net_r=157.15, pf=1.365, max_dd=16.40)),
                  ("At +1.5R", dict(breakeven_r=1.5), dict(trades=942, net_r=155.80, pf=1.341, max_dd=15.54))],
    "ablation": [("Full strategy (base)", {}, dict(trades=940, net_r=154.28, pf=1.329, max_dd=16.30)),
                 ("Without noise band", dict(use_noise=False), dict(trades=1776, net_r=196.53, pf=1.215, max_dd=35.72)),
                 ("Without ER filter", dict(use_er=False), dict(trades=1516, net_r=210.46, pf=1.274, max_dd=16.57)),
                 ("Without EMA filter", dict(use_ema=False), dict(trades=941, net_r=153.27, pf=1.327, max_dd=16.30)),
                 ("Initial stop + 15:55 exit (no trail)", dict(trail_atr=0.0),
                  dict(trades=902, net_r=222.44, pf=1.412, max_dd=16.26)),
                 ("Without noise band and ER", dict(use_noise=False, use_er=False),
                  dict(trades=4136, net_r=118.72, pf=1.055, max_dd=65.04)),
                 ("Original EMA20 / 10-bar, no noise band", dict(ema=20, breakout=10, use_noise=False),
                  dict(net_r=193.18, pf=1.153, max_dd=30.46))],
    "noise": [(f"Lookback {lb}, width x{w}", dict(noise_lookback=lb, noise_width=w), None)
              for lb in (10, 14, 20) for w in (0.8, 1.0, 1.2)],
    "history": [("Last 14 sessions that have the slot (base)", {}, None),
                ("Strict: skip if any of the 14 lacks it", dict(strict_history=True), None)],
}
NEIGHBORS = dict(ema=(12, 16, 20), breakout=(6, 8, 10), er_min=(0.30, 0.40, 0.50), stop_atr=(1.5, 2.0, 2.5),
                 trail_atr=(3.0, 3.5, 4.0))
N_RANDOM = 200


def summarize(p: Params, with_dd: bool) -> dict:
    res = bt.run(p, keep_paths=with_dd)
    out = {k: bt.stats(res, a, b) for k, (a, b) in PERIODS.items()}
    out["yearly"] = bt.yearly(res)
    return out


def _job(args):
    key, overrides, with_dd = args
    return key, summarize(replace(Params(), **overrides), with_dd)


def r2(x):
    if isinstance(x, float):
        return round(x, 4)
    if isinstance(x, dict):
        return {k: r2(v) for k, v in x.items()}
    if isinstance(x, list):
        return [r2(v) for v in x]
    return x


def weekly_bootstrap(df: pd.DataFrame, n: int = 10_000, seed: int = 7) -> dict:
    wk = df.groupby(df["entry_t"].dt.to_period("W-FRI"))["r"].agg(["sum", "count"])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(wk), size=(n, len(wk)))
    exp = wk["sum"].values[idx].sum(1) / wk["count"].values[idx].sum(1)
    return dict(lo=float(np.percentile(exp, 2.5)), hi=float(np.percentile(exp, 97.5)), mean=float(exp.mean()),
                weeks=int(len(wk)), samples=n)


def streaks_and_drawdown(df: pd.DataFrame) -> dict:
    loss = (df["r"] <= 0).values
    best, run_, best_end = 0, 0, 0
    for i, l in enumerate(loss):
        run_ = run_ + 1 if l else 0
        if run_ > best:
            best, best_end = run_, i
    eq = df["r"].cumsum().values
    peak_t, peak, longest = df["exit_t"].iloc[0], -np.inf, (0, None, None)
    for t, e in zip(df["exit_t"], eq):
        if e >= peak:
            days = (t - peak_t).days
            if days > longest[0]:
                longest = (days, peak_t, t)
            peak, peak_t = e, t
    k = max(1, int(round(len(df) * 0.05)))
    top = df["r"].nlargest(k)
    return dict(loss_streak=int(best),
                loss_streak_from=str(df["entry_t"].iloc[best_end - best + 1].date()),
                loss_streak_to=str(df["entry_t"].iloc[best_end].date()),
                dd_days=int(longest[0]), dd_from=str(longest[1].date()) if longest[1] is not None else None,
                dd_to=str(longest[2].date()) if longest[2] is not None else None,
                top5_count=k, without_top5=float(df["r"].sum() - top.sum()))


def equity(df: pd.DataFrame) -> list:
    return [[t.strftime("%Y-%m-%d %H:%M"), round(float(c), 3)] for t, c in zip(df["exit_t"], df["r"].cumsum())]


def status(ours: float, claimed: float) -> str:
    if ours <= 0:
        return "failed"
    return "confirmed" if claimed <= 0 or ours >= 0.6 * claimed else "partial"


def build_checks(R: dict) -> list:
    P, C = R["base"]["periods"], CLAIMS
    yrs = {y: v for y, v in R["base"]["yearly"].items() if 2020 <= int(y) <= 2025}
    slip1 = next(r for r in R["robustness"]["slippage"] if r["label"].startswith("1 pt"))
    spr2 = next(r for r in R["robustness"]["spread"] if "2.0" in r["label"])
    nb, rnd, bs = R["neighborhood"]["summary"], R["random"], R["bootstrap"]
    trail = P["dev"]["net_r"]
    notrail = next(r for r in R["robustness"]["ablation"] if "no trail" in r["label"])["ours"]["net_r"]
    f = lambda s: f"{s['net_r']:+.1f}R, PF {s['pf']:.2f}" if s.get("pf") else f"{s['net_r']:+.1f}R"
    checks = [
        dict(claim="Profitable on 2020–2023 (selection years)", claimed=f(C["periods"]["sel"]), ours=f(P["sel"]),
             status=status(P["sel"]["net_r"], C["periods"]["sel"]["net_r"])),
        dict(claim="Profitable on 2024–2025 (validation years)", claimed=f(C["periods"]["val"]), ours=f(P["val"]),
             status=status(P["val"]["net_r"], C["periods"]["val"]["net_r"])),
        dict(claim="Profitable on 2026 (out of sample)", claimed=f(C["periods"]["oos"]), ours=f(P["oos"]),
             status=status(P["oos"]["net_r"], C["periods"]["oos"]["net_r"])),
        dict(claim="Every development year 2020–2025 positive", claimed="6 of 6",
             ours=f"{sum(v > 0 for v in yrs.values())} of {len(yrs)}",
             status="confirmed" if all(v > 0 for v in yrs.values()) else
             ("partial" if sum(v > 0 for v in yrs.values()) >= len(yrs) - 1 else "failed")),
        dict(claim="Still profitable with 1 point slippage per fill", claimed="+107.4R, PF 1.22",
             ours=f(slip1["ours"]), status=status(slip1["ours"]["net_r"], 107.43)),
        dict(claim="Still profitable with a 2-point spread all day (our extra test)", claimed="not tested",
             ours=f(spr2["ours"]), status=status(spr2["ours"]["net_r"], 0)),
        dict(claim="All 243 neighbouring settings profitable in both periods", claimed="243 / 243 and 243 / 243",
             ours=f"{nb['profitable_sel']} / 243 and {nb['profitable_val']} / 243",
             status="confirmed" if min(nb["profitable_sel"], nb["profitable_val"]) == 243 else
             ("partial" if min(nb["profitable_sel"], nb["profitable_val"]) >= 200 else "failed")),
        dict(claim="Beats random-direction controls", claimed="199 of 200 below the strategy",
             ours=f"{rnd['n'] - rnd['n_ge']} of {rnd['n']} below the strategy",
             status="confirmed" if rnd["n_ge"] <= 0.05 * rnd["n"] else
             ("partial" if rnd["n_ge"] <= 0.2 * rnd["n"] else "failed")),
        dict(claim="Weekly-bootstrap expectancy interval above zero", claimed="+0.075R to +0.251R per trade",
             ours=f"{bs['lo']:+.3f}R to {bs['hi']:+.3f}R per trade",
             status="confirmed" if bs["lo"] > 0 else "failed"),
        dict(claim="A plain stop + 15:55 exit beats the ATR trail (the PDF's own finding)",
             claimed="+222.4R plain exit vs +154.3R trail", ours=f"{notrail:+.1f}R plain exit vs {trail:+.1f}R trail",
             status="confirmed" if notrail > trail else "failed"),
    ]
    S, CS = R["search"], C["search"]
    wf, wf_c = [w["net_r"] for w in S["walk_forward"]], list(CS["walk_forward"].values())
    dsr = [x["p"] for x in S["dsr"]]
    checks += [
        dict(claim="Anchored walk-forward 2022–2025: every year positive",
             claimed=" · ".join(f"{v:+.1f}R" for v in wf_c) + f" (sum {sum(wf_c):+.1f}R)",
             ours=" · ".join(f"{v:+.1f}R" for v in wf) + f" (sum {sum(wf):+.1f}R)",
             status=status(sum(wf), sum(wf_c)) if all(v > 0 for v in wf) else
             ("partial" if sum(wf) > 0 else "failed")),
        dict(claim="Overfitting probability of the max-Sharpe grid pick (CSCV) below 50%", claimed=f"{CS['pbo']:.1%}",
             ours=f"{S['pbo_sel']['pbo']:.1%}", status="confirmed" if S["pbo_sel"]["pbo"] < 0.5 else "failed"),
        dict(claim="Deflated Sharpe probability above 50% at every trial count",
             claimed=f"{CS['dsr_lo']:.1%} to {CS['dsr_hi']:.1%}", ours=f"{min(dsr):.1%} to {max(dsr):.1%}",
             status="confirmed" if min(dsr) >= 0.5 else ("partial" if max(dsr) >= 0.5 else "failed")),
    ]
    return checks


def main() -> None:
    t0 = time.time()
    bt.load()  # build data/prepared.pkl once before the workers start
    base_p = Params()
    print("base run ...", flush=True)
    base = bt.run(base_p)
    base_df = bt.to_frame(base)
    notrail = bt.run(replace(base_p, trail_atr=0.0))
    notrail_df = bt.to_frame(notrail)

    jobs = []
    for fam, rows in FAMILIES.items():
        for i, (_, ov, _) in enumerate(rows):
            jobs.append(((fam, i), ov, True))
    names = list(NEIGHBORS)
    combos = list(itertools.product(*NEIGHBORS.values()))
    jobs += [(("nb", i), dict(zip(names, c)), False) for i, c in enumerate(combos)]
    jobs += [(("rnd", s), dict(random_seed=s), False) for s in range(N_RANDOM)]

    results = {}
    workers = min(12, (os.cpu_count() or 4))
    print(f"{len(jobs)} backtests on {workers} processes ...", flush=True)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for n, (key, out) in enumerate(ex.map(_job, jobs, chunksize=4), 1):
            results[key] = out
            if n % 50 == 0:
                print(f"  {n}/{len(jobs)}", flush=True)

    robustness = {}
    for fam, rows in FAMILIES.items():
        robustness[fam] = [dict(label=lab, overrides=ov, claimed=cl, ours=results[(fam, i)]["dev"],
                                oos=results[(fam, i)]["oos"]) for i, (lab, ov, cl) in enumerate(rows)]

    grid = []
    for i, c in enumerate(combos):
        r = results[("nb", i)]
        grid.append(dict(zip(names, c), sel=r["sel"]["net_r"], val=r["val"]["net_r"], oos=r["oos"]["net_r"],
                         y2025=r["yearly"].get(2025, 0.0)))
    g = pd.DataFrame(grid)
    nb_summary = dict(profitable_sel=int((g.sel > 0).sum()), profitable_val=int((g.val > 0).sum()),
                      profitable_oos=int((g.oos > 0).sum()), profitable_2025=int((g.y2025 > 0).sum()),
                      weakest_sel=float(g.sel.min()), weakest_val=float(g.val.min()),
                      median_sel=float(g.sel.median()), median_val=float(g.val.median()))

    strat_dev = base_df.loc[base_df.entry_t < "2026-01-01", "r"].sum()
    rnd = np.array([results[("rnd", s)]["dev"]["net_r"] for s in range(N_RANDOM)])
    dev_df = base_df[base_df.entry_t < "2026-01-01"]

    print("3,750-configuration search ...", flush=True)
    srch = search.run_search()
    sources = json.loads(SOURCES.read_text()) if SOURCES.exists() else {}
    R = dict(
        meta=dict(generated=time.strftime("%Y-%m-%d %H:%M"),
                  data="HistData.com NSXUSD (NAS100 CFD) 1-minute bid bars, converted to New York time; "
                       "Dukascopy USATECHIDXUSD bid bars (the same quotes) for the sessions HistData lacks, "
                       "built from Dukascopy's ticks on Hugging Face (CarlosSilva1/ustech-ticks) where downloaded",
                  sources=sources,
                  first_bar=str(pd.Timestamp(bt.load()["t1"][0], unit="m")),
                  last_bar=str(pd.Timestamp(bt.load()["t1"][-1], unit="m")),
                  spread_samples=json.loads(bt.SPREAD_FILE.read_text()),
                  excluded_days=_excluded_days(), params=asdict(base_p), periods=PERIODS,
                  runtime_s=None),
        claims=CLAIMS,
        base=dict(periods={k: bt.stats(base, a, b) for k, (a, b) in PERIODS.items()},
                  yearly=bt.yearly(base), equity=equity(base_df),
                  exits=base_df["reason"].value_counts().to_dict(),
                  trades=[dict(entry_t=t.entry_t.strftime("%Y-%m-%d %H:%M"), exit_t=t.exit_t.strftime("%Y-%m-%d %H:%M"),
                               side="Long" if t.side == 1 else "Short", entry=round(t.entry, 2),
                               exit=round(t.exit, 2), stop_pts=round(t.stop_dist, 2), r=round(t.r, 3),
                               reason=t.reason) for t in base_df.itertuples()],
                  r_hist=np.histogram(base_df.r.clip(-1.5, 8), bins=np.arange(-1.5, 8.25, 0.25))[0].tolist(),
                  extra=streaks_and_drawdown(dev_df)),
        notrail=dict(periods={k: bt.stats(notrail, a, b) for k, (a, b) in PERIODS.items()},
                     yearly=bt.yearly(notrail), equity=equity(notrail_df)),
        robustness=robustness,
        neighborhood=dict(axes=NEIGHBORS, grid=grid, summary=nb_summary),
        random=dict(runs=sorted(rnd.tolist()), strategy=float(strat_dev), median=float(np.median(rnd)),
                    p5=float(np.percentile(rnd, 5)), p95=float(np.percentile(rnd, 95)),
                    n_ge=int((rnd >= strat_dev).sum()), n=N_RANDOM),
        bootstrap=weekly_bootstrap(dev_df),
        search=srch,
    )
    R["checks"] = build_checks(R)
    R["meta"]["runtime_s"] = round(time.time() - t0, 1)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(r2(R), default=str))
    print(f"wrote {OUT} in {time.time() - t0:.0f}s")
    for c in R["checks"]:
        print(f"[{c['status']:>9}] {c['claim']}: claimed {c['claimed']} | ours {c['ours']}")


def _excluded_days() -> dict:
    d = bt.load()
    days = d["days"]
    bad = ~bt.clean_day(d)
    return {int(y): int(bad[(days.year == y)].sum()) for y in range(2020, 2027)}


if __name__ == "__main__":
    main()
