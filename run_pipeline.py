# ==============================================================================
# OpenSource Pulse AI — Pipeline Orchestrator
# File: run_pipeline.py
# ==============================================================================
# This script runs the complete Phase 0 data pipeline from start to finish.
#
# What it does (in order):
#   Step 1  → Load config.yaml (all paths and settings)
#   Step 2  → Load the raw CSV file (~2.9M rows)
#   Step 3  → Validate the dataset (check columns, check not empty)
#   Step 4  → Clean the dataset (fill missing, remove duplicates, fix types,
#              normalise text, align columns)
#   Step 5  → Connect to the SQLite database
#   Step 6  → Check if the database already has data
#              If yes and rebuild_if_exists=false → warn and exit (safe)
#              If yes and rebuild_if_exists=true  → drop and rebuild (explicit)
#   Step 7  → Create the repositories table
#   Step 8  → Insert all cleaned rows in chunks
#   Step 9  → Create indexes on filter/sort columns
#   Step 10 → Verify final row count matches cleaned DataFrame
#   Step 11 → Print execution summary
#
# How to run:
#   python run_pipeline.py
#
# To rebuild an existing database, set in config/config.yaml:
#   database:
#     rebuild_if_exists: true
#
# Output files created:
#   - Data/Processed/cleaned_repository_data.csv
#   - Data/Processed/openpulse.db
#   - logs/data.log
#   - logs/database.log
#   - logs/errors.log (if any errors occur)
# ==============================================================================

import os        # For file path checks and directory creation
import sys       # For sys.exit() on safe abort
import time      # For timing each step
import yaml      # For reading config.yaml

# --- Import our custom modules ---
from src.data.loader import load_full
from src.data.validator import run_validation
from src.data.cleaner import run_cleaning_pipeline
from src.database.database import (
    create_connection,
    create_table,
    drop_table,
    create_indexes,
    get_index_list,
    insert_data_chunked,
    get_repository_count,
    table_has_data,
)
from src.utils.logger import get_logger
from src.utils.exceptions import OpenPulseError


# We use the "data" logger so pipeline output goes to logs/data.log
logger = get_logger("data")


def load_config(config_path: str = "config/config.yaml") -> dict:
    """
    Reads the config.yaml file and returns its contents as a Python dictionary.

    Args:
        config_path (str): Path to the YAML config file.

    Returns:
        dict: All configuration values from config.yaml.

    Raises:
        FileNotFoundError: If the config file does not exist.

    Example:
        config = load_config()
        raw_data_path = config["paths"]["raw_data"]
    """
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_path, "r") as f:
        config = yaml.safe_load(f)

    return config


