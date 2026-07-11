# ==============================================================================
# OpenSource Pulse AI — Database Layer
# File: src/database/database.py
# ==============================================================================
# This file manages all interactions with the SQLite database.
#
# It is designed to be GENERIC — function names do not mention "sqlite" so
# that migrating to a different database engine in a future phase only requires
# changing the connection function and driver import.
#
# Functions are organised into four groups:
#
#   SETUP FUNCTIONS:
#     create_connection()     — Open a connection to the database
#     create_table()          — Create the repositories table if it doesn't exist
#     drop_table()            — Drop the repositories table (explicit, never automatic)
#     create_indexes()        — Create B-Tree indexes on filter/sort columns
#     get_index_list()        — Return names of all indexes currently in the DB
#     insert_data_chunked()   — Insert a DataFrame in chunks (memory-safe)
#
#   INTEGRITY FUNCTIONS:
#     table_has_data()        — Return True if the repositories table has rows
#
#   SEARCH / FILTER QUERIES:
#     search_repository()     — Find repositories by partial name match
#     filter_repositories()   — Filter by language, licence, stars, forks
#
#   ANALYTICS QUERIES (aggregated — never full table scans into Python):
#     get_repository_count()       — Total number of repositories
#     get_statistics()             — AVG/MIN/MAX for stars, forks, commits
#     get_top_starred()            — Top N by stars
#     get_top_forked()             — Top N by forks
#     get_languages()              — All languages with repo counts
#     get_top_languages()          — Top N languages by repo count
#     get_licenses()               — All licenses with repo counts
#     get_creation_year_trend()    — Repository count grouped by creation year
#     get_avg_stars_per_language() — Average stars per language (top N)
#     get_avg_forks_per_language() — Average forks per language (top N)
#
# ALL queries use parameterized SQL — no string concatenation, no SQL injection risk.
#
# Dependencies:
#   - sqlite3 (Python built-in)
#   - pandas
#   - src.utils.logger
#   - src.utils.exceptions
# ==============================================================================

import sqlite3                                      # Python's built-in SQLite library
import pandas as pd                                 # For returning query results as DataFrames

from src.utils.logger import get_logger             # Our custom logger
from src.utils.exceptions import DatabaseError      # Our custom exception


# Get a logger for this module — writes to logs/database.log
logger = get_logger("database")


# ==============================================================================
# SETUP FUNCTIONS
# ==============================================================================

def create_connection(db_path: str) -> sqlite3.Connection:
    """
    Opens a connection to the SQLite database at the given path.

    If the database file does not exist yet, SQLite creates it automatically.
    This is the first function you call before doing anything with the database.

    Args:
        db_path (str): Path to the SQLite database file.
                       Example: "Data/Processed/openpulse.db"

    Returns:
        sqlite3.Connection: An open database connection.

    Raises:
        DatabaseError: If the connection cannot be established.

    Example:
        conn = create_connection("Data/Processed/openpulse.db")
    """
    logger.info(f"Connecting to database: {db_path}")

    try:
        # check_same_thread=False allows the connection to be shared across threads
        conn = sqlite3.connect(db_path, check_same_thread=False)

        # row_factory=sqlite3.Row makes results accessible by column name
        conn.row_factory = sqlite3.Row

        logger.info("Database connection established successfully.")
        return conn

    except Exception as e:
        error_message = f"Failed to connect to database '{db_path}': {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


def create_table(conn: sqlite3.Connection) -> None:
    """
    Creates the 'repositories' table if it does not already exist.

    The IF NOT EXISTS clause makes this safe to call multiple times —
    it only creates the table on the first call and does nothing thereafter.

    To drop and recreate the table, call drop_table() first — this is an
    explicit, intentional action and is never done automatically.

    Args:
        conn (sqlite3.Connection): An open database connection.

    Raises:
        DatabaseError: If the table cannot be created.

    Example:
        create_table(conn)
    """
    logger.info("Creating 'repositories' table (if it does not exist)...")

    create_sql = """
        CREATE TABLE IF NOT EXISTS repositories (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            name             TEXT,
            stars_count      INTEGER DEFAULT 0,
            forks_count      INTEGER DEFAULT 0,
            watchers         INTEGER DEFAULT 0,
            pull_requests    INTEGER DEFAULT 0,
            primary_language TEXT,
            languages_used   TEXT,
            commit_count     INTEGER DEFAULT 0,
            created_at       TEXT,
            licence          TEXT
        );
    """

    try:
        cursor = conn.cursor()
        cursor.execute(create_sql)
        conn.commit()
        logger.info("Table 'repositories' is ready.")

    except Exception as e:
        error_message = f"Failed to create table: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


