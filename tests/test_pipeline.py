import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.pipeline import (
    DEFAULT_SAMPLE_PATH,
    build_download_payloads,
    run_quality_pipeline,
    run_quality_pipeline_from_bytes,
    validate_thresholds,
)


def test_default_sample_dataset_pipeline():
    result = run_quality_pipeline(DEFAULT_SAMPLE_PATH, min_temperature=0.0, max_temperature=50.0)
    assert result["summary"]["total_records"] == 26
    assert result["summary"]["valid_readings"] == 22
    assert result["summary"]["records_needing_review"] == 4
    assert len(result["valid_df"]) == 22
    assert len(result["review_df"]) == 4
    assert result["stats"]["count"] == 22


def test_uploaded_csv_bytes_and_custom_thresholds():
    csv_bytes = b"record_number,temperature,status\n1,12.0,OK\n2,18.0,OK\n3,25.0,OK\n"
    result = run_quality_pipeline_from_bytes(csv_bytes, min_temperature=15.0, max_temperature=20.0)
    assert result["summary"]["valid_readings"] == 1
    assert result["summary"]["records_needing_review"] == 2
    assert len(result["valid_df"]) == 1
    assert len(result["review_df"]) == 2
    assert result["valid_df"].iloc[0]["temperature"] == 18.0


@pytest.mark.parametrize("low,high", [(50.0, 50.0), (60.0, 10.0), (np.nan, 50.0), (0.0, np.inf)])
def test_invalid_thresholds_rejected(low, high):
    with pytest.raises(ValueError):
        validate_thresholds(low, high)


def test_empty_dataset_with_headers_pipeline():
    csv_bytes = b"record_number,temperature,status\n"
    result = run_quality_pipeline_from_bytes(csv_bytes, 0.0, 50.0)
    assert result["summary"]["total_records"] == 0
    assert result["stats"]["analysis_possible"] is False
    assert result["valid_df"].empty
    assert result["review_df"].empty


def test_all_invalid_dataset_pipeline():
    csv_bytes = b"record_number,temperature,status\n1,-5.0,OK\n2,75.0,OK\n3,abc,ERR\n"
    result = run_quality_pipeline_from_bytes(csv_bytes, 0.0, 50.0)
    assert result["summary"]["total_records"] == 3
    assert result["summary"]["valid_readings"] == 0
    assert result["summary"]["records_needing_review"] == 3
    assert result["stats"]["analysis_possible"] is False


def test_download_payloads_and_original_preservation():
    csv_bytes = (
        b"record_number,temperature,status\n"
        b"1,20.0,OK\n2,21.0,OK\n3,21.5,OK\n4,22.0,OK\n5,22.5,OK\n6,23.0,OK\n7,48.0,OK\n8,70.0,OK\n"
    )
    result = run_quality_pipeline_from_bytes(csv_bytes, 0.0, 50.0)
    raw_before = result["raw_df"].copy(deep=True)
    payloads = build_download_payloads(result)

    # Original raw_df is untouched
    pd.testing.assert_frame_equal(result["raw_df"], raw_before)

    validated_out = pd.read_csv(pd.io.common.BytesIO(payloads["validated_csv"]))
    review_out = pd.read_csv(pd.io.common.BytesIO(payloads["review_csv"]))
    outliers_out = pd.read_csv(pd.io.common.BytesIO(payloads["outliers_csv"]))
    stats_out = json.loads(payloads["stats_json"].decode("utf-8"))

    assert len(validated_out) == 8
    assert len(review_out) == 1
    assert len(outliers_out) == 1
    assert outliers_out.loc[0, "temperature"] == 48.0
    assert stats_out["thresholds_celsius"] == {"min": 0.0, "max": 50.0}
    assert stats_out["quality_summary"]["valid_readings"] == 7


def test_streamlit_app_smoke_and_invalid_threshold_error():
    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=15)
    at.run()
    assert not at.exception
    assert len(at.metric) >= 4
    assert at.metric[0].value == "26"

    # Set minimum >= maximum and verify error alert is shown cleanly
    at.sidebar.number_input[0].set_value(60.0)
    at.run()
    assert not at.exception
    assert len(at.error) == 1


def test_utf8_bom_and_mixed_quality_end_to_end():
    bom_csv = "\ufeffrecord_number,temperature,status\n1,20.0,OK\n2,21.0,OK\n3,-5.0,OK\n".encode("utf-8")
    result = run_quality_pipeline_from_bytes(bom_csv, 0.0, 50.0)
    assert result["summary"]["total_records"] == 3
    assert result["summary"]["valid_readings"] == 2
    assert result["summary"]["records_needing_review"] == 1
    assert set(result["valid_df"].index).isdisjoint(set(result["review_df"].index))

