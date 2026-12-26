import numpy as np
import pandas as pd


def features(frame):
    reference = frame.previous_average.where(frame.previous_count > 0, 65).clip(lower=1)
    return pd.DataFrame(
        {
            "amount": np.log1p(frame.amount),
            "spend_ratio": frame.amount / reference,
            "recent_spend_ratio": frame.recent_spend / reference,
            "velocity": frame.velocity,
            "merchant_diversity": frame.diversity,
            "seconds_since": np.log1p(frame.seconds_since.astype(float)),
            "device_novelty": 1 - frame.device_familiar.astype(int),
            "new_merchant": 1 - frame.merchant_known.astype(int),
            "merchant_risk": frame.merchant_risk,
            "region_change": (frame.region != frame.home_region).astype(int),
            "ip_mismatch": (frame.region != frame.ip_region).astype(int),
            "account_days": frame.account_age,
            "chargeback_rate": frame.chargebacks / (1 + frame.previous_count),
            "web": (frame.channel == "Web").astype(int),
        }
    ).astype(float)


def dataset(path):
    frame = pd.read_csv(path, parse_dates=["timestamp"])
    if (
        len(frame) < 100
        or frame.transaction_id.duplicated().any()
        or not frame.timestamp.is_monotonic_increasing
        or frame.timestamp.duplicated().any()
    ):
        raise ValueError("Expected at least 100 ordered unique events")
    if (
        not frame.fraud_label.isin([0, 1]).all()
        or not frame.amount.gt(0).all()
        or not frame.merchant_risk.between(0, 1).all()
    ):
        raise ValueError("Invalid labels, amounts or merchant risk")
    grouped = frame.groupby("customer_id")
    if not frame.previous_count.equals(grouped.cumcount()):
        raise ValueError("Invalid prior counts")
    elapsed = grouped.timestamp.diff().dt.total_seconds()
    means = (grouped.amount.cumsum() - frame.amount) / frame.previous_count.clip(lower=1)
    if not np.allclose(means, frame.previous_average, atol=0.00501) or not np.allclose(
        elapsed, frame.seconds_since, equal_nan=True
    ):
        raise ValueError("History contains current or future data")
    if not np.isfinite(features(frame).drop(columns="seconds_since")).all().all():
        raise ValueError("Invalid features")
    return frame


def public(row):
    return {
        key: value
        for key, value in row.items()
        if key not in ("fraud_label", "scenario", "dispute")
    }
