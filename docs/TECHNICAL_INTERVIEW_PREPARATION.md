# Technical Interview Preparation Guide

This guide helps you explain, defend, and walk through every part of the **Experimental Data Quality & Visualisation System** in a technical interview.

---

## 1. Project Explanation

### What Problem It Solves
Experimental measurements from sensors or lab logs often contain missing cells, corrupted text (e.g., `"abc"`), duplicate entries, conflicting record IDs, or out-of-range readings. If you silently delete bad rows, you lose the audit trail; if you leave them in, they distort averages and standard deviations. This system solves both problems by **non-destructively annotating** every row, separating valid readings from records needing review, and computing statistics only on validated data.

### Who Might Use It
- Laboratory technicians or research engineers checking sensor CSV exports before analysis.
- Data engineers or QA analysts building an auditable pre-processing gate.

### What Happens When a CSV Is Uploaded
1. The CSV is read and checked for required columns (`record_number`, `temperature`, `status`).
2. A deep copy is annotated with boolean flags, machine-readable `issue_codes`, and human-readable `validation_messages`.
3. Valid rows are separated from rows needing review.
4. Descriptive statistics and Tukey IQR outlier fences are calculated **only** on rule-valid finite rows.
5. Five interactive Plotly charts, filterable tables, and four downloadable exports are rendered in Streamlit.

### Elevator Pitches
- **30-second explanation**:
  > "I built an Experimental Data Quality & Visualisation System in Python using Pandas, NumPy, Plotly, and Streamlit. It takes CSV temperature measurements, checks them against configurable rules like missing values, non-numeric text, duplicates, and range limits without ever modifying the original data, computes sample statistics and Tukey IQR outliers on valid readings only, and presents everything in an interactive dashboard with 58 automated pytest tests."
- **2-minute explanation**:
  > "In experimental data, bad records—like a blank cell, a typo, or a `-3.5°C` sensor glitch—can skew your mean and standard deviation if you don't catch them, but deleting them silently hides data-quality issues. So I structured this project into clean, separate modules: `data_loader.py` validates the CSV schema, `validator.py` annotates a deep copy with separate boolean flags for missing, non-numeric, non-finite, out-of-range, exact duplicate rows, and conflicting duplicate `record_number`s, and `analyzer.py` computes sample statistics (`ddof=1`) and Tukey IQR outlier fences strictly on rule-valid readings. I kept statistical outliers separate from validation failures because an unusual valid reading might be a real physical event rather than an error. Finally, `visualizer.py` builds five Plotly charts, `pipeline.py` orchestrates the workflow and CSV/JSON exports, and `app.py` ties it together in a Streamlit dashboard backed by 58 pytest tests."

---

## 2. Architecture and Workflow

### Module Responsibilities
- **`app.py`**: Streamlit UI (sidebar controls, metric cards, charts, tabbed tables, download buttons, `st.session_state` & `@st.cache_data`). Contains no validation or math logic.
- **`src/pipeline.py`**: Reusable orchestration (`run_quality_pipeline`, `run_quality_pipeline_from_bytes`, `validate_thresholds`, `build_download_payloads`).
- **`src/data_loader.py`**: Reads CSVs (`load_measurements`), rewinds file-like streams, handles empty/malformed/missing files, enforces `REQUIRED_COLUMNS`, and returns a deep copy.
- **`src/validator.py`**: Applies rule-based checks (`validate_measurements`) and aggregates counts (`quality_summary`).
- **`src/analyzer.py`**: Splits records (`split_records`), computes descriptive stats (`valid_temperature_statistics`), runs Tukey IQR outlier detection (`analyze_statistical_outliers`), and generates plain-English summaries (`interpret_statistics`).
- **`src/visualizer.py`**: Builds the 5 Plotly figures (`measurement_trend`, `valid_vs_flagged`, `issue_summary`, `temperature_histogram`, `temperature_boxplot`).

