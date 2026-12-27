# Submission & Demonstration Guide

This guide covers repository packaging, fresh-environment verification, screenshot capture, a 3–5 minute screen-recording script, and the final submission checklist.

---

## 1. Recommended Final Repository Structure
```text
experimental-data-quality/
├── .streamlit/config.toml
├── data/sample_measurements.csv
├── docs/
│   ├── SUBMISSION_AND_DEMO_GUIDE.md
│   └── TECHNICAL_INTERVIEW_PREPARATION.md
├── reports/
│   ├── sample_quality_summary.txt
│   └── test_report.txt
├── src/
│   ├── __init__.py
│   ├── analyzer.py
│   ├── data_loader.py
│   ├── pipeline.py
│   ├── validator.py
│   └── visualizer.py
├── tests/
│   ├── __init__.py
│   ├── test_analyzer.py
│   ├── test_data_loader.py
│   ├── test_pipeline.py
│   ├── test_validator.py
│   └── test_visualizer.py
├── .gitignore
├── app.py
├── pytest.ini
├── README.md
├── requirements.txt
└── STATISTICAL_METHODOLOGY.md
```

### Files to Submit vs. Exclude
- **Submit**: `app.py`, `src/`, `tests/`, `data/sample_measurements.csv`, `docs/`, `.streamlit/config.toml`, `pytest.ini`, `README.md`, `STATISTICAL_METHODOLOGY.md`, `requirements.txt`, `.gitignore`.
- **Do NOT commit**: `.venv/`, `venv/`, `__pycache__/`, `.pytest_cache/`, `*.pyc`, `outputs/charts/*.html` (already ignored in `.gitignore`), or any temporary/duplicate nested folders.

---

## 2. Preparing GitHub & Verifying `requirements.txt`

1. Check `requirements.txt` contains only the core stack:
   - `pandas>=2.2`, `numpy>=1.26`, `plotly>=5.24`, `streamlit>=1.40`, `pytest>=8.0`.
2. Initialize/check Git status and commit clean files:
   ```powershell
   git status
   git add .
   git commit -m "Complete Experimental Data Quality & Visualisation System"
   ```
3. **Test from a fresh environment** (recommended before submitting):
   ```powershell
   python -m venv .venv_fresh
   .\.venv_fresh\Scripts\Activate.ps1
   pip install -r requirements.txt
   python -m pytest -v
   streamlit run app.py
   ```

---

## 3. Manual Screenshot Checklist
Capture these screenshots manually while running `streamlit run app.py`:
- [ ] **Screenshot 1**: Full dashboard header, sidebar, and Data Quality Overview metric cards (`sample_measurements.csv`).
- [ ] **Screenshot 2**: Statistical summary metrics and Tukey IQR fence caption.
- [ ] **Screenshot 3**: Measurement trend, valid vs. flagged bar chart, and issue breakdown chart.
- [ ] **Screenshot 4**: Temperature histogram (with mean/median lines) and box plot.
- [ ] **Screenshot 5**: Records explorer showing **Records needing review** filtered by an `issue_codes` tag.
- [ ] **Screenshot 6**: Terminal showing `python -m pytest -v` with `58 passed`.

---

## 4. Screen-Recording Script (3–5 Minutes)

1. **Introduce the project (~25s)**
   - *Visible*: Terminal or IDE showing the project folder structure (`app.py`, `src/`, `tests/`).
   - *Say*: "Hi, this is my Experimental Data Quality & Visualisation System built with Python, Pandas, NumPy, Plotly, Streamlit, and pytest. It validates CSV temperature records without modifying the source data, computes statistics strictly on valid readings, and highlights potential statistical outliers."
2. **Show the default dataset (~25s)**
   - *Visible*: Browser running `streamlit run app.py` with `sample_measurements.csv` loaded and `0°C to 50°C` banner.
   - *Say*: "On startup, the dashboard loads the 26-row sample dataset using the default 0 to 50°C inclusive validation range."
3. **Explain the data quality metrics (~30s)**
   - *Visible*: **Data quality overview** metric cards (`26` total, `22` valid / `84.6%`, `4` needing review / `15.4%`, `0` statistical outliers).
   - *Say*: "Out of 26 records, 22 pass all rules and 4 are flagged for review. Notice that statistical outliers are tracked separately so unusual valid readings aren't automatically treated as errors."
