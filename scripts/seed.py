import argparse
import json
from datetime import datetime

from app.db.session import Session
from app.ml.features import dataset, public
from app.models.entities import Customer, Device, Merchant, Transaction
from sqlalchemy import func, insert, select

from data.generator import DEFAULT


def seed(folder=DEFAULT):
    frame = dataset(folder / "transactions.csv")
    entities = json.loads((folder / "entities.json").read_text())
    disputes = set(entities["disputes"])
    with Session.begin() as session:
        count = session.scalar(select(func.count()).select_from(Transaction))
        if count:
            sample = session.get(Transaction, frame.iloc[-1].transaction_id)
            if not sample or sample.facts["amount"] != frame.iloc[-1].amount:
                raise ValueError("Ledger differs, use a fresh DATABASE_URL")
            print("Already populated", count)
            return
        session.execute(
            insert(Customer),
            [{**r, "opened": datetime.fromisoformat(r["opened"])} for r in entities["customers"]],
        )
        session.execute(insert(Merchant), entities["merchants"])
        session.execute(insert(Device), entities["devices"])
        batch = []
        for r in json.loads(frame.to_json(orient="records", date_format="iso")):
            batch.append(
                dict(
                    id=r["transaction_id"],
                    customer_id=r["customer_id"],
                    merchant_id=r["merchant_id"],
                    device_id=r["device_id"],
                    timestamp=datetime.fromisoformat(r["timestamp"]),
                    amount=r["amount"],
                    region=r["region"],
                    facts={**public(r), "dispute": int(r["transaction_id"] in disputes)},
                )
            )
        for start in range(0, len(batch), 1000):
            session.execute(insert(Transaction), batch[start : start + 1000])
    print("Seeded", len(batch))


if __name__ == "__main__":
    from pathlib import Path

    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DEFAULT)
    seed(parser.parse_args().data)
