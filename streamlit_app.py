"""Root entry point for Streamlit Cloud (auto-detected)."""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
APP_PATH = BASE_DIR / "frontend" / "app.py"

sys.path.insert(0, str(BASE_DIR))
os.chdir(BASE_DIR)

with open(APP_PATH, "rb") as f:
    code = compile(f.read(), str(APP_PATH), "exec")
    exec(code)