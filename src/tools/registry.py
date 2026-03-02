"""Tool registry — discovers and manages available tools."""

from src.tools.base_tool import BaseTool
from src.tools.screener_tool import ScreenerTool
from src.tools.valuepickr_tool import ValuePickrTool


def get_all_tools() -> dict[str, BaseTool]:
    """Return a dict of all registered tools keyed by tool name."""
    tools = [
        ScreenerTool(),
        ValuePickrTool(),
    ]
    return {t.name: t for t in tools}