4. **Show the statistical summary (~30s)**
   - *Visible*: **Statistical summary** section (Mean `24.91°C`, Median `24.90°C`, Std. dev. `1.52°C`, `Q1`, `Q3`, `IQR`, Tukey fences).
   - *Say*: "All descriptive statistics use rule-valid readings only, with sample standard deviation (`ddof=1`) and linear quartiles. Excluding the 4 flagged rows prevents `-3.5°C` and `56.8°C` from distorting the mean and spread."
5. **Explain the visualisations (~45s)**
   - *Visible*: Scroll through all 5 Plotly charts.
   - *Say*: "The trend chart plots valid readings in green and flagged readings in amber against the red threshold lines. Below it are valid-vs-flagged counts, issue occurrences—where one row can have multiple issues—and the histogram and box plot for valid temperatures only."
6. **Upload a dataset containing invalid records (~30s)**
   - *Visible*: Sidebar CSV uploader; upload a test CSV (e.g., with missing, non-numeric, duplicate, and out-of-range rows) and click **Analyze Data**.
   - *Say*: "Now I'll upload a custom CSV with mixed quality issues and click Analyze Data. The dashboard updates all metrics, charts, and tables immediately."
7. **Change thresholds and show updated analysis (~30s)**
   - *Visible*: Change min/max in sidebar (e.g., `10°C` to `30°C`), notice the stale-config warning, then click **Analyze Data**.
   - *Say*: "Notice that changing thresholds warns me to click Analyze Data so stale results are never displayed. Once clicked, the new threshold lines and valid/review counts recalculate."
8. **Filter records needing review (~20s)**
   - *Visible*: **Records explorer → Records needing review** tab; select an `issue_codes` filter.
   - *Say*: "In the Records Explorer, valid and review rows are separated. I can filter flagged rows by machine-readable `issue_codes` and read the exact `validation_messages`."
9. **Download the review CSV (~15s)**
   - *Visible*: Click **Records needing review (CSV)** download button.
   - *Say*: "Finally, I can export the flagged records CSV, the full annotated CSV, or the JSON statistical summary."
10. **Briefly show the test results (~20s)**
    - *Visible*: Terminal running `.\.venv\Scripts\python.exe -m pytest -v`.
    - *Say*: "All 58 automated pytest tests—covering loading, validation, statistics, Plotly figures, exports, and Streamlit AppTest—pass cleanly. Thank you!"

---

## 5. Final Submission Checklist

- [x] **Source code**: `app.py` and `src/` modules complete and compiled cleanly.
- [x] **README**: [README.md](file:///c:/Users/rebec/Downloads/experimental-data-quality/README.md) updated with setup, commands, rules, charts, and results.
- [x] **Requirements**: [requirements.txt](file:///c:/Users/rebec/Downloads/experimental-data-quality/requirements.txt) minimal and accurate.
- [x] **Sample CSV**: [data/sample_measurements.csv](file:///c:/Users/rebec/Downloads/experimental-data-quality/data/sample_measurements.csv) preserved unchanged.
- [x] **Statistical methodology**: [STATISTICAL_METHODOLOGY.md](file:///c:/Users/rebec/Downloads/experimental-data-quality/STATISTICAL_METHODOLOGY.md) verified against `src/analyzer.py`.
- [x] **Interview preparation**: [docs/TECHNICAL_INTERVIEW_PREPARATION.md](file:///c:/Users/rebec/Downloads/experimental-data-quality/docs/TECHNICAL_INTERVIEW_PREPARATION.md) created with 32 Q&As.
- [x] **Test suite**: 58 tests in `tests/`.
- [x] **Test results**: `58 passed in 5.55s` verified via `pytest -v`.
- [ ] **Dashboard screenshots**: Capture manually using the checklist above.
- [ ] **Screen recording**: Record 3–5 minute walkthrough using the script above.
- [ ] **GitHub repository**: Push clean commit (excluding `.venv`, caches, and nested duplicate folder).
- [ ] **Final ZIP archive**: Export clean repository archive if required by submission portal.
