"""CSV loading and schema validation utilities."""
from pathlib import Path
import pandas as pd

REQUIRED_COLUMNS = {"record_number", "temperature", "status"}


class DataSchemaError(ValueError):
    """Raised when an input CSV does not have the required structure."""


def load_measurements(file_or_path) -> pd.DataFrame:
    """Load a CSV without altering the source and validate its column names."""
    if hasattr(file_or_path, "seek") and callable(file_or_path.seek):
        try:
            file_or_path.seek(0)
        except (OSError, ValueError):
            pass

    try:
        df = pd.read_csv(file_or_path)
    except FileNotFoundError:
        raise
    except pd.errors.EmptyDataError as exc:
        raise DataSchemaError("The CSV file is empty or contains no header.") from exc
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise DataSchemaError(f"Malformed CSV input: {exc}") from exc
    except Exception as exc:
        raise DataSchemaError(f"Could not read CSV: {exc}") from exc

    missing_columns = REQUIRED_COLUMNS - set(df.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise DataSchemaError(f"Missing required column(s): {missing}")

    return df.copy(deep=True)
