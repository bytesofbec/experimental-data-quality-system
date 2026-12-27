"""Streamlit interface for the Experimental Data Quality & Visualisation System."""
import hashlib
import streamlit as st

from src.data_loader import DataSchemaError
from src.pipeline import (
    DEFAULT_SAMPLE_PATH,
    build_download_payloads,
    run_quality_pipeline_from_bytes,
    validate_thresholds,
)
from src.validator import DEFAULT_MAX_TEMPERATURE, DEFAULT_MIN_TEMPERATURE
from src.visualizer import (
    issue_summary,
    measurement_trend,
    temperature_boxplot,
    temperature_histogram,
    valid_vs_flagged,
)

st.set_page_config(
    page_title="Experimental Data Quality & Visualisation System",
    page_icon=":material/monitoring:",
    layout="wide",
)


@st.cache_data(show_spinner=False)
def _cached_pipeline(csv_bytes: bytes, min_temp: float, max_temp: float) -> dict:
    return run_quality_pipeline_from_bytes(csv_bytes, min_temp, max_temp)


def _format_metric(value, unit: str = "") -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.2f}{unit}"
    return f"{value}{unit}"


# --- Sidebar: Data configuration ---
with st.sidebar:
    st.header("Data configuration")
    uploaded = st.file_uploader(
        "Upload measurement CSV",
        type=["csv"],
        help="Required columns: record_number, temperature, status.",
    )
    use_sample = st.checkbox(
        "Use default sample dataset",
        value=uploaded is None,
        disabled=uploaded is not None,
    )

    st.divider()
    st.subheader("Validation thresholds")
    st.caption(
        "Default limits (0°C to 50°C inclusive) are assessment-specific rules "
        "and can be adjusted for other experimental conditions."
    )
    min_temp = st.number_input(
        "Minimum acceptable temperature (°C)",
        value=float(DEFAULT_MIN_TEMPERATURE),
        step=0.5,
    )
    max_temp = st.number_input(
        "Maximum acceptable temperature (°C)",
        value=float(DEFAULT_MAX_TEMPERATURE),
        step=0.5,
    )
    analyze_clicked = st.button("Analyze Data", type="primary", width="stretch")

# --- Header ---
st.title("Experimental Data Quality & Visualisation System")
st.caption(
    "Validate CSV-based experimental temperature records, review flagged issues, "
    "and explore descriptive statistics and Tukey IQR outlier analysis."
)

# Resolve source bytes
source_bytes: bytes | None = None
source_label: str = ""
if uploaded is not None:
    source_bytes = uploaded.getvalue()
    source_label = uploaded.name
elif use_sample:
    if DEFAULT_SAMPLE_PATH.exists():
        source_bytes = DEFAULT_SAMPLE_PATH.read_bytes()
        source_label = DEFAULT_SAMPLE_PATH.name
    else:
        st.error("Default sample dataset not found.", title="Missing sample data")
        st.stop()
else:
    st.info(
        "Upload a CSV file or select the default sample dataset in the sidebar to begin.",
        title="No dataset selected",
    )
    st.stop()

# Validate thresholds immediately
try:
    validate_thresholds(float(min_temp), float(max_temp))
except ValueError as exc:
    st.error(str(exc), title="Invalid configuration")
    st.stop()

source_hash = hashlib.sha256(source_bytes).hexdigest()
current_config = (source_hash, float(min_temp), float(max_temp))

if "analysis_config" not in st.session_state:
    st.session_state["analysis_config"] = None
if "analysis_result" not in st.session_state:
    st.session_state["analysis_result"] = None

# Auto-run on first load or when Analyze Data is clicked
should_run = analyze_clicked or st.session_state["analysis_result"] is None
if should_run:
    try:
        st.session_state["analysis_result"] = _cached_pipeline(
            source_bytes, float(min_temp), float(max_temp)
        )
        st.session_state["analysis_config"] = current_config
    except (DataSchemaError, ValueError, FileNotFoundError) as exc:
        st.session_state["analysis_result"] = None
        st.session_state["analysis_config"] = None
        st.error(str(exc), title="Data loading or validation error")
        st.stop()

if st.session_state["analysis_config"] != current_config:
    st.warning(
        "The dataset or temperature thresholds have changed. Click **Analyze Data** "
        "in the sidebar to run the updated analysis.",
        title="Configuration changed",
    )
    st.stop()

result = st.session_state["analysis_result"]
summary = result["summary"]
stats = result["stats"]
outlier_info = result["outlier_analysis"]
validated_df = result["validated_df"]
valid_df = result["valid_df"]
review_df = result["review_df"]
outlier_df = result["outlier_df"]

st.info(
    f"Active dataset: **{source_label}** | Configured acceptable range: "
    f"**{result['min_temperature']:g}°C to {result['max_temperature']:g}°C** (inclusive)"
)

# Handle completely empty dataset (0 rows with valid headers)
if summary["total_records"] == 0:
    st.warning(
        "The CSV file has valid headers but contains 0 measurement rows.",
        title="Empty dataset",
    )
    st.stop()

# --- C. Data Quality Overview ---
st.subheader("Data quality overview")
total = summary["total_records"]
valid_pct = (summary["valid_readings"] / total * 100.0) if total > 0 else 0.0
review_pct = (summary["records_needing_review"] / total * 100.0) if total > 0 else 0.0

