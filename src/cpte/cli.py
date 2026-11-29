"""Command line: `cpte all` reproduces the whole study."""

from __future__ import annotations

import argparse
import logging
import subprocess
import sys

from .config import ROOT, load_config


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="cpte", description="Cointegrated Pairs Trading Engine")
    ap.add_argument("--config", default=None, help="path to a TOML config (default configs/default.toml)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("download", help="download / refresh Yahoo prices for every universe")
    b = sub.add_parser("backtest", help="run the full study and write reports/")
    b.add_argument("--universe", action="append", help="limit to a universe (us, etf, futures, fx, rates)")
    b.add_argument("--method", action="append", help="limit to a method")
    sub.add_parser("report", help="rebuild reports/RESULTS.md and tables from saved backtests")
    s = sub.add_parser("signals", help="pairs selected from the latest 12 months and today's z-scores")
    s.add_argument("--universe", default="us")
    s.add_argument("--method", default="scanner")
    sub.add_parser("app", help="launch the Streamlit app")
    sub.add_parser("all", help="download + backtest + report")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = load_config(a.config)

    from . import pipeline

    if a.cmd in ("download", "all"):
        pipeline.download_all(cfg)
    if a.cmd == "backtest":
        pipeline.run_study(cfg, a.universe, a.method)
    if a.cmd == "all":
        pipeline.run_study(cfg)
    if a.cmd == "report":
        pipeline.write_tables(cfg)
    if a.cmd == "signals":
        print(pipeline.latest_pairs(cfg, a.universe, a.method).round(3).to_string(index=False))
    if a.cmd == "app":
        subprocess.run([sys.executable, "-m", "streamlit", "run", str(ROOT / "streamlit_app.py")], check=False)


if __name__ == "__main__":
    main()
