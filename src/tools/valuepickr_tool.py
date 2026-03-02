"""ValuePickr Forum tool — wraps the valuepickr scraper for the tool framework."""

from src.tools.base_tool import BaseTool
from src.scrapers.valuepickr_scraper import scrape_valuepickr, format_for_llm


class ValuePickrTool(BaseTool):

    @property
    def name(self) -> str:
        return "valuepickr"

    @property
    def display_name(self) -> str:
        return "ValuePickr Forum"

    @property
    def description(self) -> str:
        return "Search and fetch stock discussions from the ValuePickr investment forum"

    @property
    def instruction_file(self) -> str:
        return "valuepickr.md"

    def fetch(self, query: str, **kwargs) -> str:
        """
        Fetch ValuePickr forum discussions about a stock.

        Args:
            query: Stock name (e.g., 'HDFC Bank', 'Reliance Industries')
            **kwargs: Optional 'max_topics', 'max_posts_per_topic'.

        Returns:
            Formatted text of forum discussions.
        """
        max_topics = kwargs.get("max_topics", 2)
        max_posts_per_topic = kwargs.get("max_posts_per_topic", 15)
        result = scrape_valuepickr(
            stock_name=query.strip(),
            max_topics=max_topics,
            max_posts_per_topic=max_posts_per_topic,
        )
        return format_for_llm(result)
