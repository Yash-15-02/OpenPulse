# ==============================================================================
# OpenSource Pulse AI — Data Validator
# File: src/data/validator.py
# ==============================================================================
# This file runs BEFORE cleaning. Its job is to check that the dataset we
# just loaded is safe to proceed with.
#
# Two checks are performed:
#   1. check_not_empty()       — Is there at least one row of data?
#   2. check_required_columns() — Are all expected columns present?
#
# Design philosophy:
#   - A missing column logs a WARNING (not a crash) so the pipeline can
#     continue with the columns that ARE present.
#   - An empty DataFrame DOES raise an error because there is nothing to process.
#
# Dependencies:
#   - pandas
#   - src.schemas.repository_schema (for REQUIRED_COLUMNS constant)
#   - src.utils.logger
#   - src.utils.exceptions
# ==============================================================================

import pandas as pd                                          # For type hints

from src.schemas.repository_schema import REQUIRED_COLUMNS  # Expected columns
from src.utils.logger import get_logger                      # Our custom logger
from src.utils.exceptions import DataValidationError         # Our custom exception


# Get a logger for this module — writes to logs/data.log
logger = get_logger("data")


def check_not_empty(df: pd.DataFrame) -> None:
    """
    Checks that the DataFrame has at least one row of data.

    If the DataFrame is empty, this function raises a DataValidationError
    because there is no data to process — there is no point continuing.

    Args:
        df (pd.DataFrame): The DataFrame to check.

    Raises:
        DataValidationError: If the DataFrame has zero rows.

    Example:
        check_not_empty(df)  # Raises error if df is empty
    """
    if df.empty:
        error_message = "Validation failed: The dataset is empty (zero rows)."
        logger.error(error_message)
        raise DataValidationError(error_message)

    logger.info(f"Empty check passed. Dataset has {len(df):,} rows.")


def check_required_columns(df: pd.DataFrame) -> list:
    """
    Checks that all required columns are present in the DataFrame.

    Instead of crashing when a column is missing, this function logs a
    WARNING for each missing column and returns a list of what is missing.
    This lets the pipeline continue with whatever columns ARE present.

    Args:
        df (pd.DataFrame): The DataFrame to check.

    Returns:
        list: A list of column names that are missing.
              Returns an empty list if all required columns are present.

    Example:
        missing = check_required_columns(df)
        if missing:
            print(f"Missing: {missing}")
    """
    # Get the actual columns in the DataFrame
    actual_columns = df.columns.tolist()

    # Find which required columns are NOT in the actual columns
    missing_columns = [col for col in REQUIRED_COLUMNS if col not in actual_columns]

    if missing_columns:
        # Log a warning for each missing column (not an error — we continue anyway)
        for col in missing_columns:
            logger.warning(f"Required column missing from dataset: '{col}'")
        logger.warning(f"Total missing columns: {len(missing_columns)} — {missing_columns}")
    else:
        logger.info("Column check passed. All required columns are present.")

    return missing_columns


def run_validation(df: pd.DataFrame) -> dict:
    """
    Runs all validation checks on the DataFrame and returns a summary.

    This is the main function called by run_pipeline.py. It runs both
    check_not_empty() and check_required_columns() and collects the results
    into a dictionary that can be logged or displayed.

    Args:
        df (pd.DataFrame): The DataFrame to validate.

    Returns:
        dict: A dictionary with these keys:
            - "rows" (int): Number of rows in the dataset.
            - "columns" (int): Number of columns in the dataset.
            - "missing_columns" (list): Any required columns not found.
            - "passed" (bool): True if all checks passed, False if warnings exist.

    Raises:
        DataValidationError: If the dataset is empty (from check_not_empty).

    Example:
        result = run_validation(df)
        print(result["passed"])  # True or False
    """
    logger.info("=" * 60)
    logger.info("Starting data validation...")
    logger.info("=" * 60)

    # Check 1: Must not be empty (raises error if it fails)
    check_not_empty(df)

    # Check 2: Warn about missing columns (does not raise error)
    missing_columns = check_required_columns(df)

    # Build the result summary
    result = {
        "rows": len(df),
        "columns": len(df.columns),
        "missing_columns": missing_columns,
        "passed": len(missing_columns) == 0,  # True only if no columns are missing
    }

    if result["passed"]:
        logger.info("Validation complete. All checks PASSED.")
    else:
        logger.warning("Validation complete. Some columns are MISSING (see warnings above).")

    return result
