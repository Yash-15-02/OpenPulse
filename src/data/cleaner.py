# ==============================================================================
# OpenSource Pulse AI — Data Cleaner
# File: src/data/cleaner.py
# ==============================================================================
# This file cleans the raw dataset AFTER validation has passed.
#
# Cleaning steps (in order):
#   1. detect_missing()          — Report how many values are missing per column
#   2. fill_missing()            — Fill missing numeric values with 0, text with "Unknown"
#   3. remove_duplicates()       — Remove exact duplicate rows
#   4. fix_dtypes()              — Convert columns to the correct data types
#   5. normalise_text_columns()  — Strip whitespace from key text columns
#   6. align_columns()           — Prune and reorder columns to match REQUIRED_COLUMNS
#   7. save_cleaned()            — Save the clean DataFrame to a CSV file
#   8. run_cleaning_pipeline()   — Runs all steps above in sequence (main entry point)
#
# Why normalise_text_columns?
#   Without stripping whitespace, " Python" and "Python" become different values
#   in SQL GROUP BY queries, silently splitting language counts into duplicates.
#
# Why align_columns?
#   The raw CSV may contain extra columns (e.g., a different dataset variant).
#   Passing an unfiltered DataFrame to pandas.to_sql() can corrupt the database
#   schema. This step enforces exactly the columns defined in repository_schema.py.
#
# Dependencies:
#   - pandas
#   - os
#   - src.schemas.repository_schema (for column name constants)
#   - src.utils.logger
#   - src.utils.exceptions
# ==============================================================================

import os                                          # For creating output directories
import pandas as pd                                # For DataFrame operations

from src.schemas.repository_schema import (
    REQUIRED_COLUMNS,    # The ordered list of expected columns
    NUMERIC_COLUMNS,     # Columns that should be integers (stars, forks, etc.)
    TEXT_COLUMNS,        # Columns that should be strings (name, language, etc.)
    COL_CREATED_AT,      # The date column
    COL_PRIMARY_LANGUAGE,
    COL_LICENCE,
)
from src.utils.logger import get_logger            # Our custom logger
from src.utils.exceptions import DataCleaningError # Our custom exception


# Get a logger for this module — writes to logs/data.log
logger = get_logger("data")


def detect_missing(df: pd.DataFrame) -> pd.DataFrame:
    """
    Counts and reports missing values in each column.

    This function does NOT change the data — it only produces a summary
    table showing how many values are missing and what percentage that is.

    Args:
        df (pd.DataFrame): The DataFrame to inspect.

    Returns:
        pd.DataFrame: A summary table with columns:
            - "column": the column name
            - "missing_count": how many NaN values exist
            - "missing_pct": percentage of rows that are NaN (rounded to 2 decimals)

    Example:
        summary = detect_missing(df)
        print(summary)
    """
    logger.info("Detecting missing values...")

    missing_counts = df.isnull().sum()
    missing_pct    = (missing_counts / len(df) * 100).round(2)

    summary = pd.DataFrame({
        "column":        missing_counts.index,
        "missing_count": missing_counts.values,
        "missing_pct":   missing_pct.values,
    })

    # Only show columns that actually have missing values
    summary = summary[summary["missing_count"] > 0].reset_index(drop=True)

    if summary.empty:
        logger.info("No missing values found in the dataset.")
    else:
        logger.info(f"Missing values found in {len(summary)} column(s):")
        for _, row in summary.iterrows():
            logger.info(
                f"  '{row['column']}': {row['missing_count']:,} missing "
                f"({row['missing_pct']}%)"
            )

    return summary


def fill_missing(df: pd.DataFrame) -> pd.DataFrame:
    """
    Fills missing values with sensible defaults.

    Rules:
    - Numeric columns (stars, forks, commits, etc.): fill with 0
    - Text columns (name, language, licence, etc.): fill with "Unknown"

    Args:
        df (pd.DataFrame): The DataFrame with possible missing values.

    Returns:
        pd.DataFrame: The DataFrame with missing values filled.

    Example:
        df = fill_missing(df)
    """
    logger.info("Filling missing values...")

    try:
        # Fill numeric columns with 0
        for col in NUMERIC_COLUMNS:
            if col in df.columns:
                before = df[col].isnull().sum()
                df[col] = df[col].fillna(0)
                if before > 0:
                    logger.info(f"  Filled {before:,} missing values in '{col}' with 0")

        # Fill text columns with "Unknown"
        for col in TEXT_COLUMNS:
            if col in df.columns:
                before = df[col].isnull().sum()
                df[col] = df[col].fillna("Unknown")
                if before > 0:
                    logger.info(f"  Filled {before:,} missing values in '{col}' with 'Unknown'")

        logger.info("Missing value filling complete.")
        return df

    except Exception as e:
        error_message = f"Failed during fill_missing: {e}"
        logger.error(error_message, exc_info=True)
        raise DataCleaningError(error_message) from e