def run_pipeline() -> None:
    """
    Runs the complete Phase 0 data pipeline.

    Safely handles:
    - Configuration loading
    - Data loading, validation, and cleaning
    - Database creation with duplication guard
    - Chunked insertion
    - Index creation
    - Post-insertion row-count verification
    - Graceful connection cleanup on both success and failure
    """

    print()
    print("=" * 65)
    print("   OpenSource Pulse AI — Phase 0 Data Pipeline")
    print("=" * 65)
    print()

    pipeline_start = time.time()
    conn           = None   # Initialise here so finally block can always close it

    try:

        # ------------------------------------------------------------------
        # Step 1: Load Configuration
        # ------------------------------------------------------------------
        logger.info("Step 1/10 — Loading configuration...")

        config = load_config("config/config.yaml")

        raw_data_path     = config["paths"]["raw_data"]
        processed_path    = config["paths"]["processed_data"]
        database_path     = config["paths"]["database"]
        chunk_size        = config["data"]["chunk_size"]
        rebuild_if_exists = config["database"].get("rebuild_if_exists", False)

        logger.info(f"  Raw data path      : {raw_data_path}")
        logger.info(f"  Processed path     : {processed_path}")
        logger.info(f"  Database path      : {database_path}")
        logger.info(f"  Chunk size         : {chunk_size:,}")
        logger.info(f"  Rebuild if exists  : {rebuild_if_exists}")

        # ------------------------------------------------------------------
        # Step 2: Load Raw CSV
        # ------------------------------------------------------------------
        logger.info("Step 2/10 — Loading raw CSV file (this may take a moment)...")
        step_start = time.time()

        df = load_full(raw_data_path)

        logger.info(f"  Loaded {len(df):,} rows in {time.time() - step_start:.1f}s.")

        # ------------------------------------------------------------------
        # Step 3: Validate Dataset
        # ------------------------------------------------------------------
        logger.info("Step 3/10 — Validating dataset...")
        step_start = time.time()

        validation_result = run_validation(df)

        logger.info(f"  Rows         : {validation_result['rows']:,}")
        logger.info(f"  Columns      : {validation_result['columns']}")
        logger.info(f"  Missing cols : {validation_result['missing_columns']}")
        logger.info(f"  Passed       : {validation_result['passed']}")
        logger.info(f"  Validation completed in {time.time() - step_start:.1f}s.")

        # ------------------------------------------------------------------
        # Step 4: Clean Dataset
        # ------------------------------------------------------------------
        logger.info("Step 4/10 — Running cleaning pipeline...")
        step_start = time.time()

        df_clean = run_cleaning_pipeline(df, save_path=processed_path)

        logger.info(f"  Cleaning completed in {time.time() - step_start:.1f}s.")
        logger.info(f"  Clean dataset: {len(df_clean):,} rows, {len(df_clean.columns)} columns.")

        # Free the raw DataFrame — we no longer need it
        del df

        # ------------------------------------------------------------------
        # Step 5: Connect to Database
        # ------------------------------------------------------------------
        logger.info("Step 5/10 — Connecting to database...")

        os.makedirs(os.path.dirname(database_path), exist_ok=True)
        conn = create_connection(database_path)

        # ------------------------------------------------------------------
        # Step 6: Duplication Guard
        # ------------------------------------------------------------------
        logger.info("Step 6/10 — Checking for existing data...")

        if table_has_data(conn):
            if not rebuild_if_exists:
                logger.warning("=" * 60)
                logger.warning("DATABASE ALREADY CONTAINS DATA.")
                logger.warning("To rebuild, set 'database.rebuild_if_exists: true'")
                logger.warning("in config/config.yaml and re-run the pipeline.")
                logger.warning("Exiting safely — no data was modified.")
                logger.warning("=" * 60)
                print()
                print("⚠️  Database already populated. Pipeline exited safely.")
                print("   Set 'database.rebuild_if_exists: true' in config.yaml")
                print("   to drop and rebuild the database.")
                print()
                sys.exit(0)
            else:
                logger.warning(
                    "rebuild_if_exists=true — dropping existing table and rebuilding."
                )
                drop_table(conn)

        # ------------------------------------------------------------------
        # Step 7: Create Table
        # ------------------------------------------------------------------
        logger.info("Step 7/10 — Creating repositories table...")

        create_table(conn)

        # ------------------------------------------------------------------
        # Step 8: Insert Data in Chunks
        # ------------------------------------------------------------------
        logger.info(
            f"Step 8/10 — Inserting {len(df_clean):,} rows "
            f"(chunk size: {chunk_size:,})..."
        )
        step_start = time.time()

        insert_data_chunked(conn, df_clean, chunk_size=chunk_size)

        logger.info(f"  Insertion completed in {time.time() - step_start:.1f}s.")

        # ------------------------------------------------------------------
        # Step 9: Create Indexes
        # ------------------------------------------------------------------
        logger.info("Step 9/10 — Creating database indexes...")

        create_indexes(conn)
        active_indexes = get_index_list(conn)
        logger.info(f"  Active indexes: {active_indexes}")

        # ------------------------------------------------------------------
        # Step 10: Post-Insertion Verification
        # ------------------------------------------------------------------
        logger.info("Step 10/10 — Verifying database row count...")

        final_count  = get_repository_count(conn)
        expected     = len(df_clean)
        count_match  = final_count == expected

        if count_match:
            logger.info(
                f"  ✅ Verification PASSED: "
                f"DB rows ({final_count:,}) == cleaned DataFrame ({expected:,})"
            )
        else:
            logger.error(
                f"  ❌ Verification FAILED: "
                f"DB rows ({final_count:,}) != cleaned DataFrame ({expected:,}). "
                f"Difference: {abs(final_count - expected):,} rows."
            )

        # ------------------------------------------------------------------
        # Pipeline Complete
        # ------------------------------------------------------------------
        total_time = time.time() - pipeline_start

        print()
        print("=" * 65)
        print("   Pipeline Complete!")
        print(f"   Total rows in database : {final_count:,}")
        print(f"   Row count verified     : {'✅ PASS' if count_match else '❌ FAIL'}")
        print(f"   Active indexes         : {len(active_indexes)}")
        print(f"   Total time             : {total_time:.1f} seconds")
        print(f"   Database saved to      : {database_path}")
        print(f"   Cleaned CSV saved to   : {processed_path}")
        print("=" * 65)
        print()

        logger.info("=" * 60)
        logger.info("Pipeline finished successfully.")
        logger.info(f"Final rows: {final_count:,} | Time: {total_time:.1f}s")
        logger.info("=" * 60)

    except OpenPulseError as e:
        # One of our custom exceptions — log with full traceback and exit
        logger.error(f"Pipeline failed with a project error: {e}", exc_info=True)
        print()
        print(f"❌ Pipeline failed: {e}")
        print("   See logs/errors.log for the full traceback.")
        print()
        sys.exit(1)

    except Exception as e:
        # Unexpected error — log with full traceback and exit
        logger.error(f"Pipeline failed with an unexpected error: {e}", exc_info=True)
        print()
        print(f"❌ Unexpected error: {e}")
        print("   See logs/errors.log for the full traceback.")
        print()
        sys.exit(1)

    finally:
        # Always close the database connection, whether we succeeded or failed
        if conn is not None:
            conn.close()
            logger.info("Database connection closed.")


# ==============================================================================
# Entry Point
# ==============================================================================
if __name__ == "__main__":
    run_pipeline()