m_cols = st.columns(4)
m_cols[0].metric("Total records", total)
m_cols[1].metric("Valid records", summary["valid_readings"], delta=f"{valid_pct:.1f}%", delta_color="normal")
m_cols[2].metric(
    "Records needing review",
    summary["records_needing_review"],
    delta=f"{review_pct:.1f}%",
    delta_color="off",
)
m_cols[3].metric(
    "Statistical outliers (valid)",
    outlier_info["outlier_count"],
    help="Rule-valid readings outside Tukey IQR fences. Informational only; not counted as failures.",
)

st.caption(
    f"**Summary:** {valid_pct:.1f}% of records passed all validation rules; "
    f"{review_pct:.1f}% require review. {result['interpretation_text']}"
)

# --- D. Statistical Summary ---
st.subheader("Statistical summary (rule-valid readings only)")
if not stats["analysis_possible"]:
    st.warning(
        "No rule-valid temperature readings are available, so descriptive statistics "
        "and outlier fences cannot be computed.",
        title="No valid data for statistics",
    )
else:
    s_row1 = st.columns(5)
    s_row1[0].metric("Mean", _format_metric(stats["mean"], " °C"))
    s_row1[1].metric("Median (Q2)", _format_metric(stats["median"], " °C"))
    s_row1[2].metric("Minimum", _format_metric(stats["min"], " °C"))
    s_row1[3].metric("Maximum", _format_metric(stats["max"], " °C"))
    s_row1[4].metric("Range", _format_metric(stats["range"], " °C"))

    s_row2 = st.columns(4)
    s_row2[0].metric(
        "Sample std. dev.",
        _format_metric(stats["std"], " °C"),
        help="Sample standard deviation (ddof=1). Undefined when fewer than 2 valid readings exist.",
    )
    s_row2[1].metric("Q1 (25th pct)", _format_metric(stats["q1"], " °C"))
    s_row2[2].metric("Q3 (75th pct)", _format_metric(stats["q3"], " °C"))
    s_row2[3].metric(
        "IQR (Q3 − Q1)",
        _format_metric(stats["iqr"], " °C"),
        help=f"Quartiles use {stats['quartile_method']} interpolation.",
    )

    if outlier_info["status"] == "ok":
        st.caption(
            f"Tukey IQR fences: [{outlier_info['lower_fence']:.2f}°C, "
            f"{outlier_info['upper_fence']:.2f}°C]. Statistical outliers are informational "
            "and are not marked invalid."
        )
    else:
        st.caption(outlier_info["message"])

# --- E. Visualisations ---
st.subheader("Visualisations")
st.plotly_chart(
    measurement_trend(validated_df, result["min_temperature"], result["max_temperature"]),
    width="stretch",
)

v_col1, v_col2 = st.columns(2)
with v_col1:
    st.plotly_chart(valid_vs_flagged(validated_df), width="stretch")
with v_col2:
    st.plotly_chart(issue_summary(validated_df), width="stretch")

v_col3, v_col4 = st.columns(2)
with v_col3:
    st.plotly_chart(
        temperature_histogram(validated_df, result["min_temperature"], result["max_temperature"]),
        width="stretch",
    )
with v_col4:
    st.plotly_chart(temperature_boxplot(validated_df), width="stretch")

# --- F. Records Explorer ---
st.subheader("Records explorer")
tab_valid, tab_review, tab_all = st.tabs([
    f"Valid records ({len(valid_df)})",
    f"Records needing review ({len(review_df)})",
    f"All annotated records ({len(validated_df)})",
])

with tab_valid:
    if valid_df.empty:
        st.info("No records passed all validation rules.")
    else:
        valid_cols = ["record_number", "temperature", "temperature_numeric", "status", "statistical_outlier"]
        st.dataframe(valid_df[valid_cols], width="stretch", hide_index=True)

with tab_review:
    if review_df.empty:
        st.success("All records passed validation; no records require review.")
    else:
        all_codes = sorted({
            code.strip()
            for entry in review_df["issue_codes"].fillna("")
            for code in str(entry).split(";")
            if code.strip()
        })
        selected_codes = st.multiselect(
            "Filter by issue code",
            options=all_codes,
            default=[],
            help="Leave empty to show all flagged records.",
        )
        filtered_review = review_df
        if selected_codes:
            mask = review_df["issue_codes"].apply(
                lambda entry: any(c in str(entry).split(";") for c in selected_codes)
            )
            filtered_review = review_df.loc[mask]

        review_cols = ["record_number", "temperature", "status", "validation_messages", "issue_codes"]
        st.dataframe(filtered_review[review_cols], width="stretch", hide_index=True)

with tab_all:
    st.dataframe(validated_df, width="stretch", hide_index=True)

# --- G. Downloadable Outputs ---
st.subheader("Downloadable outputs")
payloads = build_download_payloads(result)
dl_cols = st.columns(4)
with dl_cols[0]:
    st.download_button(
        "Validated dataset (CSV)",
        data=payloads["validated_csv"],
        file_name="validated_measurements.csv",
        mime="text/csv",
        width="stretch",
    )
with dl_cols[1]:
    st.download_button(
        "Records needing review (CSV)",
        data=payloads["review_csv"],
        file_name="records_needing_review.csv",
        mime="text/csv",
        width="stretch",
    )
with dl_cols[2]:
    st.download_button(
        "Statistical summary (JSON)",
        data=payloads["stats_json"],
        file_name="statistical_summary.json",
        mime="application/json",
        width="stretch",
    )
with dl_cols[3]:
    st.download_button(
        "Statistical outliers (CSV)",
        data=payloads["outliers_csv"],
        file_name="statistical_outliers.csv",
        mime="text/csv",
        disabled=outlier_df.empty,
        width="stretch",
    )
