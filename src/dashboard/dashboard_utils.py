# ==============================================================================
# OpenSource Pulse AI — Dashboard Utilities
# File: src/dashboard/dashboard_utils.py
# ==============================================================================
# This file provides helper functions used by pages.py.
#
# It contains two groups of helpers:
#
#   THREADED LOADER:
#     start_background_load() — Loads a CSV sample in a background thread
#                               so the Streamlit UI stays responsive.
#
#   PLOTTING HELPERS:
#     Each function accepts a small aggregated DataFrame (from a SQL query)
#     and returns a Matplotlib figure ready for st.pyplot().
#
#     All charts use SQL aggregated results — they never load the full 2.9M
#     row dataset into Python. This keeps the dashboard fast.
#
# Dependencies:
#   - threading (Python built-in)
#   - matplotlib
#   - seaborn
#   - pandas
#   - src.utils.logger
# ==============================================================================

import threading                                   # For background CSV loading
import matplotlib.pyplot as plt                    # For creating figures
import matplotlib.ticker as mticker               # For formatting axis labels
import seaborn as sns                              # For beautiful chart themes
import pandas as pd                                # For type hints
import numpy as np                                 # For numeric operations

from src.utils.logger import get_logger            # Our custom logger

# Get a logger for this module — writes to logs/dashboard.log
logger = get_logger("dashboard")

# Apply a consistent visual theme to all charts
sns.set_theme(style="darkgrid", palette="muted")


# ==============================================================================
# THREADED LOADER
# ==============================================================================

def start_background_load(path: str, n: int, session_state: dict) -> None:
    """
    Loads a CSV sample in a background thread so the Streamlit UI stays live.

    When the 271MB CSV is being read, it takes a few seconds. Without threading,
    Streamlit would freeze and show a blank screen during this time.

    This function starts a background thread that:
        1. Loads the first N rows of the CSV.
        2. Stores the result in session_state["df"].
        3. Sets session_state["load_complete"] = True when done.
        4. Sets session_state["load_error"] with any error message on failure.

    Args:
        path (str): The path to the CSV file to load.
        n (int): How many rows to load (the sample size from config).
        session_state (dict): Streamlit's st.session_state dictionary.

    Example (called from pages.py):
        if st.button("Load Dataset"):
            start_background_load(path, n=10000, session_state=st.session_state)
    """
    logger.info(f"Starting background thread to load {n:,} rows from: {path}")

    def _load():
        """
        The actual loading function that runs inside the background thread.
        """
        try:
            import pandas as pd
            from src.data.loader import load_sample

            # Load the sample from the CSV
            df = load_sample(path, n=n)

            # Store result in session_state so Streamlit can access it
            session_state["df"] = df
            session_state["load_complete"] = True
            session_state["load_error"] = None

            logger.info(f"Background load complete: {len(df):,} rows loaded.")

        except Exception as e:
            # Store the error so pages.py can display it to the user
            session_state["load_complete"] = True
            session_state["load_error"] = str(e)
            logger.error(f"Background load failed: {e}")

    # Create and start the background thread
    # daemon=True means the thread will automatically stop if the main app exits
    thread = threading.Thread(target=_load, daemon=True)
    thread.start()


# ==============================================================================
# PLOTTING HELPERS
# ==============================================================================
# All plotting helpers follow the same pattern:
#   1. Accept a small aggregated DataFrame (from a database query)
#   2. Create a Matplotlib figure
#   3. Return the figure — caller does: st.pyplot(fig)
# ==============================================================================

