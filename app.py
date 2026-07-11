# ==============================================================================
# OpenSource Pulse AI — Streamlit App Entrypoint
# File: app.py
# ==============================================================================
# This is the main file you run to start the dashboard:
#
#   streamlit run app.py
#
# What this file does:
#   1. Sets the Streamlit page configuration (title, icon, layout)
#   2. Loads config.yaml at startup
#   3. Opens one SQLite connection and stores it in st.session_state
#      (all pages share the same connection — never re-opened per page)
#   4. Renders a sidebar navigation menu with all 7 pages
#   5. Routes to the correct page based on the user's selection
#
# Design decisions:
#   - The database connection is opened once per session and reused.
#   - All page render functions live in src/dashboard/pages.py.
#   - All settings come from config/config.yaml — no hardcoded values here.
# ==============================================================================

import os
import sys
import yaml
import streamlit as st

# Add the project root to Python's path so imports like "from src.data..." work.
# This is necessary because Streamlit runs from the app.py directory.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# --- Import all page render functions ---
from src.dashboard.pages import (
    render_home,
    render_dataset_overview,
    render_analytics,
    render_search,
    render_database_explorer,
    render_logs_viewer,
    render_about,
)

# --- Import database connection function ---
from src.database.database import create_connection

# --- Import logger ---
from src.utils.logger import get_logger

logger = get_logger("dashboard")


# ==============================================================================
# STEP 1: Page Configuration
# ==============================================================================
# This MUST be the very first Streamlit call in the script.
st.set_page_config(
    page_title="OpenSource Pulse AI",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ==============================================================================
# STEP 2: Load Configuration
# ==============================================================================

@st.cache_data
def load_config() -> dict:
    """
    Loads and caches config.yaml.

    @st.cache_data means this function only runs once per session —
    the result is cached and reused on every page navigation.

    Returns:
        dict: All configuration values.
    """
    config_path = "config/config.yaml"

    if not os.path.exists(config_path):
        st.error(f"❌ Configuration file not found: {config_path}")
        st.stop()

    with open(config_path, "r") as f:
        return yaml.safe_load(f)


config = load_config()


# ==============================================================================
# STEP 3: Open Database Connection (once per session)
# ==============================================================================

@st.cache_resource
def get_db_connection(db_path: str):
    """
    Opens and caches the SQLite database connection.

    @st.cache_resource means this runs only once per session —
    the same connection object is reused across all pages and reruns.

    Args:
        db_path (str): Path to the SQLite database file.

    Returns:
        sqlite3.Connection or None: The database connection, or None if the
                                    database hasn't been built yet.
    """
    if not os.path.exists(db_path):
        return None  # Database not built yet — run run_pipeline.py first

    return create_connection(db_path)


db_path = config["paths"]["database"]
conn    = get_db_connection(db_path)


# ==============================================================================
# STEP 4: Sidebar Navigation
# ==============================================================================

# Show the project logo in the sidebar if it exists
if os.path.exists("assets/logo.png"):
    st.sidebar.image("assets/logo.png", width=80)

st.sidebar.title("OpenSource Pulse AI")
st.sidebar.caption("Phase 0 — Foundation")
st.sidebar.divider()

# All 7 pages — mapped from display label to internal page key
PAGES = {
    "🏠  Home":                 "home",
    "📋  Dataset Overview":     "dataset",
    "📈  Analytics":            "analytics",
    "🔍  Repository Search":    "search",
    "🗄️  Database Explorer":    "database",
    "⚙️  Logs Viewer":          "logs",
    "ℹ️  About":                "about",
}

selected_label = st.sidebar.radio(
    "Navigate to:",
    list(PAGES.keys()),
    key="navigation",
)

selected_page = PAGES[selected_label]

st.sidebar.divider()
st.sidebar.caption("📦 Stack: Python · Pandas · SQLite · Streamlit")

# Show database connection status in the sidebar
if conn is not None:
    st.sidebar.success("✅ Database connected")
else:
    st.sidebar.warning("⚠️ Database not built yet")
    st.sidebar.caption("Run `python run_pipeline.py` to build the database.")


# ==============================================================================
# STEP 5: Page Routing
# ==============================================================================

logger.info(f"User navigated to: {selected_label}")

if selected_page == "home":
    render_home()

elif selected_page == "dataset":
    if conn is None:
        st.warning("⚠️ Database not found. Please run `python run_pipeline.py` first.")
    else:
        render_dataset_overview(conn, config)

elif selected_page == "analytics":
    if conn is None:
        st.warning("⚠️ Database not found. Please run `python run_pipeline.py` first.")
    else:
        render_analytics(conn, config)

elif selected_page == "search":
    if conn is None:
        st.warning("⚠️ Database not found. Please run `python run_pipeline.py` first.")
    else:
        render_search(conn, config)

elif selected_page == "database":
    if conn is None:
        st.warning("⚠️ Database not found. Please run `python run_pipeline.py` first.")
    else:
        render_database_explorer(conn, config)

elif selected_page == "logs":
    render_logs_viewer(config)

elif selected_page == "about":
    render_about()
