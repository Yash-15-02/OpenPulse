# ==============================================================================
# OpenSource Pulse AI — Repository Schema Constants
# File: src/schemas/repository_schema.py
# ==============================================================================
# This file defines the column names of the repository dataset as constants.
#
# Why do this?
#   - If a column name ever changes, you update it in ONE place (here).
#   - You never scatter raw strings like "stars_count" throughout the codebase.
#   - Editors can auto-complete the constants, reducing typos.
#   - Other modules import from here: from src.schemas.repository_schema import COL_STARS
#
# Usage example:
#   from src.schemas.repository_schema import COL_STARS, REQUIRED_COLUMNS
#   df[COL_STARS].describe()
# ==============================================================================


# ==============================================================================
# Individual Column Name Constants
# ==============================================================================

# The name/title of the repository (e.g. "freeCodeCamp", "tensorflow")
COL_NAME = "name"

# Total number of GitHub stars
COL_STARS = "stars_count"

# Total number of forks
COL_FORKS = "forks_count"

# Number of watchers (users watching the repository for updates)
COL_WATCHERS = "watchers"

# Total number of pull requests (open + closed)
COL_PULL_REQUESTS = "pull_requests"

# The main/primary programming language of the repository (e.g. "Python")
COL_PRIMARY_LANGUAGE = "primary_language"

# All languages used in the repository, stored as a string list
# Example value: "['Python', 'JavaScript', 'CSS']"
COL_LANGUAGES_USED = "languages_used"

# Total number of commits made to the repository
COL_COMMIT_COUNT = "commit_count"

# The date and time the repository was created on GitHub
# Example value: "2014-12-24T17:49:19Z"
COL_CREATED_AT = "created_at"

# The open-source license used by the repository (e.g. "MIT License")
COL_LICENCE = "licence"


# ==============================================================================
# The complete list of columns that MUST exist in the dataset
# ==============================================================================
# This list is used by validator.py to check the dataset before cleaning.
# If any of these columns are missing, a warning is logged.
REQUIRED_COLUMNS = [
    COL_NAME,
    COL_STARS,
    COL_FORKS,
    COL_WATCHERS,
    COL_PULL_REQUESTS,
    COL_PRIMARY_LANGUAGE,
    COL_LANGUAGES_USED,
    COL_COMMIT_COUNT,
    COL_CREATED_AT,
    COL_LICENCE,
]


# ==============================================================================
# Columns that should contain numeric (integer) values
# ==============================================================================
# Used by cleaner.py when fixing data types.
NUMERIC_COLUMNS = [
    COL_STARS,
    COL_FORKS,
    COL_WATCHERS,
    COL_PULL_REQUESTS,
    COL_COMMIT_COUNT,
]


# ==============================================================================
# Columns that should contain text (string) values
# ==============================================================================
# Used by cleaner.py when filling missing text values with "Unknown".
TEXT_COLUMNS = [
    COL_NAME,
    COL_PRIMARY_LANGUAGE,
    COL_LANGUAGES_USED,
    COL_LICENCE,
]
