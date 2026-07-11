# ==============================================================================
# OpenSource Pulse AI — Dashboard Pages
# File: src/dashboard/pages.py
# ==============================================================================
# This file contains one render function for each dashboard page.
#
# Pages:
#   1. render_home()               — Project overview and vision
#   2. render_dataset_overview()   — Load and preview dataset sample
#   3. render_analytics()          — Charts powered by SQL aggregates
#   4. render_search()             — Search and filter repositories
#   5. render_database_explorer()  — Database statistics and top lists
#   6. render_logs_viewer()        — View live log file contents
#   7. render_about()              — Tech stack and project roadmap
#
# Design rules:
#   - Never load the full 2.9M-row DataFrame into Streamlit.
#   - Dataset Overview shows only: head(20), shape, dtypes, missing values.
#   - Analytics charts use SQL aggregated results only.
#   - All database calls go through src/database/database.py.
#
# Dependencies:
#   - streamlit
#   - pandas
#   - os
#   - sqlite3.Connection (passed from app.py via session_state)
#   - src.database.database (all query functions)
#   - src.dashboard.dashboard_utils (plotting and threaded loader)
#   - src.utils.logger
# ==============================================================================

import os
import sqlite3
import pandas as pd
import streamlit as st

from src.database.database import (
    get_repository_count,
    get_statistics,
    get_top_starred,
    get_top_forked,
    get_languages,
    get_top_languages,
    get_licenses,
    get_creation_year_trend,
    get_avg_stars_per_language,
    get_avg_forks_per_language,
    search_repository,
    filter_repositories,
)
from src.dashboard.dashboard_utils import (
    start_background_load,
    plot_language_distribution,
    plot_license_distribution,
    plot_top_starred,
    plot_top_forked,
    plot_creation_year_trend,
    plot_avg_stars_per_language,
    plot_avg_forks_per_language,
)
from src.utils.logger import get_logger

logger = get_logger("dashboard")


# ==============================================================================
# PAGE 1 — HOME
# ==============================================================================

def render_home():
    """
    Renders the Home page.

    Shows the project logo, tagline, a brief description of Phase 0,
    and a visual summary of the technology stack.
    """
    logger.info("Rendering Home page.")

    # Project header
    col1, col2 = st.columns([1, 4])
    with col1:
        if os.path.exists("assets/logo.png"):
            st.image("assets/logo.png", width=100)
    with col2:
        st.title("OpenSource Pulse AI")
        st.markdown("#### *AI-Powered Open Source Repository Intelligence Platform*")

    st.divider()

    # Vision statement
    st.markdown("""
    ### 🎯 What is OpenSource Pulse AI?

    **OpenSource Pulse AI** is an end-to-end data platform that helps developers and organizations
    evaluate the health, sustainability, and reliability of open-source GitHub repositories.

    Instead of guessing whether a library is actively maintained, this platform lets you:
    - 🔍 **Explore** 2.9 million GitHub repositories
    - 📊 **Analyze** language, license, and activity trends
    - 🗄️ **Query** repositories by language, stars, forks, and license
    - 📈 **Visualize** how open-source ecosystems have grown over time
    """)

    st.divider()

    # Phase 0 scope
    st.markdown("### 🚀 Phase 0 — Foundation")
    st.info("""
    This is **Phase 0** of the project. It focuses on building a solid foundation
    without any Machine Learning — understanding the data first.
    """)

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("**📦 Data Pipeline**")
        st.markdown("- CSV loading (2.9M rows)\n- Validation\n- Cleaning\n- SQLite storage")

    with col2:
        st.markdown("**📊 Analytics**")
        st.markdown("- Language trends\n- License distribution\n- Top repositories\n- Year trends")

    with col3:
        st.markdown("**🖥️ Dashboard**")
        st.markdown("- 7 interactive pages\n- SQL-powered charts\n- Repository search\n- Live log viewer")

    st.divider()

    # Tech stack
    st.markdown("### 🛠️ Technology Stack (Phase 0)")
    tech_data = {
        "Category": ["Language", "Data Analysis", "Database", "Dashboard", "Logging", "Config"],
        "Technology": ["Python 3.14", "Pandas, NumPy", "SQLite3", "Streamlit", "Python logging", "YAML"],
    }
    st.table(pd.DataFrame(tech_data))

    st.divider()

    # Roadmap preview
    st.markdown("### 🗺️ Project Roadmap")
    st.markdown("""
    | Phase | Focus |
    |-------|-------|
    | **Phase 0** (Current) | Foundation: Data Pipeline + Dashboard |
    | Phase 1 | Feature Engineering + MySQL migration |
    | Phase 2 | Machine Learning (LightGBM / XGBoost) |
    | Phase 3 | SHAP Explainability + FastAPI |
    | Phase 4 | MLflow + Docker + AWS |
    | Phase 5 | Survival Analysis + NLP + Research |
    """)



