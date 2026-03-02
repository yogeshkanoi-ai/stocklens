"""Screener.in HTML scraper — fetches financial data from company pages."""

import re
import time
import json
import hashlib
from pathlib import Path
from datetime import datetime, timedelta

import requests
from bs4 import BeautifulSoup

from config.settings import SCREENER_BASE_URL, USER_AGENT, SCRAPER_DELAY, CACHE_TTL_HOURS

HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
}

CACHE_DIR = Path("data/cache/screener")
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _cache_key(ticker: str, consolidated: bool) -> Path:
    key = f"{ticker}_{'cons' if consolidated else 'stand'}"
    return CACHE_DIR / f"{key}.html"


def _is_cache_valid(path: Path) -> bool:
    if not path.exists():
        return False
    age = datetime.now() - datetime.fromtimestamp(path.stat().st_mtime)
    return age < timedelta(hours=CACHE_TTL_HOURS)


def fetch_company_page(ticker: str, consolidated: bool = True) -> BeautifulSoup:
    """Fetch and parse a Screener.in company page (with caching)."""
    cache_path = _cache_key(ticker, consolidated)

    if _is_cache_valid(cache_path):
        html = cache_path.read_text(encoding="utf-8")
    else:
        url = f"{SCREENER_BASE_URL}/company/{ticker}/"
        if consolidated:
            url += "consolidated/"
        resp = requests.get(url, headers=HEADERS, timeout=30)
        resp.raise_for_status()
        html = resp.text
        cache_path.write_text(html, encoding="utf-8")
        time.sleep(SCRAPER_DELAY)

    return BeautifulSoup(html, "html.parser")


def parse_key_metrics(soup: BeautifulSoup) -> dict:
    """Extract key metrics (Market Cap, P/E, ROCE, ROE, etc.)."""
    metrics = {}
    # Try the #top-ratios list items
    for li in soup.select("#top-ratios li"):
        name_el = li.find("span", class_="name")
        value_el = li.find("span", class_="number")
        if name_el and value_el:
            metrics[name_el.get_text(strip=True)] = value_el.get_text(strip=True)

    # Fallback: look for the condensed top section
    if not metrics:
        for li in soup.select("ul.ratios li, ul li.flex"):
            text = li.get_text(" ", strip=True)
            if "₹" in text or "%" in text:
                parts = text.split("\n")
                if len(parts) >= 2:
                    metrics[parts[0].strip()] = parts[1].strip()

    return metrics


def parse_about(soup: BeautifulSoup) -> str:
    """Extract the company about/description text."""
    about = soup.find("div", class_="about")
    if about:
        return about.get_text(" ", strip=True)

    # Try the company description area
    desc = soup.find("div", {"id": "company-info"})
    if desc:
        return desc.get_text(" ", strip=True)

    return ""


def parse_pros_cons(soup: BeautifulSoup) -> dict:
    """Extract auto-generated pros and cons."""
    result = {"pros": [], "cons": []}
    for div_class, key in [("pros", "pros"), ("cons", "cons")]:
        section = soup.find("div", class_=div_class)
        if section:
            for li in section.find_all("li"):
                result[key].append(li.get_text(strip=True))
    return result


def _parse_table(section_el) -> list[dict]:
    """Parse an HTML table within a section element into a list of row dicts."""
    if not section_el:
        return []
    table = section_el.find("table")
    if not table:
        return []

    rows = table.find_all("tr")
    if not rows:
        return []

    data = []
    for row in rows:
        cells = row.find_all(["th", "td"])
        cell_texts = [c.get_text(strip=True) for c in cells]
        if cell_texts and any(cell_texts):
            data.append(cell_texts)

    return data


def _table_to_text(data: list[list[str]], section_name: str) -> str:
    """Convert parsed table data to a readable text format."""
    if not data:
        return ""

    lines = [f"\n### {section_name}\n"]
    for row in data:
        # Filter empty rows
        if not any(row):
            continue
        label = row[0] if row else ""
        values = row[1:] if len(row) > 1 else []
        if label:
            lines.append(f"{label}: {' | '.join(values)}")
    return "\n".join(lines)


def parse_quarterly_results(soup: BeautifulSoup) -> str:
    """Extract quarterly results as text."""
    section = soup.find("section", id="quarters")
    data = _parse_table(section)
    return _table_to_text(data, "Quarterly Results")


def parse_profit_loss(soup: BeautifulSoup) -> str:
    """Extract annual P&L as text."""
    section = soup.find("section", id="profit-loss")
    data = _parse_table(section)
    return _table_to_text(data, "Profit & Loss (Annual)")


