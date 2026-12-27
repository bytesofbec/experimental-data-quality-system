import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest

from src.validator import validate_measurements
from src.visualizer import (
    measurement_trend,
    valid_vs_flagged,
    issue_summary,
    temperature_histogram,
    temperature_boxplot,
)


def make_validated(rows, min_temp=0.0, max_temp=50.0):
    df = pd.DataFrame(rows, columns=["record_number", "temperature", "status"])
    return validate_measurements(df, min_temperature=min_temp, max_temperature=max_temp)


def test_all_charts_return_figures_with_titles_and_labels():
    validated = make_validated([
        (1, 20.0, "OK"),
        (2, 21.0, "OK"),
        (3, 22.0, "OK"),
        (4, 23.0, "OK"),
        (5, -5.0, "OK"),
    ])
    figs = [
        measurement_trend(validated, min_temperature=0.0, max_temperature=50.0),
        valid_vs_flagged(validated),
        issue_summary(validated),
        temperature_histogram(validated, min_temperature=0.0, max_temperature=50.0),
        temperature_boxplot(validated),
    ]
    for fig in figs:
        assert isinstance(fig, go.Figure)
        assert fig.layout.title.text
        assert fig.layout.yaxis.title.text


def test_empty_and_all_invalid_datasets_produce_empty_state():
    empty_df = make_validated([])
    all_invalid = make_validated([(1, None, "MISSING"), (2, "bad", "ERR"), (3, np.inf, "ERR")])

    for df in (empty_df, all_invalid):
        hist = temperature_histogram(df)
        box = temperature_boxplot(df)
        assert len(hist.data) == 0
        assert len(box.data) == 0
        assert len(hist.layout.annotations) == 1
        assert len(box.layout.annotations) == 1

    assert len(measurement_trend(empty_df).data) == 0
    assert len(valid_vs_flagged(empty_df).data) == 0
    assert len(issue_summary(empty_df).data) == 0


def test_measurement_trend_distinguishes_valid_outlier_and_review():
    validated = make_validated([
        (1, 20.0, "OK"),
        (2, 21.0, "OK"),
        (3, 21.5, "OK"),
        (4, 22.0, "OK"),
        (5, 22.5, "OK"),
        (6, 23.0, "OK"),
        (7, 48.0, "OK"),   # valid statistical outlier
        (8, 60.0, "OK"),   # rule-invalid
    ])
    fig = measurement_trend(validated, min_temperature=0.0, max_temperature=50.0)
    trace_names = [trace.name for trace in fig.data]
    assert "Valid" in trace_names
    assert "Statistical outlier (valid)" in trace_names
    assert "Needs review" in trace_names
    assert validated.loc[6, "validation_status"] == "valid"


def test_measurement_trend_missing_record_numbers_fallback():
    validated = make_validated([(None, 22.0, "OK"), (None, 23.0, "OK")])
    fig = measurement_trend(validated)
    assert fig.layout.xaxis.title.text == "Sequential record index"
    assert list(fig.data[0].x) == [1, 2]


def test_histogram_excludes_invalid_and_uses_exact_mean_median_and_thresholds():
    validated = make_validated(
        [(1, 10.0, "OK"), (2, 20.0, "OK"), (3, 20.0, "OK"), (4, 100.0, "OK"), (5, -10.0, "OK")],
        min_temp=5.0,
        max_temp=35.0,
    )
    fig = temperature_histogram(validated, min_temperature=5.0, max_temperature=35.0)
    # Only valid values [10.0, 20.0, 20.0] should be in the histogram
    assert list(fig.data[0].x) == [10.0, 20.0, 20.0]
    # Vertical lines: mean (16.666...), median (20.0), min (5.0), max (35.0)
    x_lines = sorted(shape.x0 for shape in fig.layout.shapes)
    assert x_lines == pytest.approx([5.0, 50.0 / 3.0, 20.0, 35.0])


def test_threshold_lines_on_trend_use_configured_limits():
    validated = make_validated([(1, 15.0, "OK"), (2, 25.0, "OK")], min_temp=12.5, max_temp=37.5)
    fig = measurement_trend(validated, min_temperature=12.5, max_temperature=37.5)
    y_lines = sorted(shape.y0 for shape in fig.layout.shapes)
    assert y_lines == pytest.approx([12.5, 37.5])


def test_boxplot_handles_zero_iqr_and_outliers():
    zero_var = make_validated([(i, 22.0, "OK") for i in range(1, 6)])
    fig_zero = temperature_boxplot(zero_var)
    assert len(fig_zero.data) == 1
    assert "IQR is 0.0" in fig_zero.layout.title.text

    with_outlier = make_validated([
        (1, 20.0, "OK"), (2, 21.0, "OK"), (3, 21.5, "OK"),
        (4, 22.0, "OK"), (5, 22.5, "OK"), (6, 23.0, "OK"),
        (7, 48.0, "OK"), (8, 90.0, "OK"),
    ])
    fig_out = temperature_boxplot(with_outlier)
    # Box trace should exclude 90.0 (needs_review) and include 7 valid points
    assert len(fig_out.data[0].y) == 7
    assert 90.0 not in list(fig_out.data[0].y)
    # Outlier scatter trace should highlight 48.0
    assert len(fig_out.data) == 2
    assert list(fig_out.data[1].y) == [48.0]


def test_valid_vs_flagged_counts_and_percentages():
    validated = make_validated([(1, 20.0, "OK"), (2, 22.0, "OK"), (3, 24.0, "OK"), (4, -5.0, "OK")])
    fig = valid_vs_flagged(validated)
    assert list(fig.data[0].y) == [3, 1]
    assert "75.0%" in fig.data[0].text[0]
    assert "25.0%" in fig.data[0].text[1]


def test_issue_summary_multiple_issues_per_record():
    validated = make_validated([(1, 60.0, "OK"), (1, 60.0, "OK")])
    fig = issue_summary(validated)
    counts = dict(zip(fig.data[0].x, fig.data[0].y))
    assert counts["Above maximum"] == 2
    assert counts["Exact duplicate row"] == 1
    assert counts["Duplicate record number"] == 1


def test_original_dataframe_unchanged_by_visualizers():
    validated = make_validated([(1, 20.0, "OK"), (2, 25.0, "OK"), (3, -2.0, "OK")])
    before = validated.copy(deep=True)
    measurement_trend(validated, min_temperature=0.0, max_temperature=50.0)
    valid_vs_flagged(validated)
    issue_summary(validated)
    temperature_histogram(validated, min_temperature=0.0, max_temperature=50.0)
    temperature_boxplot(validated)
    pd.testing.assert_frame_equal(validated, before)