# ==============================================================================
# PAGE 2 — DATASET OVERVIEW
# ==============================================================================

@st.cache_data
def _load_db_sample(_conn, n: int) -> pd.DataFrame:
    """
    Loads a sample of N rows from the SQLite database.

    Cached with @st.cache_data so navigating away and back is instant.
    The underscore prefix on _conn tells Streamlit not to hash the
    connection object (sqlite3.Connection is not hashable).

    Args:
        _conn: An open SQLite database connection.
        n (int): Number of rows to fetch.

    Returns:
        pd.DataFrame: A sample of n rows from the repositories table.
    """
    sql = "SELECT * FROM repositories LIMIT ?;"
    return pd.read_sql_query(sql, _conn, params=(n,))


def render_dataset_overview(conn: sqlite3.Connection, config: dict):
    """
    Renders the Dataset Overview page.

    The user selects how many rows to load (1,000 to 500,000).
    The table displays ALL selected rows — not a subset.
    st.dataframe handles large tables with built-in virtual scrolling.

    Args:
        conn (sqlite3.Connection): An open database connection.
        config (dict): The loaded config.yaml dictionary.
    """
    logger.info("Rendering Dataset Overview page.")

    default_n = config["data"]["sample_size"]

    st.title("📋 Dataset Overview")
    st.markdown("Explore the structure and quality of the cleaned GitHub repository dataset.")
    st.divider()

    # -----------------------------------------------------------------------
    # Row Count Selector
    # User picks exactly how many rows they want to see.
    # ALL selected rows are shown in the table — not a subset.
    # -----------------------------------------------------------------------
    st.markdown("### ⚙️ How Many Rows to Load?")
    col_input, col_info = st.columns([1, 2])

    with col_input:
        chosen_n = st.number_input(
            label="Number of rows:",
            min_value=1_000,
            max_value=500_000,
            value=default_n,
            step=1_000,
            help=(
                f"Choose between 1,000 and 500,000 rows. "
                f"Default is {default_n:,} (from config.yaml). "
                f"All selected rows will be shown in the table below."
            ),
        )

    with col_info:
        st.info(
            f"📌 **Default:** {default_n:,} rows (from `config.yaml`)  \n"
            f"📦 **Full database:** ~2,851,443 rows  \n"
            f"📊 **Selected:** {chosen_n:,} rows — all will appear in the table below."
        )

    st.divider()

    # Load sample from SQLite — near-instant even for large row counts
    # Cache key includes chosen_n so changing the number re-queries automatically
    with st.spinner(f"Loading {chosen_n:,} rows from database..."):
        df = _load_db_sample(conn, chosen_n)

    st.success(
        f"✅ Loaded **{len(df):,} rows** × **{len(df.columns)} columns** from database."
    )

    st.divider()

    # --- Dataset Shape ---
    st.markdown("### 📐 Dataset Shape")
    col1, col2, col3 = st.columns(3)
    col1.metric("Rows loaded",     f"{len(df):,}")
    col2.metric("Columns",         len(df.columns))
    col3.metric("Full DB rows",    "~2,851,443")

    st.divider()

    # --- Column Names ---
    st.markdown("### 📑 Column Names")
    st.write(df.columns.tolist())

    st.divider()

    # --- Data Types ---
    st.markdown("### 🔢 Data Types")
    dtype_df = pd.DataFrame({
        "Column":    df.dtypes.index,
        "Data Type": df.dtypes.values.astype(str),
    })
    st.dataframe(dtype_df, use_container_width=True)

    st.divider()

    # --- Missing Values ---
    # The cleaned dataset should have zero missing values.
    # This section confirms that for the loaded sample.
    st.markdown("### ❓ Missing Values (in loaded sample)")
    missing_counts = df.isnull().sum()
    missing_pct    = (missing_counts / len(df) * 100).round(2)
    missing_df     = pd.DataFrame({
        "Column":        missing_counts.index,
        "Missing Count": missing_counts.values,
        "Missing %":     missing_pct.values,
    })
    missing_df = missing_df[missing_df["Missing Count"] > 0]

    if missing_df.empty:
        st.success("✅ No missing values found — cleaning pipeline worked correctly.")
    else:
        st.warning(f"Found missing values in {len(missing_df)} column(s):")
        st.dataframe(missing_df, use_container_width=True)

    st.divider()

    # --- Full Table ---
    # Display ALL rows that were loaded — not a preview, not a subset.
    # st.dataframe renders with virtual scrolling so large tables work fine.
    st.markdown(f"### 📄 All {len(df):,} Rows")
    st.caption("Scroll vertically to see all rows. Scroll horizontally to see all columns.")
    st.dataframe(df, use_container_width=True)



