"""Web UI — desktop design for the Zomato AI Recommender.

The page follows the desktop screens in ``stitch_zomato_ai_restaurant_recommender``.
Streamlit hosts the static page full screen so the existing command still works::

    streamlit run src/ui/app.py

The same page is also served by the API at http://127.0.0.1:8000/.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

from src.common.config import PROJECT_ROOT

load_dotenv(PROJECT_ROOT / ".env")

STATIC_DIR = Path(__file__).resolve().parent / "static"
DEFAULT_API_BASE = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")

STREAMLIT_CHROME_CSS = """
<style>
  header[data-testid="stHeader"],
  [data-testid="stToolbar"],
  [data-testid="stDecoration"],
  [data-testid="stStatusWidget"],
  #MainMenu,
  footer,
  [data-testid="stSidebar"],
  [data-testid="collapsedControl"] {
    display: none !important;
  }
  html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    background: #0E0F12 !important;
  }
  [data-testid="stMainBlockContainer"],
  .block-container {
    padding: 0 !important;
    max-width: none !important;
  }
  [data-testid="stVerticalBlock"] {
    gap: 0 !important;
  }
  iframe[title="st.iframe"],
  iframe[title="streamlit.components.v1.html"] {
    position: fixed !important;
    inset: 0 !important;
    width: 100vw !important;
    height: 100vh !important;
    border: 0 !important;
    z-index: 999999;
    background: #0E0F12;
  }
</style>
"""


def _data_uri(path: Path) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/webp;base64,{encoded}"


def build_page(api_base: str = DEFAULT_API_BASE) -> str:
    """Return a self-contained HTML document with CSS, JS, and images inlined."""
    html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    css = (STATIC_DIR / "styles.css").read_text(encoding="utf-8")
    js = (STATIC_DIR / "app.js").read_text(encoding="utf-8")

    html = html.replace(
        '<link rel="stylesheet" href="styles.css">',
        f"<style>\n{css}\n</style>",
    )
    config = f"<script>window.__API_BASE_URL__ = {json.dumps(api_base)};</script>"
    for vendor in ("vendor/gsap.min.js", "vendor/SplitText.min.js"):
        vendor_js = (STATIC_DIR / vendor).read_text(encoding="utf-8").replace("</script", "<\\/script")
        html = html.replace(
            f'<script src="{vendor}"></script>',
            f"<script>\n{vendor_js}\n</script>",
        )
    html = html.replace(
        '<script src="app.js"></script>',
        f"{config}\n<script>\n{js}\n</script>",
    )
    animations = (STATIC_DIR / "animations.js").read_text(encoding="utf-8").replace("</script", "<\\/script")
    html = html.replace(
        '<script src="animations.js"></script>',
        f"<script>\n{animations}\n</script>",
    )
    for name in ("empty-plate.webp", "no-matches.webp"):
        html = html.replace(f"images/{name}", _data_uri(STATIC_DIR / "images" / name))
    js_images = {
        "images/empty-plate.webp": _data_uri(STATIC_DIR / "images" / "empty-plate.webp"),
        "images/no-matches.webp": _data_uri(STATIC_DIR / "images" / "no-matches.webp"),
    }
    for source, uri in js_images.items():
        html = html.replace(source, uri)
    return html


def main() -> None:
    st.set_page_config(
        page_title="Zomato AI Recommender",
        page_icon="🍽️",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(STREAMLIT_CHROME_CSS, unsafe_allow_html=True)
    components.html(build_page(), height=1024, scrolling=True)


if __name__ == "__main__":
    main()
