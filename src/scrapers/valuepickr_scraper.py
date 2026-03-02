"""ValuePickr Forum scraper — uses Discourse JSON API to fetch forum discussions."""

import time
import json
from pathlib import Path
from datetime import datetime, timedelta

import requests
from bs4 import BeautifulSoup

from config.settings import VALUEPICKR_BASE_URL, USER_AGENT, SCRAPER_DELAY, CACHE_TTL_HOURS

HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "application/json",
}

CACHE_DIR = Path("data/cache/valuepickr")
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _cache_path(key: str) -> Path:
    import hashlib
    hashed = hashlib.md5(key.encode()).hexdigest()
    return CACHE_DIR / f"{hashed}.json"


def _is_cache_valid(path: Path) -> bool:
    if not path.exists():
        return False
    age = datetime.now() - datetime.fromtimestamp(path.stat().st_mtime)
    return age < timedelta(hours=CACHE_TTL_HOURS)


def _get_json(endpoint: str, params: dict | None = None) -> dict:
    """Make a GET request to the Discourse JSON API with caching."""
    cache_key = endpoint + (json.dumps(params, sort_keys=True) if params else "")
    cp = _cache_path(cache_key)

    if _is_cache_valid(cp):
        return json.loads(cp.read_text(encoding="utf-8"))

    url = f"{VALUEPICKR_BASE_URL}{endpoint}"
    resp = requests.get(url, headers=HEADERS, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    cp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    time.sleep(SCRAPER_DELAY)
    return data


def _html_to_text(html: str) -> str:
    """Strip HTML tags from Discourse 'cooked' field to get plain text."""
    return BeautifulSoup(html, "html.parser").get_text(separator=" ", strip=True)


def search_stock(stock_name: str, limit: int = 5) -> list[dict]:
    """
    Search ValuePickr forum for a stock name.

    Returns list of dicts with: topic_id, topic_title, blurb, author, created_at, likes
    """
    data = _get_json("/search.json", params={"q": stock_name})

    results = []
    # Map topic IDs to topic titles
    topic_map = {}
    for topic in data.get("topics", []):
        topic_map[topic["id"]] = topic.get("fancy_title", topic.get("title", ""))

    for post in data.get("posts", [])[:limit]:
        topic_id = post.get("topic_id")
        results.append({
            "topic_id": topic_id,
            "topic_title": topic_map.get(topic_id, ""),
            "blurb": post.get("blurb", ""),
            "author": post.get("username", ""),
            "name": post.get("name", ""),
            "created_at": post.get("created_at", ""),
            "likes": post.get("like_count", 0),
            "post_number": post.get("post_number", 0),
        })

    return results


def get_topic_posts(topic_id: int, max_posts: int = 20) -> dict:
    """
    Fetch a full topic with its posts from the Discourse JSON API.

    Returns dict with: title, posts_count, views, url, posts (list)
    """
    data = _get_json(f"/t/{topic_id}.json")

    posts = []
    post_stream = data.get("post_stream", {}).get("posts", [])
    for post in post_stream[:max_posts]:
        cooked = post.get("cooked", "")
        plain_text = _html_to_text(cooked)

        # Get like count from actions_summary
        likes = 0
        for action in post.get("actions_summary", []):
            if action.get("id") == 2:  # 'like' action
                likes = action.get("count", 0)
                break

        posts.append({
            "author": post.get("username", ""),
            "name": post.get("name", ""),
            "date": post.get("created_at", ""),
            "text": plain_text,
            "likes": likes,
            "post_number": post.get("post_number", 0),
        })

    slug = data.get("slug", "")
    return {
        "title": data.get("title", ""),
        "posts_count": data.get("posts_count", 0),
        "views": data.get("views", 0),
        "url": f"{VALUEPICKR_BASE_URL}/t/{slug}/{topic_id}",
        "posts": posts,
    }


def scrape_valuepickr(stock_name: str, max_topics: int = 2, max_posts_per_topic: int = 15) -> dict:
    """
    Main entry point: search ValuePickr for a stock and fetch top topic posts.

    Args:
        stock_name: Stock name to search (e.g., 'HDFC Bank', 'Reliance')
        max_topics: Max number of topics to fetch posts from
        max_posts_per_topic: Max posts per topic

    Returns:
        dict with 'stock_name', 'search_results', 'topics' (list of topic data)
    """
    search_results = search_stock(stock_name, limit=max_topics * 3)

    # Deduplicate by topic_id and take top N
    seen_topics = set()
    unique_results = []
    for r in search_results:
        tid = r["topic_id"]
        if tid not in seen_topics:
            seen_topics.add(tid)
            unique_results.append(r)
        if len(unique_results) >= max_topics:
            break

    topics = []
    for result in unique_results:
        topic_data = get_topic_posts(result["topic_id"], max_posts=max_posts_per_topic)
        topics.append(topic_data)

    return {
        "stock_name": stock_name,
        "search_results": search_results[:5],
        "topics": topics,
    }


def format_for_llm(result: dict) -> str:
    """Format the scraped forum data into a single text block for LLM context injection."""
    parts = [
        f"# ValuePickr Forum Discussions: {result['stock_name']}",
        f"Data scraped on: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
    ]

    for topic in result["topics"]:
        parts.append(f"## Thread: {topic['title']}")
        parts.append(f"Total posts: {topic['posts_count']} | Views: {topic['views']:,}")
        parts.append(f"URL: {topic['url']}")
        parts.append("")

        for post in topic["posts"]:
            date_str = post["date"][:10] if post["date"] else "unknown"
            author = post["name"] or post["author"]
            parts.append(f"**@{post['author']}** ({author}) — {date_str} — ❤️ {post['likes']}")
            # Truncate very long posts
            text = post["text"]
            if len(text) > 2000:
                text = text[:2000] + "... [truncated]"
            parts.append(text)
            parts.append("")

    return "\n".join(parts)