# ==============================================================================
# PAGE 3 — ANALYTICS
# ==============================================================================

def render_analytics(conn: sqlite3.Connection, config: dict):
    """
    Renders the Analytics Dashboard page.

    All charts are built from SQL aggregated data — the full DataFrame
    is NEVER loaded. Only small result sets (e.g. top 20 rows) come
    into Python from the database.

    Args:
        conn (sqlite3.Connection): An open database connection.
        config (dict): The loaded config.yaml dictionary.
    """
    logger.info("Rendering Analytics page.")

    st.title("📈 Analytics Dashboard")
    st.markdown("Visual insights powered by SQL aggregate queries — no full table scans.")

    top_n_langs = config["charts"]["top_n_languages"]
    top_n_repos = config["charts"]["top_n_repos"]

    st.divider()

    # --- Language Distribution ---
    with st.expander("🌐 Top Programming Languages", expanded=True):
        st.markdown("How many repositories use each programming language?")
        try:
            lang_df = get_top_languages(conn, n=top_n_langs)
            if not lang_df.empty:
                fig = plot_language_distribution(lang_df, top_n=top_n_langs)
                st.pyplot(fig)
                st.dataframe(lang_df, use_container_width=True)
            else:
                st.warning("No language data found. Please run run_pipeline.py first.")
        except Exception as e:
            st.error(f"Chart error: {e}")

    # --- License Distribution ---
    with st.expander("📄 License Distribution"):
        st.markdown("What licenses do repositories use most?")
        try:
            lic_df = get_licenses(conn)
            if not lic_df.empty:
                fig = plot_license_distribution(lic_df)
                st.pyplot(fig)
                st.dataframe(lic_df, use_container_width=True)
            else:
                st.warning("No license data found.")
        except Exception as e:
            st.error(f"Chart error: {e}")

    # --- Top Starred ---
    with st.expander("⭐ Top Starred Repositories"):
        st.markdown("Which repositories have the most stars?")
        try:
            starred_df = get_top_starred(conn, n=top_n_repos)
            if not starred_df.empty:
                fig = plot_top_starred(starred_df, top_n=top_n_repos)
                st.pyplot(fig)
                st.dataframe(starred_df, use_container_width=True)
            else:
                st.warning("No data found.")
        except Exception as e:
            st.error(f"Chart error: {e}")

    # --- Top Forked ---
    with st.expander("🍴 Top Forked Repositories"):
        st.markdown("Which repositories have been forked the most?")
        try:
            forked_df = get_top_forked(conn, n=top_n_repos)
            if not forked_df.empty:
                fig = plot_top_forked(forked_df, top_n=top_n_repos)
                st.pyplot(fig)
                st.dataframe(forked_df, use_container_width=True)
            else:
                st.warning("No data found.")
        except Exception as e:
            st.error(f"Chart error: {e}")

    # --- Creation Year Trend ---
    with st.expander("📅 Repository Creation Trend"):
        st.markdown("How many repositories were created each year?")
        try:
            trend_df = get_creation_year_trend(conn)
            if not trend_df.empty:
                fig = plot_creation_year_trend(trend_df)
                st.pyplot(fig)
                st.dataframe(trend_df, use_container_width=True)
            else:
                st.warning("No trend data found.")
        except Exception as e:
            st.error(f"Chart error: {e}")

    # --- Avg Stars per Language ---
    with st.expander("⭐ Average Stars per Language"):
        st.markdown("Which languages tend to attract the most stars on average?")
        try:
            avg_stars_df = get_avg_stars_per_language(conn, n=top_n_langs)
            if not avg_stars_df.empty:
                fig = plot_avg_stars_per_language(avg_stars_df, top_n=top_n_langs)
                st.pyplot(fig)
                st.dataframe(avg_stars_df, use_container_width=True)
            else:
                st.warning("No data found.")
        except Exception as e:
            st.error(f"Chart error: {e}")

    # --- Avg Forks per Language ---
    with st.expander("🍴 Average Forks per Language"):
        st.markdown("Which languages tend to be forked the most on average?")
        try:
            avg_forks_df = get_avg_forks_per_language(conn, n=top_n_langs)
            if not avg_forks_df.empty:
                fig = plot_avg_forks_per_language(avg_forks_df, top_n=top_n_langs)
                st.pyplot(fig)
                st.dataframe(avg_forks_df, use_container_width=True)
            else:
                st.warning("No data found.")
        except Exception as e:
            st.error(f"Chart error: {e}")


