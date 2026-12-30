# Animall Data Analyst Assignment — Analysis Notes

This note explains how to read the SQL analysis, public dashboard, presentation, and exported results. It is intended as a reviewer-friendly companion to the project deliverables.

**Public dashboard:** [Open the live Streamlit dashboard](https://animall-data-analyst-2wfjqjzh9ohyifbzkpn9ba.streamlit.app/)

## Project links

- [SQL analysis](./sql/animall_analysis.sql)
- [Interactive dashboard source](./dashboard/app.py)
- [One-page executive dashboard PDF](./outputs/Animall_Executive_Dashboard.pdf)
- [Detailed dashboard reference PDF](./outputs/Animall_Detailed_Reference.pdf)
- [Six-slide management presentation](./outputs/Animall_Management_Presentation.pdf)
- [One-page data and methodology notes PDF](./outputs/analysis_notes.pdf)
- [Aggregated dashboard inputs](./outputs/dashboard_data/)

## Executive readout

The supplied data covers 7 September through 9 December 2026. The final signup week is partial, so the conversion decline comparison uses complete weeks only.

| Metric | Result | Interpretation |
|---|---:|---|
| Clean signups | 77,025 | Internal/test accounts excluded |
| Paid users | 6,819 | At least one successful or refunded payment |
| Signup-to-paid conversion | 8.85% | Paid users divided by clean signups |
| Net revenue | ₹31.84 lakh | Successful payment value; refunded transactions are excluded |
| Recorded marketing spend | ₹19.11 lakh | Spend represented in the supplied marketing data |
| Net revenue / recorded spend | 1.67x | Includes organic revenue; not a paid-only ROAS |
| Paid-media ROAS | 1.15x | Attributed paid-channel revenue divided by paid-channel spend |

## Conversion diagnosis

- Signup-to-paid conversion was **13.92%** for the week beginning 5 October and **3.61%** for the latest complete week beginning 30 November: a decline of **10.31 percentage points** (about 74% relative). The partial week beginning 7 December is **1.21%** and should not be compared as a complete week.
- A symmetric decomposition attributes **−2.75 pp** to channel mix and **−7.56 pp** to lower conversion within channels. This identifies where to investigate; it does not establish a cause.
- The app-version decomposition is **−6.44 pp** mix and **−3.87 pp** within-version. The mix includes users with `Unknown` version attribution, so it is also a coverage signal—not proof that a release caused the decline.
- RAM-tier conversion also declined across the same complete-week comparison: high **15.27% → 4.97%**, mid **14.41% → 4.22%**, and low **13.01% → 2.64%**. The pattern is broad rather than isolated to one RAM tier.
- The event funnel reports 77,025 signups, 64,288 listing viewers, 37,637 seller contacts, 25,812 paywall viewers, 8,669 payment starters, and 6,819 paid users. Check instrumentation and step-by-step drop-off alongside the cohort and segment trends.

## Marketing recommendation

The proposed **₹3,00,000 incremental budget** is staged toward the campaigns with the strongest observed paid-user economics:

| Campaign | Incremental allocation | Historical CAC | Historical ROAS |
|---|---:|---:|---:|
| Referral / in-app | ₹1,50,000 | ₹104 | 4.23x |
| Google UAC 2 | ₹1,00,000 | ₹244 | 1.92x |
| Google UAC 1 | ₹50,000 | ₹270 | 1.75x |
| Meta and influencer campaigns | ₹0 incremental | Higher CAC / lower ROAS | Review before scaling |

Release the budget in weekly tranches. Reassess using marginal paid-user CAC, net revenue, and a holdout or other incrementality check. Historical attributed performance may not persist as spend increases.

## Paywall experiment

| Measure | Variant A | Variant B |
|---|---:|---:|
| Assigned users | 3,011 | 3,009 |
| Paid conversion | 29.72% | 37.59% |
| Net revenue per assigned user | ₹143.11 | ₹111.01 |
| Refund rate | 1.63% | 1.79% |

Variant B's conversion lift is **7.86 pp** (95% interval: **5.48–10.24 pp**, two-proportion z-test *p* ≈ **1.1 × 10⁻¹⁰**). Variant A has higher net revenue per assigned user. **Decision: continue the experiment and evaluate revenue and retention; do not roll out B solely on conversion.**

## Data preparation and metric definitions

- The cleaning flow excludes 140 internal/test accounts, normalizes state-name variants, and resolves duplicated event IDs, gateway transaction IDs, and repeat experiment assignments.
- Payment timestamps are analyzed in IST. Weekly periods start Monday and run through Sunday.
- A paid user has at least one successful or refunded payment. Refunded users remain in the paid-user count, while refunded transactions are excluded from net revenue.
- Signup-to-paid conversion is paid users divided by clean signups. Campaign CAC is campaign spend divided by attributed paid users.
- “Net revenue / recorded spend” includes organic revenue in the numerator. Paid-media ROAS uses paid-channel revenue and paid-channel spend only; use the latter to evaluate paid media.

## Recommended next steps

1. Validate signup, app-version, and payment event coverage around the conversion break, especially the growing `Unknown` app-version group.
2. Compare release and device cohorts with instrumentation, crash, latency, and payment-failure data before attributing the decline to a product change.
3. Keep the paywall test open long enough to compare net revenue and retention, not conversion alone.
4. Scale the proposed marketing allocation gradually and change it when marginal economics or an incrementality test no longer support the baseline.

## Reproducibility and public access

The dashboard and aggregate tables are public in this repository. The source CSVs and row-level cleaned records are deliberately not published because they contain user-level identifiers. To rerun the full cleaning and SQL pipeline, obtain the authorized source CSVs separately and place them in `data/`; see the [README setup instructions](./README.md). The hosted dashboard runs from the committed aggregate tables and does not require those private source files.
