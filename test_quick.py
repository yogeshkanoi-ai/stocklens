"""Minimal E2E test — just Screener → LLM."""
import sys
sys.path.insert(0, ".")

from src.tools.registry import get_all_tools
from src.llm.chain import run_chain

tools = get_all_tools()
screener = tools["screener"]

print("Fetching Screener.in data for TCS...")
context = screener.fetch("TCS", sections=["metrics", "pros_cons"])
print(f"Context length: {len(context):,} chars")

print("Calling LLM...")
response = run_chain(
    system_instruction=screener.default_instruction,
    context=context,
    user_question="What is the P/E ratio and ROCE? Give a 3-line summary.",
)
print(f"\nLLM Response:")
print("-" * 40)
print(response)
print("-" * 40)
print("SUCCESS ✅")