# ==============================================================================
# PAGE 4 — REPOSITORY SEARCH
# ==============================================================================

def render_search(conn: sqlite3.Connection, config: dict):
    """
    Renders the Repository Search page.

    Provides a text search box and filter controls. Results come from
    parameterized SQLite queries — never a full table scan.

    Args:
        conn (sqlite3.Connection): An open database connection.
        config (dict): The loaded config.yaml dictionary.
    """
    logger.info("Rendering Repository Search page.")

    # Read configurable limits (with safe fallback defaults)
    search_limit = config.get("database", {}).get("search_limit", 100)
    filter_limit = config.get("database", {}).get("filter_limit", 200)

    st.title("🔍 Repository Search")
    st.markdown("Search and filter across 2.9 million GitHub repositories — powered by SQLite.")

    st.divider()

    # --- Search by Name ---
    st.markdown("### 🔎 Search by Name")
    search_name = st.text_input(
        "Enter repository name (partial match supported):",
        placeholder="e.g. tensorflow, freeCodeCamp, vue",
    )

    if search_name.strip():
        try:
            results = search_repository(conn, search_name.strip(), limit=search_limit)
            if results.empty:
                st.warning(f"No repositories found matching '{search_name}'.")
            else:
                st.success(
                    f"Found **{len(results)}** result(s) for '{search_name}' "
                    f"(showing up to {search_limit:,}):"
                )
                st.dataframe(results, use_container_width=True)
        except Exception as e:
            st.error(f"Search error: {e}")

    st.divider()

    # --- Filter by Attributes ---
    st.markdown("### 🎛️ Filter Repositories")

    col1, col2 = st.columns(2)

    with col1:
        # Language dropdown — fetch distinct languages from DB
        try:
            lang_df = get_languages(conn)
            language_options = ["All"] + lang_df["primary_language"].tolist()
        except Exception:
            language_options = ["All"]
        selected_language = st.selectbox("Primary Language:", language_options)

    with col2:
        # License dropdown — fetch distinct licenses from DB
        try:
            lic_df = get_licenses(conn)
            licence_options = ["All"] + lic_df["licence"].tolist()
        except Exception:
            licence_options = ["All"]
        selected_licence = st.selectbox("License:", licence_options)

    col3, col4 = st.columns(2)

    with col3:
        min_stars = st.number_input("Minimum Stars:", min_value=0, value=0, step=100)

    with col4:
        max_stars = st.number_input("Maximum Stars:", min_value=0, value=500_000, step=1000)

    col5, col6 = st.columns(2)

    with col5:
        min_forks = st.number_input("Minimum Forks:", min_value=0, value=0, step=100)

    with col6:
        max_forks = st.number_input("Maximum Forks:", min_value=0, value=500_000, step=1000)

    if st.button("🔍 Apply Filters", type="primary"):
        try:
            results = filter_repositories(
                conn,
                language=selected_language,
                licence=selected_licence,
                min_stars=int(min_stars),
                max_stars=int(max_stars),
                min_forks=int(min_forks),
                max_forks=int(max_forks),
                limit=filter_limit,
            )
            if results.empty:
                st.warning("No repositories matched the selected filters.")
            else:
                st.success(
                    f"Found **{len(results)}** result(s) "
                    f"(showing up to {filter_limit:,}):"
                )
                st.dataframe(results, use_container_width=True)
        except Exception as e:
            st.error(f"Filter error: {e}")


# ==============================================================================
# PAGE 5 — DATABASE EXPLORER
# ==============================================================================