### Data Flow
```mermaid
flowchart LR
    A["CSV Upload / Sample"] --> B["data_loader.py<br/>Schema Check"]
    B --> C["validator.py<br/>Rule Annotation"]
    C --> D["analyzer.py<br/>Valid / Review Split"]
    D --> E["analyzer.py<br/>Sample Stats (ddof=1)"]
    E --> F["analyzer.py<br/>Tukey IQR Outliers"]
    F --> G["visualizer.py<br/>5 Plotly Charts"]
    G --> H["app.py<br/>Streamlit Dashboard"]
    H --> I["pipeline.py<br/>CSV & JSON Downloads"]
```

---

## 3. Python Concepts Used (With Project Examples)

- **Functions, type hints, and return values** (`src/analyzer.py`):
  `def split_records(validated: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:`
- **Modules and imports** (`src/pipeline.py`):
  Cleanly imports `load_measurements`, `validate_measurements`, `interpret_statistics`, etc., keeping each file focused on one job.
- **Pandas DataFrames, Series, and boolean masks** (`src/validator.py`):
  ```python
  is_missing = raw_temp.isna() | raw_temp.astype(str).str.strip().eq("")
  parsed_numeric = pd.to_numeric(raw_temp, errors="coerce")
  is_non_numeric = (~is_missing) & parsed_numeric.isna()
  ```
  Boolean masks let us evaluate every row vectorized without slow Python loops for the math.
- **NumPy numerical operations** (`src/analyzer.py`):
  ```python
  q1, q2, q3 = (float(x) for x in np.percentile(arr, [25, 50, 75], method="linear"))
  variance = float(np.var(arr, ddof=1)) if count >= 2 else None
  ```
- **Exception handling** (`src/data_loader.py`):
  Catches `pd.errors.EmptyDataError`, `pd.errors.ParserError`, `UnicodeDecodeError`, and raises a domain-specific `DataSchemaError`, while letting `FileNotFoundError` pass through.
- **Copying DataFrames** (`src/validator.py`):
  `result = df.copy(deep=True)` guarantees the caller's original DataFrame is never mutated.
- **JSON and CSV export** (`src/pipeline.py`):
  `validated_csv = result["validated_df"].to_csv(index=False).encode("utf-8")` and `json.dumps(stats_payload, indent=2).encode("utf-8")`.
- **Streamlit session state & caching** (`app.py`):
  `@st.cache_data` caches `_cached_pipeline(csv_bytes, min_temp, max_temp)` by content + thresholds, while `st.session_state["analysis_config"]` detects when inputs change and prevents showing stale charts.

---

## 4. Data Validation

### Validation Rules
1. **Missing temperature (`missing_temperature`)**: `None`, `NaN`, `""`, or whitespace `"   "`.
2. **Non-numeric temperature (`non_numeric_temperature`)**: Non-blank text that fails `pd.to_numeric(..., errors="coerce")` (e.g., `"abc"`, `"22.5C"`).
3. **Non-finite temperature (`non_finite_temperature`)**: `inf` or `-inf`. Converted to `NaN` in `temperature_numeric` so they never break averages or plots.
4. **Below minimum (`below_minimum`)**: Finite number `< min_temperature` (default `0.0°C`).
5. **Above maximum (`above_maximum`)**: Finite number `> max_temperature` (default `50.0°C`).
6. **Exact duplicate rows (`exact_duplicate_row`)**: `result.duplicated(keep="first")` across all columns; preserves the first row and flags subsequent identical rows.
7. **Conflicting duplicate `record_number` (`duplicate_record_number`)**: `_conflicting_record_number_mask()` groups by `record_number` and checks if `temperature` or `status` differs. If so, **all** conflicting rows are flagged because we cannot tell which reading is true.

### Key Design Decisions
- **Separate rules & multiple issues per row**: A row like `(1, 60.0, "OK")` repeated twice gets both `above_maximum` and `exact_duplicate_row` on the second row.
- **Machine-readable codes + human-readable messages**: `issue_codes` (`"below_minimum"`) makes filtering and charts reliable, while `validation_messages` (`"Temperature is below the configured minimum of 0°C."`) makes the UI clear for humans.
- **Configurable thresholds**: `0°C` to `50°C` are assessment-specific rules, not universal physical constants, so they are passed as parameters rather than hardcoded.

