"""Chronological synthetic ledger. Only this module and offline training see outcomes."""

import argparse
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

REGIONS = ["North", "South", "West", "East", "Central"]
CATEGORIES = ["Retail", "Travel", "Grocery", "Electronics", "Dining", "Digital", "Fuel"]
SCENARIOS = [
    "account takeover",
    "stolen device",
    "card testing",
    "velocity",
    "travel",
    "new merchant",
    "coordinated",
    "mimic",
]
DEFAULT = Path("data/generated")


def history(rows, instant):
    last = rows[-1] if rows else None
    recent = [x for x in rows if (instant - x["timestamp"]).total_seconds() <= 3600]
    return dict(
        previous_count=len(rows),
        previous_average=round(sum(x["amount"] for x in rows) / max(1, len(rows)), 2),
        seconds_since=(instant - last["timestamp"]).total_seconds() if last else None,
        chargebacks=sum(x["dispute"] for x in rows),
        velocity=len(recent),
        recent_spend=round(sum(x["amount"] for x in recent), 2),
        diversity=len({x["merchant_id"] for x in recent}),
    )


def generate(size=30000, seed=42, fraud_rate=0.035, customers=500, merchants=140, devices=900):
    if min(size, customers, merchants, devices) < 1 or not 0 <= fraud_rate <= 1:
        raise ValueError("Positive counts and a rate between 0 and 1 are required")
    rng = random.Random(seed)
    choose = rng.choice
    start = datetime(2025, 1, 1)
    clients = [
        dict(
            id=f"CU{i:04}",
            region=choose(REGIONS),
            opened=start - timedelta(days=rng.randint(1, 1500)),
        )
        for i in range(customers)
    ]
    shops = [
        dict(id=f"ME{i:04}", category=choose(CATEGORIES), risk=round(rng.betavariate(1.2, 4), 3))
        for i in range(merchants)
    ]
    hardware = [dict(id=f"DV{i:04}", owner=clients[i % customers]["id"]) for i in range(devices)]
    profiles = [(rng.uniform(15, 150), rng.choices(shops, k=7)) for _ in clients]
    past = [[] for _ in clients]
    positives = set(rng.sample(range(size), round(size * fraud_rate)))
    rows = []
    instant = start
    for i in range(size):
        instant += timedelta(seconds=rng.randint(30, 300))
        fraud = i in positives
        # Legitimate lookalikes exercise the same mechanisms, at lower frequency.
        behavior = choose(SCENARIOS) if fraud or rng.random() < 0.045 else "routine"
        j = rng.randrange(customers)
        if rows and (behavior in ("velocity", "card testing") or rng.random() < 0.05):
            j = int(rows[-1]["customer_id"][2:])
        customer = clients[j]
        base, favorites = profiles[j]
        old = past[j]
        shop = choose(favorites) if rng.random() < 0.78 else choose(shops)
        amount = rng.lognormvariate(0, 0.83) * base
        device = hardware[j % devices] if rng.random() < 0.92 else choose(hardware)
        region = customer["region"] if rng.random() < 0.94 else choose(REGIONS)
        if behavior in ("account takeover", "coordinated"):
            device = choose(hardware[:5] if behavior == "coordinated" else hardware)
            amount *= rng.uniform(1, 5)
        if behavior in ("travel", "account takeover") or (
            behavior == "stolen device" and rng.random() < 0.5
        ):
            region = choose(REGIONS)
        if behavior == "new merchant":
            shop = choose([s for s in shops if s not in favorites] or shops)
            amount *= rng.uniform(2, 8)
        if behavior == "card testing":
            amount = rng.uniform(0.3, 6)
        if behavior in ("coordinated", "stolen device") and rng.random() < 0.65:
            shop = max(rng.choices(shops, k=6), key=lambda s: s["risk"])
        row = dict(
            transaction_id=f"TX{i + 1:07}",
            customer_id=customer["id"],
            merchant_id=shop["id"],
            merchant_category=shop["category"],
            amount=round(max(0.01, amount), 2),
            currency="USD",
            timestamp=instant,
            device_id=device["id"],
            channel=choose(["App", "Web", "POS"]),
            home_region=customer["region"],
            region=region,
            ip_region=region if rng.random() > 0.08 else choose(REGIONS),
            account_age=(instant - customer["opened"]).days,
            device_familiar=any(t["device_id"] == device["id"] for t in old),
            merchant_known=any(t["merchant_id"] == shop["id"] for t in old),
            merchant_risk=shop["risk"],
            **history(old, instant),
        )
        rows.append(
            {**row, "fraud_label": int(fraud), "scenario": behavior if fraud else "legitimate"}
        )
        old.append(
            {**row, "dispute": int(rng.random() < 0.006 + 0.02 * shop["risk"] + 0.23 * fraud)}
        )
    return pd.DataFrame(rows), dict(
        customers=clients,
        merchants=shops,
        devices=hardware,
        disputes=[r["transaction_id"] for group in past for r in group if r["dispute"]],
    )


def save(output=DEFAULT, **kwargs):
    frame, relations = generate(**kwargs)
    output.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output / "transactions.csv", index=False)
    (output / "entities.json").write_text(json.dumps(relations, default=str))
    print(len(frame), frame.fraud_label.sum(), output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name, value in dict(
        size=30000,
        seed=42,
        fraud_rate=0.035,
        customers=500,
        merchants=140,
        devices=900,
        output=DEFAULT,
    ).items():
        parser.add_argument("--" + name.replace("_", "-"), type=type(value), default=value)
    save(**vars(parser.parse_args()))
