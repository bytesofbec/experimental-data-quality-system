import numpy as np
import pandas as pd
import pytest
from src.validator import validate_measurements, quality_summary


def frame(rows):
    return pd.DataFrame(rows, columns=["record_number", "temperature", "status"])


def test_missing_temperature_flagged():
    result = validate_measurements(frame([(1, None, "MISSING")]))
    assert result.loc[0, "validation_status"] == "needs_review"
    assert result.loc[0, "is_missing_temperature"]
    assert not result.loc[0, "is_non_numeric_temperature"]
    assert "missing" in result.loc[0, "validation_messages"].lower()


def test_missing_versus_non_numeric_distinguished():
    data = frame([(1, None, "MISSING"), (2, "   ", "MISSING"), (3, "abc", "ERR"), (4, "22.5C", "ERR")])
    result = validate_measurements(data)
    assert result["is_missing_temperature"].tolist() == [True, True, False, False]
    assert result["is_non_numeric_temperature"].tolist() == [False, False, True, True]
    assert result["validation_status"].eq("needs_review").all()
    assert "non-numeric" in result.loc[2, "validation_messages"].lower()


def test_non_finite_temperatures_flagged():
    data = frame([(1, np.inf, "OK"), (2, -np.inf, "OK"), (3, "inf", "OK")])
    result = validate_measurements(data)
    assert result["is_non_finite_temperature"].tolist() == [True, True, True]
    assert not result["is_missing_temperature"].any()
    assert not result["is_non_numeric_temperature"].any()
    assert result["validation_status"].eq("needs_review").all()
    assert result["temperature_numeric"].isna().all()


def test_duplicate_record_flagged():
    data = frame([(1, 20, "OK"), (1, 20, "OK")])
    result = validate_measurements(data)
    assert result["is_duplicate"].tolist() == [False, True]
    assert result["is_exact_duplicate"].tolist() == [False, True]
    assert result["validation_status"].tolist() == ["valid", "needs_review"]


def test_duplicate_record_numbers_with_conflicting_temperatures():
    data = frame([(1, 20.0, "OK"), (1, 25.0, "OK"), (2, 22.0, "OK")])
    result = validate_measurements(data)
    assert result["is_exact_duplicate"].tolist() == [False, False, False]
    assert result["is_duplicate_record_number"].tolist() == [True, True, False]
    assert result["validation_status"].tolist() == ["needs_review", "needs_review", "valid"]
    assert "conflicting" in result.loc[0, "validation_messages"].lower()


def test_negative_temperature_flagged():
    result = validate_measurements(frame([(1, -0.01, "OK")]))
    assert result.loc[0, "is_out_of_range"]
    assert result.loc[0, "is_below_minimum"]
    assert not result.loc[0, "is_above_maximum"]
    assert "below the configured minimum" in result.loc[0, "validation_messages"].lower()


def test_above_range_temperature_flagged():
    result = validate_measurements(frame([(1, 50.01, "OK")]))
    assert result.loc[0, "is_out_of_range"]
    assert result.loc[0, "is_above_maximum"]
    assert not result.loc[0, "is_below_minimum"]
    assert "exceeds the configured maximum" in result.loc[0, "validation_messages"].lower()


def test_boundary_values_accepted():
    result = validate_measurements(frame([(1, 0.0, "OK"), (2, 50.0, "OK")]))
    assert result["validation_status"].eq("valid").all()
    assert not result["is_out_of_range"].any()


def test_all_valid_measurements():
    result = validate_measurements(frame([(1, 10, "OK"), (2, 25, "OK"), (3, 50, "OK")]))
    assert result["validation_status"].eq("valid").all()


def test_multiple_issues_on_one_record():
    data = frame([(1, 60.0, "OK"), (1, 60.0, "OK"), (2, "bad", "ERR"), (2, 15.0, "OK")])
    result = validate_measurements(data)
    assert "above_maximum" in result.loc[1, "issue_codes"]
    assert "exact_duplicate_row" in result.loc[1, "issue_codes"]
    assert "non_numeric_temperature" in result.loc[2, "issue_codes"]
    assert "duplicate_record_number" in result.loc[2, "issue_codes"]
    assert "exceeds the configured maximum" in result.loc[1, "validation_messages"].lower()
    assert "exact duplicate" in result.loc[1, "validation_messages"].lower()


def test_custom_validation_limits():
    data = frame([(1, 9.9, "OK"), (2, 10.0, "OK"), (3, 20.0, "OK"), (4, 20.1, "OK")])
    result = validate_measurements(data, min_temperature=10.0, max_temperature=20.0)
    assert result["validation_status"].tolist() == ["needs_review", "valid", "valid", "needs_review"]
    assert "10°C" in result.loc[0, "validation_messages"]
    assert "20°C" in result.loc[3, "validation_messages"]


@pytest.mark.parametrize("low,high", [(50.0, 10.0), (np.nan, 50.0), (0.0, np.inf)])
def test_invalid_validation_limits_raise(low, high):
    with pytest.raises(ValueError):
        validate_measurements(frame([(1, 20.0, "OK")]), min_temperature=low, max_temperature=high)


def test_empty_dataframe_with_valid_headers():
    empty_df = frame([])
    result = validate_measurements(empty_df)
    assert result.empty
    summary = quality_summary(result)
    assert summary["total_records"] == 0
    assert summary["valid_readings"] == 0
    assert summary["records_needing_review"] == 0


def test_original_dataframe_is_not_modified():
    original = frame([(1, -1, "OK"), (2, "abc", "ERR")])
    before = original.copy(deep=True)
    validate_measurements(original)
    pd.testing.assert_frame_equal(original, before)


def test_summary_counts():
    data = frame([
        (1, 10.0, "OK"),
        (2, None, "MISSING"),
        (3, "abc", "ERR"),
        (4, np.inf, "ERR"),
        (5, -5.0, "OK"),
        (6, 55.0, "OK"),
        (6, 55.0, "OK"),
        (7, 20.0, "OK"),
        (7, 25.0, "OK"),
    ])
    result = validate_measurements(data)
    summary = quality_summary(result)
    assert summary["total_records"] == 9
    assert summary["valid_readings"] == 1
    assert summary["records_needing_review"] == 8
    assert summary["missing_values"] == 1
    assert summary["non_numeric_values"] == 1
    assert summary["non_finite_values"] == 1
    assert summary["exact_duplicate_rows"] == 1
    assert summary["duplicate_records"] == 1
    assert summary["duplicate_record_numbers"] == 3
    assert summary["below_minimum_temperatures"] == 1
    assert summary["above_maximum_temperatures"] == 2
    assert summary["potentially_invalid_measurements"] == 3
