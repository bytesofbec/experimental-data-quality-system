"""Rule-based validation for experimental temperature measurements."""
import numpy as np
import pandas as pd

DEFAULT_MIN_TEMPERATURE = 0.0
DEFAULT_MAX_TEMPERATURE = 50.0
REQUIRED_COLUMNS = {"record_number", "temperature", "status"}


def _conflicting_record_number_mask(df: pd.DataFrame) -> pd.Series:
    """Return a boolean mask for rows sharing a record_number with differing values."""
    if df.empty:
        return pd.Series(False, index=df.index, dtype=bool)

    has_id = df["record_number"].notna() & ~df["record_number"].astype(str).str.strip().eq("")
    normalized_temp = df["temperature"].astype(object).where(df["temperature"].notna(), "__NA__").astype(str)
    normalized_status = df["status"].astype(object).where(df["status"].notna(), "__NA__").astype(str)

    signature = normalized_temp + "||" + normalized_status
    distinct_per_id = signature.groupby(df["record_number"]).transform("nunique")
    return has_id & (distinct_per_id > 1)


def validate_measurements(
    df: pd.DataFrame,
    min_temperature: float = DEFAULT_MIN_TEMPERATURE,
    max_temperature: float = DEFAULT_MAX_TEMPERATURE,
) -> pd.DataFrame:
    """Return an annotated copy; never mutate or delete rows from the input.

    Validation rules:
    - Temperature must be present, numeric, finite, and within [min_temperature, max_temperature].
    - Exact duplicate rows are flagged starting from the second occurrence (keep='first').
    - Duplicate record_number identifiers with conflicting measurements flag all conflicting rows.
    """
    if not np.isfinite(min_temperature) or not np.isfinite(max_temperature):
        raise ValueError("min_temperature and max_temperature must be finite numbers.")
    if min_temperature > max_temperature:
        raise ValueError("min_temperature cannot exceed max_temperature.")

    missing_columns = REQUIRED_COLUMNS - set(df.columns)
    if missing_columns:
        raise ValueError(f"Missing required column(s): {', '.join(sorted(missing_columns))}")

    result = df.copy(deep=True)
    raw_temp = result["temperature"]

    is_missing = raw_temp.isna() | raw_temp.astype(str).str.strip().eq("")
    parsed_numeric = pd.to_numeric(raw_temp, errors="coerce")
    is_non_numeric = (~is_missing) & parsed_numeric.isna()
    is_non_finite = (~is_missing) & parsed_numeric.notna() & (~np.isfinite(parsed_numeric))

    finite_numeric = parsed_numeric.where(np.isfinite(parsed_numeric), np.nan)
    is_valid_number = (~is_missing) & (~is_non_numeric) & (~is_non_finite)

    is_below_min = is_valid_number & (finite_numeric < min_temperature)
    is_above_max = is_valid_number & (finite_numeric > max_temperature)
    is_out_of_range = is_below_min | is_above_max

    is_exact_duplicate = result.duplicated(keep="first")
    is_conflicting_id = _conflicting_record_number_mask(result)
    is_duplicate_record_number = is_exact_duplicate | is_conflicting_id

    issue_codes_list = []
    messages_list = []
    for idx in result.index:
        codes = []
        msgs = []
        if bool(is_missing.loc[idx]):
            codes.append("missing_temperature")
            msgs.append("Temperature value is missing.")
        if bool(is_non_numeric.loc[idx]):
            codes.append("non_numeric_temperature")
            msgs.append("Temperature value is non-numeric and cannot be parsed.")
        if bool(is_non_finite.loc[idx]):
            codes.append("non_finite_temperature")
            msgs.append("Temperature value is non-finite (infinity).")
        if bool(is_below_min.loc[idx]):
            codes.append("below_minimum")
            msgs.append(f"Temperature is below the configured minimum of {min_temperature:g}°C.")
        if bool(is_above_max.loc[idx]):
            codes.append("above_maximum")
            msgs.append(f"Temperature exceeds the configured maximum of {max_temperature:g}°C.")
        if bool(is_exact_duplicate.loc[idx]):
            codes.append("exact_duplicate_row")
            msgs.append("Exact duplicate of an earlier record.")
        if bool(is_conflicting_id.loc[idx]):
            codes.append("duplicate_record_number")
            msgs.append("Record number appears multiple times with conflicting measurements.")
        elif bool(is_exact_duplicate.loc[idx]):
            codes.append("duplicate_record_number")

        issue_codes_list.append(";".join(codes))
        messages_list.append(" ".join(msgs))

    result["temperature_numeric"] = finite_numeric
    result["is_missing_temperature"] = is_missing
    result["is_non_numeric_temperature"] = is_non_numeric
    result["is_non_finite_temperature"] = is_non_finite
    result["is_below_minimum"] = is_below_min
    result["is_above_maximum"] = is_above_max
    result["is_out_of_range"] = is_out_of_range
    result["is_exact_duplicate"] = is_exact_duplicate
    result["is_duplicate"] = is_exact_duplicate
    result["is_duplicate_record_number"] = is_duplicate_record_number
    result["issue_codes"] = issue_codes_list
    result["validation_messages"] = messages_list
    result["review_reasons"] = messages_list
    result["validation_status"] = np.where(
        result["issue_codes"].eq(""), "valid", "needs_review"
    )
    return result


def quality_summary(validated: pd.DataFrame) -> dict:
    """Produce counts; issue counts may overlap because one row can have >1 issue."""
    return {
        "total_records": int(len(validated)),
        "valid_readings": int(validated["validation_status"].eq("valid").sum()),
        "records_needing_review": int(validated["validation_status"].eq("needs_review").sum()),
        "missing_values": int(validated["is_missing_temperature"].sum()),
        "non_numeric_values": int(validated["is_non_numeric_temperature"].sum()),
        "non_finite_values": int(validated["is_non_finite_temperature"].sum()),
        "duplicate_records": int(validated["is_exact_duplicate"].sum()),
        "exact_duplicate_rows": int(validated["is_exact_duplicate"].sum()),
        "duplicate_record_numbers": int(validated["is_duplicate_record_number"].sum()),
        "below_minimum_temperatures": int(validated["is_below_minimum"].sum()),
        "above_maximum_temperatures": int(validated["is_above_maximum"].sum()),
        "potentially_invalid_measurements": int(validated["is_out_of_range"].sum()),
    }
