from functools import lru_cache

import joblib
import numpy as np
import pandas as pd

from app.core.config import settings
from app.ml.features import features


@lru_cache
def bundle():
    return joblib.load(settings.model_path)


def risk(score, threshold):
    return "HIGH" if score >= threshold else "MEDIUM" if score >= threshold * 0.4 else "LOW"


def predict(row):
    from shap import TreeExplainer

    model = bundle()
    x = features(pd.DataFrame([row]))
    meta = model["metadata"]
    if list(x) != meta["features"]:
        raise ValueError("Feature contract mismatch")
    values = model["imputer"].transform(x)
    margin = float(model["classifier"].predict(values, output_margin=True)[0])
    probability = float(model["calibrator"].predict_proba([[margin]])[0, 1])
    impacts = TreeExplainer(model["classifier"]).shap_values(values)[0]
    return dict(
        fraud_probability=probability,
        risk_level=risk(probability, meta["threshold"]),
        model_version=meta["version"],
        top_factors=[
            dict(feature=x.columns[i], impact=float(impacts[i]))
            for i in np.argsort(-abs(impacts))[:5]
        ],
    )
