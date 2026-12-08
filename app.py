"""NAS100 strategy replication dashboard.  Run:  python app.py   (opens http://127.0.0.1:8765)

Serves the UI in ui/, the verification results, and two endpoints:
  POST /api/run   re-run the strategy with your own settings
  GET  /api/day   M5 candles, EMA, noise band and trades for one session (for the trade chart)
"""
from __future__ import annotations

import json
import mimetypes
import socket
import sys
import threading
import webbrowser
from argparse import ArgumentParser
from dataclasses import asdict, fields, replace
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import pandas as pd

import backtest as bt
import verify
from backtest import Params

ROOT = Path(__file__).parent
UI = ROOT / "ui"
RESULTS = verify.OUT
LOCK = threading.Lock()  # the engine keeps module-level state; one run at a time

# Allowed ranges for user-supplied settings (this is the trust boundary).
LIMITS = dict(ema=(2, 200), breakout=(2, 100), er_period=(2, 200), er_min=(0.0, 0.99), atr_period=(2, 200),
              stop_atr=(0.2, 20.0), trail_atr=(0.0, 20.0), breakeven_r=(0.0, 20.0), noise_lookback=(2, 60),
              noise_width=(0.1, 5.0), spread=(-1.0, 50.0), slippage=(0.0, 50.0))
BOOLS = ("use_noise", "use_er", "use_ema")
TIMES = ("window_start", "window_end")


def parse_params(body: dict) -> Params:
    base, kw = Params(), {}
    types = {f.name: f.type for f in fields(Params)}
    for k, (lo, hi) in LIMITS.items():
        if k in body:
            v = float(body[k])
            if not np.isfinite(v) or not lo <= v <= hi:
                raise ValueError(f"{k} must be between {lo} and {hi}")
            kw[k] = int(v) if "int" in str(types[k]) else v
    for k in BOOLS:
        if k in body:
            kw[k] = bool(body[k])
    for k in TIMES:
        if k in body:
            v = str(body[k])
            h, _, m = v.partition(":")
            if not (h.isdigit() and m.isdigit() and 9 * 60 + 35 <= int(h) * 60 + int(m) <= 15 * 60 + 50):
                raise ValueError(f"{k} must be a time between 09:35 and 15:50")
            kw[k] = f"{int(h):02d}:{int(m):02d}"
    p = replace(base, **kw)
    if p.window_start >= p.window_end:
        raise ValueError("window start must be before window end")
    return p


def run_variant(p: Params) -> dict:
    with LOCK:
        res = bt.run(p)
    df = bt.to_frame(res)
    return dict(params=asdict(p), periods={k: bt.stats(res, a, b) for k, (a, b) in verify.PERIODS.items()},
                yearly=bt.yearly(res), equity=verify.equity(df) if len(df) else [])


@lru_cache(maxsize=1)
def _day_context():
    d = bt.load()
    p = Params()
    ind = bt.indicators(d, p)
    m = bt.noise_m(d, p.noise_lookback)
    df = bt.to_frame(bt.run(p))
    return d, ind, m, df


