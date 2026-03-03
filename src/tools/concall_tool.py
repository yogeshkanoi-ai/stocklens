"""Concall Transcript tool — wraps the concall scraper for the tool framework."""

from src.tools.base_tool import BaseTool
from src.scrapers.concall_scraper import scrape_concall_transcripts, format_for_llm


class ConcallTool(BaseTool):
    
    def __init__(self):
        super().__init__()
        self._last_citations = None  # Store citations from last fetch
        self._last_fetched_metadata = None  # Store metadata about fetched quarters

    @property
    def name(self) -> str:
        return "concall"

    @property
    def display_name(self) -> str:
        return "Concall Transcripts"

    @property
    def description(self) -> str:
        return "Fetch and extract conference call transcripts (PDF) from Screener.in by year and quarter"

    @property
    def instruction_file(self) -> str:
        return "concall.md"
    
    def get_last_citations(self) -> list[dict] | None:
        """Get citations from the last fetch operation."""
        return self._last_citations
    
    def get_fetched_metadata(self) -> dict | None:
        """Get metadata about which quarters were fetched."""
        return self._last_fetched_metadata

    def fetch(self, query: str, **kwargs) -> str:
        """
        Fetch concall transcripts for a ticker.

        Args:
            query: Stock ticker (e.g., 'HDFCBANK', 'RELIANCE')
            **kwargs: Optional parameters:
                - year_quarters: dict mapping year -> list of quarters
                  e.g., {'2025': ['1', '2'], '2024': ['1', '2', '3', '4']}
                - OR years: list of years (for backward compatibility)
                - OR quarters: list of quarters (for backward compatibility)

        Returns:
            Formatted text of concall transcripts organized by year and quarter.
        """
        ticker = query.strip().upper()
        
        # Handle new year_quarters format (year-specific quarter selection)
        year_quarters = kwargs.get("year_quarters", None)
        if year_quarters:
            # Fetch with year-specific quarter filtering
            result = scrape_concall_transcripts(ticker, year_quarters=year_quarters)
        else:
            # Backward compatibility: use old years/quarters format
            years = kwargs.get("years", None)
            quarters = kwargs.get("quarters", None)
            result = scrape_concall_transcripts(ticker, years=years, quarters=quarters)
        
        formatted = format_for_llm(result, include_citations=True)
        
        # Store citations for UI to access
        self._last_citations = formatted["citations"]
        
        # Store metadata about fetched quarters
        transcripts = result.get("transcripts", {})
        fetched_by_year = {}
        for year in sorted(transcripts.keys(), reverse=True):
            quarters_for_year = sorted(transcripts[year].keys(), key=lambda x: int(x) if x.isdigit() else 0)
            fetched_by_year[year] = quarters_for_year
        
        self._last_fetched_metadata = {
            "ticker": result.get("ticker"),
            "company_name": result.get("company_name"),
            "fetched_by_year": fetched_by_year,
            "total_transcripts": len(formatted["citations"]),
            "downloaded": result.get("downloaded", 0),
            "failed": result.get("failed", 0),
        }
        
        # Return only the formatted text for LLM context
        return formatted["formatted_text"]
