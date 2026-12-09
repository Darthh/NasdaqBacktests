"""The PDF's parameter search, re-run: 3,750 configurations, its selection rule, the anchored walk-forward,
the CSCV overfitting probability and the deflated Sharpe ratio. Called by verify.py; run alone to print a summary.

The PDF names what it varied (EMA, breakout, ER threshold, initial stop, trail, noise filter on/off) and the
count (3,750), but not the values. This grid is our reconstruction: 5 x 5 x 5 x 5 x 3 x 2 = 3,750, and the
neighbours of the frozen settings in it are exactly the PDF's 243-setting neighbourhood.
"""
from __future__ import annotations

import itertools
import math
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from statistics import NormalDist

import numpy as np
import pandas as pd

import backtest as bt
from backtest import Params

GRID = dict(ema=(8, 12, 16, 20, 24), breakout=(4, 6, 8, 10, 12), er_min=(0.20, 0.30, 0.40, 0.50, 0.60),
            stop_atr=(1.0, 1.5, 2.0, 2.5, 3.0), trail_atr=(3.0, 3.5, 4.0), use_noise=(True, False))
FROZEN = dict(ema=16, breakout=8, er_min=0.40, stop_atr=2.0, trail_atr=3.5, use_noise=True)
SEARCH = ("2020-01-01", "2023-12-31")
WF_YEARS = (2022, 2023, 2024, 2025)
TRIALS = (10, 100, 1000, 3750)  # effective trial counts for the deflated Sharpe


def configs() -> list[dict]:
    return [dict(zip(GRID, c)) for c in itertools.product(*GRID.values())]


def _daily(overrides: dict) -> np.ndarray:
    """Net R per session (index = position in prepare()'s session list) for one configuration."""
    res = bt.run(replace(Params(), **overrides), keep_paths=False)
    n = len(bt.load()["days"])
    if not res["trades"]:
        return np.zeros(n, np.float32)
    day = np.fromiter((t["day"] for t in res["trades"]), int)
    r = np.fromiter((t["r"] for t in res["trades"]), float)
    return np.bincount(day, weights=r, minlength=n).astype(np.float32)


def daily_matrix(cfgs: list[dict]) -> np.ndarray:
    bt.load()
    with ProcessPoolExecutor(max_workers=min(12, os.cpu_count() or 4)) as ex:
        cols = list(ex.map(_daily, cfgs, chunksize=8))
    return np.stack(cols, axis=1)  # sessions x configurations


def sharpe(x: np.ndarray) -> np.ndarray:
    """Per-session Sharpe of each column (not annualised); 0 where a column never moves."""
    sd = x.std(axis=0)
    return np.divide(x.mean(axis=0), sd, out=np.zeros(x.shape[1]), where=sd > 0)


def neighbours(cfgs: list[dict]) -> list[np.ndarray]:
    """For each configuration, the grid points one step away or less on every axis, same noise setting."""
    keys = [k for k in GRID if k != "use_noise"]
    pos = np.array([[GRID[k].index(c[k]) for k in keys] for c in cfgs])
    noise = np.array([c["use_noise"] for c in cfgs])
    return [np.flatnonzero((np.abs(pos - pos[i]).max(axis=1) <= 1) & (noise == noise[i])) for i in range(len(cfgs))]


def select(sr: np.ndarray, nbrs: list[np.ndarray]) -> tuple[int, np.ndarray]:
    """The PDF's rule: pick the setting whose neighbours' lower-quartile Sharpe is highest."""
    score = np.array([np.percentile(sr[n], 25) for n in nbrs])
    return int(np.argmax(score)), score


