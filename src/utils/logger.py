# ==============================================================================
# OpenSource Pulse AI — Logger Factory
# File: src/utils/logger.py
# ==============================================================================
# This file provides a single function: get_logger(module_name)
#
# How it works:
#   - Call get_logger("data") to get a logger for the data module.
#   - Call get_logger("database") to get a logger for the database module.
#   - Each logger writes to its own dedicated log file at DEBUG level
#     (captures everything for traceability).
#   - All ERROR and CRITICAL messages also go to logs/errors.log.
#   - Console output uses a configurable level (default: INFO) to reduce noise.
#
# Log format:
#   [2026-07-06 05:00:00] [INFO] [data] :: Starting CSV load...
#
# Usage in other files:
#   from src.utils.logger import get_logger
#   logger = get_logger("data")
#   logger.info("Loading CSV file...")
#   logger.error("File not found!", exc_info=True)   # <-- always use exc_info=True in except blocks
# ==============================================================================

import logging    # Python's built-in logging library
import os         # For creating the logs/ directory if it doesn't exist


# The format used for every log message
LOG_FORMAT = "[%(asctime)s] [%(levelname)s] [%(name)s] :: %(message)s"

# The date/time format used inside each log message
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# The directory where all log files are stored
LOGS_DIR = "logs"

# The file where ALL errors from ALL modules are collected
ERROR_LOG_FILE = os.path.join(LOGS_DIR, "errors.log")

# Map each module name to its dedicated log file
MODULE_LOG_FILES = {
    "data":      os.path.join(LOGS_DIR, "data.log"),
    "database":  os.path.join(LOGS_DIR, "database.log"),
    "dashboard": os.path.join(LOGS_DIR, "dashboard.log"),
}

# Keep track of loggers already created so we don't add duplicate handlers
_loggers_created: dict = {}


def get_logger(module_name: str, console_level: str = "INFO") -> logging.Logger:
    """
    Returns a configured logger for the given module name.

    The logger writes to:
        1. Console — at `console_level` (default INFO, to reduce noise).
        2. logs/{module_name}.log — at DEBUG level (captures everything).
        3. logs/errors.log — ERROR and CRITICAL only (shared across all modules).

    Args:
        module_name (str): The module name. Use "data", "database", or "dashboard".
        console_level (str): The minimum level to show on the console.
                             Accepts "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL".
                             Default is "INFO".

    Returns:
        logging.Logger: A fully configured logger ready to use.

    Example:
        logger = get_logger("data")
        logger.info("CSV file loaded successfully.")

        # Always include exc_info=True inside except blocks:
        try:
            ...
        except Exception as e:
            logger.error("Something failed.", exc_info=True)
            raise DataLoadError(str(e)) from e
    """

    # If we already created a logger for this module, return it directly.
    # This prevents adding duplicate handlers if get_logger() is called twice
    # from different parts of the same module (e.g., data logger in cleaner + validator).
    if module_name in _loggers_created:
        return _loggers_created[module_name]

    # Make sure the logs/ directory exists before trying to write to it
    os.makedirs(LOGS_DIR, exist_ok=True)

    # Create the formatter — this controls how each log line looks
    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT)

    # Resolve the console level string to a logging constant
    numeric_console_level = getattr(logging, console_level.upper(), logging.INFO)

    # Create the logger object with the module name
    logger = logging.getLogger(module_name)

    # Set the logger's own level to DEBUG so all messages reach the handlers.
    # Individual handlers then apply their own level filters.
    logger.setLevel(logging.DEBUG)

    # -----------------------------------------------------------------------
    # Handler 1: Console
    # Respects console_level — defaults to INFO to keep terminal output clean.
    # -----------------------------------------------------------------------
    console_handler = logging.StreamHandler()
    console_handler.setLevel(numeric_console_level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # -----------------------------------------------------------------------
    # Handler 2: Module-specific log file (always DEBUG — full traceability)
    # -----------------------------------------------------------------------
    if module_name in MODULE_LOG_FILES:
        module_log_file = MODULE_LOG_FILES[module_name]
    else:
        # For unknown module names, create a generic log file
        module_log_file = os.path.join(LOGS_DIR, f"{module_name}.log")

    module_file_handler = logging.FileHandler(module_log_file, encoding="utf-8")
    module_file_handler.setLevel(logging.DEBUG)
    module_file_handler.setFormatter(formatter)
    logger.addHandler(module_file_handler)

    # -----------------------------------------------------------------------
    # Handler 3: Shared errors.log (ERROR and CRITICAL only)
    # -----------------------------------------------------------------------
    error_file_handler = logging.FileHandler(ERROR_LOG_FILE, encoding="utf-8")
    error_file_handler.setLevel(logging.ERROR)
    error_file_handler.setFormatter(formatter)
    logger.addHandler(error_file_handler)

    # Prevent messages from propagating to the root logger (avoids duplicates)
    logger.propagate = False

    # Cache the logger so it is not recreated on subsequent calls
    _loggers_created[module_name] = logger

    return logger
