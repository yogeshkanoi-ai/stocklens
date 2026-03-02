"""Application settings and configuration."""

import os

# Only load .env locally (Streamlit Cloud uses secrets.toml)
if not os.getenv("STREAMLIT_SERVER_HEADLESS"):
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

# LLM Provider settings
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")  # gemini, groq, together, openrouter
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
TOGETHER_API_KEY = os.getenv("TOGETHER_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

# Model names per provider
MODEL_NAMES = {
    "gemini": "gemini-2.0-flash",
    "groq": "llama-3.3-70b-versatile",
    "together": "meta-llama/Llama-3.1-70B-Instruct-Turbo",
    "openrouter": "google/gemma-3-27b-it:free",
}

# OpenRouter free model fallback order (try next if rate-limited)
OPENROUTER_FREE_MODELS = [
    "meta-llama/llama-3.3-70b-instruct:free",  # 128K ctx, best quality
    "mistralai/mistral-small-3.1-24b-instruct:free",  # 128K ctx
    "nousresearch/hermes-3-llama-3.1-405b:free", # 131K ctx, largest
    "google/gemma-3-27b-it:free",               # 131K ctx
    "qwen/qwen3-4b:free",                       # 40K ctx, fast
]

# Scraper settings
SCRAPER_DELAY = 2  # seconds between requests
CACHE_TTL_HOURS = 6  # cache time-to-live
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

# Screener.in
SCREENER_BASE_URL = "https://www.screener.in"

# ValuePickr
VALUEPICKR_BASE_URL = "https://forum.valuepickr.com"
