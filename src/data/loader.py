# ==============================================================================
# OpenSource Pulse AI — CSV Data Loader
# File: src/data/loader.py
# ==============================================================================
# This file is responsible for ONE thing: reading CSV files from disk.
#
# It provides three ways to load data:
#   1. load_full()    — Load the entire CSV (all 2.9M rows)
#   2. load_sample()  — Load only the first N rows (fast preview)
#   3. load_chunked() — Return an iterator of chunks (memory-safe for large files)
#
# Why three loading modes?
#   - The dataset is 271MB and has ~2.9M rows.
#   - Loading all rows at once into Streamlit would be slow and memory-heavy.
#   - load_sample() is used for UI previews.
#   - load_chunked() is used when inserting into SQLite in batches.
#   - load_full() is used when needed for full processing.
#
# Dependencies:
#   - pandas (for reading CSV files)
#   - src.utils.logger (for logging messages)
#   - src.utils.exceptions (for raising DataLoadError)
# ==============================================================================

import os                                          # For checking if file exists
import pandas as pd                                # For reading CSV files

from src.utils.logger import get_logger            # Our custom logger
from src.utils.exceptions import DataLoadError     # Our custom exception


# Get a logger for this module — writes to logs/data.log
logger = get_logger("data")


def load_full(path: str) -> pd.DataFrame:
    """
    Loads the entire CSV file into a Pandas DataFrame.

    Use this when you need all the data, for example when running the full
    cleaning pipeline before inserting into the database.

    Args:
        path (str): The file path to the CSV file.
                    Example: "Data/Raw/repository_data.csv"

    Returns:
        pd.DataFrame: The complete dataset as a DataFrame.

    Raises:
        DataLoadError: If the file does not exist or cannot be read.

    Example:
        df = load_full("Data/Raw/repository_data.csv")
        print(df.shape)  # (2917951, 10)
    """
    logger.info(f"Starting full load of file: {path}")

    # Check if the file actually exists before trying to open it
    if not os.path.exists(path):
        error_message = f"File not found: {path}"
        logger.error(error_message)
        raise DataLoadError(error_message)

    try:
        # Read the entire CSV file
        # low_memory=False tells pandas to read the whole file before deciding types
        df = pd.read_csv(path, low_memory=False)

        logger.info(f"Full load complete. Rows: {len(df):,} | Columns: {len(df.columns)}")
        return df

    except Exception as e:
        # If pandas fails for any reason, log the error and raise our custom exception
        error_message = f"Failed to read CSV file '{path}': {e}"
        logger.error(error_message)
        raise DataLoadError(error_message)


def load_sample(path: str, n: int = 10000) -> pd.DataFrame:
    """
    Loads only the first N rows of the CSV file.

    Use this for quick previews in the dashboard, where you don't want to
    load all 2.9M rows just to show the user a sample of the data.

    Args:
        path (str): The file path to the CSV file.
        n (int): Number of rows to load. Default is 10,000.

    Returns:
        pd.DataFrame: A DataFrame with the first N rows.

    Raises:
        DataLoadError: If the file does not exist or cannot be read.

    Example:
        df = load_sample("Data/Raw/repository_data.csv", n=500)
        print(df.shape)  # (500, 10)
    """
    logger.info(f"Starting sample load of {n:,} rows from: {path}")

    if not os.path.exists(path):
        error_message = f"File not found: {path}"
        logger.error(error_message)
        raise DataLoadError(error_message)

    try:
        # nrows=n tells pandas to stop reading after N rows — very fast
        df = pd.read_csv(path, nrows=n, low_memory=False)

        logger.info(f"Sample load complete. Rows loaded: {len(df):,}")
        return df

    except Exception as e:
        error_message = f"Failed to read sample from '{path}': {e}"
        logger.error(error_message)
        raise DataLoadError(error_message)


def load_chunked(path: str, chunk_size: int = 50000):
    """
    Returns a chunk iterator that reads the CSV in small batches.

    Instead of loading all 2.9M rows at once, this function returns an
    iterator. Each time you call next() on it (or use a for loop), you get
    the next chunk_size rows.

    This is memory-safe — only one chunk lives in memory at a time.

    Use this when inserting data into SQLite in the run_pipeline.py script.

    Args:
        path (str): The file path to the CSV file.
        chunk_size (int): Number of rows per chunk. Default is 50,000.

    Returns:
        pandas.io.parsers.TextFileReader: An iterator of DataFrames.

    Raises:
        DataLoadError: If the file does not exist or cannot be opened.

    Example:
        for chunk in load_chunked("Data/Raw/repository_data.csv", chunk_size=50000):
            print(f"Got chunk with {len(chunk)} rows")
    """
    logger.info(f"Opening chunked reader for: {path} | Chunk size: {chunk_size:,}")

    if not os.path.exists(path):
        error_message = f"File not found: {path}"
        logger.error(error_message)
        raise DataLoadError(error_message)

    try:
        # chunksize= tells pandas to return an iterator instead of a full DataFrame
        chunk_iterator = pd.read_csv(path, chunksize=chunk_size, low_memory=False)

        logger.info("Chunked reader opened successfully. Ready to iterate.")
        return chunk_iterator

    except Exception as e:
        error_message = f"Failed to open chunked reader for '{path}': {e}"
        logger.error(error_message)
        raise DataLoadError(error_message)