def drop_table(conn: sqlite3.Connection) -> None:
    """
    Drops the 'repositories' table from the database.

    This function is INTENTIONALLY separate from create_table().
    It must be called explicitly — it is never called automatically.

    Use this only when you need to rebuild the database from scratch
    (e.g., when the pipeline is run with rebuild_if_exists=true in config.yaml).

    Args:
        conn (sqlite3.Connection): An open database connection.

    Raises:
        DatabaseError: If the table cannot be dropped.

    Example:
        drop_table(conn)          # explicit, intentional
        create_table(conn)        # then recreate
    """
    logger.warning("Dropping 'repositories' table. All existing data will be lost.")

    try:
        cursor = conn.cursor()
        cursor.execute("DROP TABLE IF EXISTS repositories;")
        conn.commit()
        logger.info("Table 'repositories' dropped successfully.")

    except Exception as e:
        error_message = f"Failed to drop table: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


def create_indexes(conn: sqlite3.Connection) -> None:
    """
    Creates B-Tree indexes on columns used for filtering, sorting, and grouping.

    Which indexes are created and why:
        - idx_repo_stars  on stars_count  — used by ORDER BY stars_count DESC
        - idx_repo_forks  on forks_count  — used by ORDER BY forks_count DESC
        - idx_repo_lang   on primary_language — used by GROUP BY, WHERE, and filter
        - idx_repo_lic    on licence          — used by GROUP BY, WHERE, and filter

    Why NOT index 'name':
        The search_repository() query uses LIKE '%name%' (leading wildcard).
        SQLite B-Tree indexes cannot accelerate leading-wildcard LIKE queries.
        Indexing 'name' would consume disk space with no query performance benefit.

    All indexes use IF NOT EXISTS — safe to call multiple times.

    Args:
        conn (sqlite3.Connection): An open database connection.

    Raises:
        DatabaseError: If any index cannot be created.

    Example:
        create_indexes(conn)
    """
    logger.info("Creating indexes on repositories table...")

    index_statements = [
        ("idx_repo_stars", "CREATE INDEX IF NOT EXISTS idx_repo_stars ON repositories (stars_count DESC);"),
        ("idx_repo_forks", "CREATE INDEX IF NOT EXISTS idx_repo_forks ON repositories (forks_count DESC);"),
        ("idx_repo_lang",  "CREATE INDEX IF NOT EXISTS idx_repo_lang  ON repositories (primary_language);"),
        ("idx_repo_lic",   "CREATE INDEX IF NOT EXISTS idx_repo_lic   ON repositories (licence);"),
    ]

    try:
        cursor = conn.cursor()
        for index_name, sql in index_statements:
            cursor.execute(sql)
            logger.info(f"  Index '{index_name}' created (or already exists).")
        conn.commit()
        logger.info("All indexes created successfully.")

    except Exception as e:
        error_message = f"Failed to create indexes: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


def get_index_list(conn: sqlite3.Connection) -> list:
    """
    Returns the names of all indexes currently defined in the database.

    Used by run_pipeline.py to verify that indexes were created successfully
    as part of the post-insertion integrity check.

    Args:
        conn (sqlite3.Connection): An open database connection.

    Returns:
        list[str]: A list of index names. Empty list if no indexes exist.

    Example:
        indexes = get_index_list(conn)
        print(indexes)  # ['idx_repo_stars', 'idx_repo_forks', ...]
    """
    logger.info("Fetching list of existing database indexes...")

    try:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='index';")
        rows    = cursor.fetchall()
        indexes = [row["name"] for row in rows if row["name"]]
        logger.info(f"  Found {len(indexes)} index(es): {indexes}")
        return indexes

    except Exception as e:
        error_message = f"get_index_list() failed: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


