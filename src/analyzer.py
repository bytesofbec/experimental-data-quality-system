"""Analytical helpers for rule-valid experimental temperature measurements."""
import numpy as np
import pandas as pd

QUARTILE_METHOD = "linear"
MIN_OBSERVATIONS_FOR_OUTLIERS = 4


def split_records(validated: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split validated records into rule-valid and needs-review copies."""
    valid = validated.loc[validated["validation_status"] == "valid"].copy()
    review = validated.loc[validated["validation_status"] == "needs_review"].copy()
    return valid, review


def _valid_numeric_series(validated: pd.DataFrame) -> pd.Series:
    """Extract finite numeric temperatures from rule-valid rows only."""
    if validated.empty:
        return pd.Series(dtype=float)
    valid_mask = validated["validation_status"].eq("valid")
    values = pd.to_numeric(validated.loc[valid_mask, "temperature_numeric"], errors="coerce")
    return values[np.isfinite(values)]


def valid_temperature_statistics(validated: pd.DataFrame) -> dict:
    """Calculate descriptive statistics using rule-valid readings only.

    Uses sample variance and sample standard deviation (ddof=1) when at least
    two valid observations are present, and linear interpolation for quartiles.
    """
    values = _valid_numeric_series(validated)
    count = int(values.count())

    if count == 0:
        return {
            "analysis_possible": False,
            "has_sufficient_variation": False,
            "count": 0,
            "mean": None,
            "median": None,
            "min": None,
            "max": None,
            "range": None,
            "variance": None,
            "std": None,
            "q1": None,
            "q2": None,
            "q3": None,
            "iqr": None,
            "quartile_method": QUARTILE_METHOD,
        }

    arr = values.to_numpy(dtype=float)
    q1, q2, q3 = (float(x) for x in np.percentile(arr, [25, 50, 75], method=QUARTILE_METHOD))
    iqr = float(q3 - q1)
    min_val = float(np.min(arr))
    max_val = float(np.max(arr))
    variance = float(np.var(arr, ddof=1)) if count >= 2 else None
    std = float(np.std(arr, ddof=1)) if count >= 2 else None
    has_variation = bool(count >= 2 and std is not None and std > 0.0)

    return {
        "analysis_possible": True,
        "has_sufficient_variation": has_variation,
        "count": count,
        "mean": float(np.mean(arr)),
        "median": q2,
        "min": min_val,
        "max": max_val,
        "range": float(max_val - min_val),
        "variance": variance,
        "std": std,
        "q1": q1,
        "q2": q2,
        "q3": q3,
        "iqr": iqr,
        "quartile_method": QUARTILE_METHOD,
    }


def analyze_statistical_outliers(
    validated: pd.DataFrame,
    method: str = "iqr",
    min_observations: int = MIN_OBSERVATIONS_FOR_OUTLIERS,
) -> dict:
    """Detect statistical outliers among rule-valid readings using Tukey IQR fences.

    Outlier flags are informational only and never modify validation_status.
    Quartiles use linear interpolation. When fewer than `min_observations` valid
    readings exist or when IQR == 0 (insufficient variation), no outliers are flagged.
    """
    if method != "iqr":
        raise ValueError("Only method='iqr' is currently supported.")

    outliers = pd.Series(False, index=validated.index, dtype=bool)
    values = _valid_numeric_series(validated)
    count = int(values.count())

    if count == 0:
        return {
            "outliers": outliers,
            "outlier_count": 0,
            "lower_fence": None,
            "upper_fence": None,
            "q1": None,
            "q3": None,
            "iqr": None,
            "quartile_method": QUARTILE_METHOD,
            "status": "no_valid_data",
            "message": "No rule-valid observations are available for outlier detection.",
        }

    arr = values.to_numpy(dtype=float)
    q1, q3 = (float(x) for x in np.percentile(arr, [25, 75], method=QUARTILE_METHOD))
    iqr = float(q3 - q1)

    if count < min_observations:
        return {
            "outliers": outliers,
            "outlier_count": 0,
            "lower_fence": None,
            "upper_fence": None,
            "q1": q1,
            "q3": q3,
            "iqr": iqr,
            "quartile_method": QUARTILE_METHOD,
            "status": "insufficient_observations",
            "message": (
                f"At least {min_observations} rule-valid observations are required for "
                f"IQR outlier detection (found {count})."
            ),
        }

    lower_fence = float(q1 - 1.5 * iqr)
    upper_fence = float(q3 + 1.5 * iqr)

    if iqr == 0.0:
        return {
            "outliers": outliers,
            "outlier_count": 0,
            "lower_fence": lower_fence,
            "upper_fence": upper_fence,
            "q1": q1,
            "q3": q3,
            "iqr": iqr,
            "quartile_method": QUARTILE_METHOD,
            "status": "zero_iqr",
            "message": (
                "IQR is 0.0°C (insufficient variation); IQR outlier detection is not "
                "applied to avoid misleading flags."
            ),
        }

    eligible = validated["validation_status"].eq("valid") & validated["temperature_numeric"].notna()
    valid_temps = validated.loc[eligible, "temperature_numeric"]
    outliers.loc[eligible] = valid_temps.lt(lower_fence) | valid_temps.gt(upper_fence)
    outlier_count = int(outliers.sum())

    return {
        "outliers": outliers,
        "outlier_count": outlier_count,
        "lower_fence": lower_fence,
        "upper_fence": upper_fence,
        "q1": q1,
        "q3": q3,
        "iqr": iqr,
        "quartile_method": QUARTILE_METHOD,
        "status": "ok",
        "message": (
            f"Detected {outlier_count} potential statistical outlier(s) outside "
            f"[{lower_fence:.2f}°C, {upper_fence:.2f}°C]."
        ),
    }


def identify_statistical_outliers(validated: pd.DataFrame, method: str = "iqr") -> pd.Series:
    """Return a boolean Series flagging statistical outliers among rule-valid readings."""
    return analyze_statistical_outliers(validated, method=method)["outliers"]


def interpret_statistics(validated: pd.DataFrame) -> dict:
    """Produce a concise, non-speculative analytical interpretation of valid readings."""
    stats = valid_temperature_statistics(validated)
    outlier_info = analyze_statistical_outliers(validated)
    points = []

    if not stats["analysis_possible"]:
        points.append("No rule-valid temperature readings are available for statistical analysis.")
        return {
            "stats": stats,
            "outlier_analysis": outlier_info,
            "summary_points": points,
            "interpretation_text": " ".join(points),
        }

    count = stats["count"]
    points.append(
        f"Analysis is based on {count} rule-valid observation(s) "
        f"(mean = {stats['mean']:.2f}°C, median = {stats['median']:.2f}°C)."
    )

    if count == 1:
        points.append(
            "Only one valid observation is present; sample variance and standard deviation "
            "are undefined."
        )
    elif not stats["has_sufficient_variation"]:
        points.append(
            f"All {count} valid observations are identical ({stats['min']:.2f}°C), "
            "so sample variance, standard deviation, and IQR are 0.00."
        )
    else:
        points.append(
            f"Measurement spread: sample standard deviation = {stats['std']:.2f}°C, "
            f"range = {stats['range']:.2f}°C ({stats['min']:.2f}°C to {stats['max']:.2f}°C), "
            f"and IQR = {stats['iqr']:.2f}°C (Q1 = {stats['q1']:.2f}°C, Q3 = {stats['q3']:.2f}°C)."
        )

    points.append(outlier_info["message"])

    return {
        "stats": stats,
        "outlier_analysis": outlier_info,
        "summary_points": points,
        "interpretation_text": " ".join(points),
    }
