import argparse
import hashlib
from pathlib import Path

import joblib
import numpy as np
from app.core.config import settings
from app.ml.features import dataset, features
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, precision_recall_curve
from xgboost import XGBClassifier

from data.generator import DEFAULT


def train(path):
    frame = dataset(path)
    x, y = features(frame), frame.fraud_label
    end, cal, val = [int(len(x) * p) for p in (0.65, 0.75, 0.85)]
    if any(part.nunique() != 2 for part in (y[:end], y[end:cal], y[cal:val])):
        raise ValueError("Increase dataset size or change seed to cover both classes")
    imputer = SimpleImputer(strategy="median", keep_empty_features=True).fit(x[:end])
    values = imputer.transform(x[:val])
    weight = (1 - y[:end].mean()) / y[:end].mean()
    scores = []
    for depth in (3, 5, 7):
        estimator = XGBClassifier(
            n_estimators=130,
            max_depth=depth,
            learning_rate=0.07,
            random_state=42,
            n_jobs=2,
            tree_method="hist",
            scale_pos_weight=weight,
        )
        estimator.fit(values[:end], y[:end])
        raw = estimator.predict_proba(values[cal:])[:, 1]
        scores.append((float(average_precision_score(y[cal:val], raw)), depth, estimator))
    ap, depth, model = max(scores)
    margins = model.predict(values[end:], output_margin=True).reshape(-1, 1)
    calibrator = LogisticRegression().fit(margins[: cal - end], y[end:cal])
    prob = calibrator.predict_proba(margins[cal - end :])[:, 1]
    precision, recall, cuts = precision_recall_curve(y[cal:val], prob)
    f1 = 2 * precision * recall / (precision + recall + 1e-12)
    threshold = float(cuts[np.argmax(f1[:-1])])
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    metadata = dict(
        version="xgb-1-" + digest[:10],
        dataset=digest,
        threshold=threshold,
        depth=depth,
        validation_ap=ap,
        validation_brier=float(brier_score_loss(y[cal:val], prob)),
        raw_brier=float(brier_score_loss(y[cal:val], model.predict_proba(values[cal:])[:, 1])),
        features=list(x),
        importance=dict(zip(x.columns, model.feature_importances_.tolist())),
        splits=[end, cal, val, len(x)],
        validation_scores={str(d): s for s, d, _ in scores},
    )
    settings.model_path.parent.mkdir(exist_ok=True, parents=True)
    joblib.dump(
        dict(imputer=imputer, classifier=model, calibrator=calibrator, metadata=metadata),
        settings.model_path,
    )
    print(metadata)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DEFAULT / "transactions.csv")
    train(parser.parse_args().data)
