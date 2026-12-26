"""Backfill a synthetic alert queue with real interrupted offline investigations."""

from datetime import timedelta

from app.agent.graph import checkpoints, workflow
from app.core.config import settings
from app.db.session import Session
from app.ml.features import dataset, features
from app.ml.model import bundle, risk
from app.models.entities import Case, Transaction, now
from app.services.cases import enqueue, run
from sqlalchemy import select

from data.generator import DEFAULT


def demo():
    if settings.llm_provider != "fake":
        raise ValueError("Demo backfill requires LLM_PROVIDER=fake")
    model = bundle()
    frame = dataset(DEFAULT / "transactions.csv").iloc[model["metadata"]["splits"][2] :]
    values = model["imputer"].transform(features(frame))
    margins = model["classifier"].predict(values, output_margin=True)
    probabilities = model["calibrator"].predict_proba(margins.reshape(-1, 1))[:, 1]
    frame = frame.assign(band=[risk(p, model["metadata"]["threshold"]) for p in probabilities])
    ids = []
    for level, n in [("HIGH", 26), ("MEDIUM", 38), ("LOW", 76)]:
        group = frame[frame.band == level]
        ids.extend(group.sample(min(n, len(group)), random_state=13).transaction_id)
    with Session() as db:
        if db.scalar(select(Case.id).limit(1)):
            print("Existing queue preserved")
            return
        if not db.get(Transaction, frame.iloc[-1].transaction_id):
            raise ValueError("Seed the ledger first")
    import random

    rng = random.Random(21)
    rng.shuffle(ids)
    from app.retrieval.index import warmup

    warmup()
    with checkpoints() as saver:
        graph = workflow(saver)
        for i, tx in enumerate(ids):
            with Session.begin() as db:
                case, _ = enqueue(db, tx, None)
                # Simulate historical alert arrival dates. Investigation timestamps remain real.
                case.created = now() - timedelta(
                    days=(0 if i >= len(ids) - 8 else rng.randrange(1, 14)),
                    minutes=rng.randrange(0, 300),
                )
            run(graph, case.id)
    with Session() as db:
        print(
            "Imported",
            len(ids),
            "failed",
            len(db.scalars(select(Case).where(Case.status == "FAILED")).all()),
        )


if __name__ == "__main__":
    demo()
