# DataClinic 2.1

[Interactive sample](https://endfr1.github.io/dataclinic/) · [Example PDF](docs/report.pdf) · [Synthetic orders](orders.csv)

Open a CSV, check which rows need attention and compare cleanup rules before saving a copy. The local app uses pandas for checks, Plotly for charts and ReportLab for PDF exports.

## What changes in the sample?

The score is the share of rows with no flags, rounded to one decimal place. Multiple issues on the same row count once. On the synthetic orders, removing duplicates and filling numeric gaps with medians changes the score from 75.0 (186 of 248) to 91.7 (220 of 240). The 20 remaining flagged rows deserve review. A higher score does not establish that imputation is appropriate.

The public demo shows one square per order. Switch either cleanup rule to see how many orders still need attention. The squares are grouped by outcome, so their positions do not correspond to row numbers. Only the local app processes new files. It also exports CSV, JSON and a one-page before/after PDF.

## Optional local AI

Run Ollama with qwen3.5:4b-q4_K_M or qwen3.5:9b-q4_K_M installed. Choose AI insights and generate a review. Only aggregate counts and the score go to the local model. Responses never modify data. The audit works without Ollama.

## Docker

    docker build -t dataclinic .
    docker run --rm -p 127.0.0.1:8501:8501 dataclinic

Open http://127.0.0.1:8501. Container AI requires an Ollama instance reachable through host.docker.internal. Use native Python if the host only accepts loopback requests. GitHub Actions runs pytest, builds the image and checks the container health endpoint.

## Run

Windows users with Python 3.14 and uv can double-click Start.cmd. The first launch installs the pinned dependencies. Alternatively, run these commands from this directory in a Python 3.14 virtual environment.

    python -m pip install -r requirements.txt
    python -m streamlit run app.py --server.port 8533
    python -m pytest -q

Open http://127.0.0.1:8533. The default dataset is synthetic. Its 248 orders include 8 duplicate rows, 49 blank cells, 4 nonnumeric delivery times and 7 unusual revenue values.

## Walkthrough

1. Filter Flagged rows by type conflict and check delivery_days.
2. Compare units and revenue in Correlations. Pearson coefficients use at least three valid pairs.
3. Under Clean & export, trim whitespace, remove duplicates and select delivery_days for median filling. Review the edits. Expect 240 rows and four unresolved text values.
4. Download the cleaned CSV and JSON audit. Clear the upload to restore the example.

## Scope

Up to 10 MB, 150 columns and 500,000 cells. Use unique headers. Choose a delimiter manually if detection fails. Blank or whitespace-only fields are normalized to missing on import. Literal NA remains text. Exports are UTF-8 with BOM, comma-delimited and preserve formula-like strings. Do not open untrusted data in spreadsheet programs.

A column with at least 80% parseable nonblank numbers is treated as numeric unless it contains leading-zero integer codes. Numeric identifiers may still be classified as measurements. Dates and category spelling are not validated. Outlier checks use 1.5 times the interquartile range beyond either quartile with at least four values. Review statistical flags before changing data.

Cleaning runs on a copy in this order — trim, keep the first matching row, then fill selected blanks with the median of remaining finite values. Outliers and type conflicts are never explicitly corrected. Uploaded files are processed locally without a database. The report contains the filename, field names, aggregate metrics and correlations.

