import io
import pandas as pd
import pytest
from src.data_loader import load_measurements, DataSchemaError


def test_load_valid_csv(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("record_number,temperature,status\n1,22.5,OK\n", encoding="utf-8")
    result = load_measurements(path)
    assert list(result.columns) == ["record_number", "temperature", "status"]
    assert len(result) == 1


def test_empty_csv_raises(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(DataSchemaError):
        load_measurements(path)


def test_headers_only_csv_returns_empty_dataframe(tmp_path):
    path = tmp_path / "headers_only.csv"
    path.write_text("record_number,temperature,status\n", encoding="utf-8")
    result = load_measurements(path)
    assert list(result.columns) == ["record_number", "temperature", "status"]
    assert result.empty


def test_incorrect_columns_raise(tmp_path):
    path = tmp_path / "wrong.csv"
    path.write_text("id,temp,state\n1,22,OK\n", encoding="utf-8")
    with pytest.raises(DataSchemaError, match="Missing required"):
        load_measurements(path)


def test_missing_single_required_column_raises(tmp_path):
    path = tmp_path / "missing_col.csv"
    path.write_text("record_number,temperature\n1,22.5\n", encoding="utf-8")
    with pytest.raises(DataSchemaError, match="status"):
        load_measurements(path)


def test_malformed_csv_raises(tmp_path):
    path = tmp_path / "malformed.csv"
    path.write_text('record_number,temperature,status\n1,"22.5,OK\n', encoding="utf-8")
    with pytest.raises(DataSchemaError, match="Malformed CSV"):
        load_measurements(path)


def test_file_not_found_raises(tmp_path):
    missing = tmp_path / "does_not_exist.csv"
    with pytest.raises(FileNotFoundError):
        load_measurements(missing)


def test_file_like_object_not_at_beginning_is_rewound():
    buffer = io.StringIO("record_number,temperature,status\n1,21.0,OK\n")
    buffer.read()  # Move pointer to EOF
    result = load_measurements(buffer)
    assert len(result) == 1
    assert result.loc[0, "temperature"] == 21.0


def test_extra_columns_are_preserved(tmp_path):
    path = tmp_path / "extra.csv"
    path.write_text("record_number,temperature,status,sensor_id\n1,22.5,OK,S1\n", encoding="utf-8")
    result = load_measurements(path)
    assert "sensor_id" in result.columns
    assert result.loc[0, "sensor_id"] == "S1"
