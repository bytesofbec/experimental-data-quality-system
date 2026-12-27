"""Reusable data-quality pipeline and export helpers for the dashboard."""
import io
import json
from pathlib import Path
import numpy as np
import pandas as pd

from src.analyzer import interpret_statistics, split_records
from src.data_loader import load_measurements
from src.validator import validate_measurements, quality_summary

DEFAULT_SAMPLE_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_measurements.csv"


def validate_thresholds(min_temperature: float, max_temperature: float) -> None:
    """Validate that temperature thresholds are finite and strictly ordered."""
    if not np.isfinite(min_temperature) or not np.isfinite(max_temperature):
        raise ValueError("Temperature thresholds must be finite numbers.")
    if min_temperature >= max_temperature:
        raise ValueError("Minimum temperature must be strictly less than maximum temperature.")


def run_quality_pipeline(
    source,
    min_temperature: float = 0.0,
    max_temperature: float = 50.0,
) -> dict:
    """Load, validate, and analyze a measurement CSV without mutating the source."""
    validate_thresholds(min_temperature, max_temperature)
    raw_df = load_measurements(source)
    validated_df = validate_measurements(
        raw_df,
        min_temperature=min_temperature,
        max_temperature=max_temperature,
    )
    summary = quality_summary(validated_df)
    interpretation = interpret_statistics(validated_df)
    outlier_analysis = interpretation["outlier_analysis"]

    annotated_df = validated_df.copy(deep=True)
    annotated_df["statistical_outlier"] = outlier_analysis["outliers"]

    valid_df, review_df = split_records(annotated_df)
    outlier_df = annotated_df.loc[annotated_df["statistical_outlier"]].copy()

    return {
        "raw_df": raw_df,
        "validated_df": annotated_df,
        "valid_df": valid_df,
        "review_df": review_df,
        "outlier_df": outlier_df,
        "summary": summary,
        "stats": interpretation["stats"],
        "outlier_analysis": {k: v for k, v in outlier_analysis.items() if k != "outliers"},
        "summary_points": interpretation["summary_points"],
        "interpretation_text": interpretation["interpretation_text"],
        "min_temperature": float(min_temperature),
        "max_temperature": float(max_temperature),
    }


def run_quality_pipeline_from_bytes(
    csv_bytes: bytes,
    min_temperature: float,
    max_temperature: float,
) -> dict:
    """Run the quality pipeline from raw CSV bytes (cache-friendly)."""
    return run_quality_pipeline(
        io.BytesIO(csv_bytes),
        min_temperature=min_temperature,
        max_temperature=max_temperature,
    )


def build_download_payloads(result: dict) -> dict[str, bytes]:
    """Build downloadable CSV and JSON payloads from the current pipeline result."""
    validated_csv = result["validated_df"].to_csv(index=False).encode("utf-8")
    review_csv = result["review_df"].to_csv(index=False).encode("utf-8")
    outliers_csv = result["outlier_df"].to_csv(index=False).encode("utf-8")

    stats_payload = {
        "thresholds_celsius": {
            "min": result["min_temperature"],
            "max": result["max_temperature"],
        },
        "quality_summary": result["summary"],
        "statistics": result["stats"],
        "outlier_analysis": result["outlier_analysis"],
        "interpretation": result["interpretation_text"],
    }
    stats_json = json.dumps(stats_payload, indent=2).encode("utf-8")

    return {
        "validated_csv": validated_csv,
        "review_csv": review_csv,
        "outliers_csv": outliers_csv,
        "stats_json": stats_json,
    }