def remove_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """
    Removes exact duplicate rows from the DataFrame.

    A duplicate row is one where EVERY column has the same value as another row.
    The first occurrence is kept; subsequent duplicates are dropped.

    Args:
        df (pd.DataFrame): The DataFrame to deduplicate.

    Returns:
        pd.DataFrame: The DataFrame with duplicates removed.

    Example:
        df = remove_duplicates(df)
    """
    logger.info("Removing duplicate rows...")

    rows_before = len(df)
    df = df.drop_duplicates(keep="first").reset_index(drop=True)
    rows_after  = len(df)
    removed     = rows_before - rows_after

    if removed > 0:
        logger.info(f"Removed {removed:,} duplicate rows. Rows remaining: {rows_after:,}")
    else:
        logger.info("No duplicate rows found.")

    return df


def fix_dtypes(df: pd.DataFrame) -> pd.DataFrame:
    """
    Converts columns to their correct data types.

    - Numeric columns are converted to integer (int64).
    - The created_at date column is formatted as a clean date string (YYYY-MM-DD).
    - Any unparseable date values are replaced with "Unknown".

    Args:
        df (pd.DataFrame): The DataFrame with potentially wrong types.

    Returns:
        pd.DataFrame: The DataFrame with corrected data types.

    Example:
        df = fix_dtypes(df)
    """
    logger.info("Fixing data types...")

    try:
        # Convert numeric columns to integer.
        # errors="coerce" turns unconvertible values into NaN; we then fill
        # those with 0 so the integer conversion succeeds.
        for col in NUMERIC_COLUMNS:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype("int64")
                logger.info(f"  '{col}' converted to int64")

        # Convert the date column to a clean YYYY-MM-DD string.
        if COL_CREATED_AT in df.columns:
            df[COL_CREATED_AT] = (
                pd.to_datetime(df[COL_CREATED_AT], errors="coerce")
                .dt.strftime("%Y-%m-%d")
            )
            df[COL_CREATED_AT] = df[COL_CREATED_AT].fillna("Unknown")
            logger.info(f"  '{COL_CREATED_AT}' formatted as YYYY-MM-DD")

        logger.info("Data type fixing complete.")
        return df

    except Exception as e:
        error_message = f"Failed during fix_dtypes: {e}"
        logger.error(error_message, exc_info=True)
        raise DataCleaningError(error_message) from e


