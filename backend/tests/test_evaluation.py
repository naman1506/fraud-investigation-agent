from scripts.evaluate import quality, summarize


def test_confusion_and_latency():
    rows = [
        dict(truth=a, ml=b, ml_ms=i + 1)
        for i, (a, b) in enumerate([(1, 0.8), (1, 0.1), (0, 0.6), (0, 0.2)])
    ]
    scores = summarize(rows, "ml", 0.5)
    assert [scores[n] for n in ("tn", "fp", "fn", "tp")] == [1] * 4
    assert scores["mean_ms"] == scores["median_ms"] == 2.5
    assert scores["f1"] == scores["fpr"] == 0.5


def test_unknown_cost():
    data = quality(
        [
            dict(
                tools=[],
                errors=0,
                citations=0,
                valid=0,
                tokens_in=0,
                tokens_out=0,
                unknown=True,
                completed=False,
            )
        ]
    )
    assert data["cost"] is None and data["validity"] is None and data["completion"] == 0