def parse_balance_sheet(soup: BeautifulSoup) -> str:
    """Extract balance sheet as text."""
    section = soup.find("section", id="balance-sheet")
    data = _parse_table(section)
    return _table_to_text(data, "Balance Sheet")


def parse_cash_flow(soup: BeautifulSoup) -> str:
    """Extract cash flow statement as text."""
    section = soup.find("section", id="cash-flow")
    data = _parse_table(section)
    return _table_to_text(data, "Cash Flows")


def parse_ratios(soup: BeautifulSoup) -> str:
    """Extract ratios as text."""
    section = soup.find("section", id="ratios")
    data = _parse_table(section)
    return _table_to_text(data, "Ratios")


def parse_shareholding(soup: BeautifulSoup) -> str:
    """Extract shareholding pattern as text."""
    section = soup.find("section", id="shareholding")
    data = _parse_table(section)
    return _table_to_text(data, "Shareholding Pattern")


def parse_peer_comparison(soup: BeautifulSoup) -> str:
    """Extract peer comparison table as text."""
    section = soup.find("section", id="peers")
    data = _parse_table(section)
    return _table_to_text(data, "Peer Comparison")


def get_company_name(soup: BeautifulSoup) -> str:
    """Extract the company name from the page."""
    h1 = soup.find("h1")
    if h1:
        return h1.get_text(strip=True)
    return ""


def scrape_screener(ticker: str, sections: list[str] | None = None) -> dict:
    """
    Main entry point: scrape Screener.in for a given ticker.

    Args:
        ticker: NSE/BSE ticker symbol (e.g., 'HDFCBANK', 'RELIANCE')
        sections: List of sections to scrape. If None, scrapes all.
                  Options: 'metrics', 'about', 'pros_cons', 'quarters',
                           'profit_loss', 'balance_sheet', 'cash_flow',
                           'ratios', 'shareholding', 'peers'

    Returns:
        dict with 'company_name', 'ticker', 'url', 'sections' (dict of section_name -> text)
    """
    all_sections = [
        "metrics", "about", "pros_cons", "quarters", "profit_loss",
        "balance_sheet", "cash_flow", "ratios", "shareholding", "peers"
    ]
    if sections is None:
        sections = all_sections

    soup = fetch_company_page(ticker.upper(), consolidated=True)
    company_name = get_company_name(soup)

    parsers = {
        "metrics": lambda: _format_metrics(parse_key_metrics(soup)),
        "about": lambda: parse_about(soup),
        "pros_cons": lambda: _format_pros_cons(parse_pros_cons(soup)),
        "quarters": lambda: parse_quarterly_results(soup),
        "profit_loss": lambda: parse_profit_loss(soup),
        "balance_sheet": lambda: parse_balance_sheet(soup),
        "cash_flow": lambda: parse_cash_flow(soup),
        "ratios": lambda: parse_ratios(soup),
        "shareholding": lambda: parse_shareholding(soup),
        "peers": lambda: parse_peer_comparison(soup),
    }

    result_sections = {}
    for s in sections:
        if s in parsers:
            text = parsers[s]()
            if text:
                result_sections[s] = text

    url = f"{SCREENER_BASE_URL}/company/{ticker.upper()}/consolidated/"

    return {
        "company_name": company_name,
        "ticker": ticker.upper(),
        "url": url,
        "sections": result_sections,
    }


def _format_metrics(metrics: dict) -> str:
    if not metrics:
        return ""
    lines = ["\n### Key Metrics\n"]
    for k, v in metrics.items():
        lines.append(f"- {k}: {v}")
    return "\n".join(lines)


def _format_pros_cons(data: dict) -> str:
    lines = []
    if data.get("pros"):
        lines.append("\n### Pros")
        for p in data["pros"]:
            lines.append(f"  ✅ {p}")
    if data.get("cons"):
        lines.append("\n### Cons")
        for c in data["cons"]:
            lines.append(f"  ⚠️ {c}")
    return "\n".join(lines) if lines else ""


def format_for_llm(result: dict) -> str:
    """Format the scraped data into a single text block for LLM context injection."""
    parts = [
        f"# {result['company_name']} ({result['ticker']})",
        f"Source: {result['url']}",
        f"Data scraped on: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
    ]
    for section_name, text in result["sections"].items():
        parts.append(text)
        parts.append("")

    return "\n".join(parts)