def normalise_text_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Strips leading/trailing whitespace from key categorical text columns.

    Why this matters:
        Without this step, values like " Python" and "Python" are treated as
        different groups in SQL GROUP BY queries. This silently splits language
        and licence counts, making analytics charts incorrect.

    Columns normalised:
        - primary_language: e.g. " Python " → "Python"
        - licence:          e.g. " MIT License " → "MIT License"

    Args:
        df (pd.DataFrame): The DataFrame after type correction.

    Returns:
        pd.DataFrame: The DataFrame with normalised text columns.

    Example:
        df = normalise_text_columns(df)
    """
    logger.info("Normalising text columns (strip whitespace)...")

    columns_to_normalise = [COL_PRIMARY_LANGUAGE, COL_LICENCE]

    for col in columns_to_normalise:
        if col in df.columns:
            before_unique = df[col].nunique()
            df[col] = df[col].str.strip()
            after_unique = df[col].nunique()

            if before_unique != after_unique:
                logger.info(
                    f"  '{col}': normalised from {before_unique} → {after_unique} "
                    f"unique values (whitespace removed)"
                )
            else:
                logger.info(f"  '{col}': no whitespace found, {after_unique} unique values.")

    logger.info("Text normalisation complete.")
    return df


def align_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Filters and reorders the DataFrame columns to exactly match REQUIRED_COLUMNS.

    Why this matters:
        The raw CSV may contain extra or differently-ordered columns (especially
        if a different dataset variant is used). Passing an unaligned DataFrame
        to pandas.to_sql() can cause schema mismatches or insert unexpected
        columns into the SQLite database.

        This step enforces a strict contract: the output of the cleaning
        pipeline always has exactly the columns defined in repository_schema.py,
        in that exact order.

    Args:
        df (pd.DataFrame): The cleaned DataFrame.

    Returns:
        pd.DataFrame: A DataFrame with only REQUIRED_COLUMNS, in the correct order.

    Raises:
        DataCleaningError: If any REQUIRED_COLUMNS are missing after all prior
                           cleaning steps have run.

    Example:
        df = align_columns(df)
    """
    logger.info("Aligning DataFrame columns to match database schema...")

    # Check if any required columns are missing at this point
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        error_message = (
            f"align_columns() failed: the following required columns are missing "
            f"after cleaning — {missing}. Check the raw CSV schema."
        )
        logger.error(error_message)
        raise DataCleaningError(error_message)

    # Report any extra columns that will be dropped
    extra = [col for col in df.columns if col not in REQUIRED_COLUMNS]
    if extra:
        logger.info(f"  Dropping {len(extra)} unexpected column(s): {extra}")

    # Select only required columns in the correct order
    df = df[REQUIRED_COLUMNS].copy()

    logger.info(
        f"  Column alignment complete. Final schema: {df.columns.tolist()}"
    )
    return df


def save_cleaned(df: pd.DataFrame, path: str) -> None:
    """
    Saves the cleaned DataFrame to a CSV file.

    Creates any missing parent directories automatically.

    Args:
        df (pd.DataFrame): The cleaned DataFrame to save.
        path (str): The output file path.
                    Example: "Data/Processed/cleaned_repository_data.csv"

    Raises:
        DataCleaningError: If the file cannot be saved.

    Example:
        save_cleaned(df, "Data/Processed/cleaned_repository_data.csv")
    """
    logger.info(f"Saving cleaned dataset to: {path}")

    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        df.to_csv(path, index=False)
        logger.info(f"Cleaned dataset saved successfully. Rows: {len(df):,}")

    except Exception as e:
        error_message = f"Failed to save cleaned dataset to '{path}': {e}"
        logger.error(error_message, exc_info=True)
        raise DataCleaningError(error_message) from e


def run_cleaning_pipeline(df: pd.DataFrame, save_path: str = None) -> pd.DataFrame:
    """
    Runs all cleaning steps in the correct order and returns the cleaned DataFrame.

    Steps:
        1. detect_missing()          — Report missing values (no data change)
        2. fill_missing()            — Fill NaN values with defaults
        3. remove_duplicates()       — Drop exact duplicate rows
        4. fix_dtypes()              — Correct all column data types
        5. normalise_text_columns()  — Strip whitespace from categorical columns
        6. align_columns()           — Prune and reorder to match REQUIRED_COLUMNS
        7. save_cleaned()            — Save to CSV (if save_path is provided)

    Args:
        df (pd.DataFrame): The raw, validated DataFrame.
        save_path (str, optional): If provided, saves the cleaned dataset here.

    Returns:
        pd.DataFrame: The fully cleaned, schema-aligned DataFrame.

    Example:
        df_clean = run_cleaning_pipeline(df, save_path="Data/Processed/cleaned.csv")
    """
    logger.info("=" * 60)
    logger.info("Starting cleaning pipeline...")
    logger.info("=" * 60)

    # Step 1: Report missing values (no data change)
    detect_missing(df)

    # Step 2: Fill missing values with defaults
    df = fill_missing(df)

    # Step 3: Remove exact duplicate rows
    df = remove_duplicates(df)

    # Step 4: Correct all column data types
    df = fix_dtypes(df)

    # Step 5: Normalise categorical text columns (strip whitespace)
    df = normalise_text_columns(df)

    # Step 6: Enforce schema alignment (prune + reorder columns)
    df = align_columns(df)

    # Step 7: Save the cleaned dataset to disk (if requested)
    if save_path:
        save_cleaned(df, save_path)

    logger.info("=" * 60)
    logger.info(
        f"Cleaning pipeline complete. "
        f"Final dataset: {len(df):,} rows, {len(df.columns)} columns."
    )
    logger.info("=" * 60)

    return df
