# Experimental Data Quality & Visualisation System

A Python, Pandas, NumPy, Plotly, and Streamlit application for validating CSV-based experimental temperature measurements, computing descriptive statistics on rule-valid readings, detecting Tukey IQR statistical outliers, and exporting annotated datasets.

## Problem Statement
Experimental sensor and laboratory datasets frequently contain missing entries, corrupted text, duplicate rows, conflicting record identifiers, and out-of-range measurements. Silently dropping bad rows destroys auditability, while including them in summary statistics distorts the results. This system preserves every original record, routes problematic rows to review with clear explanations, and computes statistics strictly from validated readings.

## Key Features
- **Schema & CSV loading**: Validates required columns (`record_number`, `temperature`, `status`), handles empty/malformed/UTF-8 BOM files, and rewinds seekable streams.
- **Granular rule-based validation**: Distinguishes missing, non-numeric, non-finite (`inf`/`-inf`), below-minimum, above-maximum, exact duplicate rows, and conflicting duplicate `record_number` identifiers.
- **Non-destructive annotation**: Never modifies or deletes original rows; outputs boolean flags, machine-readable `issue_codes`, and human-readable `validation_messages` on a deep copy.
- **Statistical analysis (`ddof=1`)**: Computes count, mean, median, min, max, range, sample variance, sample standard deviation, quartiles ($Q_1, Q_2, Q_3$), and IQR using rule-valid readings only.
- **Tukey IQR outlier detection**: Flags unusual readings among valid observations as informational without marking them validation failures.
- **Five interactive Plotly charts**: Measurement trend, valid vs. flagged comparison, issue-occurrence breakdown, temperature histogram, and box plot.
- **Streamlit dashboard & downloads**: Configurable thresholds, interactive filtering, and 4 downloadable outputs (validated CSV, review CSV, statistical summary JSON, outliers CSV).
- **Automated testing**: 58 pytest tests covering loading, validation, statistics, visualisations, pipeline, and Streamlit `AppTest`.

## Technology Stack
- **Python** (3.10+ recommended; verified on Python 3.14.4)
- **Pandas** (`>=2.2`) — CSV loading, DataFrame manipulation, tabular exports
- **NumPy** (`>=1.26`) — Sample statistics, percentiles, finiteness checks
- **Plotly** (`>=5.24`) — Interactive scientific visualisations
- **Streamlit** (`>=1.40`) — Web dashboard interface and `AppTest`
- **pytest** (`>=8.0`) — Automated unit and integration testing

## Project Architecture
The application separates concerns across five modules orchestrated by [app.py](app.py):
1. [src/data_loader.py](src/data_loader.py) — Reads CSV input and enforces the required column schema.
2. [src/validator.py](src/validator.py) — Evaluates rule-based checks on a deep copy and generates `quality_summary()`.
3. [src/analyzer.py](src/analyzer.py) — Splits valid/review records and computes sample statistics and Tukey IQR outliers on valid data only.
4. [src/visualizer.py](src/visualizer.py) — Builds five responsive Plotly figures with consistent colour coding and empty-state handling.
5. [src/pipeline.py](src/pipeline.py) — Connects loading, validation, analysis, and CSV/JSON export generation for the UI and tests.

## Folder Structure
```text
experimental-data-quality/
├── .streamlit/
│   └── config.toml               # Light scientific dashboard theme
├── data/
│   └── sample_measurements.csv   # 26-row sample dataset (22 valid, 4 review)
├── docs/
│   ├── SUBMISSION_AND_DEMO_GUIDE.md
│   └── TECHNICAL_INTERVIEW_PREPARATION.md
├── outputs/
│   └── charts/                   # Generated HTML chart previews
├── reports/
│   ├── sample_quality_summary.txt
│   └── test_report.txt
├── src/
│   ├── __init__.py
│   ├── analyzer.py               # Descriptive stats, IQR outliers, interpretation
│   ├── data_loader.py            # CSV loading and schema checks
│   ├── pipeline.py               # Reusable end-to-end pipeline & downloads
│   ├── validator.py              # Rule-based validation & quality summary
│   └── visualizer.py             # Five Plotly charts
├── tests/
│   ├── __init__.py
│   ├── test_analyzer.py
│   ├── test_data_loader.py
│   ├── test_pipeline.py
│   ├── test_validator.py
│   └── test_visualizer.py
├── .gitignore
├── app.py                        # Streamlit dashboard entrypoint
├── pytest.ini                    # Scopes pytest discovery to tests/
├── README.md
├── requirements.txt
└── STATISTICAL_METHODOLOGY.md
```

## Installation & Setup (Windows PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(macOS/Linux alternative: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`)*

## Launching the Application
```powershell
.\.venv\Scripts\streamlit.exe run app.py
```
The dashboard loads `data/sample_measurements.csv` by default with an acceptable range of `0.0°C` to `50.0°C` (inclusive).

## Running Automated Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
To verify Python syntax compilation across all modules and tests:
```powershell
.\.venv\Scripts\python.exe -m compileall -q app.py src tests
```

