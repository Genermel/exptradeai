"""yfinance-backed market data feed.

Fetches OHLCV bars for any ticker supported by Yahoo Finance and converts
them to BarClose events for use with any bot in EXPTradeAI.

Common futures tickers
----------------------
ES=F   S&P 500 E-mini (continuous front month)
NQ=F   Nasdaq-100 E-mini
MES=F  Micro E-mini S&P 500
MNQ=F  Micro E-mini Nasdaq-100
YM=F   Dow Jones Mini
RTY=F  Russell 2000 Mini

Valid intervals
---------------
Intraday: 1m, 2m, 5m, 15m, 30m, 60m, 90m
Daily+:   1d, 5d, 1wk, 1mo, 3mo

Valid periods (relative to today)
----------------------------------
1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, 10y, ytd, max

Note: 1m data is limited to the last 7 days; 5m/15m to 60 days.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd

# Common futures symbols as constants for IDE autocomplete
ES = "ES=F"
NQ = "NQ=F"
MES = "MES=F"
MNQ = "MNQ=F"
YM = "YM=F"
RTY = "RTY=F"


class YFinanceFeed:
    """Fetches OHLCV data from Yahoo Finance and returns BarClose events.

    Parameters
    ----------
    symbol : Yahoo Finance ticker (e.g. "ES=F", "NQ=F", "SPY").
    """

    def __init__(self, symbol: str) -> None:
        self.symbol = symbol

    # ── public API ────────────────────────────────────────────────────────────

    def fetch(
        self,
        period: str = "5d",
        interval: str = "5m",
    ) -> list:
        """Fetch bars using a relative period (e.g. "5d", "1mo").

        Parameters
        ----------
        period   : How far back to fetch (e.g. "1d", "5d", "1mo").
        interval : Bar size (e.g. "1m", "5m", "1d").

        Returns
        -------
        List of BarClose events, sorted ascending by timestamp.
        """
        import yfinance as yf

        df = yf.download(
            self.symbol,
            period=period,
            interval=interval,
            progress=False,
            auto_adjust=True,
        )
        return self._df_to_bars(df)

    def fetch_range(
        self,
        start: str | datetime,
        end: str | datetime | None = None,
        interval: str = "5m",
    ) -> list:
        """Fetch bars between explicit dates.

        Parameters
        ----------
        start    : Start date as "YYYY-MM-DD" string or datetime.
        end      : End date (exclusive). Defaults to now.
        interval : Bar size (e.g. "1m", "5m", "1d").

        Returns
        -------
        List of BarClose events, sorted ascending by timestamp.
        """
        import yfinance as yf

        df = yf.download(
            self.symbol,
            start=start,
            end=end,
            interval=interval,
            progress=False,
            auto_adjust=True,
        )
        return self._df_to_bars(df)

    # ── internals ─────────────────────────────────────────────────────────────

    def _df_to_bars(self, df: "pd.DataFrame") -> list:
        """Convert a yfinance DataFrame to a list of BarClose events."""
        from exptradeai.feeds.events import BarClose

        if df.empty:
            return []

        # yfinance may return MultiIndex columns when fetching a single ticker
        # via download(); flatten them to simple names.
        if hasattr(df.columns, "levels"):
            df.columns = [col[0] if isinstance(col, tuple) else col for col in df.columns]

        required = {"Open", "High", "Low", "Close", "Volume"}
        missing = required - set(df.columns)
        if missing:
            raise ValueError(f"yfinance response missing columns: {missing}")

        bars: list[BarClose] = []
        for ts, row in df.iterrows():
            # Normalise timestamp to UTC-aware datetime
            if hasattr(ts, "tzinfo") and ts.tzinfo is not None:
                dt = ts.to_pydatetime().astimezone(timezone.utc)
            else:
                dt = ts.to_pydatetime().replace(tzinfo=timezone.utc)

            bars.append(
                BarClose(
                    symbol=self.symbol,
                    timestamp=dt,
                    open=float(row["Open"]),
                    high=float(row["High"]),
                    low=float(row["Low"]),
                    close=float(row["Close"]),
                    volume=int(row["Volume"]),
                )
            )

        return bars