def day_payload(date: str) -> dict:
    with LOCK:
        d, ind, m, trades = _day_context()
    day = pd.Timestamp(date).normalize()
    i = int(np.searchsorted(d["days"], day))
    if i >= len(d["days"]) or d["days"][i] != day:
        raise ValueError(f"{date} is not a full NYSE session in the data")
    J = d["J"][i]
    O, P = d["O"][i], d["P"][i]
    up, lo = np.fmax(O, P) * (1 + m[i]), np.fmin(O, P) * (1 - m[i])
    ok = J >= 0
    jj = J.clip(min=0)
    pick = lambda a: [round(float(x), 2) if k else None for x, k in zip(a[jj], ok)]
    labels = [f"{(bt.FIRST_SLOT + 5 * k) // 60:02d}:{(bt.FIRST_SLOT + 5 * k) % 60:02d}" for k in range(bt.SLOTS)]
    tday = trades[trades["entry_t"].dt.normalize() == day]
    return dict(date=str(day.date()), labels=labels, open=pick(d["o5"]), high=pick(d["h5"]), low=pick(d["l5"]),
                close=pick(d["c5"]), ema=pick(ind["ema"]),
                upper=[round(float(x), 2) if np.isfinite(x) else None for x in up],
                lower=[round(float(x), 2) if np.isfinite(x) else None for x in lo],
                day_open=None if np.isnan(O) else round(float(O), 2),
                prev_close=None if np.isnan(P) else round(float(P), 2),
                trades=[dict(side="Long" if t.side == 1 else "Short", entry_t=t.entry_t.strftime("%H:%M"),
                             exit_t=t.exit_t.strftime("%H:%M"), entry=round(t.entry, 2), exit=round(t.exit, 2),
                             stop=round(t.entry - t.side * t.stop_dist, 2), r=round(t.r, 3), reason=t.reason)
                        for t in tday.itertuples()])


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):  # keep the console quiet
        pass

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(verify.r2(obj), default=str).encode(), "application/json")

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/results.json":
            return self._send(200, RESULTS.read_bytes(), "application/json")
        if url.path == "/api/day":
            try:
                return self._json(day_payload(parse_qs(url.query).get("date", [""])[0]))
            except FileNotFoundError:
                return self._json({"error": NO_DATA}, 503)
            except (ValueError, TypeError) as e:
                return self._json({"error": str(e)}, 400)
        name = "index.html" if url.path in ("", "/") else url.path.lstrip("/")
        f = (UI / name).resolve()
        if UI.resolve() not in f.parents or not f.is_file():  # no path traversal out of ui/
            return self._send(404, b"not found", "text/plain")
        self._send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "application/octet-stream")

    def do_POST(self):
        if urlparse(self.path).path != "/api/run":
            return self._send(404, b"not found", "text/plain")
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 10_000:
                raise ValueError("request too large")
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("expected a JSON object")
            self._json(run_variant(parse_params(body)))
        except FileNotFoundError:
            self._json({"error": NO_DATA}, 503)
        except (ValueError, TypeError, json.JSONDecodeError) as e:
            self._json({"error": str(e)}, 400)


NO_DATA = "No market data yet: run  python fetch_data.py  then restart the app."


class DashboardServer(ThreadingHTTPServer):
    def server_bind(self) -> None:
        if sys.platform == "win32":
            # Windows address reuse can let two dashboard processes bind the same port.
            self.allow_reuse_address = False
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def main(port: int = 8765, *, scan_ports: bool = True, open_browser: bool = True) -> None:
    has_data = bt.M1_FILE.exists()
    stale = RESULTS.exists() and RESULTS.stat().st_mtime < (ROOT / "backtest.py").stat().st_mtime
    if has_data and (not RESULTS.exists() or stale):
        print("Running the verification suite first (about 15 seconds) ...")
        verify.main()
    elif not RESULTS.exists():
        sys.exit("No results and no market data. Run  python fetch_data.py  first.")
    elif not has_data:
        print("Showing the committed results. Variant runs and session charts need  python fetch_data.py")
    last_port = min(port + 19, 65535) if scan_ports else port
    for p in range(port, last_port + 1):
        try:
            srv = DashboardServer(("127.0.0.1", p), Handler)
            break
        except OSError:
            continue
    else:
        if last_port == port:
            sys.exit(f"Could not listen on 127.0.0.1:{port}. Choose another port.")
        sys.exit(f"No free port between {port} and {last_port}.")
    url = f"http://127.0.0.1:{srv.server_port}"
    print(f"Dashboard: {url}   (Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    with srv:
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    parser = ArgumentParser(description="Run the NasdaqBacktests dashboard on localhost.")
    parser.add_argument("--port", type=int, help="Listen on this port. By default, try ports 8765 through 8784.")
    parser.add_argument("--no-browser", action="store_true", help="Skip opening a browser.")
    args = parser.parse_args()
    if args.port is not None and not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    main(
        port=args.port if args.port is not None else 8765,
        scan_ports=args.port is None,
        open_browser=not args.no_browser,
    )