def plot_language_distribution(agg_df: pd.DataFrame, top_n: int = 20) -> plt.Figure:
    """
    Creates a horizontal bar chart showing the top N programming languages.

    Args:
        agg_df (pd.DataFrame): Output of get_top_languages(). 
                               Columns: primary_language, repo_count.
        top_n (int): How many languages to display. Default is 20.

    Returns:
        plt.Figure: The chart figure.

    Example:
        fig = plot_language_distribution(df, top_n=20)
        st.pyplot(fig)
    """
    logger.info(f"Plotting language distribution (top {top_n})...")

    # Limit to top N and reverse for horizontal bar (highest at top)
    df = agg_df.head(top_n).sort_values("repo_count", ascending=True)

    fig, ax = plt.subplots(figsize=(12, 8))
    bars = ax.barh(df["primary_language"], df["repo_count"], color=sns.color_palette("viridis", len(df)))

    # Add value labels at the end of each bar
    for bar in bars:
        width = bar.get_width()
        ax.text(width * 1.01, bar.get_y() + bar.get_height() / 2,
                f"{int(width):,}", va="center", fontsize=9)

    ax.set_title(f"Top {top_n} Programming Languages by Repository Count", fontsize=14, pad=15)
    ax.set_xlabel("Number of Repositories", fontsize=11)
    ax.set_ylabel("Language", fontsize=11)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))

    plt.tight_layout()
    return fig


def plot_license_distribution(agg_df: pd.DataFrame) -> plt.Figure:
    """
    Creates a horizontal bar chart showing the distribution of repository licenses.

    Args:
        agg_df (pd.DataFrame): Output of get_licenses().
                               Columns: licence, repo_count.

    Returns:
        plt.Figure: The chart figure.
    """
    logger.info("Plotting license distribution...")

    # Show top 15 licenses to keep the chart readable
    df = agg_df.head(15).sort_values("repo_count", ascending=True)

    fig, ax = plt.subplots(figsize=(12, 7))
    bars = ax.barh(df["licence"], df["repo_count"], color=sns.color_palette("magma", len(df)))

    for bar in bars:
        width = bar.get_width()
        ax.text(width * 1.01, bar.get_y() + bar.get_height() / 2,
                f"{int(width):,}", va="center", fontsize=9)

    ax.set_title("Repository License Distribution (Top 15)", fontsize=14, pad=15)
    ax.set_xlabel("Number of Repositories", fontsize=11)
    ax.set_ylabel("License", fontsize=11)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))

    plt.tight_layout()
    return fig


def plot_top_starred(agg_df: pd.DataFrame, top_n: int = 10) -> plt.Figure:
    """
    Creates a horizontal bar chart showing the top N most-starred repositories.

    Args:
        agg_df (pd.DataFrame): Output of get_top_starred().
                               Columns: name, stars_count, forks_count, primary_language.
        top_n (int): How many repositories to show. Default is 10.

    Returns:
        plt.Figure: The chart figure.
    """
    logger.info(f"Plotting top {top_n} starred repositories...")

    df = agg_df.head(top_n).sort_values("stars_count", ascending=True)

    fig, ax = plt.subplots(figsize=(12, 6))
    bars = ax.barh(df["name"], df["stars_count"], color=sns.color_palette("YlOrRd", len(df)))

    for bar in bars:
        width = bar.get_width()
        ax.text(width * 1.01, bar.get_y() + bar.get_height() / 2,
                f"{int(width):,}", va="center", fontsize=9)

    ax.set_title(f"Top {top_n} Most Starred Repositories", fontsize=14, pad=15)
    ax.set_xlabel("Star Count", fontsize=11)
    ax.set_ylabel("Repository", fontsize=11)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))

    plt.tight_layout()
    return fig


def plot_top_forked(agg_df: pd.DataFrame, top_n: int = 10) -> plt.Figure:
    """
    Creates a horizontal bar chart showing the top N most-forked repositories.

    Args:
        agg_df (pd.DataFrame): Output of get_top_forked().
                               Columns: name, forks_count, stars_count, primary_language.
        top_n (int): How many repositories to show. Default is 10.

    Returns:
        plt.Figure: The chart figure.
    """
    logger.info(f"Plotting top {top_n} forked repositories...")

    df = agg_df.head(top_n).sort_values("forks_count", ascending=True)

    fig, ax = plt.subplots(figsize=(12, 6))
    bars = ax.barh(df["name"], df["forks_count"], color=sns.color_palette("Blues_d", len(df)))

    for bar in bars:
        width = bar.get_width()
        ax.text(width * 1.01, bar.get_y() + bar.get_height() / 2,
                f"{int(width):,}", va="center", fontsize=9)

    ax.set_title(f"Top {top_n} Most Forked Repositories", fontsize=14, pad=15)
    ax.set_xlabel("Fork Count", fontsize=11)
    ax.set_ylabel("Repository", fontsize=11)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))

    plt.tight_layout()
    return fig


