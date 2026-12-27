# Statistical Methodology

This document explains the mathematical basis, formulas, and edge-case rules implemented in `src/analyzer.py`.

## 1. Scope of Analysis
All statistical calculations are performed **only on rule-valid finite observations** (`validation_status == "valid"` and finite `temperature_numeric`). Records with missing, non-numeric, non-finite (`inf`/`-inf`), duplicate, or out-of-range temperatures are excluded so that data-entry or sensor-failure artifacts do not distort summary metrics.

## 2. Descriptive Statistics

Given $n$ rule-valid temperature readings $x_1, x_2, \dots, x_n$:

- **Sample Mean**:
  $$\bar{x} = \frac{1}{n} \sum_{i=1}^{n} x_i$$
- **Range**:
  $$\text{Range} = \max(x) - \min(x)$$
- **Sample Variance & Sample Standard Deviation (`ddof=1`)**:
  $$s^2 = \frac{1}{n - 1} \sum_{i=1}^{n} (x_i - \bar{x})^2, \qquad s = \sqrt{s^2}$$
  We use **sample** variance (`ddof=1`, dividing by $n - 1$ rather than $n$) because experimental measurements represent a sample from a broader process. Dividing by $n - 1$ (Bessel's correction) provides an unbiased estimator of the population variance. When $n < 2$, $n - 1 \le 0$, so sample variance and sample standard deviation are mathematically undefined and returned as `None`.

## 3. Quartiles and Interquartile Range (IQR)

Quartiles divide the sorted valid observations into four equal parts using **linear interpolation** (`np.percentile(..., method="linear")`, NumPy's default):
- $Q_1$: 25th percentile
- $Q_2$: 50th percentile (median)
- $Q_3$: 75th percentile
- **Interquartile Range**:
  $$\text{IQR} = Q_3 - Q_1$$

### Worked Example 1 (Exact Hand Calculation)
For valid readings `[10.0, 12.0, 14.0, 16.0]` ($n = 4$):
- Mean: $(10 + 12 + 14 + 16) / 4 = 13.0\text{ °C}$
- Sample variance: $\frac{(-3)^2 + (-1)^2 + 1^2 + 3^2}{4 - 1} = \frac{20}{3} \approx 6.67\text{ °C}^2$
- Sample standard deviation: $\sqrt{20/3} \approx 2.58\text{ °C}$
- Linear quartiles: $Q_1 = 11.5\text{ °C}$, $Q_2 = 13.0\text{ °C}$, $Q_3 = 14.5\text{ °C}$
- $\text{IQR} = 14.5 - 11.5 = 3.0\text{ °C}$

### Worked Example 2 (`data/sample_measurements.csv`)
From the 26 rows in `data/sample_measurements.csv`, 4 rows fail validation rules (`-3.5°C`, `56.8°C`, missing, and exact duplicate `26.2°C`), leaving $n = 22$ rule-valid readings:
- Mean = `24.91°C`, Median ($Q_2$) = `24.90°C`
- Min = `22.40°C`, Max = `27.40°C`, Range = `5.00°C`
- Sample variance = `2.30°C²`, Sample standard deviation = `1.52°C`
- $Q_1 = 23.775\text{ °C}$, $Q_3 = 26.15\text{ °C}$, $\text{IQR} = 2.375\text{ °C}$
- Tukey fences: $[20.2125\text{ °C}, 29.7125\text{ °C}]$ → `0` statistical outliers.

## 4. Tukey IQR Outlier Detection

Potential statistical outliers are identified among rule-valid readings using Tukey's fences:
$$\text{Lower fence} = Q_1 - 1.5 \times \text{IQR}$$
$$\text{Upper fence} = Q_3 + 1.5 \times \text{IQR}$$

Any rule-valid reading $x_i$ with $x_i < \text{Lower fence}$ or $x_i > \text{Upper fence}$ is marked as a **potential statistical outlier**.

### Why Statistical Outliers Are Not Automatically Invalid
- **Rule-based validation failure** means a reading violates a hard domain/assessment rule (e.g., outside $0\text{–}50\text{ °C}$, missing, or duplicated).
- **Statistical outlier** means a reading is unusual relative to the rest of the valid distribution. It may reflect a genuine physical event (e.g., a sudden thermal spike) rather than an error, so `validation_status` remains `"valid"` and the outlier flag is strictly informational.

## 5. Edge-Case Handling & Limitations
- **No valid data ($n = 0$)**: `analysis_possible` is `False`; all numeric metrics return `None` and outlier detection returns `status = "no_valid_data"`.
- **Single valid reading ($n = 1$)**: Mean, min, max, and quartiles equal the single value; `variance` and `std` are `None` (undefined for $n < 2$).
- **Small datasets ($n < 4$, `min_observations = 4`)**: IQR outlier detection is skipped (`status = "insufficient_observations"`) because quartiles on 1–3 points are too unstable to define reliable fences.
- **Zero IQR ($\text{IQR} = 0$)**: When 50%+ of valid observations share the exact same value, $\text{IQR} = 0$ and the fences collapse to $[Q_1, Q_3]$. Outlier detection is skipped (`status = "zero_iqr"`) to avoid misleadingly flagging minor normal variations.
- **Distribution assumption**: Tukey fences are non-parametric (they do not assume normality), but they are most informative for unimodal distributions with $n \ge 4$ and $\text{IQR} > 0$.
