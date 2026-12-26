"""Build repeatable artifacts or initialize a database from prebuilt image assets."""

import argparse
import json
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from app.core.config import settings

from data.generator import DEFAULT, save


def build():
    from scripts.build_index import index
    from scripts.train import train

    save()
    source = DEFAULT / "transactions.csv"
    train(source)
    index(source)


def prepare():
    from app.db.session import Session
    from app.ml.model import bundle
    from app.models.entities import Evaluation

    from scripts.seed import seed

    command.upgrade(Config("alembic.ini"), "head")
    seed()
    result = Path("artifacts/evaluation/summary.json")
    if result.exists():
        data = json.loads(result.read_text())
        if data["version"] == bundle()["metadata"]["version"]:
            with Session.begin() as session:
                if not session.get(Evaluation, data["run"]):
                    session.add(Evaluation(id=data["run"], size=data["size"], data=data))
    if settings.llm_provider == "fake" and os.getenv("DEMO_QUEUE", "true").lower() == "true":
        from scripts.demo import demo

        demo()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", action="store_true", help="Only build immutable image assets")
    parser.add_argument(
        "--runtime", action="store_true", help="Migrate and seed using existing assets"
    )
    args = parser.parse_args()
    if not args.runtime:
        build()
    if not args.image:
        prepare()
