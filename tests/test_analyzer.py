import numpy as np
import pandas as pd
import pytest

from src.validator import validate_measurements
from src.analyzer import (
    split_records,
    valid_temperature_statistics,
    analyze_statistical_outliers,
    identify_statistical_outliers,
    interpret_statistics,
)


def make_validated(rows, min_temp=0.0, max_temp=50.0):
    df = pd.DataFrame(rows, columns=["record_number", "temperature", "status"])
    return validate_measurements(df, min_temperature=min_temp, max_temperature=max_temp)


def test_split_records():
    validated = make_validated([(1, 20.0, "OK"), (2, -2.0, "OK")])
    valid, review = split_records(validated)
    assert len(valid) == 1
    assert len(review) == 1


def test_descriptive_statistics_exact_values():
    validated = make_validated([
        (1, 10.0, "OK"),
        (2, 12.0, "OK"),
        (3, 14.0, "OK"),
        (4, 16.0, "OK"),
    ])
    stats = valid_temperature_statistics(validated)
    assert stats["analysis_possible"] is True
    assert stats["has_sufficient_variation"] is True
    assert stats["count"] == 4
    assert stats["mean"] == pytest.approx(13.0)
    assert stats["median"] == pytest.approx(13.0)
    assert stats["min"] == pytest.approx(10.0)
    assert stats["max"] == pytest.approx(16.0)
    assert stats["range"] == pytest.approx(6.0)
    assert stats["variance"] == pytest.approx(20.0 / 3.0)
    assert stats["std"] == pytest.approx(np.sqrt(20.0 / 3.0))
    assert stats["q1"] == pytest.approx(11.5)
    assert stats["q2"] == pytest.approx(13.0)
    assert stats["q3"] == pytest.approx(14.5)
    assert stats["iqr"] == pytest.approx(3.0)
    assert stats["quartile_method"] == "linear"


def test_statistics_exclude_flagged_values():
    validated = make_validated([
        (1, 10.0, "OK"),
        (2, 20.0, "OK"),
        (3, 100.0, "OK"),
        (4, -5.0, "OK"),
        (5, None, "MISSING"),
        (6, "bad", "ERR"),
        (7, np.inf, "ERR"),
    ])
    stats = valid_temperature_statistics(validated)
    assert stats["count"] == 2
    assert stats["mean"] == pytest.approx(15.0)
    assert stats["median"] == pytest.approx(15.0)
    assert stats["std"] == pytest.approx(np.sqrt(50.0))


def test_outlier_detection_and_fences():
    validated = make_validated([
        (1, 20.0, "OK"),
        (2, 21.0, "OK"),
        (3, 21.5, "OK"),
        (4, 22.0, "OK"),
        (5, 22.5, "OK"),
        (6, 23.0, "OK"),
        (7, 48.0, "OK"),
    ])
    result = analyze_statistical_outliers(validated)
    assert result["status"] == "ok"
    assert result["q1"] == pytest.approx(21.25)
    assert result["q3"] == pytest.approx(22.75)
    assert result["iqr"] == pytest.approx(1.5)
    assert result["lower_fence"] == pytest.approx(19.0)
    assert result["upper_fence"] == pytest.approx(25.0)
    assert result["outlier_count"] == 1
    assert result["outliers"].tolist() == [False, False, False, False, False, False, True]
    assert validated["validation_status"].eq("valid").all()


def test_outlier_flag_is_informational():
    validated = make_validated([(i, t, "OK") for i, t in enumerate([10, 10, 10, 10, 10, 10, 10, 45], start=1)])
    flags = identify_statistical_outliers(validated)
    assert flags.dtype == bool
    assert validated["validation_status"].eq("valid").all()


def test_zero_iqr_and_identical_measurements():
    validated = make_validated([(1, 22.0, "OK"), (2, 22.0, "OK"), (3, 22.0, "OK"), (4, 22.0, "OK")])
    stats = valid_temperature_statistics(validated)
    assert stats["analysis_possible"] is True
    assert stats["has_sufficient_variation"] is False
    assert stats["variance"] == pytest.approx(0.0)
    assert stats["std"] == pytest.approx(0.0)
    assert stats["iqr"] == pytest.approx(0.0)

    outlier_info = analyze_statistical_outliers(validated)
    assert outlier_info["status"] == "zero_iqr"
    assert outlier_info["outlier_count"] == 0
    assert not outlier_info["outliers"].any()


def test_small_datasets_one_and_two_observations():
    one = make_validated([(1, 25.0, "OK")])
    stats_one = valid_temperature_statistics(one)
    assert stats_one["analysis_possible"] is True
    assert stats_one["count"] == 1
    assert stats_one["mean"] == pytest.approx(25.0)
    assert stats_one["variance"] is None
    assert stats_one["std"] is None
    out_one = analyze_statistical_outliers(one)
    assert out_one["status"] == "insufficient_observations"
    assert out_one["lower_fence"] is None

    two = make_validated([(1, 20.0, "OK"), (2, 30.0, "OK")])
    stats_two = valid_temperature_statistics(two)
    assert stats_two["count"] == 2
    assert stats_two["mean"] == pytest.approx(25.0)
    assert stats_two["variance"] == pytest.approx(50.0)
    assert stats_two["std"] == pytest.approx(np.sqrt(50.0))
    out_two = analyze_statistical_outliers(two)
    assert out_two["status"] == "insufficient_observations"


def test_empty_and_all_invalid_datasets():
    empty_validated = make_validated([])
    stats_empty = valid_temperature_statistics(empty_validated)
    assert stats_empty["analysis_possible"] is False
    assert stats_empty["count"] == 0
    assert stats_empty["mean"] is None

    all_invalid = make_validated([(1, -10.0, "OK"), (2, 60.0, "OK"), (3, None, "MISSING")])
    stats_invalid = valid_temperature_statistics(all_invalid)
    assert stats_invalid["analysis_possible"] is False
    assert stats_invalid["count"] == 0
    out_invalid = analyze_statistical_outliers(all_invalid)
    assert out_invalid["status"] == "no_valid_data"
    assert out_invalid["outlier_count"] == 0


def test_custom_limits_affect_statistics():
    validated = make_validated(
        [(1, 5.0, "OK"), (2, 15.0, "OK"), (3, 25.0, "OK")],
        min_temp=10.0,
        max_temp=30.0,
    )
    stats = valid_temperature_statistics(validated)
    assert stats["count"] == 2
    assert stats["mean"] == pytest.approx(20.0)


def test_original_dataframe_preserved_during_analysis():
    validated = make_validated([(1, 20.0, "OK"), (2, 22.0, "OK"), (3, 24.0, "OK"), (4, 26.0, "OK")])
    before = validated.copy(deep=True)
    valid_temperature_statistics(validated)
    analyze_statistical_outliers(validated)
    interpret_statistics(validated)
    pd.testing.assert_frame_equal(validated, before)


def test_interpret_statistics_outputs():
    validated = make_validated([
        (1, 20.0, "OK"),
        (2, 21.0, "OK"),
        (3, 21.5, "OK"),
        (4, 22.0, "OK"),
        (5, 22.5, "OK"),
        (6, 23.0, "OK"),
        (7, 48.0, "OK"),
    ])
    report = interpret_statistics(validated)
    assert report["stats"]["count"] == 7
    assert report["outlier_analysis"]["outlier_count"] == 1
    assert len(report["summary_points"]) >= 3
    assert "7 rule-valid observation(s)" in report["interpretation_text"]