def pbo(x: np.ndarray, blocks: int = 16) -> dict:
    """Probability of backtest overfitting by CSCV (Bailey, Borwein, Lopez de Prado & Zhu) for a max-Sharpe pick."""
    T = len(x) // blocks * blocks
    b = x[:T].reshape(blocks, T // blocks, -1).astype(np.float64)
    s, q, m = b.sum(1), (b ** 2).sum(1), np.full(blocks, T // blocks, float)
    combos = np.array([[i in c for i in range(blocks)] for c in itertools.combinations(range(blocks), blocks // 2)],
                      float)
    lam = []
    for chunk in np.array_split(combos, max(1, len(combos) // 1000)):
        def sr(mask):
            n = mask @ m
            mu = (mask @ s) / n[:, None]
            var = (mask @ q) / n[:, None] - mu ** 2
            return mu / np.sqrt(np.maximum(var, 1e-18))
        is_sr, oos_sr = sr(chunk), sr(1 - chunk)
        best = is_sr.argmax(axis=1)
        pick = oos_sr[np.arange(len(chunk)), best]
        w = ((oos_sr < pick[:, None]).sum(axis=1) + 1) / (x.shape[1] + 1)
        lam.append(np.log(w / (1 - w)))
    lam = np.concatenate(lam)
    return dict(pbo=float((lam <= 0).mean()), splits=int(len(lam)), blocks=blocks, median_logit=float(np.median(lam)))


def deflated_sharpe(r: np.ndarray, sr_all: np.ndarray, trials: int) -> float:
    """Bailey & Lopez de Prado (2014): probability the true Sharpe is above the best of `trials` lucky ones."""
    nd, g = NormalDist(), 0.5772156649
    sr = r.mean() / r.std()
    z = pd.Series(r)
    skew, kurt = float(z.skew()), float(z.kurt()) + 3.0
    sr0 = math.sqrt(sr_all.var()) * ((1 - g) * nd.inv_cdf(1 - 1 / trials) + g * nd.inv_cdf(1 - 1 / (trials * math.e)))
    return nd.cdf((sr - sr0) * math.sqrt(len(r) - 1) / math.sqrt(1 - skew * sr + (kurt - 1) / 4 * sr ** 2))


def run_search() -> dict:
    d = bt.load()
    cfgs = configs()
    X = daily_matrix(cfgs)
    days, ok = d["days"], bt.clean_day(d)
    rows = lambda a, b: ok & (days >= pd.Timestamp(a)) & (days <= pd.Timestamp(b))
    nbrs = neighbours(cfgs)
    frozen = cfgs.index(FROZEN)

    sel_rows = rows(*SEARCH)
    sr_sel = sharpe(X[sel_rows])
    pick, score = select(sr_sel, nbrs)
    net = lambda i, a, b: float(X[rows(a, b), i].sum())

    wf = []
    for y in WF_YEARS:
        i, _ = select(sharpe(X[rows("2020-01-01", f"{y - 1}-12-31")]), nbrs)
        wf.append(dict(year=y, picked=dict(cfgs[i]), is_frozen=i == frozen, net_r=net(i, f"{y}-01-01", f"{y}-12-31"),
                       frozen_r=net(frozen, f"{y}-01-01", f"{y}-12-31")))

    val = X[rows("2024-01-01", "2025-12-31")].sum(axis=0)
    sel = X[sel_rows].sum(axis=0)
    r_frozen = X[sel_rows, frozen].astype(np.float64)
    return dict(
        grid={k: list(v) for k, v in GRID.items()}, n=len(cfgs),
        sessions=int(sel_rows.sum()),
        selection=dict(picked=dict(cfgs[pick]), picked_is_frozen=pick == frozen,
                       frozen_rank=int((score > score[frozen]).sum()) + 1,
                       picked_sel_r=float(sel[pick]), picked_val_r=float(val[pick]),
                       picked_oos_r=net(pick, "2026-01-01", "2026-11-25"),
                       frozen_score=float(score[frozen]), picked_score=float(score[pick])),
        walk_forward=wf,
        losing_val=int((val < 0).sum()), losing_sel=int((sel < 0).sum()),
        losing_val_noise_on=int((val[[c["use_noise"] for c in cfgs]] < 0).sum()),
        pbo_sel=pbo(X[sel_rows]), pbo_dev=pbo(X[rows("2020-01-01", "2025-12-31")]),
        dsr=[dict(trials=n, p=deflated_sharpe(r_frozen, sr_sel, n)) for n in TRIALS],
        frozen_sharpe_annual=float(sr_sel[frozen] * math.sqrt(252)),
        best_sharpe_annual=float(sr_sel.max() * math.sqrt(252)),
    )


def _self_check() -> None:
    cfgs = configs()
    assert len(cfgs) == 3750 and FROZEN in cfgs
    nb = neighbours(cfgs)[cfgs.index(FROZEN)]
    assert len(nb) == 243, "the frozen settings' neighbours must be the PDF's 243"
    # CSCV on pure noise should sit near 50%; with one real edge among noise it should sit near 0%
    rng = np.random.default_rng(1)
    noise = rng.normal(0, 1, (1600, 50))
    assert 0.3 < pbo(noise)["pbo"] < 0.7
    noise[:, 0] += 0.3
    assert pbo(noise)["pbo"] < 0.05
    # more spread between the trials' Sharpe ratios can only lower the deflated Sharpe
    r = rng.normal(0.05, 1, 1000)
    assert deflated_sharpe(r, np.full(10, 0.0) + rng.normal(0, 0.03, 10), 10) < deflated_sharpe(r, np.zeros(10) + 1e-9, 10)


if __name__ == "__main__":
    import json
    import time
    _self_check()
    t = time.time()
    out = run_search()
    print(json.dumps({k: v for k, v in out.items() if k != "grid"}, indent=1, default=str))
    print(f"{time.time() - t:.0f}s")