def render_database_explorer(conn: sqlite3.Connection, config: dict):
    """
    Renders the Database Explorer page.

    Shows database statistics, aggregate metrics, and top-10 tables
    for stars, forks, and languages.

    Args:
        conn (sqlite3.Connection): An open database connection.
        config (dict): The loaded config.yaml dictionary.
    """
    logger.info("Rendering Database Explorer page.")

    st.title("🗄️ Database Explorer")
    st.markdown("Explore the SQLite database statistics and top repository rankings.")

    db_path = config["paths"]["database"]
    top_n = config["charts"]["top_n_repos"]

    st.divider()

    # --- Database File Info ---
    st.markdown("### 💾 Database File")
    col1, col2 = st.columns(2)
    col1.text_input("Database Path", value=db_path, disabled=True)

    if os.path.exists(db_path):
        size_mb = os.path.getsize(db_path) / (1024 * 1024)
        col2.metric("Database Size", f"{size_mb:.2f} MB")
    else:
        col2.warning("Database file not found. Run run_pipeline.py first.")
        return

    st.divider()

    # --- Total Count ---
    st.markdown("### 📊 Summary Statistics")

    try:
        total = get_repository_count(conn)
        stats_df = get_statistics(conn)

        col1, col2, col3 = st.columns(3)
        col1.metric("Total Repositories", f"{total:,}")
        col2.metric("Avg Stars", f"{stats_df['avg_stars'].values[0]:,.0f}")
        col3.metric("Avg Forks", f"{stats_df['avg_forks'].values[0]:,.0f}")

        col4, col5, col6 = st.columns(3)
        col4.metric("Max Stars", f"{stats_df['max_stars'].values[0]:,}")
        col5.metric("Max Forks", f"{stats_df['max_forks'].values[0]:,}")
        col6.metric("Max Commits", f"{stats_df['max_commits'].values[0]:,}")

        st.divider()

        st.markdown("### 🔢 Full Statistics Table")
        st.dataframe(stats_df, use_container_width=True)

    except Exception as e:
        st.error(f"Statistics error: {e}")

    st.divider()

    # --- Top 10 Tables ---
    col_left, col_right = st.columns(2)

    with col_left:
        st.markdown(f"### ⭐ Top {top_n} by Stars")
        try:
            top_starred = get_top_starred(conn, n=top_n)
            st.dataframe(top_starred[["name", "stars_count", "primary_language"]],
                         use_container_width=True)
        except Exception as e:
            st.error(f"Error: {e}")

    with col_right:
        st.markdown(f"### 🍴 Top {top_n} by Forks")
        try:
            top_forked = get_top_forked(conn, n=top_n)
            st.dataframe(top_forked[["name", "forks_count", "primary_language"]],
                         use_container_width=True)
        except Exception as e:
            st.error(f"Error: {e}")

    st.divider()

    st.markdown(f"### 🌐 Top {top_n} Languages")
    try:
        top_langs = get_top_languages(conn, n=top_n)
        st.dataframe(top_langs, use_container_width=True)
    except Exception as e:
        st.error(f"Error: {e}")


# ==============================================================================
# PAGE 6 — LOGS VIEWER
# ==============================================================================

def render_logs_viewer(config: dict):
    """
    Renders the Logs Viewer page.

    Lets the user select a log file and view its last 200 lines.
    Useful for monitoring what the pipeline and dashboard are doing.

    Args:
        config (dict): The loaded config.yaml dictionary.
    """
    logger.info("Rendering Logs Viewer page.")

    st.title("⚙️ Logs Viewer")
    st.markdown("View live log output from each module of the application.")

    st.divider()

    # Build the list of log files from config
    log_files = config["logging"]["files"]

    log_options = {
        "Data Logs (data.log)":         log_files["data"],
        "Database Logs (database.log)": log_files["database"],
        "Dashboard Logs (dashboard.log)": log_files["dashboard"],
        "Error Logs (errors.log)":      log_files["errors"],
    }

    selected_label = st.selectbox("Select Log File:", list(log_options.keys()))
    selected_path  = log_options[selected_label]

    col1, col2 = st.columns([3, 1])
    with col2:
        lines_to_show = st.number_input("Lines to show:", min_value=10,
                                        max_value=500, value=200, step=10)

    st.divider()

    # Read and display the log file
    if os.path.exists(selected_path):
        with open(selected_path, "r", encoding="utf-8") as f:
            all_lines = f.readlines()

        # Get last N lines
        last_lines = all_lines[-lines_to_show:]
        log_content = "".join(last_lines)

        st.markdown(f"**Showing last {len(last_lines)} lines of `{selected_path}`:**")
        st.code(log_content, language=None)

        st.caption(f"Total lines in file: {len(all_lines):,}")

    else:
        st.warning(f"Log file not found: `{selected_path}`")
        st.info("Log files are created automatically when you run the pipeline or the dashboard.")

    if st.button("🔄 Refresh"):
        st.rerun()


