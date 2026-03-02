"""End-to-end test: scrape → inject context → call LLM → get response."""
import sys
sys.path.insert(0, ".")

from src.tools.registry import get_all_tools
from src.llm.chain import run_chain


def test_screener_llm():
    print("=" * 60)
    print("E2E Test: Screener.in → LLM")
    print("=" * 60)

    tools = get_all_tools()
    screener = tools["screener"]

    # Fetch data
    print("Fetching Screener.in data for TCS...")
    context = screener.fetch("TCS", sections=["metrics", "pros_cons", "quarters"])
    print(f"Context length: {len(context):,} chars")

    # Call LLM
    print("Calling LLM...")
    response = run_chain(
        system_instruction=screener.default_instruction,
        context=context,
        user_question="What is the current P/E ratio and ROCE of TCS? Is the profit growing?",
    )
    print(f"\nLLM Response ({len(response)} chars):")
    print("-" * 40)
    print(response[:2000])
    print("-" * 40)
    return True


def test_valuepickr_llm():
    print("\n" + "=" * 60)
    print("E2E Test: ValuePickr → LLM")
    print("=" * 60)

    tools = get_all_tools()
    vp = tools["valuepickr"]

    # Fetch data
    print("Fetching ValuePickr data for 'Bajaj Finance'...")
    context = vp.fetch("Bajaj Finance", max_topics=1, max_posts_per_topic=5)
    print(f"Context length: {len(context):,} chars")

    # Call LLM
    print("Calling LLM...")
    response = run_chain(
        system_instruction=vp.default_instruction,
        context=context,
        user_question="What is the community sentiment about this stock? What are the key risks?",
    )
    print(f"\nLLM Response ({len(response)} chars):")
    print("-" * 40)
    print(response[:2000])
    print("-" * 40)
    return True


if __name__ == "__main__":
    ok = True
    try:
        ok = test_screener_llm() and ok
    except Exception as e:
        print(f"SCREENER E2E FAILED: {e}")
        import traceback
        traceback.print_exc()
        ok = False

    try:
        ok = test_valuepickr_llm() and ok
    except Exception as e:
        print(f"VALUEPICKR E2E FAILED: {e}")
        import traceback
        traceback.print_exc()
        ok = False

    print("\n" + "=" * 60)
    if ok:
        print("ALL E2E TESTS PASSED ✅")
    else:
        print("SOME E2E TESTS FAILED ❌")
