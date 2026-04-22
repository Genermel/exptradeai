#!/usr/bin/env python3
"""End-to-end vertical-slice demo.

Generates synthetic ES 1-minute bars (default) or fetches real market data
via yfinance, drives them through ESNQBot, executes signals via
ExecutionSimulator, records performance metrics, and prints a formatted
summary.

Usage
-----
    python -m exptradeai.scripts.demo_run            # synthetic data
    python -m exptradeai.scripts.demo_run --real     # live yfinance data
    python -m exptradeai.scripts.demo_run --real --symbol NQ=F --period 5d --interval 5m
    exptradeai-demo          # if installed with pip install -e .
    exptradeai-demo --real
"""
from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta

from exptradeai.analytics.metrics import PerformanceMetrics
from exptradeai.bots.es_nq_bot import ESNQBot
from exptradeai.execution.simulator import ExecutionSimulator, Fill, ClosedTrade
from exptradeai.feeds.events import BarClose, SignalEvent
from exptradeai.feeds.yfinance_feed import YFinanceFeed


# ── synthetic data ─────────────────────────────────────────────────────────────


def generate_bars(
    symbol: str,
    n: int = 300,
    start_price: float = 5500.0,
    seed: int = 42,
) -> list[BarClose]:
    """Generate *n* synthetic 1-minute OHLCV bars.

    Uses a trending random-walk that periodically reverses to create the
    kind of directional structure the breakout detector looks for.

    Parameters
    ----------
    symbol      : Instrument label (e.g. "ES").
    n           : Number of bars to generate.
    start_price : Opening price of the first bar.
    seed        : RNG seed for reproducible output.
    """
    rng = random.Random(seed)
    bars: list[BarClose] = []
    price = start_price
    t0 = datetime(2026, 4, 21, 9, 30, 0)

    trend = 0.0
    trend_ttl = 0
    for i in range(n):
        if trend_ttl <= 0:
            trend = rng.gauss(0.0, 0.35)
            trend_ttl = rng.randint(15, 50)
        trend_ttl -= 1

        change = trend + rng.gauss(0.0, 1.8)
        bar_open = price
        bar_close = price + change
        wick_h = abs(rng.gauss(0.0, 0.9))
        wick_l = abs(rng.gauss(0.0, 0.9))
        bar_high = max(bar_open, bar_close) + wick_h
        bar_low = min(bar_open, bar_close) - wick_l

        # Volume scales with absolute move (busy bars are bigger)
        vol_scale = 1.0 + abs(change) / 1.8
        volume = max(100, int(rng.gauss(2000, 350) * vol_scale))

        def snap(p: float) -> float:          # ES ticks at 0.25
            return round(p / 0.25) * 0.25

        bars.append(
            BarClose(
                symbol=symbol,
                timestamp=t0 + timedelta(minutes=i),
                open=snap(bar_open),
                high=snap(bar_high),
                low=snap(bar_low),
                close=snap(bar_close),
                volume=volume,
            )
        )
        price = bar_close

    return bars


# ── formatting helpers ─────────────────────────────────────────────────────────

_W = 64
_WIDE = "=" * _W
_THIN = "-" * _W


def _header(text: str) -> None:
    print(f"\n{_WIDE}")
    print(f"  {text}")
    print(_WIDE)


def _section(text: str) -> None:
    print(f"\n{_THIN}")
    print(f"  {text}")
    print(_THIN)


def _row(*cols: str, widths: list[int]) -> str:
    return "  " + "  ".join(c.ljust(w) for c, w in zip(cols, widths))


# ── main ───────────────────────────────────────────────────────────────────────


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="EXPTradeAI demo runner")
    p.add_argument("--real", action="store_true", help="Fetch real data via yfinance")
    p.add_argument("--symbol", default="ES=F", help="yfinance ticker (default: ES=F)")
    p.add_argument("--period", default="5d", help="Lookback period for yfinance (default: 5d)")
    p.add_argument("--interval", default="5m", help="Bar interval for yfinance (default: 5m)")
    return p.parse_args()


