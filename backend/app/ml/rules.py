"""Frozen baselines. Labels are deliberately absent from both interfaces."""


def rules(t):
    signals = [
        t["velocity"] >= 2,
        not t["device_familiar"],
        t["region"] != t["home_region"],
        t["amount"] >= 3 * max(30, t["previous_average"]),
        t["merchant_risk"] > 0.55,
        t["amount"] < 6 and t["velocity"] >= 1,
    ]
    return sum(signals) / len(signals)


def hybrid(probability, threshold, action):
    # Do not override a confident prediction; missing or ambiguous guidance keeps ML.
    if 0.5 * threshold <= probability < 2 * threshold:
        if action == "FLAG":
            return min(1.0, probability * 2)
        if action == "CLEAR":
            return probability * 0.5
    return probability
