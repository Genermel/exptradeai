from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Query
from pydantic import BaseModel

from exptradeai.feeds.events import SignalEvent

# ── response models ───────────────────────────────────────────────────────────


class HealthResponse(BaseModel):
    status: str
    version: str
    signals_ingested: int
    trades_recorded: int


class SignalStats(BaseModel):
    total: int
    by_direction: dict[str, int]
    by_label: dict[str, int]
    avg_score: float
    latest_timestamp: str | None


# ── app ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="EXPTradeAI Dashboard",
    version="0.1.0",
    description="Signal monitoring and performance dashboard for EXPTradeAI.",
)

# In-memory stores — replaced per process; suitable for demo and single-worker
# deployments.  Use a database for multi-worker or persistent operation.
_signals: list[SignalEvent] = []
_trade_records: list[dict[str, Any]] = []


# ── routes ────────────────────────────────────────────────────────────────────


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Service liveness check with basic counts."""
    return HealthResponse(
        status="ok",
        version="0.1.0",
        signals_ingested=len(_signals),
        trades_recorded=len(_trade_records),
    )


@app.get("/signals")
async def get_signals(
    limit: int = Query(20, ge=1, le=500),
    direction: str | None = None,
    label: str | None = None,
) -> list[dict[str, Any]]:
    """Return the most recent *limit* signals, optionally filtered by direction or label."""
    subset = list(_signals)
    if direction:
        subset = [s for s in subset if s.direction == direction]
    if label:
        subset = [s for s in subset if s.label == label]
    return [s.model_dump(mode="json") for s in subset[-limit:]]


@app.get("/signals/latest")
async def get_latest_signal() -> dict[str, Any] | None:
    """Return the single most recent signal, or null if none exist."""
    if not _signals:
        return None
    return _signals[-1].model_dump(mode="json")


@app.get("/signals/stats", response_model=SignalStats)
async def signal_stats() -> SignalStats:
    """Aggregate counts and averages across all ingested signals."""
    if not _signals:
        return SignalStats(
            total=0, by_direction={}, by_label={}, avg_score=0.0, latest_timestamp=None
        )
    by_dir: dict[str, int] = {}
    by_label: dict[str, int] = {}
    for s in _signals:
        by_dir[s.direction] = by_dir.get(s.direction, 0) + 1
        by_label[s.label] = by_label.get(s.label, 0) + 1
    avg_score = sum(s.score for s in _signals) / len(_signals)
    latest = max(_signals, key=lambda s: s.timestamp).timestamp.isoformat()
    return SignalStats(
        total=len(_signals),
        by_direction=by_dir,
        by_label=by_label,
        avg_score=round(avg_score, 1),
        latest_timestamp=latest,
    )


@app.get("/trades")
async def get_trades(limit: int = Query(20, ge=1, le=500)) -> list[dict[str, Any]]:
    """Return the most recent *limit* closed trade records."""
    return list(_trade_records[-limit:])


@app.get("/metrics")
async def get_metrics() -> dict[str, Any]:
    """Compute live performance metrics from all recorded trades."""
    if not _trade_records:
        return {"message": "No trades recorded yet."}

    r_values = [t["outcome_r"] for t in _trade_records]
    wins = [r for r in r_values if r > 0]
    losses = [r for r in r_values if r <= 0]
    total = len(r_values)

    total_r = sum(r_values)
    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor: float | None = (
        round(gross_profit / gross_loss, 3) if gross_loss > 0 else None
    )

    peak = equity = max_dd = 0.0
    for r in r_values:
        equity += r
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)

    return {
        "total_trades": total,
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": round(len(wins) / total, 4),
        "avg_r": round(total_r / total, 4),
        "total_r": round(total_r, 2),
        "profit_factor": profit_factor,
        "max_drawdown_r": round(max_dd, 2),
    }


# ── ingestion endpoints ───────────────────────────────────────────────────────


@app.post("/signals", status_code=201)
async def ingest_signal(signal: SignalEvent) -> dict[str, str]:
    """Ingest one signal event from a running bot."""
    _signals.append(signal)
    return {"status": "ok"}


@app.post("/signals/bulk", status_code=201)
async def ingest_signals_bulk(signals: list[SignalEvent]) -> dict[str, Any]:
    """Ingest a batch of signal events (e.g. after a replay run)."""
    _signals.extend(signals)
    return {"status": "ok", "ingested": len(signals)}


@app.post("/trades", status_code=201)
async def ingest_trade(trade: dict[str, Any]) -> dict[str, str]:
    """Ingest one closed trade record (serialised ClosedTrade dict)."""
    _trade_records.append(trade)
    return {"status": "ok"}


@app.post("/trades/bulk", status_code=201)
async def ingest_trades_bulk(trades: list[dict[str, Any]]) -> dict[str, Any]:
    """Ingest a batch of closed trade records."""
    _trade_records.extend(trades)
    return {"status": "ok", "ingested": len(trades)}


@app.delete("/signals", status_code=200)
async def clear_all() -> dict[str, str]:
    """Clear all signals and trades (useful for test resets)."""
    _signals.clear()
    _trade_records.clear()
    return {"status": "cleared"}


# ── entry point ───────────────────────────────────────────────────────────────


def main() -> None:
    import uvicorn

    uvicorn.run("exptradeai.ui.dashboard_api:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
