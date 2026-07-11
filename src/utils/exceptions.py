# ==============================================================================
# OpenSource Pulse AI — Custom Exception Classes
# File: src/utils/exceptions.py
# ==============================================================================
# This file defines all the custom exceptions used across the project.
#
# Why custom exceptions?
#   - They make error messages more informative and specific.
#   - When something goes wrong, you know exactly which module caused the issue.
#   - They are easy to catch individually: except DataLoadError vs except Exception.
#
# Exception Hierarchy:
#
#   OpenPulseError          <-- Base class for ALL project exceptions
#   ├── DataLoadError       <-- CSV reading failures
#   ├── DataValidationError <-- Missing columns, empty dataset
#   ├── DataCleaningError   <-- Cleaning step failures
#   └── DatabaseError       <-- SQLite operation failures
# ==============================================================================


class OpenPulseError(Exception):
    """
    Base exception class for all OpenSource Pulse AI errors.

    All other custom exceptions inherit from this class.
    This allows you to catch any project-specific error with:
        except OpenPulseError as e:
    """
    pass


class DataLoadError(OpenPulseError):
    """
    Raised when the CSV file cannot be loaded.

    Examples of when this is raised:
        - The file path does not exist.
        - The file is corrupted or cannot be parsed as CSV.
        - Permission issues reading the file.

    Example usage:
        raise DataLoadError("File not found: Data/Raw/repository_data.csv")
    """
    pass


class DataValidationError(OpenPulseError):
    """
    Raised when the loaded dataset fails validation checks.

    Examples of when this is raised:
        - The DataFrame is empty (zero rows).
        - Required columns are missing from the CSV.

    Example usage:
        raise DataValidationError("Required column 'stars_count' is missing.")
    """
    pass


class DataCleaningError(OpenPulseError):
    """
    Raised when a data cleaning step fails unexpectedly.

    Examples of when this is raised:
        - A type conversion fails on a column.
        - The cleaned file cannot be saved to disk.

    Example usage:
        raise DataCleaningError("Failed to convert 'commit_count' to integer.")
    """
    pass


class DatabaseError(OpenPulseError):
    """
    Raised when a database operation fails.

    Examples of when this is raised:
        - Cannot connect to the SQLite database.
        - Table creation fails.
        - A query returns an unexpected error.

    Example usage:
        raise DatabaseError("Failed to insert chunk into database.")
    """
    pass
