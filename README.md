# Animall Data Analyst Assignment

This project analyzes signup, event, payment, paywall, and marketing data with DuckDB SQL, Python, Streamlit, and PDF reporting.

**Live dashboard:** [Open the public Streamlit app](https://animall-data-analyst-2wfjqjzh9ohyifbzkpn9ba.streamlit.app/)
**Reviewer notes:** [Read the analysis notes](./ANALYSIS_NOTES.md)

## Deliverables

- `sql/animall_analysis.sql`: executable DuckDB analysis
- `dashboard/app.py`: one-page executive dashboard
- `Download one-page dashboard`: executive PDF with KPI strip, conversion trend, quantified driver decomposition, funnel, segment comparisons, budget recommendation, and experiment decision
- `Download detailed reference`: optional multi-page PDF with the broader chart and table detail
- Marketing section includes platform installs, actual signups, install/signup costs, paid users, CAC, revenue, ROAS, and scale/hold/reduce actions
- `outputs/Animall_Management_Presentation.pdf`: six-slide management presentation
- `outputs/analysis_notes.pdf`: one-page data and methodology notes
- `outputs/dashboard_data/`: SQL and validation outputs used by the dashboard
- `scripts/`: profiling, cleaning, SQL execution, and report generation

## Setup

1. Create a virtual environment.
2. Install dependencies:
   ```powershell
   python -m pip install -r requirements.txt
   ```
3. Place the five source CSVs in `data/`. They are intentionally excluded from GitHub because they contain user-level identifiers. The published dashboard uses the included aggregate tables in `outputs/dashboard_data/`.

## Execute

```powershell
python run_project.py
python -m streamlit run dashboard/app.py
```

To run the SQL independently from the project directory:

```powershell
python -c "import duckdb; con=duckdb.connect('animall.duckdb'); con.execute(open('sql/animall_analysis.sql', encoding='utf-8').read()); print(con.execute('SELECT * FROM executive_summary').fetchdf())"
```

## Deploy the dashboard

The dashboard is configured for Streamlit Community Cloud. Connect the GitHub repository, choose the `main` branch, and set the app file to `dashboard/app.py`. The aggregate dashboard tables are committed so the hosted app can start without access to the private source CSVs.

## Metric definitions

- A paid user has at least one successful or refunded payment.
- Net revenue includes successful payments and excludes refunded payments.
- Conversion is paid users divided by signups.
- Weeks run Monday through Sunday in IST.
- Payment UTC timestamps are converted to IST before analysis.
- App 6.2, 6.1, and 6.0 conversion is attributed from the earliest app event, with payment fallback.

## 45-minute interview explanation

1. **Data quality (5–7 minutes):** explain internal-account exclusion, state normalization, event and gateway deduplication, and paywall assignment deduplication.
2. **SQL (8–10 minutes):** trace `users_clean`, `payments_clean`, `user_payments`, funnel CTEs, marketing joins, and the A/B table.
3. **Conversion (8–10 minutes):** show weekly drop-off, early-versus-late period, channel mix, app version, RAM, and funnel evidence.
4. **Marketing (5–7 minutes):** distinguish platform-reported installs from registrations and paid-user CAC from nominal install cost.
5. **Experiment (5–7 minutes):** explain the two-proportion z-test, Wilson intervals, lift CI, and why revenue quality matters.
6. **Limitations and actions (5 minutes):** distinguish correlation from causation and explain the next experiments.

## Key assumptions

- Missing states are retained as `Unknown`.
- The first row for a duplicated event or gateway transaction is retained.
- The earliest paywall assignment is retained for repeated users.
- Marketing attribution is limited to campaign/channel consistency in the supplied files.
- Organic is reported with no paid marketing spend.

