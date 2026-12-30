import json
import sys
from pathlib import Path

import duckdb
import pandas as pd
from scipy.stats import norm
from statsmodels.stats.proportion import proportions_ztest, proportion_confint


BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "outputs" / "dashboard_data"


def wilson_ci(successes: int, trials: int) -> tuple[float, float]:
    low, high = proportion_confint(successes, trials, alpha=0.05, method="wilson")
    return float(low), float(high)


def run() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(BASE / "animall.duckdb"))
    sql = (BASE / "sql" / "animall_analysis.sql").read_text(encoding="utf-8")
    con.execute(sql)

    tables = [
        "executive_summary",
        "weekly_conversion",
        "weekly_channel_conversion",
        "weekly_ram_conversion",
        "weekly_app_conversion",
        "channel_conversion",
        "state_conversion",
        "ram_conversion",
        "app_version_conversion",
        "funnel",
        "marketing_channel",
        "paid_media_summary",
        "campaign_performance",
        "paywall_experiment",
        "paywall_randomization_balance",
        "user_payments",
        "period_channel_conversion",
        "period_ram_conversion",
        "period_app_conversion",
        "conversion_channel_decomposition",
        "conversion_app_decomposition",
    ]
    exports = {}
    for table in tables:
        df = con.execute(f"SELECT * FROM {table}").fetchdf()
        df.to_csv(OUT / f"{table}.csv", index=False)
        exports[table] = df

    weekly = exports["weekly_conversion"]
    weekly["week_start"] = pd.to_datetime(weekly["week_start"], utc=True)

    early = weekly[weekly["week_start"] == pd.Timestamp("2026-10-05", tz="UTC")]
    late_complete = weekly[weekly["week_start"] == pd.Timestamp("2026-11-30", tz="UTC")]
    latest = weekly[weekly["week_start"] == pd.Timestamp("2026-12-07", tz="UTC")]
    early_pct = float(early["conversion_pct"].iloc[0]) if not early.empty else None
    late_pct = float(late_complete["conversion_pct"].iloc[0]) if not late_complete.empty else None
    latest_partial_pct = float(latest["conversion_pct"].iloc[0]) if not latest.empty else None
    absolute_decline = early_pct - late_pct if early_pct is not None and late_pct is not None else None
    relative_decline = 100 * absolute_decline / early_pct if early_pct else None

    exp = exports["paywall_experiment"].set_index("variant")
    a = exp.loc["A"]
    b = exp.loc["B"]
    count_a, count_b = int(a["assigned_users"]), int(b["assigned_users"])
    paid_a, paid_b = int(a["paid_users"]), int(b["paid_users"])
    rate_a, rate_b = paid_a / count_a, paid_b / count_b
    absolute_lift = rate_b - rate_a
    relative_lift = absolute_lift / rate_a if rate_a else None
    z_stat, p_value = proportions_ztest([paid_b, paid_a], [count_b, count_a])
    ci_a = wilson_ci(paid_a, count_a)
    ci_b = wilson_ci(paid_b, count_b)
    se_diff = (rate_a * (1 - rate_a) / count_a + rate_b * (1 - rate_b) / count_b) ** 0.5
    lift_low = absolute_lift - norm.ppf(0.975) * se_diff
    lift_high = absolute_lift + norm.ppf(0.975) * se_diff

    experiment_stats = {
        "A": {
            "assigned_users": count_a,
            "paid_users": paid_a,
            "conversion_pct": round(100 * rate_a, 2),
            "ci95_low_pct": round(100 * ci_a[0], 2),
            "ci95_high_pct": round(100 * ci_a[1], 2),
            "net_revenue_per_assigned": float(a["net_revenue_per_assigned"]),
            "refund_rate_pct": float(a["refund_rate_pct"]),
        },
        "B": {
            "assigned_users": count_b,
            "paid_users": paid_b,
            "conversion_pct": round(100 * rate_b, 2),
            "ci95_low_pct": round(100 * ci_b[0], 2),
            "ci95_high_pct": round(100 * ci_b[1], 2),
            "net_revenue_per_assigned": float(b["net_revenue_per_assigned"]),
            "refund_rate_pct": float(b["refund_rate_pct"]),
        },
        "absolute_lift_pct_points": round(100 * absolute_lift, 2),
        "relative_lift_pct": round(100 * relative_lift, 2) if relative_lift is not None else None,
        "lift_ci95_low_pct_points": round(100 * lift_low, 2),
        "lift_ci95_high_pct_points": round(100 * lift_high, 2),
        "z_stat": round(float(z_stat), 4),
        "p_value": float(p_value),
    }
    (OUT / "experiment_stats.json").write_text(
        json.dumps(experiment_stats, indent=2), encoding="utf-8"
    )

    summary = exports["executive_summary"].iloc[0].to_dict()
    summary["paid_channel_roas"] = float(
        exports["paid_media_summary"].iloc[0]["paid_channel_roas"]
    )
    summary.update({
        "early_october_conversion_pct": early_pct,
        "latest_complete_week_conversion_pct": late_pct,
        "latest_partial_week_conversion_pct": latest_partial_pct,
        "absolute_decline_pp": absolute_decline,
        "relative_decline_pct": relative_decline,
    })
    (OUT / "analysis_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")

    channel_decomposition = exports["conversion_channel_decomposition"].iloc[0].to_dict()
    app_decomposition = exports["conversion_app_decomposition"].iloc[0].to_dict()
    if abs(
        float(channel_decomposition["mix_effect_pp"])
        + float(channel_decomposition["within_channel_effect_pp"])
        - float(channel_decomposition["total_change_pp"])
    ) > 0.02:
        raise RuntimeError("Channel mix decomposition does not reconcile to total change.")
    if abs(
        float(app_decomposition["mix_effect_pp"])
        + float(app_decomposition["within_version_effect_pp"])
        - float(app_decomposition["total_change_pp"])
    ) > 0.02:
        raise RuntimeError("App-version decomposition does not reconcile to total change.")
    driver_summary = {
        "comparison": "Signup week 2026-10-05 versus latest complete signup week 2026-11-30",
        "channel": channel_decomposition,
        "app_version_including_unknown": app_decomposition,
        "app_version_caveat": (
            "The mix effect includes Unknown version assignment. This is a measurement-coverage signal, "
            "not evidence that an app release caused the change."
        ),
    }
    (OUT / "conversion_driver_summary.json").write_text(
        json.dumps(driver_summary, indent=2, default=str), encoding="utf-8"
    )

    # Incremental allocation is a recommendation, not an observed result.
    # The evidence and staged-release condition are persisted with the calculated outputs.
    recommendation = {
        "incremental_budget_inr": 300000,
        "allocation": [
            {"campaign_id": "REF_IN_APP", "amount_inr": 150000, "reason": "Best observed CAC and ROAS; release in measured tranches."},
            {"campaign_id": "G_UAC_2", "amount_inr": 100000, "reason": "Best-performing paid-media campaign by observed ROAS."},
            {"campaign_id": "G_UAC_1", "amount_inr": 50000, "reason": "Paid conversion and ROAS exceed Meta and influencer campaigns."},
        ],
        "incremental_hold_inr": {
            "INF_REELS": 0,
            "M_BUYER": 0,
            "M_SELLER": 0,
        },
        "review_condition": (
            "Release in weekly tranches; compare marginal paid-user CAC and net revenue to the observed "
            "campaign baseline. Change allocation if performance degrades or a holdout shows weak incrementality."
        ),
        "caveat": "Historical attributed performance does not guarantee that added spend will scale at the same efficiency.",
    }
    (OUT / "budget_recommendation.json").write_text(
        json.dumps(recommendation, indent=2), encoding="utf-8"
    )

    paid_count = con.execute(
        "SELECT SUM(is_paid) FROM user_payments"
    ).fetchone()[0]
    payment_paid_reconcile = con.execute(
        "SELECT COUNT(DISTINCT user_id) FROM payments_clean WHERE status IN ('success','refunded')"
    ).fetchone()[0]
    if int(paid_count) != int(payment_paid_reconcile):
        raise RuntimeError(
            f"Paid-user reconciliation failed: SQL={paid_count}, payment={payment_paid_reconcile}"
        )

    checks = {
        "paid_user_reconciliation": {
            "user_payments_count": int(paid_count),
            "distinct_successful_or_refunded_payment_users": int(payment_paid_reconcile),
            "passed": int(paid_count) == int(payment_paid_reconcile),
        },
        "marketing_spend_reconciliation": {
            "marketing_table_spend": float(con.execute("SELECT SUM(spend_inr) FROM marketing_clean").fetchone()[0]),
            "source_spend": float(pd.read_csv(BASE / "data" / "marketing_spend.csv")["spend_inr"].sum()),
        },
        "experiment_variant_counts": exp[["assigned_users", "paid_users"]].to_dict("index"),
    }
    (OUT / "validation_checks.json").write_text(json.dumps(checks, indent=2), encoding="utf-8")
    con.close()
    print(json.dumps({"summary": summary, "experiment": experiment_stats, "checks": checks}, indent=2, default=str))
    return {"summary": summary, "experiment": experiment_stats, "checks": checks}


if __name__ == "__main__":
    run()
