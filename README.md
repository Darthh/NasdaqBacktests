<p align="center">
  <img src="docs/assets/dashboard-verdict.png" alt="NasdaqBacktests dashboard: verdict tab showing 10 of 12 claims confirmed and 2 partial, +137.7R for 2020 to 2025 and +37.1R in 2026" width="900">
</p>

<h1 align="center">NasdaqBacktests</h1>

<p align="center"><strong>An independent replication of the NAS100 day-trading strategy “I couldn’t break.”</strong><br>Same rules. Different data. Every claim re-tested.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-22c3ab" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/Python-%3E%3D3.10-333333" alt="Python 3.10 or newer">
  <img src="https://img.shields.io/badge/data-HistData_%2B_Dukascopy_M1-22c3ab" alt="Data: HistData and Dukascopy NAS100 one-minute bars">
  <img src="https://img.shields.io/badge/backtests-4%2C235-333333" alt="4,235 backtests">
  <img src="https://img.shields.io/badge/status-research_only-dca94c" alt="Research only">
</p>

In December 2026 the Algovibes video **“A Viewer Built a Day Trading Strategy I Couldn’t Break”** presented a viewer’s intraday trend-following system for NAS100. The viewer published exact rules, results and a long list of robustness checks, and asked for the strategy to be *reproduced on independent data*. This repository does that. It rebuilds every rule in Python, runs it on a third data source neither of them used, re-runs the robustness and luck tests from the PDF and the 3,750-setting search behind the rules, and shows the claim and the re-run side by side in a local dashboard styled after [FearGreedFlow](https://feargreedflow.com).

**Status: research replication.** The results describe one historical dataset with modelled costs. They are not a forecast, a trading recommendation or financial advice. A positive backtest, including one that survives every check here, does not establish that the strategy will make money live.

## Contents

- [The verdict](#the-verdict)
- [What changed in this re-run](#what-changed-in-this-re-run)
- [Why this exists](#why-this-exists)
- [What the project implements](#what-the-project-implements)
- [The strategy, exactly](#the-strategy-exactly)
- [How a backtest runs](#how-a-backtest-runs)
- [Fills, costs and measurement](#fills-costs-and-measurement)
- [The verification suite](#the-verification-suite)
- [Results in detail](#results-in-detail)
- [The 3,750-setting search](#the-3750-setting-search)
- [What the video does not stress](#what-the-video-does-not-stress)
- [Dashboard and API](#dashboard-and-api)
- [Data](#data)
- [Repository map](#repository-map)
- [Getting started](#getting-started)
- [Commands](#commands)
- [Troubleshooting](#troubleshooting)
- [Limitations](#limitations)
- [Sources](#sources)
- [Contributing and license](#contributing-and-license)

## The verdict

**The trading claims hold; the search behind them does not.** On independent data with the 2023 gap filled, all 10 of the video’s headline claims are confirmed. 2020–2023 still earns only about three-quarters of the claimed profit, and the result depends on a handful of big trend days. The two claims about the 3,750-setting search itself fall short: the walk-forward is half the PDF’s, and the deflated Sharpe drops below 50% once all 3,750 tries are counted.

| Claim | Video / PDF | This replication | Status |
| --- | --- | --- | --- |
| Profitable on 2020–2023 (selection years) | +108.8R, PF 1.34 | +78.4R, PF 1.25 | Confirmed |
| Profitable on 2024–2025 (validation years) | +45.5R, PF 1.30 | +59.3R, PF 1.42 | Confirmed |
| Profitable on 2026 (out of sample) | +33.0R, PF 1.57 | +37.1R, PF 1.73 | Confirmed |
| Every development year 2020–2025 positive | 6 of 6 | 6 of 6 | Confirmed |
| Still profitable at 1 point slippage per fill | +107.4R, PF 1.22 | +107.2R, PF 1.23 | Confirmed |
| Still profitable with a 2-point spread all day (extra test) | not tested | +128.9R, PF 1.28 | Confirmed |
| All 243 neighbouring settings profitable in both periods | 243 / 243 and 243 / 243 | 243 / 243 and 243 / 243 | Confirmed |
| Beats random-direction controls | 199 of 200 below the strategy | 200 of 200 below the strategy | Confirmed |
| Weekly-bootstrap expectancy interval above zero | +0.075R to +0.251R per trade | +0.062R to +0.245R per trade | Confirmed |
| A plain stop + 15:55 exit beats the ATR trail (the PDF’s own finding) | +222.4R vs +154.3R | +217.1R vs +137.7R | Confirmed |
| Anchored walk-forward 2022–2025: every year positive | +30.9R · +25.7R · +39.8R · +5.7R (sum +102.1R) | +23.3R · +7.8R · +24.9R · −4.8R (sum +51.2R) | Partial |
| Deflated Sharpe above 50% at every trial count | 69.7% to 99.9% | 49.3% (N = 3,750) to 90.0% (N = 10) | Partial |

**Confirmed** means the same sign and at least 60% of the claimed size; **partial** means the same sign but smaller, or holding only part of the time; **failed** means the claim did not hold. 1R is the initial stop distance (the video risks $200 per trade). PF is profit factor. The search rows use a grid reconstructed from the PDF’s description, because the PDF lists the search’s axes and size but not its values ([details](#the-3750-setting-search)).

<p align="center">
  <img src="docs/assets/equity-curve.png" alt="Cumulative R from 2020 to 29 November 2026 for the ATR-trail strategy and the plain 15:55 exit, with the video's reported totals marked as diamonds" width="900">
</p>

## What changed in this re-run

This run redid every test from the beginning, on the branch `rerun/fill-data-gaps`. The previous published run (10 of 10 claims, with 111 sessions of 2023 untraded) is commit `b47043c` in the history.

| Change | Before | Now |
| --- | --- | --- |
| 2023 data gap | 111 sessions of 2023 untraded: HistData is missing whole hours on most of February to July 2023. | 109 of them filled. **114 of HistData’s 131 gap sessions** now come from Dukascopy’s quotes, 63 of them built from Dukascopy’s ticks [published on Hugging Face](https://huggingface.co/datasets/CarlosSilva1/ustech-ticks) (see [Data](#data)). So do the 9 sessions from 13 Nov 2026, where HistData stops, to the video’s last day. |
| Untraded sessions | 130 (2020: 5, 2023: 111, 2024: 6, 2025: 3, 2026: 5) | 16 (2020: 4, 2023: 2, 2024: 3, 2025: 3, 2026: 4). All 16 are short in both feeds, including the four March 2020 circuit-breaker halts. |
| Missing noise-band history | One missing session blocked that clock time for the next 14 sessions. | The band averages the last 14 sessions that *have* that clock time. The strict rule stays as a robustness row (2020–2025: +141.9R strict vs +137.7R). |
| The 3,750-setting search | Not replicated. | Re-run: selection rule, anchored walk-forward, CSCV and deflated Sharpe ([`search.py`](search.py)). Two new claims, 12 in total. |
| Pending data | — | Every day Dukascopy has not served yet is logged in [`data/sources.json`](data/sources.json) under `pending_dukascopy` (8 UTC days, 30 Nov to 8 Dec 2026); `python fetch_data.py` picks them up later. |

<p align="center">
  <img src="docs/assets/session-2023-05-26.png" alt="Five-minute candles for 26 May 2023, a session rebuilt from Dukascopy ticks: a 09:55 long above the noise band held to 15:55 for plus 5.33R" width="900">
</p>

26 May 2023 is one of the 111 sessions of 2023 that could not be traded before. Its bars are now built from Dukascopy’s ticks: a 09:55 long breaks above the noise band and rides the trend to the 15:55 exit for +5.33R, the best result on any filled session. 62 of the 109 filled 2023 sessions have a trade.

What moved: 2020–2023 rises from +71.4R to **+78.4R** (2023 from +5.1R to +21.4R), 2024–2025 from +58.5R to +59.3R, and 2026 goes from +38.0R to +37.1R, now measured to the video’s last day, 25 Nov. 2020 falls from +17.3R to +8.1R, mostly because the tolerant history rule now trades the weeks after the March 2020 halts: −5.6R from 9 March to 30 April, where the strict rule makes +0.5R (and +14.2R for the year).

## Why this exists

The video’s case rests on two things: a simple rule set, and an unusually thorough attempt to break it (parameter neighbourhoods, cost stress, window shifts, ablations, random-direction controls and a bootstrap). The viewer was explicit about what was still unresolved:

1. All of the evidence came from **one data feed** (FTMO bid/ask minute quotes).
2. The selected parameters came from a **search of 3,750 configurations** on 2020–2023.
3. Part of 2026 had already been seen before the rules were frozen.

The YouTuber re-tested on Nasdaq futures. This project adds a third, independent feed, keeps the frozen rules, re-runs the checks so that each claim can be compared one-to-one, and re-runs the search to test point 2.

## What the project implements

| Capability | Implementation |
| --- | --- |
| Exact rule rebuild | Every signal, filter, stop, exit and rearm rule from the PDF, in [`backtest.py`](backtest.py). |
| Independent data | HistData NSXUSD one-minute bid bars, converted to New York time, with every session HistData cannot trade taken from Dukascopy’s identical quotes ([`fetch_data.py`](fetch_data.py)). |
| Measured costs | Bid/ask spread profile per year and 5-minute slot from HistData ticks ([`fetch_spreads.py`](fetch_spreads.py)), plus 0.25 pt slippage per fill. |
| Claim-by-claim verification | 485 rule-level backtests and the 3,750-setting search, 4,235 in all, on 12 processes ([`verify.py`](verify.py), [`search.py`](search.py)). |
| Independent self-check | 25 random trades re-derived from raw minutes with separate, naive code, plus a check that the tick-built bars equal Dukascopy’s ([`test_backtest.py`](test_backtest.py)). |
| Interactive dashboard | Verdict, robustness, luck tests and the search, trade log with session charts, and rules ([`app.py`](app.py), [`ui/`](ui)). |
| Variant runner | Change any rule in the dashboard and re-run 2020–2026 in about 0.3 seconds. |
| Works without data | Committed `results/results.json` lets the dashboard open straight after cloning. |

## The strategy, exactly

All signals use **completed 5-minute bid candles**, including overnight history.

| Rule | Definition |
| --- | --- |
| Long signal | All five: close > EMA16 · EMA16 > its value 3 bars earlier · close > highest high of the prior 8 bars (signal candle excluded) · ER20 > 0.40 · close > upper noise boundary. |
| Short signal | Mirror image, still requiring ER20 > 0.40 and a close below the lower noise boundary. |
| Efficiency ratio | ER20 = \|close − close 20 bars ago\| ÷ sum of the 20 absolute close-to-close changes. |
| Noise boundary | m = mean of \|close at this clock time ÷ 09:30 open − 1\| over the last 14 full sessions that have that clock time. Upper = max(O, P) × (1 + m), lower = min(O, P) × (1 − m), with O today’s 09:30 open and P the previous full session’s 16:00 close. |
| Entry | Market order at the first quote after the signal candle closes, from 09:40 (inclusive) to 15:00 (exclusive), New York. |
| Initial stop | 2 × ATR14, where ATR is the simple average of true range. |
| Trailing stop | 3.5 × current ATR14 behind the best bid since entry, updated at M5 boundaries, only tightens. |
| Exit | Stop, or the first quote from 15:55 New York. No take profit, no breakeven. |
| Position rules | One position at a time. After a trade, rearm on an M5 close inside the noise band while flat, or on a new date. No daily cap. |
| Calendar | Full NYSE sessions only; weekends, holidays and early closes excluded. |
| Skips | Fewer than 14 earlier sessions with that clock time, incomplete signal candles, and entries delayed more than 60 seconds. |

The idea draws on three papers cited by the viewer: Zarattini, Aziz & Barbon’s noise boundary, Moskowitz, Ooi & Pedersen’s time-series momentum, and Grebenkov & Serror’s EMA trend-following analysis (see [Sources](#sources)).

## How a backtest runs

```mermaid
flowchart TB
    HD["HistData.com<br/>NSXUSD M1 bid bars + ticks"] -->|"fetch_data.py"| M1["data/nas100_m1.pkl<br/>New York time"]
    HF["Hugging Face ustech-ticks<br/>Dukascopy ticks, 2023 to May 2026"] -->|"gap sessions they cover whole"| M1
    DK["Dukascopy feed<br/>USATECHIDXUSD M1 bid bars"] -->|"other gap days and the tail"| M1
    M1 --> SRC["data/sources.json<br/>filled · short · pending days"]
    HD -->|"fetch_spreads.py"| SP["data/spread_samples.json<br/>spread per 5-min slot"]
    M1 --> PREP["backtest.prepare()<br/>M5 candles · full sessions · noise matrix"]
    PREP --> RUN["backtest.run(Params)<br/>signals · fills · stops"]
    SP --> RUN
    RUN --> STATS["stats() · yearly() · max_drawdown()"]
    STATS --> VER["verify.py<br/>485 backtests, 12 processes"]
    RUN --> SRCH["search.py<br/>3,750 settings · walk-forward · CSCV · DSR"]
    SRCH --> VER
    VER --> RES["results/results.json"]
    RES --> APP["app.py<br/>127.0.0.1:8765"]
    RUN -->|"/api/run · /api/day"| APP
    APP --> UI["ui/ dashboard<br/>Chart.js · FearGreedFlow dark"]
    TEST["test_backtest.py<br/>naive re-derivation"] -.-> RUN
```

1. **Prepare once.** `prepare()` builds M5 bid candles labelled by their close time, the list of full NYSE sessions from `pandas_market_calendars`, a matrix of 78 slot closes (09:35 to 16:00) per session, each session’s 09:30 open and previous 16:00 close, and the count of cash-session minutes per day. The result is cached in `data/prepared.pkl` and rebuilt whenever `backtest.py` or the data changes.
2. **Vectorise the filters.** For a given `Params`, the EMA, ER, ATR and breakout levels are computed over the whole continuous M5 series; long and short candidates become boolean matrices of shape *sessions × slots*.
3. **Walk each session.** A small state machine handles one-position-at-a-time and the rearm rule. When a candidate fires while armed, the trade is simulated on one-minute bars until it exits.
4. **Measure.** Each trade records entry, exit, stop distance, R, exit reason and its minute-close mark-to-market path, so drawdown includes open losses.

## Fills, costs and measurement

| Item | Model |
| --- | --- |
| Long entry | Bid open of the first minute after the signal + spread + 0.25 pt. |
| Short entry | Bid open − 0.25 pt. |
| Long stop | Fills on the bid at the stop, or at the minute’s open if price gapped through it, − 0.25 pt. |
| Short stop | Triggers when the ask (bid high + spread) reaches the stop; fills at the stop or the gapped ask open, + 0.25 pt. |
| Time exit | The 15:55 minute’s open on the exit side, ± 0.25 pt. |
| Spread | Median bid/ask spread for the trade’s year and 5-minute slot, measured from HistData ticks. Nearly flat through the session: about 1.4 pts in 2020–2024, 1.15 pts in 2025 and 0.96 pts in 2026. |
| Commission | None, as in the video. |
| R | (exit − entry) ÷ initial stop distance, signed by direction. No compounding. |
| Drawdown | Peak to trough of equity marked at every minute close, open trades included. |
| Stop updates | Applied when an M5 candle completes, effective from the next minute. |

## The verification suite

[`verify.py`](verify.py) runs everything below and writes `results/results.json`. Each robustness row is a complete system run, so holding times and later signals change with it, just as in the PDF.

| Family | What changes | Runs | Compared with |
| --- | --- | --- | --- |
| Headline periods | Nothing: the video’s rules | 1 | 2020–23, 2024–25, 2020–25, 2026 |
| Plain exit | Trail off: initial stop + 15:55 exit | 1 | PDF ablation |
| Slippage | 0.25, 0.5, 1 pt per fill | 3 | PDF cost table |
| Spread | Measured profile vs fixed 1, 2, 3 pts all day | 4 | Extra test |
| Entry window | 09:35, 09:40, 09:45, 09:50 start; 14:55, 15:05 end | 6 | PDF window table |
| ATR period | 10, 14, 20 | 3 | PDF |
| ER period | 14, 20, 28 | 3 | PDF |
| Breakeven | Off, +1R, +1.5R | 3 | PDF |
| Ablations | Without noise band, ER, EMA, trail, noise + ER; original EMA20 / 10-bar | 7 | PDF ablation table |
| Noise band | Lookback 10/14/20 × width ×0.8/1.0/1.2 | 9 | PDF range |
| Missing history | Last 14 sessions that have the slot (base) vs strict: skip if any of the 14 lacks it | 2 | Extra test |
| Neighbourhood | EMA 12/16/20 × breakout 6/8/10 × ER 0.30/0.40/0.50 × stop 1.5/2/2.5 × trail 3/3.5/4 | 243 | PDF neighbourhood |
| Random direction | A seeded coin picks long or short at every qualifying signal | 200 | PDF controls |
| Weekly bootstrap | Weeks of trades resampled with replacement | 10,000 samples | PDF interval |
| Search | EMA × breakout × ER × stop × trail × noise band on/off | 3,750 | PDF search, walk-forward, CSCV, DSR |

## Results in detail

Every figure in this section is read from the committed [`results/results.json`](results/results.json), so it can be checked without downloading market data. The video’s numbers sit under `claims`, ours under `base`, `robustness`, `neighborhood`, `random`, `bootstrap` and `search`. For example, `python -c "import json; print(json.load(open('results/results.json', encoding='utf-8'))['search']['walk_forward'])"` prints the walk-forward table below.

### By period

| Period | Trades (ours / video) | Net R | PF | Max DD |
| --- | --- | --- | --- | --- |
| 2020–2023 selection | 615 / 642 | +78.4R / +108.8R | 1.25 / 1.34 | 21.4R / 16.3R |
| 2024–2025 validation | 283 / 298 | +59.3R / +45.5R | 1.42 / 1.30 | 11.6R / 14.7R |
| 2020–2025 combined | 898 / 940 | +137.7R / +154.3R | 1.31 / 1.33 | 21.4R / 16.3R |
| 2026 out of sample | 124 / 131 | +37.1R / +33.0R | 1.73 / 1.57 | 17.5R / 11.0R |
| After the video (26 Nov 2026 on) | no full session yet | — | — | — |

Per trade, 2020–2025 earns **+0.153R** against the video’s +0.164R. With the 2023 gap filled, the trade count is within 5% of the video’s. The win rate is 38.6% (video 39.0%), with an average win of 1.69R and an average loss of 0.82R. By year: 2020 +8.1R, 2021 +18.8R, 2022 +30.2R, 2023 +21.4R, 2024 +35.5R, 2025 +23.8R, 2026 +37.1R to 25 Nov. After the video’s last day the data has no full session yet: 26 Nov is Thanksgiving, 27 Nov a half day, and 30 Nov on waits on Dukascopy’s feed; see [Pending days](#pending-days).

### Robustness (2020–2025 net R, ours vs video)

| Test | Ours | Video |
| --- | --- | --- |
| Slippage 0.5 / 1 pt per fill | +129.1R / +107.2R | +135.6R / +107.4R |
| Fixed spread 1 / 2 / 3 pts all day | +142.3R / +128.9R / +97.5R | not tested |
| Window from 09:35 / 09:45 / 09:50 | +151.5R / +137.6R / +103.8R | +178.1R / +150.0R / +119.9R |
| Window until 14:55 / 15:05 | +136.0R / +135.8R | +152.6R / +151.0R |
| ATR 10 / 20 | +127.2R / +157.3R | +140.6R / +187.5R |
| ER period 14 / 28 | +131.8R / +109.3R | +158.3R / +135.8R |
| Breakeven at +1R / +1.5R | +145.6R / +141.2R | +157.2R / +155.8R |
| Noise lookback × width (9 combos) | +114.0R to +149.9R | +134.0R to +180.7R |
| Strict missing-history rule | +141.9R, PF 1.32, 884 trades | not tested |
| Without noise band | +194.6R, PF 1.21, DD 33.5R, **2026 +16.8R** | +196.5R, PF 1.22, DD 35.7R |
| Without ER filter | +166.3R, PF 1.23, DD 21.5R | +210.5R, PF 1.27, DD 16.6R |
| Without EMA filter | identical to the base run | +153.3R (one trade different) |
| Initial stop + 15:55 exit | +217.1R, PF 1.41, **2026 +31.5R** | +222.4R, PF 1.41 |
| Without noise band and ER | +120.7R, PF 1.05, DD 80.0R | +118.7R, PF 1.06, DD 65.0R |

Every robustness row stays profitable, and the shapes match the PDF. Starting at 09:35 raises the total and starting later lowers it. Removing the noise band or ER raises the total but lowers the profit factor, and removing both nearly erases the edge.

<p align="center">
  <img src="docs/assets/neighbourhood.png" alt="Heat grid of 243 parameter combinations; every tile is profitable on 2020 to 2023" width="900">
</p>

**Neighbourhood:** 243 of 243 settings are profitable on 2020–2023, 243 of 243 on 2024–2025 and 243 of 243 in 2026; 213 of 243 are profitable in 2025 alone. The weakest settings make +31.0R on 2020–23 (video +80.1R) and +34.7R on 2024–25 (video +18.4R); the medians are +73.4R and +57.6R. The floor holds in both periods, but on the selection years it is well under half the video’s.

### Luck tests

<p align="center">
  <img src="docs/assets/random-direction.png" alt="Histogram of 200 random-direction runs centred near +28R, with the strategy at +137.7R on the far right" width="900">
</p>

- **Random direction:** median +27.6R (video +37.9R), 5th to 95th percentile −37.4R to +94.9R (video −26.1R to +99.0R), best run +129.1R. None of the 200 runs reached the strategy’s +137.7R; the PDF had one. The positive median shows that the exits alone capture some intraday trend; the direction still adds most of the result.
- **Weekly bootstrap:** 305 weeks, 10,000 resamples, 95% interval **+0.062R to +0.245R per trade** (mean +0.154R), close to the video’s +0.075R to +0.251R.
- **These controls do not adjust for the 3,750-setting search.** The PDF says the same; [the next section](#the-3750-setting-search) does.

### Fragility

| Measure | 2020–2025 | YouTuber’s futures re-test |
| --- | --- | --- |
| Without the best 5% of trades (45) | **−68.7R** (from +137.7R) | −48R |
| Longest losing streak | 11 trades, 5 Jan to 28 Jan 2022 | 12 |
| Longest wait for a new equity high | 313 days, 15 Sep 2023 to 24 Jul 2024 | 304 days |
| How trades end (all years) | 533 trailing stop · 357 initial stop · 132 at 15:55 | — |

<p align="center">
  <img src="docs/assets/session-2025-04-09.png" alt="Five-minute candles for 9 April 2025: a long stopped out at minus 1R, then a re-entry after a close inside the band held to 15:55 for plus 6.16R" width="900">
</p>

9 Apr 2025, the day of the tariff-pause rally, shows the rules at work. A 09:40 long is stopped for −1.00R, then the price closes back inside the band (rearm). A 13:20 long rides the rally to 15:55 for +6.16R.

## The 3,750-setting search

The PDF says the frozen rules were picked from 3,750 configurations on 2020–2023, and backs that up with an anchored walk-forward, a CSCV overfitting probability and a deflated Sharpe ratio. It names the axes and the count but not the values, so [`search.py`](search.py) reconstructs the grid:

| Axis | Values |
| --- | --- |
| EMA length | 8, 12, 16, 20, 24 |
| Breakout bars | 4, 6, 8, 10, 12 |
| ER threshold | 0.2, 0.3, 0.4, 0.5, 0.6 |
| Initial stop (× ATR) | 1, 1.5, 2, 2.5, 3 |
| Trail (× ATR) | 3, 3.5, 4 |
| Noise band | on, off |

5 × 5 × 5 × 5 × 3 × 2 = 3,750, and the video’s 243-setting neighbourhood sits exactly inside it (±1 step on every axis around EMA 16 · 8-bar · ER 0.40 · stop 2 · trail 3.5). Each setting is a full backtest; its daily R series feeds the statistics below.

<p align="center">
  <img src="docs/assets/search.png" alt="The 3,750-setting search re-run: the selection rule picks EMA 8, 4-bar, ER 0.50, stop 3, trail 3.5; anchored walk-forward +51.2R against the PDF's +102.1R; deflated Sharpe from 90.0% at 10 trials to 49.3% at 3,750" width="900">
</p>

- **Selection rule.** The PDF’s rule, best lower-quartile daily Sharpe among each setting’s neighbours on 2020–2023, picks **EMA 8 · 4-bar · ER 0.50 · stop 3× · trail 3.5× ATR**. The video’s setting ranks 1,714th of 3,750. The pick makes +48.0R on 2020–23, +34.2R on 2024–25 and +14.8R in 2026, all below the video’s setting.
- **Anchored walk-forward.** Pick on 2020 up to the year before, trade the year:

  | Year | Setting picked | Ours | Video | Video’s setting that year |
  | --- | --- | --- | --- | --- |
  | 2022 | EMA 8 · 6-bar · ER 0.20 · stop 3× · trail 3.5× | +23.3R | +30.9R | +30.2R |
  | 2023 | EMA 8 · 4-bar · ER 0.60 · stop 3× · trail 3.5× | +7.8R | +25.7R | +21.4R |
  | 2024 | EMA 8 · 4-bar · ER 0.50 · stop 3× · trail 3.5× | +24.9R | +39.8R | +35.5R |
  | 2025 | EMA 8 · 4-bar · ER 0.60 · stop 3× · trail 3.5× | −4.8R | +5.7R | +23.8R |
  | Sum | | **+51.2R** | +102.1R | +110.9R |

  The rule never re-picks the video’s setting, and the settings it does pick earn half as much. The video’s frozen setting would have made +110.9R over the same four years, so the setting is better than the procedure said to have found it.
- **Overfitting probability (CSCV).** 2020–2023 split into 16 blocks, all 12,870 half/half combinations: the best in-sample setting lands in the bottom half out of sample **56.4%** of the time (PDF 34.3%). On 2020–2025 it is 44.2%.
- **Deflated Sharpe.** The video’s setting has an annualised daily Sharpe of 1.07 on 2020–2023; the best of the grid has 1.49. The probability that its Sharpe beats the best of N lucky tries is 90.0% at N = 10, 75.0% at 100, 58.4% at 1,000 and **49.3% at 3,750** (PDF 69.7% to 99.9%, N not stated).
- **Losing settings.** 0 of 3,750 settings lose on 2024–2025 (video: 47) and 2 lose on 2020–2023. On this feed, nearly any trend setting made money in these years, which is part of why the search cannot tell the chosen one apart.

## What the video does not stress

- **The profit is in the tail.** Without its best 45 trades, 2020–2025 loses 68.7R. Most trades lose up to 1R; the largest single trade made +8.7R.
- **The search does not single out these rules.** Re-run on this feed, the PDF’s own selection rule picks a different setting, the walk-forward makes half the PDF’s total, and the overfitting checks do not clear 50%.
- **The noise band does the real work.** Without it, drawdown rises from 21.4R to 33.5R, the profit factor falls from 1.31 to 1.21, and 2026 shrinks from +37.1R to +16.8R.
- **EMA16 is redundant in this rule set.** Removing the EMA filter gives identical trades. A close outside the band that also breaks the 8-bar range already implies the trend.
- **The better exit flips out of sample.** The plain 15:55 exit wins 2020–2025 (+217.1R vs +137.7R), as the PDF found, but the ATR trail wins 2026 (+37.1R vs +31.5R).
- **The 2026 drawdown is about 1.6 times the claim** (17.5R vs 11.0R) on this feed.

## Dashboard and API

```sh
python app.py
```

Opens `http://127.0.0.1:8765`. The server binds to localhost only.

| Tab | What it shows |
| --- | --- |
| Verdict | Headline metrics, bottom line, claim-by-claim table, equity curve with the video’s running totals, results by period, net R by year. |
| Robustness | The 243-setting heat grid (switch between 2020–23, 2024–25, 2026 and 2025 alone) and every robustness family with the video’s number marked on each bar. |
| Luck tests | Random-direction histogram, weekly bootstrap interval, fragility measures, distribution of trade results, and the 3,750-setting search with its walk-forward and deflated-Sharpe tables. |
| Trades | Every trade, filterable by year, side and result. Click one to draw that session’s M5 candles with EMA16, noise band, entries, exits and the initial stop. Deep link: `#trades=2025-04-09`. |
| Rules and data | The exact rules, what differs from the video, where each session’s data came from, and the measured spread profile per year. |

The **Run a variant** panel re-runs 2020–2026 with your own settings and overlays the result on the Verdict tab as a blue line and column.

| Endpoint | Behaviour |
| --- | --- |
| `GET /results.json` | The verification results written by `verify.py`. |
| `POST /api/run` | JSON body with any `Params` fields; returns period stats, yearly R and the equity curve. Values are range-checked; invalid input returns 400. |
| `GET /api/day?date=YYYY-MM-DD` | M5 candles, EMA16, noise band and trades for one full session. |

Without downloaded market data, the dashboard shows the committed results; the two `/api` endpoints return 503 with instructions.

## Data

<p align="center">
  <img src="docs/assets/data-sources.png" alt="Dashboard Rules and data tab: HistData source, 114 of 131 gap sessions and the 9 sessions after HistData's last bar filled from Dukascopy, 63 built from Hugging Face ticks, 17 short in both feeds, 8 UTC days pending, sessions not traded per year and the end date" width="900">
</p>

| Item | Detail |
| --- | --- |
| Source | [HistData.com](https://www.histdata.com) NSXUSD (NAS100 CFD) one-minute **bid** bars, January 2019 to 13 Nov 2026. Every session HistData cannot trade, and every day from 13 to 29 Nov 2026, comes from [Dukascopy](https://www.dukascopy.com) USATECHIDXUSD bid quotes. |
| Time zone | HistData stamps UTC−5, but UTC−4 while Europe is on summer time (last Sunday of March to last Sunday of October). Bars are converted to New York time. `test_backtest.py` requires the 09:30 volatility spike on the 09:30 bar in every month. See [The clock fix](#the-clock-fix). |
| Gap fill | HistData is missing cash minutes on 131 full sessions, 111 of them in 2023. `fetch_data.py` replaces each one with its whole UTC day (the session and the night before it) from Dukascopy, which leaves no seam: HistData’s NAS100 bars are Dukascopy’s quotes. 114 sessions are filled: 51 from Dukascopy’s minute-candle feed and 63 from Dukascopy’s ticks. The 9 sessions from 13 Nov 2026, where HistData stops, come from the feed. |
| Tick source | [CarlosSilva1/ustech-ticks](https://huggingface.co/datasets/CarlosSilva1/ustech-ticks) on Hugging Face: Dukascopy USTECH bid/ask ticks via Tickstory, Parquet by year and month, CC BY 4.0. The 132 files for January 2023 to May 2026 (2.3 GB) match the dataset’s published sizes. Built into one-minute bid bars, they equal HistData on **all 280,723 cash minutes** of HistData’s whole sessions in that span, and Dukascopy’s own minute candles on 99.99% of the 76,309 minutes both have. Shifting them by an hour either way puts them 27 to 49 points off, so the clock is right. |
| Ask side | Bid + the measured spread profile for that year and 5-minute slot ([`data/spread_samples.json`](data/spread_samples.json)): September of each year from 2020 to 2026, measured on the corrected clock. |
| Untraded | A full session missing more than 5 of its 390 cash minutes is not traded: 2020: 4, 2023: 2, 2024: 3, 2025: 3, 2026: 4. All 16 are short in both feeds, among them the 9, 12, 16 and 18 March 2020 circuit-breaker halts. |
| End date | HistData stops at 13 Nov 2026; Dukascopy carries the data to 29 Nov 2026, past the video’s last day (25 Nov), so the 2026 out-of-sample period is complete. No full session follows it yet: 26 Nov is Thanksgiving, 27 Nov a half day, and 30 Nov on is [pending](#pending-days). |
| Record | [`data/sources.json`](data/sources.json) lists every filled session, which came from the ticks, which are short in both feeds and which UTC days are pending. |
| History | [`data/history/`](data/history) holds the same NAS100 and QQQ data, one file per month, so you can test on the same data points without downloading anything. See [Data history in this repository](#data-history-in-this-repository). |
| Downloads | `fetch_data.py` downloads the data afresh from HistData (about 40 MB of zips) and Dukascopy (about 17 KB per day); the tick files are downloaded separately. Its downloads (`data/raw/`) and pickles are not committed. Use them under each provider’s terms; the tick dataset’s CC BY 4.0 licence asks for the credit given here. |

### Data history in this repository

[`data/history/`](data/history) is a copy of the NAS100 and QQQ part of [Nasdaq-QQQ-Options-Data](https://github.com/Darthh/Nasdaq-QQQ-Options-Data) as of 9 Dec 2026: 654 files, 265 MB, one file per month in a folder per year. From January 2019 its NAS100 series is the series behind the published results, bar for bar (2,699,593 bars, to 29 Nov 2026).

| Folder | One file per month | Months |
| --- | --- | --- |
| `nasdaq100/nas100-m1/YYYY/` | `nas100_m1_YYYY-MM.parquet`: the series this project tests. HistData bid bars in New York time (no time zone attached), gap sessions filled from Dukascopy; columns `open high low close` | Jan 2016 – Nov 2026 (to the 29th), 3.7 M bars |
| `nasdaq100/histdata-m1/YYYY/` | `NSXUSD_YYYYMM.zip`: HistData’s NAS100 one-minute bid bars as downloaded, and each year’s gap report (`.txt`) | Jan 2016 – Nov 2026 (to the 13th) |
| `nasdaq100/dukascopy-m1/YYYY/MM/` | `USATECHIDXUSD_YYYYMMDD.bi5`: Dukascopy minute candles for the 112 UTC days used to fill gaps | Mar 2016 – Nov 2026 |
| `nasdaq100/sources_2016-2018.json` | The 2016–2018 sessions taken from Dukascopy (2019 on: [`data/sources.json`](data/sources.json)) | |
| `qqq/qqq-m1/YYYY/` | `qqq_m1_YYYY-MM.parquet`: QQQ one-minute bars, the NAS100 bars scaled by the previous close ratio, then real Yahoo bars from 13 Nov 2026 | Jan 2016 – Dec 2026 (to the 8th) |
| `qqq/yahoo-m1/YYYY/` | `qqq_1m_yahoo_YYYY-MM.parquet`: real Yahoo QQQ one-minute bars, pre-market to after-hours | 13 Nov – 8 Dec 2026 |
| `qqq/daily/YYYY/` | `qqq_daily_YYYY-MM.csv`: QQQ close, VXN, NAS100 close and their ratio per day | Dec 2015 – Dec 2026 |
| `qqq/vol_profile.json`, `qqq/sources.json` | [OptionsBacktests](https://github.com/Darthh/OptionsBacktests)’ intraday volatility profile and coverage log | |

To test on it instead of running `fetch_data.py` (needs `pyarrow`):

```sh
python -c "import glob, pandas as pd; pd.concat(map(pd.read_parquet, sorted(glob.glob('data/history/nasdaq100/nas100-m1/*/*.parquet')))).loc['2019':].to_pickle('data/nas100_m1.pkl')"
```

This writes `data/nas100_m1.pkl` from January 2019, as the published results use it. The 2016–2018 months were added later: HistData stamps them in New York time, and before 2019 HistData and Dukascopy sit 1–2 points apart, so a filled session can show a step where the two join (details in the data repository’s [2016 to 2018](https://github.com/Darthh/Nasdaq-QQQ-Options-Data#2016-to-2018) notes). This project does not use the QQQ data; it is here for anyone who wants the same QQQ points. The QQQ option chains and the 2.3 GB of tick files stay in the data repository.

The files keep their sources’ terms, not this repository’s MIT licence: HistData’s free-download terms, Dukascopy’s terms and Yahoo Finance’s terms. If you hold rights to any of them and want them removed, open an issue.

### Pending days

Dukascopy throttles its free feed to a short burst and then about one day a minute, answering 503 when asked faster. This run fetched what it could at that pace rather than get round the limit, and logged what is left in `data/sources.json`:

| Pending | UTC days | What they hold |
| --- | --- | --- |
| Everything after the last fetched day | 30 Nov to 8 Dec 2026, Saturdays excepted (8 days) | The first sessions after the video |

The four HistData gap sessions the ticks do not cover (2025-09-26, 2026-05-28, 2026-06-05, 2026-06-08) have since been fetched: Dukascopy is short on them too, so they join the table below.

| Short in both feeds (not traded) | Sessions |
| --- | --- |
| 2019 (before the backtest) | 25 Jan |
| 2020 | 9, 12, 16 and 18 Mar (market-wide circuit-breaker halts) |
| 2023 | 2 Jun, 7 Aug |
| 2024 | 7 Mar, 12 Aug, 26 Aug |
| 2025 | 1 Jul, 27 Aug, 26 Sep |
| 2026 | 24 Mar, 28 May, 5 Jun, 8 Jun |

To finish the fill later, run `python fetch_data.py` (it fetches only pending days, about 10 minutes for 8), then `python verify.py`. `python fetch_data.py --no-feed` rebuilds the data from what is cached without touching the feed.

### The clock fix

Earlier versions read HistData’s stamps as a fixed UTC−5 all year. Filling the 2023 gap from Dukascopy, whose stamps are UTC, showed that this was wrong for seven months of every year. From the last Sunday of March to the last Sunday of October, every bar landed one hour late. The “09:30 open” was the 08:30 price, entries ran from 08:40 to 14:00 and the “15:55” exit happened at 14:55. The spread measured “from 09:30 to 10:30” was really the pre-market spread. On the old data, the 09:30 bar is not the widest minute of the open in 55 of 95 months, every April to October.

The days below pin the rule down. They fall in the weeks when US and European clocks change on different dates. On each day, the closes of the two feeds are identical (median difference 0.00 points) at exactly one shift:

| Days checked | US summer time | Europe summer time | Shift that makes HistData match Dukascopy |
| --- | --- | --- | --- |
| 2020-03-24, 2021-11-02, 2022-03-22, 2022-10-31, 2024-03-12, 2026-03-24 | yes | no | none |
| 2019-06-12, 2020-03-31, 2022-03-29, 2022-10-25, 2023-09-19, 2026-07-15 | yes | yes | −60 min |
| 2022-11-15, 2023-01-10, 2026-11-10 | no | no | none |

So HistData’s stamps follow European daylight saving: they are London clock time minus 5 hours. `fetch_data.histdata_to_ny` and `fetch_spreads.py` both convert that way now.

## Repository map

```text
.
├── app.py                  # Local dashboard server, /api/run and /api/day
├── backtest.py             # Strategy engine: data prep, signals, fills, stats
├── verify.py               # Verification suite → results/results.json
├── search.py               # 3,750-setting search: selection, walk-forward, CSCV, deflated Sharpe
├── fetch_data.py           # HistData M1 bid bars + Dukascopy (feed or local ticks) for gap days → data/nas100_m1.pkl
├── fetch_spreads.py        # HistData ticks → data/spread_samples.json
├── test_backtest.py        # Independent re-derivation of 25 trades + invariants
├── data/
│   ├── history/            # NAS100 and QQQ data, one file per month (see Data history)
│   ├── sources.json        # Where each filled session came from; short and pending days (committed)
│   └── spread_samples.json # Measured spread profiles (committed); *.pkl and raw/ are ignored
├── results/
│   └── results.json        # Committed results so the dashboard opens without data
├── ui/
│   ├── index.html          # Dashboard layout
│   ├── style.css           # FearGreedFlow dark tokens and panels
│   ├── app.ts              # Charts, tables, variant runner, session charts
│   ├── dashboard.d.ts      # Results and API types
│   ├── app.js              # Compiled dashboard for the browser
│   ├── chart.umd.min.js    # Chart.js 4.5.1 (MIT)
│   ├── Inter.woff2         # Inter font
│   └── Inter-LICENSE.txt   # SIL Open Font License for Inter
├── docs/assets/            # README screenshots
├── requirements.txt
└── LICENSE
```

## Getting started

### Requirements

- Python **3.10 or newer**.
- `pandas`, `numpy`, `requests`, `pandas_market_calendars`, and `pyarrow` for the optional tick files (see [`requirements.txt`](requirements.txt)).
- A modern browser. Running the dashboard requires no Node.js, build step or API keys.

### Look at the results

```sh
git clone https://github.com/Darthh/NasdaqBacktests.git
cd NasdaqBacktests
python -m pip install -r requirements.txt
python app.py
```

The dashboard opens with the committed results. To start it without opening a browser, run `python app.py --no-browser`. The terminal prints the local URL, including the port the server selected. Open that URL from the same machine and stop the server with Ctrl+C. For a fixed local address, run `python app.py --port 9000 --no-browser` and open `http://127.0.0.1:9000`.

To check a fresh checkout, append `/results.json` to the printed URL. It should return the bundled results before you download market data. Variant runs and session charts need the data from the next step.

### Edit the dashboard

Edit [ui/app.ts](ui/app.ts). The types in [ui/dashboard.d.ts](ui/dashboard.d.ts) describe the results from `verify.py` and the responses from `app.py`. With Node.js and npm installed, run these commands from the repository root.

```sh
npm ci           # install the compiler and matching Chart.js types
npm test         # type-check without writing files
npm run build    # generate ui/app.js
```

Commit the generated `ui/app.js` with source changes so the dashboard still runs with Python alone. Keep the Chart.js version in `package.json` aligned with the bundled `ui/chart.umd.min.js`.

### Reproduce everything

```sh
python fetch_data.py      # HistData, then Dukascopy for the gap days (see below),
                          # or build the same file from data/history/ in a second
python fetch_spreads.py   # optional: fill in missing spread profiles
python test_backtest.py   # self-check
python verify.py          # 4,235 backtests; 803 s here on 12 processes
python app.py
```

To skip most of the Dukascopy wait, first put the tick dataset’s `year=2023` to `year=2026` folders in `data/raw/ustech-ticks/` (download them from the [dataset page](https://huggingface.co/datasets/CarlosSilva1/ustech-ticks/tree/main), keeping the `year=YYYY/month=MM/` folders). `fetch_data.py` then builds every gap session the ticks cover whole from them, and fetches only the rest from the feed.

The default is equivalent to `python fetch_data.py 2026 12`. It requests yearly archives from 2019 through 2025 and monthly archives for January through December 2026. The year and month arguments set the last archive to request. Check the printed date range and any `skip` messages before comparing results. A skipped archive may be unpublished or may have failed to download or parse. The script then fills each session HistData cannot trade, prints how many it filled, how many are short in both feeds and how many days are still pending, and writes that record to `data/sources.json`. Dukascopy throttles its free feed to about one day a minute, so a first run without the tick files takes two hours or more; later runs read the cache.

The repository includes the spread profiles used in the published results. `fetch_spreads.py` only downloads months missing from `data/spread_samples.json`. After `backtest.py` changes, `app.py` re-runs the verification suite automatically when data is present.

## Commands

| Command | Purpose / effect |
| --- | --- |
| `python app.py [--port PORT] [--no-browser]` | Start the dashboard on localhost. By default, try ports 8765 through 8784. With `--port`, use the requested port and exit if it is unavailable. |
| `python fetch_data.py [year] [month]` | Download HistData M1 bid bars into `data/raw/`, replace each session HistData cannot trade by Dukascopy bars (local ticks first, then the feed, cached in `data/raw/dukascopy/`), build `data/nas100_m1.pkl` and write `data/sources.json`. |
| `python fetch_data.py --no-feed` | The same without waiting on Dukascopy’s feed: uses cached days and local ticks, and lists the rest as pending. |
| `python fetch_spreads.py` | Measure missing yearly spread profiles from tick data, then delete the downloaded tick archives. |
| `python verify.py` | Run the full suite and the search, and write `results/results.json`; prints each claim’s status. |
| `python search.py` | Run only the 3,750-setting search and print its results (about 2 minutes). |
| `python test_backtest.py` | Re-derive 25 random trades with separate code; check entry window, sessions, no overlaps, 15:55 exits, loss bounds, the noise-band history rule and the tick-built bars. |
| `python backtest.py` | Run the base strategy and print the four headline periods. |

## Troubleshooting

| Symptom | Check / next step |
| --- | --- |
| `No results and no market data` | Run `python fetch_data.py`, then `python app.py`. |
| Variant run or session chart says “No market data yet” | The dashboard is showing committed results; download data with `fetch_data.py`. |
| `keep HistData for 2023-...` | Dukascopy did not answer after several retries (it answers 503 or drops connections when asked too quickly). The day is listed as pending; run `fetch_data.py` again later. Finished days are cached. |
| `... Dukascopy is missing cash minutes too` | Neither feed has that session in full. It stays untraded; nothing to fix. |
| `N UTC days still to fetch from the feed` | Pending days, listed in `data/sources.json`. Run `python fetch_data.py` when you can leave it about a minute per day. |
| `skip 2026-12: ... not a zip` | The server did not return a valid archive. Check whether HistData has published that month and retry a failed download. Earlier archives can still load. |
| `ImportError: ... pyarrow` | Only needed for the tick files: `python -m pip install -r requirements.txt`. |
| `... is not a full NYSE session in the data` | The date is a weekend, holiday or early close, or falls outside the data. |
| The requested port is busy | Choose a different `--port` or omit it to let the dashboard select a free port from 8765 through 8784. |
| Results look stale after editing `backtest.py` | Restart `app.py` (it re-runs the suite when data is present) or run `python verify.py`. |
| `ModuleNotFoundError: pandas_market_calendars` | `python -m pip install -r requirements.txt`. |
| Numbers differ from this README | Newer months add trades, and the figures here stop at 29 Nov 2026. If `fetch_data.py` has since fetched pending days, sessions after the video appear. Re-run `verify.py` and read the dashboard. |

## Limitations

- **Different instrument feed.** HistData and Dukascopy are the same NAS100 CFD quotes, not FTMO’s quotes or Nasdaq futures. The bars are bid-only, so the ask is modelled from measured spreads (one month per year), not observed trade by trade.
- **A few sessions are still missing.** 16 sessions from 2020 to 2026 are untraded, all short in both feeds. The data stops at 29 Nov 2026, so no session after the video’s last day is tested yet.
- **The tick-built sessions come from a third-party upload.** They match HistData and Dukascopy bar for bar where all three overlap, but they were not published by Dukascopy itself.
- **Minute-bar fills.** As in the video, stops and exits are filled from one-minute bars; the path inside a minute is unknown.
- **The search grid is a reconstruction.** The PDF names the search’s axes and size, not its values. A different grid of the same size could give a different walk-forward, CSCV and deflated Sharpe; the 243-setting neighbourhood is the one part known to match.
- **No commission or financing**, matching the video. Live CFD or futures trading adds both, plus execution risk this model does not capture.
- **One market, one era.** Results cover NAS100 from 2020 to 29 Nov 2026 only.

## Sources

- Algovibes, “A Viewer Built a Day Trading Strategy I Couldn’t Break” (YouTube, December 2026): the video, the YouTuber’s futures re-test, and the viewer’s PDF “The Strategy I Couldn’t Break: NAS100 intraday trend following” (28 Nov 2026), whose rules and results are quoted above.
- Zarattini, Aziz & Barbon, *Beat the Market* (2024/2025): the 14-session time-of-day noise boundary. [PDF](https://concretumgroup.com/wp-content/uploads/2026/02/Beat-the-Market.pdf)
- Moskowitz, Ooi & Pedersen, *Time Series Momentum* (2012): the continuation and volatility-scaling rationale. [PDF](https://w4.stern.nyu.edu/facdir/lpederse/papers/TimeSeriesMomentum.pdf)
- Grebenkov & Serror, *Following a Trend with an Exponential Moving Average* (2013/2014): trend timescales and costs. [arXiv](https://arxiv.org/pdf/1308.5658)
- Bailey & López de Prado, *The Deflated Sharpe Ratio* (2014), and Bailey, Borwein, López de Prado & Zhu, *The Probability of Backtest Overfitting* (2015): the deflated Sharpe and CSCV used in [`search.py`](search.py).
- CarlosSilva1, [ustech-ticks](https://huggingface.co/datasets/CarlosSilva1/ustech-ticks) (Hugging Face, CC BY 4.0): Dukascopy NAS100 ticks used for 63 gap sessions.

## Contributing and license

Keep changes focused and reproducible: run `python test_backtest.py` and `python verify.py`, and commit the updated `results/results.json` and `data/sources.json` with any engine or data change. When a rule interpretation is ambiguous, document the choice in [`backtest.py`](backtest.py) and in the dashboard’s Rules tab. Do not commit downloaded market data outside `data/history/`, the source video or screenshots of the viewer’s PDF.

Code is distributed under the [MIT License](LICENSE). The data in `data/history/` keeps its sources’ terms ([Data history](#data-history-in-this-repository)). Chart.js is MIT-licensed; the Inter font is distributed under the [SIL Open Font License](ui/Inter-LICENSE.txt). The dashboard’s look follows [FearGreedFlow](https://feargreedflow.com). Third-party names and marks belong to their respective owners. Nothing here is financial advice.
