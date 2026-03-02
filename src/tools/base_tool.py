"""Base tool abstraction — all tools inherit from this."""

from abc import ABC, abstractmethod
from pathlib import Path


class BaseTool(ABC):
    """Abstract base class for all StockLens tools."""

    def __init__(self):
        self._default_instruction = self._load_default_instruction()

    @property
    @abstractmethod
    def name(self) -> str:
        """Short tool name (e.g., 'screener')."""
        ...

    @property
    @abstractmethod
    def display_name(self) -> str:
        """Human-readable name for the UI."""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """Short description of what this tool does."""
        ...

    @property
    @abstractmethod
    def instruction_file(self) -> str:
        """Filename of the default instruction (e.g., 'screener.md')."""
        ...

    @abstractmethod
    def fetch(self, query: str, **kwargs) -> str:
        """
        Fetch and format data for LLM context injection.

        Args:
            query: The stock name / ticker / search query.

        Returns:
            Formatted text ready for LLM prompt injection.
        """
        ...

    @property
    def default_instruction(self) -> str:
        return self._default_instruction

    def _load_default_instruction(self) -> str:
        path = Path("config/default_instructions") / self.instruction_file
        if path.exists():
            return path.read_text(encoding="utf-8").strip()
        return "Analyze the provided data. Use only the provided context."