## Sample Dataset Description
[data/sample_measurements.csv](data/sample_measurements.csv) contains **26 records** (`record_number`, `temperature`, `status`):
- **22 valid readings** ranging from `22.4°C` to `27.4°C` (mean `24.91°C`, median `24.90°C`, sample std. dev. `1.52°C`, `IQR = 2.375°C`).
- **4 records needing review**:
  - Record `22`: `-3.5°C` (below configured minimum `0°C`)
  - Record `23`: `56.8°C` (above configured maximum `50°C`)
  - Record `24`: blank temperature (missing value)
  - Record `25` (second occurrence): `26.2°C` (exact duplicate row)

## Validation Rules & Duplicate-Handling Policy
- **Configurable inclusive range**: Default `0.0°C` to `50.0°C` (inclusive). Minimum must be strictly less than maximum (`min < max`) and both must be finite.
- **Granular temperature checks**:
  - `missing_temperature`: `None`, `NaN`, empty string, or whitespace.
  - `non_numeric_temperature`: Unparseable text (e.g., `"abc"`), kept separate from missing cells.
  - `non_finite_temperature`: `inf` or `-inf`, converted to `NaN` in `temperature_numeric`.
  - `below_minimum` / `above_maximum`: Finite values outside `[min_temperature, max_temperature]`.
- **Duplicate-handling policy**:
  - `exact_duplicate_row`: Checked across all columns (`keep="first"`). The first row is preserved; subsequent identical rows are flagged.
  - `duplicate_record_number`: Checked independently. When a `record_number` appears multiple times with conflicting `temperature` or `status` values, **all** conflicting rows are flagged.
- **Multiple issues & overlapping counts**: One row can trigger multiple `issue_codes`, so category counts in `quality_summary()` may sum to more than `records_needing_review`.

## Statistical Methodology Overview
All statistics in [src/analyzer.py](src/analyzer.py) use **rule-valid finite observations only** (`validation_status == "valid"`). See [STATISTICAL_METHODOLOGY.md](STATISTICAL_METHODOLOGY.md) for full formulas and worked examples.
- **Sample variance & std. dev. (`ddof=1`)**: Computed when $n \ge 2$; undefined (`None`) when $n < 2$.
- **Quartiles**: Linear interpolation (`np.percentile(..., method="linear")`) for $Q_1$, $Q_2$ (median), and $Q_3$.
- **Tukey IQR fences**: $\text{Lower} = Q_1 - 1.5 \times \text{IQR}$, $\text{Upper} = Q_3 + 1.5 \times \text{IQR}$. Skipped safely when $n < 4$ (`insufficient_observations`) or $\text{IQR} = 0$ (`zero_iqr`). Statistical outliers remain `"valid"`.

## Visualisations
1. **Temperature measurement trend (`measurement_trend`)**: Sequence plot distinguishing **Valid** (green), **Statistical outlier (valid)** (purple), and **Needs review** (amber) readings, with configured min/max lines. Excludes missing/non-numeric/non-finite points.
2. **Valid vs. flagged records (`valid_vs_flagged`)**: Bar chart of valid vs. review record counts and percentages across all rows.
3. **Validation issue occurrences (`issue_summary`)**: Bar chart of `issue_codes` occurrences. Counts issue occurrences, not unique rows.
4. **Temperature distribution histogram (`temperature_histogram`)**: Frequency distribution of rule-valid readings with mean, median, and min/max reference lines.
5. **Temperature box plot (`temperature_boxplot`)**: Box plot of rule-valid readings showing median, $Q_1$, $Q_3$, whiskers, and informational IQR outliers.

## Downloadable Outputs
- **Validated dataset (CSV)**: Full dataset with all validation flags, `issue_codes`, `validation_messages`, `validation_status`, and `statistical_outlier`.
- **Records needing review (CSV)**: Subset of flagged rows for triage.
- **Statistical summary (JSON)**: Configured thresholds, `quality_summary`, descriptive statistics, outlier analysis, and interpretation text.
- **Statistical outliers (CSV)**: Rule-valid readings falling outside Tukey IQR fences (disabled when 0 outliers exist).

## Example Workflow
1. Launch `streamlit run app.py` (loads `data/sample_measurements.csv`).
2. Review the **Data quality overview** (`26` total, `22` valid, `4` needing review, `0` outliers).
3. Inspect the **Statistical summary** and all five interactive charts.
4. Upload a custom CSV or adjust the sidebar thresholds (e.g., `10.0°C` to `30.0°C`), then click **Analyze Data**.
5. Open **Records needing review**, filter by `issue_codes` (e.g., `below_minimum`), and download `records_needing_review.csv`.

## Known Limitations
- Expects the fixed `record_number`, `temperature`, and `status` schema; other measurement types require parameterizing column names and units.
- Quartile outlier detection supports the Tukey IQR method only (`min_observations=4`, skipped when `IQR = 0`).
- Verification of the Streamlit UI was performed via `streamlit.testing.v1.AppTest` and headless server startup; manual interactive browser testing was not performed.

## Testing Results
- `.\.venv\Scripts\python.exe -m pytest -v`: **58 passed in 5.55s** (`test_analyzer.py`: 11, `test_data_loader.py`: 9, `test_pipeline.py`: 11, `test_validator.py`: 17, `test_visualizer.py`: 10).
- `.\.venv\Scripts\python.exe -m compileall -q app.py src tests`: **Exited with code 0**.
