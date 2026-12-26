import pytest
from app.core.config import settings
from app.ml.features import features, public
from app.ml.model import predict, risk

from data.generator import generate


def test_history():
    frame, _ = generate(500, customers=5)
    again, _ = generate(200, customers=5)
    assert frame.equals(generate(500, customers=5)[0])
    for _, group in frame.groupby("customer_id"):
        assert group.previous_count.tolist() == list(range(len(group)))
        assert group.iloc[0].previous_average == 0
        assert group.iloc[1].previous_average == group.iloc[0].amount
    assert len(again) == 200
    assert features(frame).equals(features(frame.drop(columns=["scenario", "fraud_label"])))
    assert risk(0.2, 0.5) == "MEDIUM" and risk(0.5, 0.5) == "HIGH" and risk(0.1, 0.5) == "LOW"


@pytest.mark.skipif(not settings.model_path.exists(), reason="Train first")
def test_prediction():
    row = public(generate(50)[0].iloc[-1].to_dict())
    result = predict(row)
    assert result == predict(row)
    assert 0 < result["fraud_probability"] < 1
    assert any(f["impact"] for f in result["top_factors"])
