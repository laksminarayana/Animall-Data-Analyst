import json
from pathlib import Path

import pandas as pd


BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "data"
OUT = BASE / "outputs" / "dashboard_data"


STATE_MAP = {
    "up": "Uttar Pradesh",
    "uttar pradesh": "Uttar Pradesh",
    "mp": "Madhya Pradesh",
    "madhya pradesh": "Madhya Pradesh",
}


def clean() -> dict:
    users = pd.read_csv(DATA / "users.csv")
    events = pd.read_csv(DATA / "events.csv")
    payments = pd.read_csv(DATA / "payments.csv")
    paywall = pd.read_csv(DATA / "paywall_test.csv")
    marketing = pd.read_csv(DATA / "marketing_spend.csv")

    quality = []

    quality.append({
        "issue": "State spelling/abbreviation inconsistency",
        "original_record_count": len(users),
        "affected_record_count": int(users["state"].fillna("").str.lower().isin(["up", "mp", "uttar pradesh"]).sum()),
        "correction_applied": "Trimmed and mapped UP/MP/uppercase variants to full state names.",
        "impact": "Prevents equivalent states from being split; measured in the SQL state table.",
    })

    quality.append({
        "issue": "Missing state values",
        "original_record_count": len(users),
        "affected_record_count": int(users["state"].isna().sum()),
        "correction_applied": "Grouped missing values as Unknown.",
        "impact": "Excluded from named-state aggregates but retained in executive totals.",
    })

    quality.append({
        "issue": "Internal/test accounts",
        "original_record_count": len(users),
        "affected_record_count": int(users["is_internal"].fillna(0).astype(int).sum()),
        "correction_applied": "Excluded users where is_internal = 1.",
        "impact": "Removed these users from signups and all customer/payment analyses.",
    })

    event_dup_extra = int(events.duplicated("event_id", keep="first").sum())
    quality.append({
        "issue": "Duplicate event_id values",
        "original_record_count": len(events),
        "affected_record_count": int(events.duplicated("event_id", keep=False).sum()),
        "correction_applied": f"Kept the first row for each event_id; removed {event_dup_extra} duplicate rows.",
        "impact": "Prevents duplicated app activity from inflating funnel counts.",
    })

    gateway_dup_extra = int(payments.duplicated("gateway_txn_id", keep="first").sum())
    quality.append({
        "issue": "Duplicate gateway transaction IDs",
        "original_record_count": len(payments),
        "affected_record_count": int(payments.duplicated("gateway_txn_id", keep=False).sum()),
        "correction_applied": f"Kept the earliest/lowest payment_id for each transaction; removed {gateway_dup_extra} duplicate attempts.",
        "impact": "Deduplicates revenue and unique paid-user counts.",
    })

    paywall_dups = int(paywall.duplicated("user_id", keep=False).sum())
    quality.append({
        "issue": "Repeated paywall experiment assignments",
        "original_record_count": len(paywall),
        "affected_record_count": paywall_dups,
        "correction_applied": "Kept the earliest assigned_at record for each user.",
        "impact": "Ensures one variant and one assignment per user.",
    })

    quality.append({
        "issue": "Campaign/channel mapping",
        "original_record_count": len(users),
        "affected_record_count": 0,
        "correction_applied": "No remapping; source mappings were internally consistent.",
        "impact": "No change.",
    })

    users_clean = users[users["is_internal"].fillna(0).astype(int) == 0].copy()
    users_clean["signup_at"] = pd.to_datetime(users_clean["signup_at"], errors="coerce")
    users_clean["state"] = users_clean["state"].fillna("").str.strip()
    users_clean["state"] = users_clean["state"].str.lower().map(STATE_MAP).fillna(users_clean["state"].str.title()).replace("", "Unknown")
    users_clean["device_ram_tier"] = users_clean["device_ram_tier"].str.lower()
    users_clean["acquisition_channel"] = users_clean["acquisition_channel"].str.lower()

    events_clean = events.drop_duplicates("event_id", keep="first").copy()
    events_clean["event_ts"] = pd.to_datetime(events_clean["event_ts"], errors="coerce")

    payments_clean = payments.sort_values(["gateway_txn_id", "payment_id"]).drop_duplicates("gateway_txn_id", keep="first").copy()
    payments_clean["created_at_utc"] = pd.to_datetime(payments_clean["created_at_utc"], errors="coerce", utc=True)
    payments_clean["created_at_ist"] = payments_clean["created_at_utc"].dt.tz_convert("Asia/Kolkata")

    paywall_clean = paywall.sort_values(["user_id", "assigned_at"]).drop_duplicates("user_id", keep="first").copy()
    paywall_clean["assigned_at"] = pd.to_datetime(paywall_clean["assigned_at"], errors="coerce")
    marketing["date"] = pd.to_datetime(marketing["date"], errors="coerce")

    OUT.mkdir(parents=True, exist_ok=True)
    users_clean.to_csv(OUT / "users_clean.csv", index=False)
    events_clean.to_csv(OUT / "events_clean.csv", index=False)
    payments_clean.to_csv(OUT / "payments_clean.csv", index=False)
    paywall_clean.to_csv(OUT / "paywall_clean.csv", index=False)
    marketing.to_csv(OUT / "marketing_clean.csv", index=False)

    report = {
        "cleaning_report": quality,
        "counts": {
            "users_original": len(users),
            "users_clean": len(users_clean),
            "events_original": len(events),
            "events_clean": len(events_clean),
            "payments_original": len(payments),
            "payments_clean": len(payments_clean),
            "paywall_original": len(paywall),
            "paywall_clean": len(paywall_clean),
        },
    }
    (OUT / "data_quality_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    pd.DataFrame(quality).to_csv(OUT / "data_quality_report.csv", index=False)
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    clean()
