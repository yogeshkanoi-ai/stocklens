"""Screener.in tool — wraps the screener scraper for the tool framework."""

from src.tools.base_tool import BaseTool
from src.scrapers.screener_scraper import scrape_screener, format_for_llm


class ScreenerTool(BaseTool):

    @property
    def name(self) -> str:
        return "screener"

    @property
    def display_name(self) -> str:
        return "Screener.in — Financials"

    @property
    def description(self) -> str:
        return "Fetch quarterly results, P&L, balance sheet, ratios, shareholding from Screener.in"

    @property
    def instruction_file(self) -> str:
        return "screener.md"

    def fetch(self, query: str, **kwargs) -> str:
        """
        Fetch Screener.in data for a ticker.

        Args:
            query: Stock ticker (e.g., 'HDFCBANK', 'RELIANCE')
            **kwargs: Optional 'sections' list to limit which sections to fetch.

        Returns:
            Formatted text of financial data.
        """
        sections = kwargs.get("sections", None)
        ticker = query.strip().upper()
        result = scrape_screener(ticker, sections=sections)
        return format_for_llm(result)
