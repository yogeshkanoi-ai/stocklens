"""Chain builder — assembles system prompt + context + user query and calls LLM."""

from src.llm.provider import get_llm, invoke_with_fallback


def build_prompt(system_instruction: str, context: str, user_question: str) -> list[tuple[str, str]]:
    """
    Build the message list for the LLM.

    Returns list of (role, content) tuples.
    """
    system_content = f"""{system_instruction}

IMPORTANT: Answer ONLY based on the following data.
If the data does not contain enough information, say "The provided data does not contain this information."
Do NOT use your training knowledge. Do NOT hallucinate.

--- PROVIDED DATA ---
{context}
--- END DATA ---"""

    return [
        ("system", system_content),
        ("human", user_question),
    ]


def run_chain(
    system_instruction: str,
    context: str,
    user_question: str,
    provider: str | None = None,
    chat_history: list[tuple[str, str]] | None = None,
) -> str:
    """
    Run the full chain: build prompt → call LLM → return response.

    Args:
        system_instruction: The tool's system instruction text.
        context: Scraped/fetched data to inject as context.
        user_question: The user's question.
        provider: LLM provider override.
        chat_history: Optional list of (role, content) for multi-turn chat.

    Returns:
        The LLM's response text.
    """
    messages = build_prompt(system_instruction, context, user_question)

    # Insert chat history before the final user message if provided
    if chat_history:
        system_msg = messages[0]
        user_msg = messages[-1]
        messages = [system_msg] + chat_history + [user_msg]

    response = invoke_with_fallback(messages, provider=provider)
    return response.content