def main() -> None:
    args = _parse_args()

    if args.real:
        symbol = args.symbol
        _header(f"EXPTradeAI  |  Live Data Demo  |  {symbol}")
        print(f"\n  Fetching {args.interval} bars via yfinance  (period={args.period}) ...\n")
        feed = YFinanceFeed(symbol)
        bars = feed.fetch(period=args.period, interval=args.interval)
        if not bars:
            print("  ERROR: yfinance returned no data. Check symbol and network.\n")
            return
        n_bars = len(bars)
        print(f"  {n_bars} bars loaded  ({bars[0].timestamp:%Y-%m-%d %H:%M} UTC"
              f"  ->  {bars[-1].timestamp:%Y-%m-%d %H:%M} UTC)\n")
    else:
        symbol = "ES"
        n_bars = 300
        _header(f"EXPTradeAI  |  Vertical Slice Demo  |  {symbol}")
        print(f"\n  Generating {n_bars} x 1-min synthetic bars (seed=42, start=5500.00)\n")
        bars = generate_bars(symbol, n=n_bars)

    # ── components ──────────────────────────────────────────────────────────────
    bot = ESNQBot(symbol)
    sim = ExecutionSimulator(
        tick_size=0.25,
        point_value=50.0,  # $50/pt for ES
        spread_ticks=1,
        slippage_ticks=1,
        stop_atr_mult=1.5,
        target_atr_mult=3.0,
    )
    metrics = PerformanceMetrics()

    signals: list[SignalEvent] = []
    fills: list[Fill] = []

    # ── replay loop ─────────────────────────────────────────────────────────────
    bot.on_start()
    for bar in bars:
        for event in bot.process_event(bar):
            if isinstance(event, SignalEvent):
                signals.append(event)
                fill = sim.on_signal(event, bar, atr=bot.atr.value)
                if fill:
                    fills.append(fill)
        for trade in sim.on_bar(bar):
            metrics.record(trade)
    bot.on_stop()

    # ── signals table ────────────────────────────────────────────────────────────
    _section(f"Signals  ({len(signals)} fired)")
    if signals:
        cw = [5, 5, 6, 8, 26]
        print(_row("Time", "Dir", "Score", "Label", "Features", widths=cw))
        print(_row(*["-" * w for w in cw], widths=cw))
        for sig in signals:
            t = sig.timestamp.strftime("%H:%M")
            f = sig.features
            feat = (
                f"{'V+' if f.get('vwap_alignment') else 'V-'}"
                f" {'E+' if f.get('ema_alignment') else 'E-'}"
                f" {'D+' if f.get('delta_confirmation') else 'D-'}"
                f" str={f.get('breakout_strength', 0):.2f}"
            )
            print(_row(t, sig.direction[:5].upper(), f"{sig.score:.1f}", sig.label, feat, widths=cw))

    # ── fills table ──────────────────────────────────────────────────────────────
    _section(f"Fills  ({len(fills)} executed,  {len(sim.open_positions)} still open)")
    if fills:
        cw = [5, 5, 8, 8, 8, 6, 5]
        print(_row("Time", "Dir", "Entry", "Stop", "Target", "Risk", "Scr", widths=cw))
        print(_row(*["-" * w for w in cw], widths=cw))
        for f in fills:
            print(_row(
                f.filled_at.strftime("%H:%M"),
                f.direction[:5].upper(),
                f"{f.entry_price:.2f}",
                f"{f.stop_price:.2f}",
                f"{f.target_price:.2f}",
                f"{f.risk_points:.2f}",
                f"{f.signal_score:.0f}",
                widths=cw,
            ))

    # ── closed trades table ──────────────────────────────────────────────────────
    closed = metrics.trades
    _section(f"Closed Trades  ({len(closed)} completed)")
    if closed:
        cw = [5, 5, 8, 8, 7, 7, 5]
        print(_row("Time", "Dir", "Entry", "Exit", "Reason", "R", "Score", widths=cw))
        print(_row(*["-" * w for w in cw], widths=cw))
        for t in closed:
            sign = "+" if t.outcome_r >= 0 else ""
            pnl_str = f"{sign}{t.outcome_r:.3f}"
            print(_row(
                t.exited_at.strftime("%H:%M"),
                t.fill.direction[:5].upper(),
                f"{t.fill.entry_price:.2f}",
                f"{t.exit_price:.2f}",
                t.exit_reason,
                pnl_str,
                f"{t.fill.signal_score:.0f}",
                widths=cw,
            ))

    # ── equity curve (sparkline) ──────────────────────────────────────────────────
    if closed:
        _section("Equity Curve  (R)")
        equity = 0.0
        points: list[float] = []
        for t in closed:
            equity += t.outcome_r
            points.append(round(equity, 2))

        # Compact ASCII equity line: one char per closed trade
        chars = " ._-+*#"
        lo, hi = min(points), max(points)
        span = hi - lo if hi != lo else 1.0
        line = "  "
        for p in points:
            idx = int((p - lo) / span * (len(chars) - 1))
            line += chars[idx]
        print(line)
        print(f"  lo={lo:+.2f}R   hi={hi:+.2f}R   final={points[-1]:+.2f}R")

    # ── performance summary ───────────────────────────────────────────────────────
    s = metrics.summary()
    _section("Performance")
    if s["total_trades"] == 0:
        print("  No closed trades — indicators may still be warming up.")
        print("  Try increasing n_bars or lowering BREAKOUT_ATR_MULT.")
    else:
        pf_str = f"{s['profit_factor']:.3f}" if s["profit_factor"] is not None else "inf"
        rows = [
            ("Trades",         f"{s['total_trades']}  ({s['wins']}W / {s['losses']}L)"),
            ("Win rate",       f"{s['win_rate'] * 100:.1f}%"),
            ("Avg R",          f"{s['avg_r']:+.4f}"),
            ("Avg win R",      f"{s['avg_win_r']:+.4f}"),
            ("Avg loss R",     f"{s['avg_loss_r']:+.4f}"),
            ("Total R",        f"{s['total_r']:+.2f}"),
            ("Max drawdown",   f"{s['max_drawdown_r']:.2f} R"),
            ("Profit factor",  pf_str),
            ("Expectancy",     f"{s['expectancy']:+.4f} R/trade"),
            ("Largest win",    f"{s['largest_win_r']:+.4f} R"),
            ("Largest loss",   f"{s['largest_loss_r']:+.4f} R"),
        ]
        for label, value in rows:
            print(f"  {label:<22} {value}")

    # ── footer ────────────────────────────────────────────────────────────────────
    print(f"\n{_WIDE}")
    print("  Dashboard:  exptradeai-api")
    print("  API docs:   http://localhost:8000/docs")
    print(_WIDE + "\n")


if __name__ == "__main__":
    main()
