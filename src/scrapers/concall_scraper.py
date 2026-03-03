"""Screener.in Concall Transcript scraper — fetches and extracts PDF transcripts."""

import re
import time
import json
from pathlib import Path
from datetime import datetime, timedelta
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
import pdfplumber

from config.settings import SCREENER_BASE_URL, USER_AGENT, SCRAPER_DELAY, CACHE_TTL_HOURS

HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
}

CACHE_DIR = Path("data/cache/concall_transcripts")
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _cache_key(ticker: str) -> Path:
    """Get cache file path for transcript metadata."""
    return CACHE_DIR / f"{ticker}_metadata.json"


def _pdf_cache_key(ticker: str, year: str, quarter: str) -> Path:
    """Get cache file path for extracted PDF text."""
    filename = f"{ticker}_{year}_{quarter}_transcript.txt"
    return CACHE_DIR / filename


def _is_cache_valid(path: Path) -> bool:
    """Check if cache file is still valid."""
    if not path.exists():
        return False
    age = datetime.now() - datetime.fromtimestamp(path.stat().st_mtime)
    return age < timedelta(hours=CACHE_TTL_HOURS)


def fetch_company_page(ticker: str) -> BeautifulSoup:
    """Fetch and parse a Screener.in company page."""
    url = f"{SCREENER_BASE_URL}/company/{ticker}/consolidated/"
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    time.sleep(SCRAPER_DELAY)
    return BeautifulSoup(resp.text, "html.parser")


def _month_to_quarter(month: str) -> tuple[str, int]:
    """
    Convert month name to quarter number and fiscal year adjustment.
    
    Returns:
        Tuple of (quarter, year_adjustment)
        year_adjustment: -1 if announcement in Q4 (Jan-Mar), 0 otherwise
    
    Fiscal year logic (Apr-Mar):
    - Q1: Apr-Jun (announced Jul-Sep) → no adjustment
    - Q2: Jul-Sep (announced Oct-Dec) → no adjustment
    - Q3: Oct-Dec (announced Jan-Mar) → year - 1
    - Q4: Jan-Mar (announced Apr-Jun) → year - 1
    """
    month_to_q = {
        "jan": ("3", -1), "feb": ("3", -1), "mar": ("3", -1),  # Q3 results (Oct-Dec), adjust year
        "apr": ("4", -1), "may": ("4", -1), "jun": ("4", -1),  # Q4 results (Jan-Mar), adjust year
        "jul": ("1", 0), "aug": ("1", 0), "sep": ("1", 0),     # Q1 results (Apr-Jun), no adjustment
        "oct": ("2", 0), "nov": ("2", 0), "dec": ("2", 0),     # Q2 results (Jul-Sep), no adjustment
    }
    return month_to_q.get(month.lower()[:3], ("", 0))


def extract_concall_links(soup: BeautifulSoup) -> list[dict]:
    """
    Extract concall transcript PDF links from the company page.
    
    Returns list of dicts with: year, quarter, url, date, month
    """
    transcripts = []
    
    # Find the concalls section (it's a div with class "concalls")
    concalls_section = soup.find("div", class_=lambda x: x and "concalls" in x if x else False)
    
    if not concalls_section:
        return transcripts
    
    # Get all list items in the concalls section
    items = concalls_section.find_all("li")
    
    for item in items:
        # Look for PDF links within this item
        link = item.find("a", href=lambda x: x and x.endswith(".pdf") if x else False)
        
        if not link:
            continue
        
        link_text = link.get_text(strip=True)
        link_url = link.get("href", "")
        
        # Only process transcript links (exclude PPT, AI Summary, etc.)
        if link_text.lower() != "transcript":
            continue
        
        # Extract date from the item text (format: "Month Year")
        item_text = item.get_text(strip=True)
        date_match = re.search(r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{4})', item_text)
        
        if not date_match:
            continue
        
        month, year = date_match.groups()
        quarter, year_adjustment = _month_to_quarter(month)
        
        # Adjust fiscal year if needed (for Q3 and Q4 announcements)
        fiscal_year = str(int(year) + year_adjustment)
        
        # Make URL absolute if it's relative
        full_url = urljoin(SCREENER_BASE_URL, link_url) if not link_url.startswith("http") else link_url
        
        transcripts.append({
            "year": fiscal_year,
            "quarter": quarter,
            "month": month,
            "url": full_url,
            "title": f"{month} {year} - FY{fiscal_year} Q{quarter} Results",
            "date": datetime.now().isoformat()
        })
    
    return transcripts


