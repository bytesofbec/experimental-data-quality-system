"""Plotly charts for measurement trends, distributions, and data-quality summaries."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from src.analyzer import analyze_statistical_outliers, valid_temperature_statistics

COLOR_VALID = "#16865B"
COLOR_REVIEW = "#D97706"
COLOR_OUTLIER = "#6366F1"
COLOR_MEAN = "#1D4ED8"
COLOR_MEDIAN = "#0F766E"
COLOR_THRESHOLD = "#DC2626"
COLOR_ISSUE = "#4866A8"

ISSUE_LABELS = {
    "missing_temperature": "Missing temperature",
    "non_numeric_temperature": "Non-numeric temperature",
    "non_finite_temperature": "Non-finite temperature",
    "below_minimum": "Below minimum",
    "above_maximum": "Above maximum",
    "exact_duplicate_row": "Exact duplicate row",
    "duplicate_record_number": "Duplicate record number",
}


def _apply_base_layout(
    fig: go.Figure,
    title: str,
    xaxis_title: str = "",
    yaxis_title: str = "",
) -> go.Figure:
    fig.update_layout(
        title=title,
        xaxis_title=xaxis_title,
        yaxis_title=yaxis_title,
        template="plotly_white",
        paper_bgcolor="white",
        plot_bgcolor="white",
        autosize=True,
        margin={"l": 60, "r": 30, "t": 70, "b": 55},
    )
    return fig


def _empty_state_figure(title: str, message: str) -> go.Figure:
    fig = go.Figure()
    _apply_base_layout(fig, title=title)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font={"size": 14, "color": "#4B5563"},
    )
    return fig


def _valid_finite_temperatures(validated: pd.DataFrame) -> pd.Series:
    if validated.empty:
        return pd.Series(dtype=float)
    mask = validated["validation_status"].eq("valid")
    vals = pd.to_numeric(validated.loc[mask, "temperature_numeric"], errors="coerce")
    return vals[np.isfinite(vals)]


def measurement_trend(
    validated: pd.DataFrame,
    min_temperature: float | None = None,
    max_temperature: float | None = None,
) -> go.Figure:
    """Plot temperature readings across record sequence, distinguishing valid, outlier, and review rows."""
    title = "Temperature measurements by record"
    if validated.empty:
        return _empty_state_figure(title, "No records available to display.")

    plot_df = validated.copy()
    numeric_temps = pd.to_numeric(plot_df["temperature_numeric"], errors="coerce")
    finite_mask = numeric_temps.notna() & np.isfinite(numeric_temps)
    plot_df = plot_df.loc[finite_mask].copy()

    if plot_df.empty:
        return _empty_state_figure(title, "No finite numeric temperature readings available to plot.")

    outlier_series = analyze_statistical_outliers(validated)["outliers"]
    plot_df["_is_outlier"] = outlier_series.reindex(plot_df.index, fill_value=False)

    # Use record_number if any non-null values exist; otherwise fall back to sequential index.
    has_record_num = plot_df["record_number"].notna().any()
    if has_record_num:
        seq_fallback = pd.Series(range(1, len(plot_df) + 1), index=plot_df.index)
        x_vals = plot_df["record_number"].where(plot_df["record_number"].notna(), seq_fallback)
        x_label = "Record number"
    else:
        x_vals = pd.Series(range(1, len(plot_df) + 1), index=plot_df.index)
        x_label = "Sequential record index"
    plot_df["_x"] = x_vals

    messages = (
        plot_df["validation_messages"]
        if "validation_messages" in plot_df.columns
        else plot_df.get("review_reasons", pd.Series("", index=plot_df.index))
    )
    plot_df["_messages"] = messages.replace("", "None")

    categories = [
        (
            "Valid",
            (plot_df["validation_status"] == "valid") & (~plot_df["_is_outlier"]),
            COLOR_VALID,
            "circle",
        ),
        (
            "Statistical outlier (valid)",
            (plot_df["validation_status"] == "valid") & (plot_df["_is_outlier"]),
            COLOR_OUTLIER,
            "diamond",
        ),
        (
            "Needs review",
            plot_df["validation_status"] == "needs_review",
            COLOR_REVIEW,
            "x",
        ),
    ]

    fig = go.Figure()
    for label, mask, color, symbol in categories:
        subset = plot_df.loc[mask]
        if subset.empty:
            continue
        customdata = np.stack(
            [
                subset["record_number"].astype(str),
                subset["validation_status"].astype(str),
                subset["_messages"].astype(str),
            ],
            axis=-1,
        )
        fig.add_trace(
            go.Scatter(
                x=subset["_x"],
                y=subset["temperature_numeric"],
                mode="markers",
                name=label,
                marker={"color": color, "size": 10, "symbol": symbol},
                customdata=customdata,
                hovertemplate=(
                    "Record: %{customdata[0]}<br>"
                    "Temperature: %{y:.2f} °C<br>"
                    "Status: %{customdata[1]}<br>"
                    "Issues: %{customdata[2]}<extra>" + label + "</extra>"
                ),
            )
        )

    if min_temperature is not None and np.isfinite(min_temperature):
        fig.add_hline(
            y=min_temperature,
            line_dash="dashdot",
            line_color=COLOR_THRESHOLD,
            annotation_text=f"Min: {min_temperature:g} °C",
            annotation_position="bottom right",
        )
    if max_temperature is not None and np.isfinite(max_temperature):
        fig.add_hline(
            y=max_temperature,
            line_dash="dashdot",
            line_color=COLOR_THRESHOLD,
            annotation_text=f"Max: {max_temperature:g} °C",
            annotation_position="top right",
        )

    _apply_base_layout(fig, title=title, xaxis_title=x_label, yaxis_title="Temperature (°C)")
    fig.update_layout(legend_title_text="Classification")
    return fig


def valid_vs_flagged(validated: pd.DataFrame) -> go.Figure:
    """Compare counts (and percentages) of valid records vs. records requiring review."""
    title = "Valid readings vs. records requiring review"
    if validated.empty:
        return _empty_state_figure(title, "No records available to classify.")

    counts = validated["validation_status"].value_counts().reindex(
        ["valid", "needs_review"], fill_value=0
    )
    total = int(counts.sum())
    labels = ["Valid", "Needs review"]
    values = [int(counts["valid"]), int(counts["needs_review"])]
    pcts = [(v / total * 100.0) if total > 0 else 0.0 for v in values]

    fig = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            marker_color=[COLOR_VALID, COLOR_REVIEW],
            text=[f"{v} ({p:.1f}%)" for v, p in zip(values, pcts)],
            textposition="auto",
            customdata=pcts,
            hovertemplate="%{x}: %{y} records (%{customdata:.1f}%)<extra></extra>",
        )
    )
    _apply_base_layout(
        fig,
        title=title,
        xaxis_title="Record classification",
        yaxis_title="Number of records",
    )
    fig.update_layout(showlegend=False)
    return fig


def issue_summary(validated: pd.DataFrame) -> go.Figure:
    """Plot validation issue occurrences from issue_codes (one record may have >1 issue)."""
    title = "Validation issue occurrences (records may have multiple issues)"
    if validated.empty:
        return _empty_state_figure(title, "No records available to summarise.")

    counts: dict[str, int] = {label: 0 for label in ISSUE_LABELS.values()}
    if "issue_codes" in validated.columns:
        for entry in validated["issue_codes"].fillna(""):
            for code in str(entry).split(";"):
                code = code.strip()
                if code:
                    label = ISSUE_LABELS.get(code, code)
                    counts[label] = counts.get(label, 0) + 1

    non_zero = [(label, count) for label, count in counts.items() if count > 0]
    if not non_zero:
        return _empty_state_figure(title, "No validation issues detected.")

    labels = [item[0] for item in non_zero]
    values = [item[1] for item in non_zero]

    fig = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            marker_color=COLOR_ISSUE,
            hovertemplate="%{x}: %{y} occurrence(s)<extra></extra>",
        )
    )
    _apply_base_layout(
        fig,
        title=title,
        xaxis_title="Issue category",
        yaxis_title="Issue occurrences",
    )
    return fig


def temperature_histogram(
    validated: pd.DataFrame,
    min_temperature: float | None = None,
    max_temperature: float | None = None,
) -> go.Figure:
    """Plot the distribution of rule-valid temperature readings with mean and median lines."""
    title = "Distribution of rule-valid temperatures (°C)"
    values = _valid_finite_temperatures(validated)
    stats = valid_temperature_statistics(validated)

    if values.empty or not stats["analysis_possible"]:
        return _empty_state_figure(title, "No rule-valid temperature readings available.")

    fig = go.Figure(
        go.Histogram(
            x=values,
            nbinsx=min(20, max(5, len(values))),
            marker_color=COLOR_VALID,
            opacity=0.8,
            name="Valid readings",
            hovertemplate="Temperature bin: %{x} °C<br>Count: %{y}<extra></extra>",
        )
    )

    if stats["mean"] is not None:
        fig.add_vline(
            x=stats["mean"],
            line_dash="dash",
            line_color=COLOR_MEAN,
            annotation_text=f"Mean: {stats['mean']:.2f} °C",
            annotation_position="top left",
        )
    if stats["median"] is not None:
        fig.add_vline(
            x=stats["median"],
            line_dash="dot",
            line_color=COLOR_MEDIAN,
            annotation_text=f"Median: {stats['median']:.2f} °C",
            annotation_position="top right",
        )

    if min_temperature is not None and np.isfinite(min_temperature):
        fig.add_vline(
            x=min_temperature,
            line_dash="dashdot",
            line_color=COLOR_THRESHOLD,
            annotation_text=f"Min: {min_temperature:g} °C",
            annotation_position="bottom left",
        )
    if max_temperature is not None and np.isfinite(max_temperature):
        fig.add_vline(
            x=max_temperature,
            line_dash="dashdot",
            line_color=COLOR_THRESHOLD,
            annotation_text=f"Max: {max_temperature:g} °C",
            annotation_position="bottom right",
        )

    _apply_base_layout(
        fig,
        title=title,
        xaxis_title="Temperature (°C)",
        yaxis_title="Number of valid readings",
    )
    fig.update_layout(showlegend=False)
    return fig


def temperature_boxplot(validated: pd.DataFrame) -> go.Figure:
    """Plot a box plot of rule-valid temperatures with IQR outlier context."""
    title = "Temperature box plot & statistical outlier analysis (valid readings)"
    values = _valid_finite_temperatures(validated)
    outlier_info = analyze_statistical_outliers(validated)

    if values.empty:
        return _empty_state_figure(title, "No rule-valid temperature readings available.")

    fig = go.Figure(
        go.Box(
            y=values,
            name="Rule-valid readings",
            marker_color=COLOR_VALID,
            boxpoints="outliers",
            jitter=0.25,
            hovertemplate="Temperature: %{y:.2f} °C<extra></extra>",
        )
    )

    if outlier_info["status"] == "ok" and outlier_info["outlier_count"] > 0:
        out_mask = outlier_info["outliers"]
        out_vals = validated.loc[out_mask, "temperature_numeric"]
        fig.add_trace(
            go.Scatter(
                x=["Rule-valid readings"] * len(out_vals),
                y=out_vals,
                mode="markers",
                name="Statistical outlier (valid)",
                marker={"color": COLOR_OUTLIER, "size": 10, "symbol": "diamond"},
                hovertemplate="Statistical outlier: %{y:.2f} °C<extra></extra>",
            )
        )

    _apply_base_layout(
        fig,
        title=f"{title}<br><sup>{outlier_info['message']}</sup>",
        xaxis_title="",
        yaxis_title="Temperature (°C)",
    )
    return fig
