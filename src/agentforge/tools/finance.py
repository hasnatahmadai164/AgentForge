"""Stock lookups through yfinance. Yahoo can change or block this at any time, so treat it as a demo source."""

import re
from collections.abc import Callable
from typing import Any

from langchain_core.tools import BaseTool, tool

from agentforge.errors import ToolExecutionError
from agentforge.tools.http import safe

SYMBOL = re.compile(r"^[A-Za-z0-9.\-^=]{1,12}$")
PERIODS = {"1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "ytd", "max"}

TickerFactory = Callable[[str], Any]


def _default_factory(symbol: str) -> Any:
    try:
        import yfinance
    except ImportError as exc:
        raise ToolExecutionError("install yfinance: pip install 'agentforge[finance]'") from exc
    return yfinance.Ticker(symbol)


def _check_symbol(symbol: str) -> str:
    symbol = symbol.strip().upper()
    if not SYMBOL.match(symbol):
        raise ToolExecutionError(f"'{symbol}' does not look like a ticker symbol")
    return symbol


def _fmt(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:,.2f}"
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def finance_tools(ticker_factory: TickerFactory | None = None) -> list[BaseTool]:
    make = ticker_factory or _default_factory

    @tool
    @safe
    def stock_quote(symbol: str) -> str:
        """Get the latest price and key numbers for a stock ticker such as AAPL."""
        sym = _check_symbol(symbol)
        try:
            info = make(sym).info or {}
        except ToolExecutionError:
            raise
        except Exception as exc:
            raise ToolExecutionError(f"could not load {sym}: {exc.__class__.__name__}") from exc
        price = info.get("currentPrice") or info.get("regularMarketPrice")
        if price is None:
            return f"no price data found for {sym}"
        fields = [
            ("name", info.get("shortName")),
            ("price", price),
            ("currency", info.get("currency")),
            ("market cap", info.get("marketCap")),
            ("pe ratio", info.get("trailingPE")),
            ("52 week high", info.get("fiftyTwoWeekHigh")),
            ("52 week low", info.get("fiftyTwoWeekLow")),
        ]
        return f"{sym}\n" + "\n".join(f"{k}: {_fmt(v)}" for k, v in fields if v is not None)

    @tool
    @safe
    def stock_history(symbol: str, period: str = "1mo") -> str:
        """Summarize a stock's price history. Period is one of 1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, ytd, max."""
        sym = _check_symbol(symbol)
        if period not in PERIODS:
            raise ToolExecutionError(f"period must be one of {', '.join(sorted(PERIODS))}")
        try:
            hist = make(sym).history(period=period)
        except ToolExecutionError:
            raise
        except Exception as exc:
            raise ToolExecutionError(f"could not load {sym}: {exc.__class__.__name__}") from exc
        if hist is None or len(hist) == 0:
            return f"no history found for {sym}"
        close = hist["Close"]
        first, last = float(close.iloc[0]), float(close.iloc[-1])
        change = (last - first) / first * 100 if first else 0.0
        return (
            f"{sym} over {period}: {len(hist)} trading days\n"
            f"first close {first:,.2f}, last close {last:,.2f}, change {change:+.2f}%\n"
            f"high {float(close.max()):,.2f}, low {float(close.min()):,.2f}"
        )

    return [stock_quote, stock_history]
