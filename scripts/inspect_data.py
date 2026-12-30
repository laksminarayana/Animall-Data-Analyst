import json
from pathlib import Path

import pandas as pd


BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "data"


def duplicate_gateway_transactions(payments: pd.DataFrame) -> int:
    return int(payments.duplicated("gateway_txn_id", keep=False).sum())


def inspect() -> dict:
    users = pd.read_csv(DATA / "users.csv")
    events = pd.read_csv(DATA / "events.csv")
    payments = pd.read_csv(DATA / "payments.csv")
    paywall = pd.read_csv(DATA / "paywall_test.csv")
    marketing = pd.read_csv(DATA / "marketing_spend.csv")

    report = {
        "users": {
            "rows": len(users),
            "missing": users.isna().sum().to_dict(),
            "duplicate_rows": int(users.duplicated().sum()),
            "internal_accounts": int(users["is_internal"].fillna(0).astype(int).sum()),
            "state_values": users["state"].value_counts(dropna=False).to_dict(),
            "channel_values": users["acquisition_channel"].value_counts(dropna=False).to_dict(),
        },
        "events": {
            "rows": len(events),
            "missing": events.isna().sum().to_dict(),
            "duplicate_rows": int(events.duplicated().sum()),
            "duplicate_event_ids": int(events.duplicated("event_id", keep=False).sum()),
            "event_values": events["event_name"].value_counts().to_dict(),
        },
        "payments": {
            "rows": len(payments),
            "missing": payments.isna().sum().to_dict(),
            "duplicate_rows": int(payments.duplicated().sum()),
            "duplicate_gateway_rows": duplicate_gateway_transactions(payments),
            "gateway_duplicate_ids": int(payments["gateway_txn_id"].duplicated().sum()),
            "status_values": payments["status"].value_counts().to_dict(),
            "plan_values": payments["plan"].value_counts().to_dict(),
        },
        "paywall_test": {
            "rows": len(paywall),
            "missing": paywall.isna().sum().to_dict(),
            "duplicate_rows": int(paywall.duplicated().sum()),
            "duplicate_user_rows": int(paywall.duplicated("user_id", keep=False).sum()),
            "variant_values": paywall["variant"].value_counts().to_dict(),
        },
        "marketing_spend": {
            "rows": len(marketing),
            "missing": marketing.isna().sum().to_dict(),
            "duplicate_rows": int(marketing.duplicated().sum()),
        },
    }

    out = BASE / "outputs" / "data_profile.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    inspect()
