"""Quick search test."""
import sys
sys.path.insert(0, ".")
from src.scrapers.valuepickr_scraper import search_stock

results = search_stock("IDFC First Bank", limit=5)
for r in results:
    print(f"  Topic {r['topic_id']}: {r['topic_title']} (likes={r['likes']})")