def plot_creation_year_trend(agg_df: pd.DataFrame) -> plt.Figure:
    """
    Creates a line chart showing how many repositories were created each year.

    Args:
        agg_df (pd.DataFrame): Output of get_creation_year_trend().
                               Columns: year, repo_count.

    Returns:
        plt.Figure: The chart figure.
    """
    logger.info("Plotting repository creation year trend...")

    fig, ax = plt.subplots(figsize=(12, 5))

    ax.plot(agg_df["year"], agg_df["repo_count"],
            color="#4CAF50", linewidth=2.5, marker="o", markersize=5)
    ax.fill_between(agg_df["year"], agg_df["repo_count"], alpha=0.15, color="#4CAF50")

    ax.set_title("Repository Creation Trend by Year", fontsize=14, pad=15)
    ax.set_xlabel("Year", fontsize=11)
    ax.set_ylabel("Repositories Created", fontsize=11)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))
    plt.xticks(rotation=45)

    plt.tight_layout()
    return fig


def plot_avg_stars_per_language(agg_df: pd.DataFrame, top_n: int = 20) -> plt.Figure:
    """
    Creates a bar chart of average star count per programming language.

    Args:
        agg_df (pd.DataFrame): Output of get_avg_stars_per_language().
                               Columns: primary_language, avg_stars.
        top_n (int): How many languages to display. Default is 20.

    Returns:
        plt.Figure: The chart figure.
    """
    logger.info(f"Plotting average stars per language (top {top_n})...")

    df = agg_df.head(top_n).sort_values("avg_stars", ascending=True)

    fig, ax = plt.subplots(figsize=(12, 8))
    bars = ax.barh(df["primary_language"], df["avg_stars"],
                   color=sns.color_palette("coolwarm", len(df)))

    for bar in bars:
        width = bar.get_width()
        ax.text(width * 1.01, bar.get_y() + bar.get_height() / 2,
                f"{width:,.1f}", va="center", fontsize=9)

    ax.set_title(f"Average Stars per Language (Top {top_n})", fontsize=14, pad=15)
    ax.set_xlabel("Average Star Count", fontsize=11)
    ax.set_ylabel("Language", fontsize=11)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))

    plt.tight_layout()
    return fig


def plot_avg_forks_per_language(agg_df: pd.DataFrame, top_n: int = 20) -> plt.Figure:
    """
    Creates a bar chart of average fork count per programming language.

    Args:
        agg_df (pd.DataFrame): Output of get_avg_forks_per_language().
                               Columns: primary_language, avg_forks.
        top_n (int): How many languages to display. Default is 20.

    Returns:
        plt.Figure: The chart figure.
    """
    logger.info(f"Plotting average forks per language (top {top_n})...")

    df = agg_df.head(top_n).sort_values("avg_forks", ascending=True)

    fig, ax = plt.subplots(figsize=(12, 8))
    bars = ax.barh(df["primary_language"], df["avg_forks"],
                   color=sns.color_palette("rocket", len(df)))

    for bar in bars:
        width = bar.get_width()
        ax.text(width * 1.01, bar.get_y() + bar.get_height() / 2,
                f"{width:,.1f}", va="center", fontsize=9)

    ax.set_title(f"Average Forks per Language (Top {top_n})", fontsize=14, pad=15)
    ax.set_xlabel("Average Fork Count", fontsize=11)
    ax.set_ylabel("Language", fontsize=11)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))

    plt.tight_layout()
    return fig
