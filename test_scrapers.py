"""Test script for scrapers."""
import sys
sys.path.insert(0, ".")

def test_screener():
    print("=" * 60)
    print("Testing Screener.in scraper")
    print("=" * 60)
    from src.scrapers.screener_scraper import scrape_screener, format_for_llm

    result = scrape_screener("HDFCBANK", sections=["metrics", "pros_cons", "quarters"])
    print(f"Company: {result['company_name']}")
    print(f"Ticker: {result['ticker']}")
    print(f"URL: {result['url']}")
    print(f"Sections fetched: {list(result['sections'].keys())}")

    formatted = format_for_llm(result)
    print(f"Total formatted text length: {len(formatted):,} chars")
    print()
    print("--- First 2000 chars ---")
    print(formatted[:2000])
    print()
    return True


def test_valuepickr():
    print("=" * 60)
    print("Testing ValuePickr scraper")
    print("=" * 60)
    from src.scrapers.valuepickr_scraper import scrape_valuepickr, format_for_llm

    result = scrape_valuepickr("HDFC Bank", max_topics=1, max_posts_per_topic=3)
    print(f"Stock: {result['stock_name']}")
    print(f"Search results: {len(result['search_results'])}")
    print(f"Topics fetched: {len(result['topics'])}")

    if result["topics"]:
        t = result["topics"][0]
        print(f"  Topic: {t['title']}")
        print(f"  Posts: {t['posts_count']}, Views: {t['views']:,}")
        print(f"  URL: {t['url']}")
        print(f"  Posts fetched: {len(t['posts'])}")

    formatted = format_for_llm(result)
    print(f"Total formatted text length: {len(formatted):,} chars")
    print()
    print("--- First 2000 chars ---")
    print(formatted[:2000])
    print()
    return True


def test_tools():
    print("=" * 60)
    print("Testing Tool framework")
    print("=" * 60)
    from src.tools.registry import get_all_tools

    tools = get_all_tools()
    print(f"Registered tools: {list(tools.keys())}")
    for name, tool in tools.items():
        print(f"  {name}: {tool.display_name} - {tool.description}")
        print(f"    Instruction length: {len(tool.default_instruction)} chars")
    return True


if __name__ == "__main__":
    ok = True
    try:
        ok = test_screener() and ok
    except Exception as e:
        print(f"SCREENER FAILED: {e}")
        import traceback
        traceback.print_exc()
        ok = False

    try:
        ok = test_valuepickr() and ok
    except Exception as e:
        print(f"VALUEPICKR FAILED: {e}")
        import traceback
        traceback.print_exc()
        ok = False

    try:
        ok = test_tools() and ok
    except Exception as e:
        print(f"TOOLS FAILED: {e}")
        import traceback
        traceback.print_exc()
        ok = False

    print()
    print("=" * 60)
    if ok:
        print("ALL TESTS PASSED ✅")
    else:
        print("SOME TESTS FAILED ❌")