def table_has_data(conn: sqlite3.Connection) -> bool:
    """
    Returns True if the 'repositories' table exists and contains at least one row.

    Used by run_pipeline.py to guard against accidental data duplication.
    If this returns True and rebuild_if_exists is False, the pipeline stops safely.

    Args:
        conn (sqlite3.Connection): An open database connection.

    Returns:
        bool: True if the table has rows, False if it is empty or does not exist.

    Example:
        if table_has_data(conn):
            print("Database already populated.")
    """
    try:
        cursor = conn.cursor()
        # Check the table exists first
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='repositories';"
        )
        if cursor.fetchone() is None:
            return False

        # Check if it has any rows
        cursor.execute("SELECT COUNT(*) AS total FROM repositories;")
        result = cursor.fetchone()
        return result["total"] > 0

    except Exception as e:
        error_message = f"table_has_data() failed: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


def insert_data_chunked(
    conn: sqlite3.Connection,
    df: pd.DataFrame,
    chunk_size: int = 50000
) -> None:
    """
    Inserts a large DataFrame into the database in small batches (chunks).

    Why chunks?
        The dataset has ~2.9 million rows. Inserting all rows at once would
        require huge memory. Chunking means only chunk_size rows live in
        memory at a time.

    Note on method="multi":
        This is intentionally NOT used. SQLite limits SQL variables to 999
        per statement. With 10 columns × chunk_size rows, that limit is easily
        exceeded. The default executemany path has no such limit.

    Args:
        conn (sqlite3.Connection): An open database connection.
        df (pd.DataFrame): The full cleaned DataFrame to insert.
        chunk_size (int): Number of rows per batch. Default is 50,000.

    Raises:
        DatabaseError: If any insertion chunk fails.

    Example:
        insert_data_chunked(conn, df_clean, chunk_size=50000)
    """
    total_rows   = len(df)
    total_chunks = (total_rows // chunk_size) + (1 if total_rows % chunk_size else 0)
    chunk_number = 0

    logger.info(
        f"Starting chunked insertion: {total_rows:,} rows, "
        f"{total_chunks} chunk(s) of {chunk_size:,} rows each."
    )

    try:
        for chunk_number, start_row in enumerate(range(0, total_rows, chunk_size), start=1):
            end_row = start_row + chunk_size
            chunk   = df.iloc[start_row:end_row]

            chunk.to_sql(
                name="repositories",
                con=conn,
                if_exists="append",
                index=False,
            )

            logger.info(
                f"  Chunk {chunk_number}/{total_chunks} inserted "
                f"({len(chunk):,} rows, rows {start_row:,}–{start_row + len(chunk) - 1:,})"
            )

        logger.info(f"All {total_rows:,} rows inserted successfully.")

    except Exception as e:
        conn.rollback()
        error_message = f"Insertion failed on chunk {chunk_number}: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


# ==============================================================================
# SEARCH / FILTER QUERIES
# ==============================================================================

def search_repository(
    conn: sqlite3.Connection,
    name: str,
    limit: int = 100
) -> pd.DataFrame:
    """
    Searches for repositories whose name contains the given text.

    The search is case-insensitive and uses a partial match (LIKE '%name%').

    Note: A B-Tree index on 'name' is NOT created because leading-wildcard
    LIKE queries ('%name%') cannot use B-Tree indexes. This query performs
    a full table scan — acceptable given the search is user-triggered and
    returns quickly with LIMIT applied.

    Args:
        conn (sqlite3.Connection): An open database connection.
        name (str): The text to search for in repository names.
        limit (int): Maximum number of results to return. Default is 100.

    Returns:
        pd.DataFrame: Matching repositories sorted by stars (highest first).

    Raises:
        DatabaseError: If the query fails.

    Example:
        results = search_repository(conn, "tensorflow", limit=100)
    """
    logger.info(f"Searching repositories by name: '{name}' (limit={limit})")

    sql = """
        SELECT name, stars_count, forks_count, watchers, pull_requests,
               primary_language, commit_count, created_at, licence
        FROM repositories
        WHERE name LIKE ?
        ORDER BY stars_count DESC
        LIMIT ?;
    """

    try:
        df = pd.read_sql_query(sql, conn, params=(f"%{name}%", limit))
        logger.info(f"Search returned {len(df)} result(s) for '{name}'.")
        return df

    except Exception as e:
        error_message = f"search_repository() failed: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


def filter_repositories(
    conn: sqlite3.Connection,
    language: str = None,
    licence: str = None,
    min_stars: int = 0,
    max_stars: int = 999_999_999,
    min_forks: int = 0,
    max_forks: int = 999_999_999,
    limit: int = 200
) -> pd.DataFrame:
    """
    Filters repositories using multiple optional conditions.

    Any parameter set to None or "All" is ignored in the filter.
    If min_stars > max_stars (or min_forks > max_forks), the values are
    swapped automatically and a warning is logged — this prevents the
    common UX mistake of entering limits in the wrong order.

    Args:
        conn (sqlite3.Connection): An open database connection.
        language (str, optional): Filter by primary language (e.g. "Python").
        licence (str, optional): Filter by licence type (e.g. "MIT License").
        min_stars (int): Minimum star count. Default is 0.
        max_stars (int): Maximum star count. Default is unlimited.
        min_forks (int): Minimum fork count. Default is 0.
        max_forks (int): Maximum fork count. Default is unlimited.
        limit (int): Maximum number of results to return. Default is 200.

    Returns:
        pd.DataFrame: Matching repositories sorted by stars (highest first).

    Raises:
        DatabaseError: If the query fails.

    Example:
        results = filter_repositories(conn, language="Python", min_stars=1000)
    """
    # Guard: swap inverted ranges rather than returning silent empty results
    if min_stars > max_stars:
        logger.warning(
            f"min_stars ({min_stars}) > max_stars ({max_stars}): values swapped automatically."
        )
        min_stars, max_stars = max_stars, min_stars

    if min_forks > max_forks:
        logger.warning(
            f"min_forks ({min_forks}) > max_forks ({max_forks}): values swapped automatically."
        )
        min_forks, max_forks = max_forks, min_forks

    logger.info(
        f"Filtering repositories: language={language!r}, licence={licence!r}, "
        f"stars={min_stars}–{max_stars}, forks={min_forks}–{max_forks}, limit={limit}"
    )

    # Build the WHERE clause dynamically using only the supplied filters
    conditions = [
        "stars_count BETWEEN ? AND ?",
        "forks_count BETWEEN ? AND ?",
    ]
    params = [min_stars, max_stars, min_forks, max_forks]

    if language and language != "All":
        conditions.append("primary_language = ?")
        params.append(language)

    if licence and licence != "All":
        conditions.append("licence = ?")
        params.append(licence)

    where_clause = " AND ".join(conditions)

    sql = f"""
        SELECT name, stars_count, forks_count, watchers, pull_requests,
               primary_language, commit_count, created_at, licence
        FROM repositories
        WHERE {where_clause}
        ORDER BY stars_count DESC
        LIMIT ?;
    """
    params.append(limit)

    try:
        df = pd.read_sql_query(sql, conn, params=tuple(params))
        logger.info(f"Filter returned {len(df)} result(s).")
        return df

    except Exception as e:
        error_message = f"filter_repositories() failed: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


# ==============================================================================
# ANALYTICS QUERIES — SQL aggregation only, no full table scans into Python
# ==============================================================================

def get_repository_count(conn: sqlite3.Connection) -> int:
    """
    Returns the total number of repositories in the database.

    Uses SQL COUNT(*) — fast even on 2.9M rows.

    Args:
        conn (sqlite3.Connection): An open database connection.

    Returns:
        int: Total row count.

    Example:
        count = get_repository_count(conn)
        print(f"Total: {count:,}")
    """
    logger.info("Fetching total repository count...")

    sql = "SELECT COUNT(*) AS total FROM repositories;"

    try:
        cursor = conn.cursor()
        cursor.execute(sql)
        result = cursor.fetchone()
        count  = result["total"]
        logger.info(f"Total repositories: {count:,}")
        return count

    except Exception as e:
        error_message = f"get_repository_count() failed: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


def get_statistics(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    Returns aggregate statistics: average, min, and max for key numeric columns.

    Uses SQL AVG(), MIN(), MAX() — computed entirely in the database.

    Args:
        conn (sqlite3.Connection): An open database connection.

    Returns:
        pd.DataFrame: One row with avg/min/max of stars, forks, and commits.

    Example:
        stats = get_statistics(conn)
        print(stats["avg_stars"].values[0])
    """
    logger.info("Fetching aggregate statistics...")

    sql = """
        SELECT
            ROUND(AVG(stars_count), 2)   AS avg_stars,
            MIN(stars_count)             AS min_stars,
            MAX(stars_count)             AS max_stars,
            ROUND(AVG(forks_count), 2)   AS avg_forks,
            MIN(forks_count)             AS min_forks,
            MAX(forks_count)             AS max_forks,
            ROUND(AVG(commit_count), 2)  AS avg_commits,
            MIN(commit_count)            AS min_commits,
            MAX(commit_count)            AS max_commits
        FROM repositories;
    """

    try:
        df = pd.read_sql_query(sql, conn)
        logger.info("Statistics fetched successfully.")
        return df

    except Exception as e:
        error_message = f"get_statistics() failed: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


def get_top_starred(conn: sqlite3.Connection, n: int = 10) -> pd.DataFrame:
    """
    Returns the top N repositories sorted by star count (highest first).

    Args:
        conn (sqlite3.Connection): An open database connection.
        n (int): How many repositories to return. Default is 10.

    Returns:
        pd.DataFrame: Top N repositories with name, stars, forks, language.

    Example:
        top10 = get_top_starred(conn, n=10)
    """
    logger.info(f"Fetching top {n} repositories by stars...")

    sql = """
        SELECT name, stars_count, forks_count, primary_language, licence
        FROM repositories
        ORDER BY stars_count DESC
        LIMIT ?;
    """

    try:
        df = pd.read_sql_query(sql, conn, params=(n,))
        logger.info(f"Top {n} starred repositories fetched.")
        return df

    except Exception as e:
        error_message = f"get_top_starred() failed: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


def get_top_forked(conn: sqlite3.Connection, n: int = 10) -> pd.DataFrame:
    """
    Returns the top N repositories sorted by fork count (highest first).

    Args:
        conn (sqlite3.Connection): An open database connection.
        n (int): How many repositories to return. Default is 10.

    Returns:
        pd.DataFrame: Top N repositories with name, forks, stars, language.

    Example:
        top10 = get_top_forked(conn, n=10)
    """
    logger.info(f"Fetching top {n} repositories by forks...")

    sql = """
        SELECT name, forks_count, stars_count, primary_language, licence
        FROM repositories
        ORDER BY forks_count DESC
        LIMIT ?;
    """

    try:
        df = pd.read_sql_query(sql, conn, params=(n,))
        logger.info(f"Top {n} forked repositories fetched.")
        return df

    except Exception as e:
        error_message = f"get_top_forked() failed: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


def get_languages(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    Returns all distinct primary languages with the count of repositories using each.

    Uses SQL GROUP BY — computed entirely in the database.

    Args:
        conn (sqlite3.Connection): An open database connection.

    Returns:
        pd.DataFrame: Columns: primary_language, repo_count. Sorted by count desc.

    Example:
        langs = get_languages(conn)
    """
    logger.info("Fetching all languages with repo counts...")

    sql = """
        SELECT primary_language, COUNT(*) AS repo_count
        FROM repositories
        WHERE primary_language != 'Unknown'
          AND primary_language IS NOT NULL
        GROUP BY primary_language
        ORDER BY repo_count DESC;
    """

    try:
        df = pd.read_sql_query(sql, conn)
        logger.info(f"Found {len(df)} distinct languages.")
        return df

    except Exception as e:
        error_message = f"get_languages() failed: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


def get_top_languages(conn: sqlite3.Connection, n: int = 20) -> pd.DataFrame:
    """
    Returns the top N primary languages by repository count.

    Args:
        conn (sqlite3.Connection): An open database connection.
        n (int): How many languages to return. Default is 20.

    Returns:
        pd.DataFrame: Columns: primary_language, repo_count.

    Example:
        top20 = get_top_languages(conn, n=20)
    """
    logger.info(f"Fetching top {n} languages...")

    sql = """
        SELECT primary_language, COUNT(*) AS repo_count
        FROM repositories
        WHERE primary_language != 'Unknown'
          AND primary_language IS NOT NULL
        GROUP BY primary_language
        ORDER BY repo_count DESC
        LIMIT ?;
    """

    try:
        df = pd.read_sql_query(sql, conn, params=(n,))
        logger.info(f"Top {n} languages fetched.")
        return df

    except Exception as e:
        error_message = f"get_top_languages() failed: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


def get_licenses(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    Returns all distinct licenses with the count of repositories using each.

    Args:
        conn (sqlite3.Connection): An open database connection.

    Returns:
        pd.DataFrame: Columns: licence, repo_count. Sorted by count desc.

    Example:
        licenses = get_licenses(conn)
    """
    logger.info("Fetching license distribution...")

    sql = """
        SELECT licence, COUNT(*) AS repo_count
        FROM repositories
        WHERE licence != 'Unknown'
          AND licence IS NOT NULL
        GROUP BY licence
        ORDER BY repo_count DESC;
    """

    try:
        df = pd.read_sql_query(sql, conn)
        logger.info(f"Found {len(df)} distinct licenses.")
        return df

    except Exception as e:
        error_message = f"get_licenses() failed: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


def get_creation_year_trend(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    Returns the number of repositories created in each year.

    Uses SQLite's SUBSTR() to extract the year from the created_at string.
    The created_at column is stored as "YYYY-MM-DD" after cleaning.

    Args:
        conn (sqlite3.Connection): An open database connection.

    Returns:
        pd.DataFrame: Columns: year, repo_count. Sorted by year ascending.

    Example:
        trend = get_creation_year_trend(conn)
    """
    logger.info("Fetching repository creation year trend...")

    sql = """
        SELECT SUBSTR(created_at, 1, 4) AS year, COUNT(*) AS repo_count
        FROM repositories
        WHERE created_at != 'Unknown'
          AND created_at IS NOT NULL
          AND LENGTH(created_at) >= 4
        GROUP BY year
        ORDER BY year ASC;
    """

    try:
        df = pd.read_sql_query(sql, conn)
        logger.info(f"Year trend data fetched: {len(df)} year(s).")
        return df

    except Exception as e:
        error_message = f"get_creation_year_trend() failed: {e}"
        logger.error(error_message, exc_info=True)
        raise DatabaseError(error_message) from e


# def get_avg_stars_per_language(conn: sqlite3.Connection, n: int = 20) -> pd.DataFrame:
#     """
#     Returns the average star count per primary language (top N languages).

#     Only languages with more than 100 repositories are included to avoid
#     skewed averages from rare languages with just one or two very popular repos.

#     Args:
#         conn (sqlite3.Connection): An open database connection.
#         n (int): How many languages to return. Default is 20.

#     Returns:
#         pd.DataFrame: Columns: primary_language, avg_stars. Sorted by avg_stars desc.

#     Example:
#         avg_stars = get_avg_stars_per_language(conn, n=20)
#     """
#     logger.info(f"Fetching average stars per language (top {n})...")

#     sql = """
#         SELECT primary_language,
#                ROUND(AVG(stars_count), 2) AS avg_stars
#         FROM repositories
#         WHERE primary_language != 'Unknown'
#           AND primary_language IS NOT NULL
#         GROUP BY primary_language
#         HAVING COUNT(*) > 100
#         ORDER BY avg_stars DESC
#         LIMIT ?;
#     """

#     try:
#         df = pd.read_sql_query(sql, conn, params=(n,))
#         logger.info(f"Average stars per language fetched: {len(df)} language(s).")
#         return df

#     except Exception as e:
#         error_message = f"get_avg_stars_per_language() failed: {e}"
#         logger.error(error_message, exc_info=True)
#         raise DatabaseError(error_message) from e


# def get_avg_forks_per_language(conn: sqlite3.Connection, n: int = 20) -> pd.DataFrame:
#     """
#     Returns the average fork count per primary language (top N languages).

#     Only languages with more than 100 repositories are included.

#     Args:
#         conn (sqlite3.Connection): An open database connection.
#         n (int): How many languages to return. Default is 20.

#     Returns:
#         pd.DataFrame: Columns: primary_language, avg_forks. Sorted by avg_forks desc.

#     Example:
#         avg_forks = get_avg_forks_per_language(conn, n=20)
#     """
#     logger.info(f"Fetching average forks per language (top {n})...")

#     sql = """
#         SELECT primary_language,
#                ROUND(AVG(forks_count), 2) AS avg_forks
#         FROM repositories
#         WHERE primary_language != 'Unknown'
#           AND primary_language IS NOT NULL
#         GROUP BY primary_language
#         HAVING COUNT(*) > 100
#         ORDER BY avg_forks DESC
#         LIMIT ?;
#     """

#     try:
#         df = pd.read_sql_query(sql, conn, params=(n,))
#         logger.info(f"Average forks per language fetched: {len(df)} language(s).")
#         return df

#     except Exception as e:
#         error_message = f"get_avg_forks_per_language() failed: {e}"
#         logger.error(error_message, exc_info=True)
#         raise DatabaseError(error_message) from e