---

## 5. Statistical Concepts and Calculations

- **Mean**: $\bar{x} = \frac{1}{n}\sum x_i$ — arithmetic average of valid readings.
- **Median ($Q_2$)**: Middle value (50th percentile), robust against extreme values.
- **Min, Max, Range**: Extremes and total spread ($\max - \min$).
- **Sample Variance & Standard Deviation (`ddof=1`)**:
  $s^2 = \frac{1}{n-1}\sum (x_i - \bar{x})^2$, $s = \sqrt{s^2}$.
  - *Why `ddof=1`?* Experimental data is a sample, not the entire population. Dividing by $n - 1$ (Bessel's correction) corrects bias. For $n = 1$, $n - 1 = 0$, so variance/std are undefined (`None`).
- **Quartiles & IQR**: $Q_1$ (25th pct), $Q_3$ (75th pct) via linear interpolation; $\text{IQR} = Q_3 - Q_1$ measures the spread of the middle 50%.
- **Tukey Fences**: $\text{Lower} = Q_1 - 1.5 \times \text{IQR}$, $\text{Upper} = Q_3 + 1.5 \times \text{IQR}$.
  - *Worked example (`sample_measurements.csv`, 22 valid rows)*: Mean = `24.91°C`, Median = `24.90°C`, `Q1 = 23.775°C`, `Q3 = 26.15°C`, `IQR = 2.375°C`, fences = `[20.2125°C, 29.7125°C]`, `0` outliers.
- **Why outliers are not automatically invalid**: A rule failure (`-3.5°C`) violates a known limit; a statistical outlier (`48.0°C` when most readings are `20–23°C`) is still within `0–50°C` and may be a real thermal spike.

---

## 6. Visualisations

1. **Measurement trend (`measurement_trend`)**: Uses all finite numeric rows; distinguishes Valid (green), Statistical outlier (purple), and Needs review (amber), with min/max lines. Look for drift, clusters, or threshold breaches.
2. **Valid vs. flagged (`valid_vs_flagged`)**: Uses all rows; shows counts and percentages. Look for overall pass rate.
3. **Issue breakdown (`issue_summary`)**: Reads `issue_codes` from all rows; counts **issue occurrences** (one row can add to multiple bars). Look for dominant error types.
4. **Temperature histogram (`temperature_histogram`)**: Uses **valid finite rows only**; plots distribution with mean, median, and min/max lines. Look for skewness or multimodality.
5. **Temperature box plot (`temperature_boxplot`)**: Uses **valid finite rows only**; displays median, $Q_1$, $Q_3$, whiskers, and informational IQR outliers. Look for spread and unusual valid points.

---

## 7. Testing and Quality Assurance

- **Why pytest**: Concise assertions, `pytest.approx` for floats, `@pytest.mark.parametrize`, and `tmp_path` fixtures.
- **Organisation (58 tests total)**:
  - `test_data_loader.py` (9): valid CSV, empty, headers-only, missing columns, malformed, missing file, stream rewind, extra columns.
  - `test_validator.py` (17): missing vs. non-numeric, `inf`/`-inf`, boundaries `0`/`50` and `-0.01`/`50.01`, exact vs. conflicting duplicates, multi-issue rows, custom/invalid limits, immutability, summary counts.
  - `test_analyzer.py` (11): exact hand-calculated stats, valid-only filtering, IQR fences, zero IQR, 1/2/empty/all-invalid datasets, immutability, interpretation.
  - `test_visualizer.py` (10): figure types, empty states, trace separation, fallback index, exact mean/median/threshold lines, box plot outliers, multi-issue counts, immutability.
  - `test_pipeline.py` (11): end-to-end pipeline, UTF-8 BOM, downloads, and `streamlit.testing.v1.AppTest` smoke test.
- **What tests prove vs. do not prove**: They prove our logic handles all 58 tested scenarios and regressions reliably; they do *not* prove every possible real-world CSV encoding or manual browser interaction works without testing those specifically.

---

## 8. Technical Interview Questions (32 Questions & Answers)

1. **Why did you split the code into `data_loader`, `validator`, `analyzer`, `visualizer`, and `pipeline`?**
   So each module has one responsibility, can be unit-tested independently without Streamlit running, and can be reused in a CLI or batch script later.
2. **Why use `df.copy(deep=True)` instead of modifying the DataFrame in place?**
   To guarantee immutability of the input data—callers and tests can inspect the original data unchanged, and re-running with different thresholds never leaks old annotations.
3. **How do you distinguish missing values from non-numeric strings like `"abc"`?**
   We check `raw_temp.isna()` and stripped empty strings *before* calling `pd.to_numeric(..., errors="coerce")`. Anything non-blank that coerces to `NaN` is flagged as `non_numeric_temperature`.
4. **Why check `np.isfinite()` separately from `isna()`?**
   Because `pd.to_numeric("inf")` returns `np.inf` (which is not `NaN`), and `inf` would break histogram binning or skew statistics if not caught as `non_finite_temperature`.
5. **What is the difference between `is_exact_duplicate` and `is_duplicate_record_number`?**
   `is_exact_duplicate` uses `duplicated(keep="first")` across all columns, keeping the first row valid. `is_duplicate_record_number` also checks if the same `record_number` has differing `temperature` or `status` values—if so, all conflicting rows are flagged because neither can be trusted.
6. **Why can `quality_summary()` issue counts sum to more than `records_needing_review`?**
   Because one record can fail multiple rules at once (e.g., both `above_maximum` and `exact_duplicate_row`), so it increments two issue counters while counting as one review record.
7. **Why keep both `issue_codes` and `validation_messages`?**
   `issue_codes` are stable machine-readable tokens for filtering and grouping in `issue_summary()`; `validation_messages` are readable sentences for humans.
8. **Why use `file_or_path.seek(0)` in `load_measurements`?**
   If a file-like object (`StringIO`, `BytesIO`, or upload buffer) was already read, its cursor is at EOF; rewinding prevents a false `EmptyDataError`.
9. **Why exclude `needs_review` records from `valid_temperature_statistics()`?**
   Including corrupted or out-of-range values like `-3.5°C` or `56.8°C` would bias the mean and inflate the standard deviation.
10. **What is the difference between `ddof=0` and `ddof=1` in standard deviation?**
    `ddof=0` divides by $n$ (population); `ddof=1` divides by $n - 1$ (sample, Bessel's correction) for an unbiased variance estimate from a sample.
11. **Why return `None` instead of `0.0` for standard deviation when $n = 1$?**
    With one observation, $n - 1 = 0$, so sample variance is mathematically undefined. Returning `0.0` would falsely imply zero variation across multiple readings.
12. **How are quartiles calculated in your project?**
    Using NumPy's `np.percentile(..., [25, 50, 75], method="linear")`, which linearly interpolates between adjacent sorted values.
13. **How does Tukey IQR outlier detection work?**
    $\text{IQR} = Q_3 - Q_1$; fences are $Q_1 - 1.5 \times \text{IQR}$ and $Q_3 + 1.5 \times \text{IQR}$. Points outside are flagged as potential statistical outliers.
14. **Why not mark statistical outliers as `needs_review` automatically?**
    Because a statistical outlier is unusual relative to the distribution, not necessarily wrong—it may be a real physical event within the valid `0–50°C` range.
15. **What happens in your outlier detector when `IQR == 0`?**
    When 50%+ of values are identical, fences collapse to $[Q_1, Q_3]$. We skip outlier flagging (`status="zero_iqr"`) so tiny normal variations aren't misleadingly flagged.
16. **Why require at least 4 valid observations for IQR outlier detection?**
    With 1–3 points, quartiles are too unstable to form meaningful fences, so we return `status="insufficient_observations"`.
17. **Why use `st.cache_data` keyed on `csv_bytes` (or SHA-256) and thresholds in `app.py`?**
    So repeated UI interactions (like filtering tabs) don't recompute validation/stats, while changing the file or thresholds invalidates the cache key.
18. **How do you prevent showing stale charts when the user edits a threshold?**
    We store `analysis_config = (source_hash, min_temp, max_temp)` in `st.session_state` and compare it to `current_config` on every rerun; if they differ, we show a warning until **Analyze Data** is clicked.
19. **Why use `width="stretch"` instead of `use_container_width=True` in Streamlit?**
    In Streamlit 1.69, `use_container_width` is deprecated in favor of `width="stretch"`.
20. **How did you handle empty datasets with valid headers in `visualizer.py`?**
    Each chart checks for empty or zero-valid data and returns an `_empty_state_figure()` with a clear annotation instead of crashing or drawing an empty misleading axis.
21. **Why does `measurement_trend()` fall back to a sequential index if `record_number` is missing?**
    So valid temperature readings can still be plotted in sequence even if the `record_number` column contains nulls.
22. **What happens if `min_temperature >= max_temperature` in the UI?**
    `validate_thresholds()` raises `ValueError`, which `app.py` catches and displays via `st.error()` before running the pipeline.
23. **How did you test the Streamlit UI without a browser?**
    Using `streamlit.testing.v1.AppTest`, which executes `app.py` in-memory and lets us inspect `at.metric` and `at.error` after changing sidebar inputs.
24. **Why use `pytest.approx` when testing variance and quartiles?**
    Floating-point arithmetic (e.g., `20.0 / 3.0`) can differ in the last decimal place; `pytest.approx` checks within standard floating-point tolerance.
25. **Why did you add `pytest.ini`?**
    To scope `testpaths = tests` so pytest wouldn't collide with a duplicate nested directory in the workspace.
26. **What is the difference between `pd.errors.EmptyDataError` and a headers-only CSV?**
    A 0-byte file raises `EmptyDataError`; a file with `record_number,temperature,status\n` loads as a 0-row DataFrame with valid columns.
27. **How does UTF-8 BOM handling work?**
    Pandas `pd.read_csv()` handles UTF-8 BOM (`\ufeff`) cleanly by default, and we verified this with an automated end-to-end test.
28. **If the dataset had 1 million rows, what would be the bottleneck?**
    The Python `for idx in result.index:` loop in `validate_measurements()` that builds `issue_codes` and `validation_messages` row by row, plus Plotly rendering 1M scatter markers in the browser.
29. **How would you vectorize that message-building loop for scale?**
    Use vectorized `np.where` / `pd.Series.str.cat` operations on the boolean masks instead of iterating over `result.index`.
30. **How would you extend this system to pressure (kPa) or humidity (%)?**
    Move the target column name, unit (`"°C"`, `"kPa"`, `"%"`), and default min/max limits into a `MeasurementConfig` dataclass passed into `validate_measurements` and `visualizer`.
31. **What if a sensor has seasonal drift rather than a static range?**
    Static min/max and global IQR wouldn't catch local anomalies; you would need rolling-window statistics or time-series decomposition using timestamps.
32. **What do your 58 pytest tests *not* guarantee?**
    They don't replace live manual browser UX testing across different browsers/screen sizes, nor do they test multi-megabyte performance or arbitrary non-standard CSV delimiters (like semicolons).

---

## 9. Limitations and Future Improvements

- **Other measurement types & units**: Parameterize column names and units via a configuration object.
- **Configurable CSV schemas**: Allow mapping custom column names (e.g., `temp_c` → `temperature`) in the UI.
- **Additional outlier methods**: Add Z-score or rolling-window outlier detection for time-indexed data.
- **Large dataset performance**: Vectorize message formatting and downsample scatter plots for >50k rows.
- **End-to-end browser tests**: Add Playwright/Selenium browser tests for file upload and download clicks.
