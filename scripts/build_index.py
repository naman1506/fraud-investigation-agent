import argparse
from datetime import timedelta
from pathlib import Path

from app.ml.features import dataset
from app.retrieval.index import build, describe

from data.generator import DEFAULT


def index(path):
    frame = dataset(path)
    archive = []
    for row in (
        frame.iloc[: int(0.65 * len(frame))]
        .sample(n=min(450, len(frame) // 2), random_state=42)
        .to_dict("records")
    ):
        # Simulated prior analyst outcomes based only on observable signals.
        flags = sum(
            [
                row["velocity"] >= 2,
                row["region"] != row["home_region"],
                not row["device_familiar"],
                row["amount"] > 3 * max(30, row["previous_average"]),
                row["merchant_risk"] > 0.6,
            ]
        )
        decision = "ESCALATED" if flags >= 2 else "CLEARED"
        archive.append(
            dict(
                id="AR" + row["transaction_id"][2:],
                summary=describe(row),
                decision=decision,
                decided_at=(row["timestamp"] + timedelta(hours=24)).isoformat(),
            )
        )
    build("cases", archive)
    build(
        "policies",
        [
            dict(id=p.stem, summary=p.read_text().strip())
            for p in sorted(Path("data/policies").glob("*.md"))
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DEFAULT / "transactions.csv")
    index(parser.parse_args().data)
