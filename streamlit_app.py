"""Streamlit entry point: the research results page, refreshed with live prices.

Run locally with `make app` (or `streamlit run streamlit_app.py`). On Streamlit
Community Cloud, point the app at this file. The interactive dashboard is the
second page in the top navigation (views/dashboard.py).
"""

from __future__ import annotations

import logging
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from cpte import pipeline
from cpte.config import load_config
from cpte.webpage import render_page

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Pairs Trading Engine", page_icon="🔗", layout="wide")
logging.basicConfig(level=logging.INFO)
cfg = load_config(ROOT / "configs" / "default.toml")


@st.cache_data(ttl=6 * 3600, show_spinner="Downloading the latest prices from Yahoo Finance...")
def page_html() -> str:
    try:
        pipeline.download_all(cfg)
    except Exception as e:  # the saved backtest still renders without fresh prices
        logging.warning("price download failed: %s", e)
    return render_page(cfg, ROOT / "web" / "results_page.html")


def results_page() -> None:
    st.markdown("<style>.block-container{padding:0.5rem 0.5rem 0 0.5rem;max-width:100%}"
                "header[data-testid='stHeader']{background:transparent}</style>", unsafe_allow_html=True)
    try:
        components.html(page_html(), height=9400, scrolling=True)
    except Exception as e:
        st.error(f"The results could not be built: {e}")


st.navigation([
    st.Page(results_page, title="Results", icon="📊", default=True),
    st.Page(ROOT / "views" / "dashboard.py", url_path="dashboard", title="Dashboard", icon="🧭"),
], position="top").run()
