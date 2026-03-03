"""Tool registry — discovers and manages available tools."""

from src.tools.base_tool import BaseTool
from src.tools.screener_tool import ScreenerTool
from src.tools.valuepickr_tool import ValuePickrTool
from src.tools.concall_tool import ConcallTool


def get_all_tools() -> dict[str, BaseTool]:
    """Return a dict of all registered tools keyed by tool name."""
    tools = [
        ScreenerTool(),
        ValuePickrTool(),
        ConcallTool(),
    ]
    return {t.name: t for t in tools}
