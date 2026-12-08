<p align="center">
  <img src="docs/assets/dashboard-verdict.png" alt="NasdaqBacktests dashboard: verdict tab showing 10 of 10 claims confirmed, +129.9R for 2020 to 2025 and +38.0R in 2026" width="900">
</p>

<h1 align="center">NasdaqBacktests</h1>

<p align="center"><strong>An independent replication of the NAS100 day-trading strategy “I couldn’t break.”</strong><br>Same rules. Different data. Every claim re-tested.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-22c3ab" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/Python-%3E%3D3.10-333333" alt="Python 3.10 or newer">
  <img src="https://img.shields.io/badge/data-HistData_NAS100_M1-22c3ab" alt="Data: HistData NAS100 one-minute bars">
  <img src="https://img.shields.io/badge/backtests-483-333333" alt="483 backtests">
  <img src="https://img.shields.io/badge/status-research_only-dca94c" alt="Research only">
</p>

In December 2026 the Algovibes video **“A Viewer Built a Day Trading Strategy I Couldn’t Break”** presented a viewer’s intraday trend-following system for NAS100. The viewer published exact rules, results and a long list of robustness checks, and asked for the strategy to be *reproduced on independent data*. This repository does that. It rebuilds every rule in Python, runs it on a third data source neither of them used, re-runs the robustness and luck tests from the PDF, and shows the claim and the re-run side by side in a local dashboard styled after [FearGreedFlow](https://feargreedflow.com).

**Status: research replication.** The results describe one historical dataset with modelled costs. They are not a forecast, a trading recommendation or financial advice. A positive backtest, including one that survives every check here, does not establish that the strategy will make money live.

## Contents

- [The verdict](#the-verdict)
- [Why this exists](#why-this-exists)
- [What the project implements](#what-the-project-implements)
- [The strategy, exactly](#the-strategy-exactly)
- [How a backtest runs](#how-a-backtest-runs)
- [Fills, costs and measurement](#fills-costs-and-measurement)
- [The verification suite](#the-verification-suite)
- [Results in detail](#results-in-detail)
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

**Mostly true.** The edge reproduces on independent data, and all 10 of the video’s headline claims are confirmed. But 2020–2023 earns about two-thirds of the claimed profit, and the result depends on a handful of big trend days.

| Claim | Video / PDF | This replication | Status |
| --- | --- | --- | --- |
| Profitable on 2020–2023 (selection years) | +108.8R, PF 1.34 | +71.4R, PF 1.28 | Confirmed, though 111 sessions of 2023 cannot be traded yet (data gaps) |
| Profitable on 2024–2025 (validation years) | +45.5R, PF 1.30 | +58.5R, PF 1.42 | Confirmed |
| Profitable on 2026 (out of sample) | +33.0R, PF 1.57 | +38.0R, PF 1.88 | Confirmed |
| Every development year 2020–2025 positive | 6 of 6 | 6 of 6 | Confirmed |
| Still profitable at 1 point slippage per fill | +107.4R, PF 1.22 | +102.9R, PF 1.25 | Confirmed |
| Still profitable with a 2-point spread all day (extra test) | not tested | +121.9R, PF 1.31 | Confirmed |
| All 243 neighbouring settings profitable in both periods | 243 / 243 and 243 / 243 | 243 / 243 and 243 / 243 | Confirmed |
| Beats random-direction controls | 199 of 200 below the strategy | 200 of 200 below the strategy | Confirmed |
| Weekly-bootstrap expectancy interval above zero | +0.075R to +0.251R per trade | +0.068R to +0.265R per trade | Confirmed |
| A plain stop + 15:55 exit beats the ATR trail (the PDF’s own finding) | +222.4R vs +154.3R | +202.6R vs +129.9R | Confirmed |

These results use the corrected clock described in [The clock fix](#the-clock-fix). Before that fix, from late March to late October every bar was read an hour late, and only 9 of the 10 claims were confirmed.

**Confirmed** means the same sign and at least 60% of the claimed size; **partial** means the same sign but smaller; **failed** means the claim did not hold. 1R is the initial stop distance (the video risks $200 per trade). PF is profit factor.

<p align="center">
  <img src="docs/assets/equity-curve.png" alt="Cumulative R from 2020 to November 2026 for the ATR-trail strategy and the plain 15:55 exit, with the video's reported totals marked as diamonds" width="900">
</p>

## Why this exists

The video’s case rests on two things: a simple rule set, and an unusually thorough attempt to break it (parameter neighbourhoods, cost stress, window shifts, ablations, random-direction controls and a bootstrap). The viewer was explicit about what was still unresolved:

1. All of the evidence came from **one data feed** (FTMO bid/ask minute quotes).
2. The selected parameters came from a **search of 3,750 configurations** on 2020–2023.
3. Part of 2026 had already been seen before the rules were frozen.

The YouTuber re-tested on Nasdaq futures. This project adds a third, independent feed, keeps the frozen rules, and re-runs the checks so that each claim can be compared one-to-one.

## What the project implements

| Capability | Implementation |
| --- | --- |
| Exact rule rebuild | Every signal, filter, stop, exit and rearm rule from the PDF, in [`backtest.py`](backtest.py). |
| Independent data | HistData NSXUSD one-minute bid bars, converted to New York time ([`fetch_data.py`](fetch_data.py)). The script can also fill the sessions HistData is missing from Dukascopy’s identical feed; the published results do not include that fill yet. |
| Measured costs | Bid/ask spread profile per year and 5-minute slot from HistData ticks ([`fetch_spreads.py`](fetch_spreads.py)), plus 0.25 pt slippage per fill. |
| Claim-by-claim verification | 483 backtests across 12 processes in about 15 seconds ([`verify.py`](verify.py)). |
| Independent self-check | 25 random trades re-derived from raw minutes with separate, naive code ([`test_backtest.py`](test_backtest.py)). |
| Interactive dashboard | Verdict, robustness, luck tests, trade log with session charts, and rules ([`app.py`](app.py), [`ui/`](ui)). |
| Variant runner | Change any rule in the dashboard and re-run 2020–2026 in about 0.3 seconds. |
| Works without data | Committed `results/results.json` lets the dashboard open straight after cloning. |

## The strategy, exactly

All signals use **completed 5-minute bid candles**, including overnight history.

| Rule | Definition |
| --- | --- |
| Long signal | All five: close > EMA16 · EMA16 > its value 3 bars earlier · close > highest high of the prior 8 bars (signal candle excluded) · ER20 > 0.40 · close > upper noise boundary. |
| Short signal | Mirror image, still requiring ER20 > 0.40 and a close below the lower noise boundary. |
| Efficiency ratio | ER20 = \|close − close 20 bars ago\| ÷ sum of the 20 absolute close-to-close changes. |
| Noise boundary | m = mean of \|close at this clock time ÷ 09:30 open − 1\| over the previous 14 full sessions. Upper = max(O, P) × (1 + m), lower = min(O, P) × (1 − m), with O today’s 09:30 open and P the previous full session’s 16:00 close. |
| Entry | Market order at the first quote after the signal candle closes, from 09:40 (inclusive) to 15:00 (exclusive), New York. |
| Initial stop | 2 × ATR14, where ATR is the simple average of true range. |
| Trailing stop | 3.5 × current ATR14 behind the best bid since entry, updated at M5 boundaries, only tightens. |
| Exit | Stop, or the first quote from 15:55 New York. No take profit, no breakeven. |
| Position rules | One position at a time. After a trade, rearm on an M5 close inside the noise band while flat, or on a new date. No daily cap. |
| Calendar | Full NYSE sessions only; weekends, holidays and early closes excluded. |
| Skips | Missing history, incomplete signal candles, and entries delayed more than 60 seconds. |

The idea draws on three papers cited by the viewer: Zarattini, Aziz & Barbon’s noise boundary, Moskowitz, Ooi & Pedersen’s time-series momentum, and Grebenkov & Serror’s EMA trend-following analysis (see [Sources](#sources)).

## How a backtest runs

```mermaid
flowchart TB
    HD["HistData.com<br/>NSXUSD M1 bid bars + ticks"] -->|"fetch_data.py"| M1["data/nas100_m1.pkl<br/>New York time"]
    DK["Dukascopy<br/>USATECHIDXUSD M1 bid bars"] -->|"days HistData is missing"| M1
    HD -->|"fetch_spreads.py"| SP["data/spread_samples.json<br/>spread per 5-min slot"]
    M1 --> PREP["backtest.prepare()<br/>M5 candles · full sessions · noise matrix"]
    PREP --> RUN["backtest.run(Params)<br/>signals · fills · stops"]
    SP --> RUN
    RUN --> STATS["stats() · yearly() · max_drawdown()"]
    STATS --> VER["verify.py<br/>483 backtests, 12 processes"]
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
| Spread | Median bid/ask spread for the trade’s year and 5-minute slot, measured from HistData ticks. Nearly flat through the session: about 1.4 pts in 2020–2024, 1.15 pts in 2025 and 0.96 pts in 2026. (Before the clock fix, the 3.4-point pre-market spread appeared to run from 09:30 to 10:30.) |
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
| Neighbourhood | EMA 12/16/20 × breakout 6/8/10 × ER 0.30/0.40/0.50 × stop 1.5/2/2.5 × trail 3/3.5/4 | 243 | PDF neighbourhood |
| Random direction | A seeded coin picks long or short at every qualifying signal | 200 | PDF controls |
| Weekly bootstrap | Weeks of trades resampled with replacement | 10,000 samples | PDF interval |

## Results in detail

Every figure in this section is read from the committed [`results/results.json`](results/results.json), so it can be checked without downloading market data. The video’s numbers sit under `claims`, ours under `base`, `robustness`, `neighborhood`, `random` and `bootstrap`. For example, `python -c "import json; print(json.load(open('results/results.json', encoding='utf-8'))['neighborhood']['summary'])"` prints the neighbourhood counts and weakest settings quoted below.

### By period

| Period | Trades (ours / video) | Net R | PF | Max DD |
| --- | --- | --- | --- | --- |
| 2020–2023 selection | 511 / 642 | +71.4R / +108.8R | 1.28 / 1.34 | 21.4R / 16.3R |
| 2024–2025 validation | 278 / 298 | +58.5R / +45.5R | 1.42 / 1.30 | 11.6R / 14.7R |
| 2020–2025 combined | 789 / 940 | +129.9R / +154.3R | 1.33 / 1.33 | 21.4R / 16.3R |
| 2026 out of sample | 108 / 131 | +38.0R / +33.0R | 1.88 / 1.57 | 16.1R / 11.0R |

Per trade, 2020–2025 earns **+0.165R**, the same as the video’s +0.164R. The total is lower mainly because there are fewer trades, partly because 111 sessions of 2023 cannot be traded yet. The win rate is 38.8% (video 39.0%), with an average win of 1.71R and an average loss of 0.81R. By year: 2020 +17.3R, 2021 +18.8R, 2022 +30.2R, 2023 +5.1R, 2024 +35.4R, 2025 +23.1R, 2026 +38.0R to 13 Nov.

### Robustness (2020–2025 net R, ours vs video)

| Test | Ours | Video |
| --- | --- | --- |
| Slippage 0.5 / 1 pt per fill | +122.5R / +102.9R | +135.6R / +107.4R |
| Fixed spread 1 / 2 / 3 pts all day | +133.5R / +121.9R / +92.6R | not tested |
| Window from 09:35 / 09:45 / 09:50 | +144.5R / +130.3R / +95.0R | +178.1R / +150.0R / +119.9R |
| Window until 14:55 / 15:05 | +130.4R / +127.9R | +152.6R / +151.0R |
| ATR 10 / 20 | +124.0R / +148.7R | +140.6R / +187.5R |
| ER period 14 / 28 | +128.8R / +100.7R | +158.3R / +135.8R |
| Breakeven at +1R / +1.5R | +130.8R / +130.6R | +157.2R / +155.8R |
| Noise lookback × width (9 combos) | +110.7R to +138.4R | +134.0R to +180.7R |
| Without noise band | +166.2R, PF 1.19, DD 33.7R, **2026 +16.2R** | +196.5R, PF 1.22, DD 35.7R |
| Without ER filter | +175.3R, PF 1.28, DD 21.5R | +210.5R, PF 1.27, DD 16.6R |
| Without EMA filter | identical to the base run | +153.3R (one trade different) |
| Initial stop + 15:55 exit | +202.6R, PF 1.44, **2026 +28.6R** | +222.4R, PF 1.41 |
| Without noise band and ER | +78.9R, PF 1.03, DD 83.0R | +118.7R, PF 1.06, DD 65.0R |

Every robustness row stays profitable, and the shapes match the PDF. Starting at 09:35 raises the total and starting later lowers it. Removing the noise band or ER raises the total but lowers the profit factor, and removing both nearly erases the edge.

<p align="center">
  <img src="docs/assets/neighbourhood.png" alt="Heat grid of 243 parameter combinations; every tile is profitable on 2020 to 2023" width="900">
</p>

**Neighbourhood:** 243 of 243 settings are profitable on 2020–2023, 243 of 243 on 2024–2025 and 243 of 243 in 2026; 213 of 243 are profitable in 2025 alone. The weakest settings make +34.8R on 2020–23 (video +80.1R) and +35.6R on 2024–25 (video +18.4R). The floor holds in both periods, but on the selection years it is less than half the video’s.

### Luck tests

<p align="center">
  <img src="docs/assets/random-direction.png" alt="Histogram of 200 random-direction runs centred near +16R, with the strategy at +129.9R on the far right" width="900">
</p>

- **Random direction:** median +16.1R (video +37.9R), 5th to 95th percentile −48.1R to +62.9R, best run +107.6R. None of the 200 runs reached the strategy’s +129.9R; the PDF had one. The positive median shows that the exits alone capture some intraday trend; the direction still adds most of the result.
- **Weekly bootstrap:** 275 weeks, 10,000 resamples, 95% interval **+0.068R to +0.265R per trade** (mean +0.164R), close to the video’s +0.075R to +0.251R.
- **These controls do not adjust for the original 3,750-configuration search.** The PDF says the same.

### Fragility

| Measure | 2020–2025 | YouTuber’s futures re-test |
| --- | --- | --- |
| Without the best 5% of trades (39) | **−53.9R** (from +129.9R) | −48R |
| Longest losing streak | 11 trades, 5 Jan to 28 Jan 2022 | 12 |
| Longest wait for a new equity high | 313 days, 15 Sep 2023 to 24 Jul 2024 | 304 days |
| How trades end (all years) | 472 trailing stop · 315 initial stop · 110 at 15:55 | — |

<p align="center">
  <img src="docs/assets/session-2025-04-09.png" alt="Five-minute candles for 9 April 2025: a long stopped out at minus 1R, then a re-entry after a close inside the band held to 15:55 for plus 6.16R" width="900">
</p>

9 Apr 2025, the day of the tariff-pause rally, shows the rules at work. A 09:40 long is stopped for −1.00R, then the price closes back inside the band (rearm). A 13:20 long rides the rally to 15:55 for +6.16R.

## What the video does not stress

- **The profit is in the tail.** Without its best 39 trades, 2020–2025 loses 53.9R. Most trades lose up to 1R; the largest single trade made +8.7R.
- **The noise band does the real work.** Without it, drawdown rises from 21.4R to 33.7R, the profit factor falls from 1.33 to 1.19, and 2026 shrinks from +38.0R to +16.2R.
- **EMA16 is redundant in this rule set.** EMA lengths 5 to 100 produce identical trades; EMA 200 changes one trade. A close outside the band that also breaks the 8-bar range already implies the trend.
- **The better exit flips out of sample.** The plain 15:55 exit wins 2020–2025 (+202.6R vs +129.9R), as the PDF found, but the ATR trail wins 2026 (+38.0R vs +28.6R).
- **The 2026 drawdown is about 1.5 times the claim** (16.1R vs 11.0R) on this feed.

## Dashboard and API

```sh
python app.py
```

Opens `http://127.0.0.1:8765`. The server binds to localhost only.

| Tab | What it shows |
| --- | --- |
| Verdict | Headline metrics, bottom line, claim-by-claim table, equity curve with the video’s running totals, results by period, net R by year. |
| Robustness | The 243-setting heat grid (switch between 2020–23, 2024–25, 2026 and 2025 alone) and every robustness family with the video’s number marked on each bar. |
| Luck tests | Random-direction histogram, weekly bootstrap interval, fragility measures, distribution of trade results. |
| Trades | Every trade, filterable by year, side and result. Click one to draw that session’s M5 candles with EMA16, noise band, entries, exits and the initial stop. Deep link: `#trades=2025-04-09`. |
| Rules and data | The exact rules, what differs from the video, and the measured spread profile per year. |

The **Run a variant** panel re-runs 2020–2026 with your own settings and overlays the result on the Verdict tab as a blue line and column.

| Endpoint | Behaviour |
| --- | --- |
| `GET /results.json` | The verification results written by `verify.py`. |
| `POST /api/run` | JSON body with any `Params` fields; returns period stats, yearly R and the equity curve. Values are range-checked; invalid input returns 400. |
| `GET /api/day?date=YYYY-MM-DD` | M5 candles, EMA16, noise band and trades for one full session. |

Without downloaded market data, the dashboard shows the committed results; the two `/api` endpoints return 503 with instructions.

## Data

| Item | Detail |
| --- | --- |
| Source | [HistData.com](https://www.histdata.com) NSXUSD (NAS100 CFD) one-minute **bid** bars, January 2019 to the latest published month. |
| Time zone | HistData stamps UTC−5, but UTC−4 while Europe is on summer time (last Sunday of March to last Sunday of October). Bars are converted to New York time. `test_backtest.py` requires the 09:30 volatility spike on the 09:30 bar in every month. See [The clock fix](#the-clock-fix). |
| Gap days | `fetch_data.py` replaces each session HistData cannot trade with its whole UTC day (the session and the night before it) from [Dukascopy](https://www.dukascopy.com) USATECHIDXUSD one-minute bid bars. HistData’s NAS100 bars are Dukascopy’s quotes. On the 22 UTC days compared, from 2019 to March 2026, every bar matches: same count, same open, high, low and close. So the swap leaves no seam. **The published results do not include this fill yet.** Dukascopy throttles its free feed to about 9 days per 20 minutes, and the download was stopped at 12 of 131 days. |
| Ask side | Bid + the measured spread profile for that year and 5-minute slot ([`data/spread_samples.json`](data/spread_samples.json)): September of each year from 2020 to 2026, measured on the corrected clock. |
| Gaps | A full session missing more than 5 of its 390 cash minutes is not traded: 2020: 5, 2023: 111, 2024: 6, 2025: 3, 2026: 5 in the published results. Most of February to July 2023 is missing whole hours in both HistData’s minute and tick files. |
| End date | The data used here ends 13 Nov 2026; the video’s out-of-sample period runs to 25 Nov 2026. |
| Not included | Market data is not redistributed. `fetch_data.py` downloads it from HistData (about 40 MB of zips) and Dukascopy (about 17 KB per day). Use it under each provider’s terms. |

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
├── fetch_data.py           # HistData NSXUSD M1 bid bars (+ Dukascopy for gap days) → data/nas100_m1.pkl
├── fetch_spreads.py        # HistData ticks → data/spread_samples.json
├── test_backtest.py        # Independent re-derivation of 25 trades + invariants
├── data/
│   └── spread_samples.json # Measured spread profiles (committed); *.pkl and raw/ are ignored
├── results/
│   └── results.json        # Committed results so the dashboard opens without data
├── ui/
│   ├── index.html          # Dashboard layout
│   ├── style.css           # FearGreedFlow dark tokens and panels
│   ├── app.js              # Charts, tables, variant runner, session charts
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
- `pandas`, `numpy`, `requests`, `pandas_market_calendars` (see [`requirements.txt`](requirements.txt)).
- A modern browser. No Node.js, build step or API keys.

### Look at the results

```sh
git clone https://github.com/Darthh/NasdaqBacktests.git
cd NasdaqBacktests
python -m pip install -r requirements.txt
python app.py
```

The dashboard opens with the committed results. To start it without opening a browser, run `python app.py --no-browser`. The terminal prints the local URL, including the port the server selected. Open that URL from the same machine and stop the server with Ctrl+C. For a fixed local address, run `python app.py --port 9000 --no-browser` and open `http://127.0.0.1:9000`.

To check a fresh checkout, append `/results.json` to the printed URL. It should return the bundled results before you download market data. Variant runs and session charts need the data from the next step.

### Reproduce everything

```sh
python fetch_data.py      # use the default download window
python fetch_spreads.py   # optional: fill in missing spread profiles
python test_backtest.py   # self-check
python verify.py          # 483 backtests, about 15 s on 12 processes
python app.py
```

The default is equivalent to `python fetch_data.py 2026 12`. It requests yearly archives from 2019 through 2025 and monthly archives for January through December 2026. The year and month arguments set the last archive to request. Check the printed date range and any `skip` messages before comparing results. A skipped archive may be unpublished or may have failed to download or parse. The script then fetches Dukascopy minute bars for each session HistData cannot trade (about 130 days) and prints how many it filled. Dukascopy throttles its free feed hard, so the first run can take an hour or more; later runs read the cache.

The repository includes the spread profiles used in the published results. `fetch_spreads.py` only downloads months missing from `data/spread_samples.json`. After `backtest.py` changes, `app.py` re-runs the verification suite automatically when data is present.

## Commands

| Command | Purpose / effect |
| --- | --- |
| `python app.py [--port PORT] [--no-browser]` | Start the dashboard on localhost. By default, try ports 8765 through 8784. With `--port`, use the requested port and exit if it is unavailable. |
| `python fetch_data.py [year] [month]` | Download HistData M1 bid bars into `data/raw/`, replace each session HistData cannot trade by Dukascopy bars (cached in `data/raw/dukascopy/`), and build `data/nas100_m1.pkl`. |
| `python fetch_spreads.py` | Measure missing yearly spread profiles from tick data, then delete the downloaded tick archives. |
| `python verify.py` | Run the full suite and write `results/results.json`; prints each claim’s status. |
| `python test_backtest.py` | Re-derive 25 random trades with separate code; check entry window, sessions, no overlaps, 15:55 exits and loss bounds. |
| `python backtest.py` | Run the base strategy and print the four headline periods. |

## Troubleshooting

| Symptom | Check / next step |
| --- | --- |
| `No results and no market data` | Run `python fetch_data.py`, then `python app.py`. |
| Variant run or session chart says “No market data yet” | The dashboard is showing committed results; download data with `fetch_data.py`. |
| `keep HistData for 2023-...` | Dukascopy did not answer after several retries (it answers 503 or drops connections when asked too quickly). Run `fetch_data.py` again later; finished days are cached. |
| `skip 2026-12: ... not a zip` | The server did not return a valid archive. Check whether HistData has published that month and retry a failed download. Earlier archives can still load. |
| `... is not a full NYSE session in the data` | The date is a weekend, holiday or early close, or falls outside the data. |
| The requested port is busy | Choose a different `--port` or omit it to let the dashboard select a free port from 8765 through 8784. |
| Results look stale after editing `backtest.py` | Restart `app.py` (it re-runs the suite when data is present) or run `python verify.py`. |
| `ModuleNotFoundError: pandas_market_calendars` | `python -m pip install -r requirements.txt`. |
| Numbers differ from this README | Newer months add trades, and the 2026 figures here stop at 13 Nov 2026. If `fetch_data.py` filled gap days from Dukascopy, 2023 has more trades than the published results, which do not include the fill yet. Re-run `verify.py` and read the dashboard. |

## Limitations

- **Different instrument feed.** HistData is a NAS100 CFD feed, not FTMO’s quotes or Nasdaq futures. Its bars are bid-only, so the ask is modelled from measured spreads (one month per year), not observed trade by trade.
- **Missing 2023.** 111 sessions of 2023 are untradeable in the published results, which explains most of the 2020–2023 shortfall in trade count and much of the shortfall in profit. `fetch_data.py` can fill them from Dukascopy, but that download has not finished.
- **Minute-bar fills.** As in the video, stops and exits are filled from one-minute bars; the path inside a minute is unknown.
- **Selection bias remains.** The frozen rules were chosen from a large search on 2020–2023. The neighbourhood, random controls and bootstrap here do not adjust for that search, and part of 2026 was seen before the rules were frozen.
- **Not replicated:** the 3,750-configuration search itself and its CSCV / deflated-Sharpe diagnostics.
- **No commission or financing**, matching the video. Live CFD or futures trading adds both, plus execution risk this model does not capture.
- **One market, one era.** Results cover NAS100 from 2020 to 13 Nov 2026 only.

## Sources

- Algovibes, “A Viewer Built a Day Trading Strategy I Couldn’t Break” (YouTube, December 2026): the video, the YouTuber’s futures re-test, and the viewer’s PDF “The Strategy I Couldn’t Break: NAS100 intraday trend following” (28 Nov 2026), whose rules and results are quoted above.
- Zarattini, Aziz & Barbon, *Beat the Market* (2024/2025): the 14-session time-of-day noise boundary. [PDF](https://concretumgroup.com/wp-content/uploads/2026/02/Beat-the-Market.pdf)
- Moskowitz, Ooi & Pedersen, *Time Series Momentum* (2012): the continuation and volatility-scaling rationale. [PDF](https://w4.stern.nyu.edu/facdir/lpederse/papers/TimeSeriesMomentum.pdf)
- Grebenkov & Serror, *Following a Trend with an Exponential Moving Average* (2013/2014): trend timescales and costs. [arXiv](https://arxiv.org/pdf/1308.5658)

## Contributing and license

Keep changes focused and reproducible: run `python test_backtest.py` and `python verify.py`, and commit the updated `results/results.json` with any engine change. When a rule interpretation is ambiguous, document the choice in [`backtest.py`](backtest.py) and in the dashboard’s Rules tab. Do not commit market data, the source video or screenshots of the viewer’s PDF.

Code is distributed under the [MIT License](LICENSE). Chart.js is MIT-licensed; the Inter font is distributed under the [SIL Open Font License](ui/Inter-LICENSE.txt). The dashboard’s look follows [FearGreedFlow](https://feargreedflow.com). Third-party names and marks belong to their respective owners. Nothing here is financial advice.