# ==============================================================================
# PAGE 7 — ABOUT
# ==============================================================================

def render_about():
    """
    Renders the About page.

    Provides a professional summary of the project, the Phase 0 technology stack,
    and the full project roadmap for future phases.
    """
    logger.info("Rendering About page.")

    st.title("ℹ️ About OpenSource Pulse AI")

    st.markdown("""
    ### 🎯 Project Vision

    **OpenSource Pulse AI** is an end-to-end Data Science and MLOps portfolio project
    that helps developers and organizations evaluate the long-term health and sustainability
    of open-source GitHub repositories.

    Companies depend on thousands of open-source libraries. Choosing an inactive or abandoned
    repository can lead to security risks, maintenance issues, and increased engineering costs.

    This platform aims to make repository evaluation data-driven, transparent, and explainable.
    """)

    st.divider()

    st.markdown("### 📦 Phase 0 — What Was Built")
    st.markdown("""
    Phase 0 establishes the foundation of the platform using only beginner-friendly technologies:

    | Module | Description |
    |--------|-------------|
    | `src/data/loader.py` | Reads the 271MB CSV in full, sample, or chunked mode |
    | `src/data/validator.py` | Pre-cleaning checks for empty datasets and missing columns |
    | `src/data/cleaner.py` | Fills missing values, removes duplicates, fixes data types |
    | `src/database/database.py` | SQLite setup, chunked insertion, and 12 query functions |
    | `src/dashboard/` | 7-page Streamlit dashboard with SQL-powered analytics |
    | `src/utils/logger.py` | Per-module logging with a shared errors.log |
    | `src/utils/exceptions.py` | Custom exception hierarchy for all project errors |
    | `src/schemas/repository_schema.py` | Column name constants — no magic strings in code |
    | `run_pipeline.py` | One command to build the full database from scratch |
    """)

    st.divider()

    st.markdown("### 🛠️ Technology Stack")
    tech_df = pd.DataFrame({
        "Category": ["Language", "Data", "Database", "Dashboard", "Logging", "Config", "Version Control"],
        "Technology": ["Python 3.14", "Pandas, NumPy", "SQLite3 (MySQL-ready)", "Streamlit",
                       "Python logging (4 log files)", "PyYAML", "Git + GitHub"],
        "Phase 0": ["✅", "✅", "✅", "✅", "✅", "✅", "✅"],
    })
    st.table(tech_df)

    st.divider()

    st.markdown("### 🗺️ Project Roadmap")
    roadmap_df = pd.DataFrame({
        "Phase": ["Phase 0 (Current)", "Phase 1", "Phase 2", "Phase 3", "Phase 4", "Phase 5"],
        "Focus": [
            "Foundation: Data Pipeline + SQLite + Streamlit Dashboard",
            "Feature Engineering + MySQL Migration",
            "Machine Learning (LightGBM / XGBoost) — Health Classifier",
            "SHAP Explainability + FastAPI REST Service",
            "MLflow Experiment Tracking + Docker + AWS Deployment",
            "Survival Analysis + NLP + Research (Temporal Prediction)",
        ],
        "Status": ["✅ Complete", "⏳ Planned", "⏳ Planned", "⏳ Planned", "⏳ Planned", "⏳ Planned"],
    })
    st.dataframe(roadmap_df, use_container_width=True)

    st.divider()

    st.markdown("### 📁 Dataset")
    st.markdown("""
    - **Source**: `repository_data.csv`
    - **Rows**: ~2,917,951 repositories
    - **Columns**: name, stars_count, forks_count, watchers, pull_requests,
      primary_language, languages_used, commit_count, created_at, licence
    """)

    st.divider()

    st.caption("OpenSource Pulse AI — Phase 0 | Built with Python, Pandas, SQLite3, and Streamlit")