def download_and_extract_pdf(pdf_url: str, timeout: int = 30) -> str:
    """
    Download PDF from URL and extract text using pdfplumber.
    
    Returns extracted text from the PDF.
    """
    try:
        resp = requests.get(pdf_url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
        
        # Save to temporary file
        temp_pdf = Path("/tmp") / f"temp_{int(time.time())}.pdf"
        temp_pdf.write_bytes(resp.content)
        
        # Extract text using pdfplumber
        text_content = []
        try:
            with pdfplumber.open(str(temp_pdf)) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    text = page.extract_text()
                    if text:
                        text_content.append(f"--- Page {page_num} ---\n{text}")
        finally:
            temp_pdf.unlink(missing_ok=True)
        
        return "\n\n".join(text_content) if text_content else ""
    
    except Exception as e:
        return f"Error extracting PDF: {str(e)}"


def scrape_concall_transcripts(ticker: str, years: list[str] | None = None, quarters: list[str] | None = None, year_quarters: dict | None = None) -> dict:
    """
    Main entry point: scrape Screener.in for concall transcripts.
    
    Args:
        ticker: NSE/BSE ticker symbol (e.g., 'HDFCBANK', 'RELIANCE')
        year_quarters: Optional dict mapping year -> list of quarters
                      e.g., {'2025': ['1', '2'], '2024': ['1', '2', '3', '4']}
        years: Optional list of years to fetch (e.g., ['2025', '2026']) - DEPRECATED, use year_quarters instead
        quarters: Optional list of quarters to fetch (e.g., ['1', '2', '3', '4']) - DEPRECATED, use year_quarters instead
    
    Returns:
        dict with 'company_name', 'ticker', 'transcripts' (dict of year -> dict of quarter -> text)
    """
    soup = fetch_company_page(ticker.upper())
    
    # Extract company name
    h1 = soup.find("h1")
    company_name = h1.get_text(strip=True) if h1 else ""
    
    # Extract concall links
    concall_links = extract_concall_links(soup)
    
    if not concall_links:
        return {
            "company_name": company_name,
            "ticker": ticker.upper(),
            "url": f"{SCREENER_BASE_URL}/company/{ticker.upper()}/consolidated/",
            "transcripts": {},
            "total_transcripts": 0,
            "filtered_years": years,
            "filtered_quarters": quarters,
        }
    
    # Download and extract each transcript
    transcripts_by_year = {}
    downloaded_count = 0
    failed_count = 0
    
    for item in concall_links:
        year = item.get("year", "unknown")
        quarter = item.get("quarter", "unknown")
        url = item.get("url", "")
        
        # Apply filtering based on format
        if year_quarters:
            # Use year_quarters dict format: {year: [quarters]}
            if year not in year_quarters:
                continue
            if quarter not in year_quarters[year]:
                continue
        else:
            # Use old format: separate years and quarters lists
            if years and year not in years:
                continue
            if quarters and quarter not in quarters:
                continue
        
        if not url:
            continue
        
        # Check cache first
        cache_path = _pdf_cache_key(ticker.upper(), year, quarter)
        if _is_cache_valid(cache_path):
            transcript_text = cache_path.read_text(encoding="utf-8")
            print(f"✓ Using cache for {year} Q{quarter}")
        else:
            # Download and extract
            print(f"Downloading {year} Q{quarter}...")
            transcript_text = download_and_extract_pdf(url)
            if transcript_text and "Error" not in transcript_text[:50]:
                cache_path.write_text(transcript_text, encoding="utf-8")
                downloaded_count += 1
                print(f"✓ Downloaded {year} Q{quarter}")
            else:
                failed_count += 1
                print(f"✗ Failed to download {year} Q{quarter}")
            time.sleep(SCRAPER_DELAY)
        
        # Organize by year and quarter
        if year not in transcripts_by_year:
            transcripts_by_year[year] = {}
        
        transcripts_by_year[year][quarter] = {
            "text": transcript_text,
            "url": url,
            "title": item.get("title", ""),
            "month": item.get("month", ""),
            "year": year,
            "quarter": quarter,
            "cache_path": str(cache_path)
        }
    
    return {
        "company_name": company_name,
        "ticker": ticker.upper(),
        "url": f"{SCREENER_BASE_URL}/company/{ticker.upper()}/consolidated/",
        "transcripts": transcripts_by_year,
        "total_transcripts": len(concall_links),
        "downloaded": downloaded_count,
        "failed": failed_count,
        "filtered_years": years,
        "filtered_quarters": quarters,
    }


def format_for_llm(result: dict, include_citations: bool = True) -> dict:
    """
    Format the extracted transcripts for LLM context injection with citation metadata.
    
    Returns:
        dict with 'formatted_text' (for LLM context) and 'citations' (source info for answers)
    """
    parts = [
        f"# {result['company_name']} ({result['ticker']}) - Concall Transcripts",
        f"Source: {result['url']}",
        f"Data scraped on: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"Total transcripts found: {result['total_transcripts']}",
    ]
    
    if result.get('downloaded'):
        parts.append(f"Downloaded this session: {result['downloaded']}")
    
    transcripts = result.get("transcripts", {})
    citations = []  # Track citations for answers
    
    if not transcripts:
        parts.append("\n⚠️ No concall transcripts found for this company.")
        return {
            "formatted_text": "\n".join(parts),
            "citations": [],
            "citation_template": None
        }
    
    parts.append("")
    citation_id = 1
    
    # Sort by year (newest first)
    for year in sorted(transcripts.keys(), reverse=True):
        year_transcripts = transcripts[year]
        parts.append(f"\n## FY {year}")
        
        # Sort quarters in descending order (Q4, Q3, Q2, Q1)
        for quarter in sorted(year_transcripts.keys(), key=lambda x: int(x) if x.isdigit() else 0, reverse=True):
            transcript_data = year_transcripts[quarter]
            month = transcript_data.get('month', '')
            title = transcript_data.get('title', f'Q{quarter} {year}')
            cache_path = transcript_data.get('cache_path', '')
            
            parts.append(f"\n### Q{quarter} ({month} {year}) [SOURCE_{citation_id}]")
            parts.append(f"**Title:** {title}")
            parts.append(f"**URL:** {transcript_data['url']}")
            
            # Track citation
            citations.append({
                "id": citation_id,
                "source_id": f"SOURCE_{citation_id}",
                "company": result['company_name'],
                "ticker": result['ticker'],
                "year": year,
                "quarter": quarter,
                "month": month,
                "title": title,
                "url": transcript_data['url'],
                "file": Path(cache_path).name if cache_path else "online",
                "file_path": cache_path,
                "char_count": len(transcript_data.get('text', ''))
            })
            citation_id += 1
            
            # Include transcript text, with a reasonable limit
            transcript_text = transcript_data.get('text', '')
            if transcript_text:
                if len(transcript_text) > 8000:
                    parts.append(f"\n#### Transcript (First 8000 characters)\n")
                    parts.append(transcript_text[:8000])
                    parts.append(f"\n\n... (truncated. Full text: {len(transcript_text)} characters)")
                else:
                    parts.append(f"\n#### Transcript\n")
                    parts.append(transcript_text)
            else:
                parts.append("*No transcript text extracted*")
            
            parts.append("")
    
    return {
        "formatted_text": "\n".join(parts),
        "citations": citations,
        "citation_template": "\n\n### 📑 Sources\n" + "\n".join(
            f"**[SOURCE_{c['id']}]**: {c['title']} ({c['month']} {c['year']}) from {c['file']}"
            for c in citations
        ) if citations else None
    }
