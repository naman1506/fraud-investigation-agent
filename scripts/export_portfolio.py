"""Export an offline demo from an isolated synthetic ledger, never the operator database."""

import json
from pathlib import Path

from app.agent.graph import checkpoints, workflow
from app.agent.schemas import Review
from app.api.routes import detail, info
from app.core.config import settings
from app.db.session import Session
from app.models.entities import Case, User
from app.services.cases import review
from sqlalchemy import select
from sqlalchemy.engine import make_url


def export():
    if (
        settings.llm_provider != "fake"
        or make_url(settings.database_url).database != "artifacts/pages-synthetic.db"
    ):
        raise ValueError("Use the disposable offline preview database")
    with Session() as db:
        cases = list(db.scalars(select(Case).order_by(Case.created.desc(), Case.id)))
        if db.query(User).count() or len(cases) != 140:
            raise ValueError("Expected the clean synthetic backfill with zero accounts")
        if any(
            c.provider != "fake" or c.submitted_by or c.status != "AWAITING_REVIEW" for c in cases
        ):
            raise ValueError("Export only freshly generated, unreviewed offline cases")

    reserved = set()
    for level in ("HIGH", "MEDIUM", "LOW"):
        bucket = [c for c in cases if c.risk == level]
        reserved.update(c.id for c in bucket[-6:])

    # Exercise the real human gate with scripted example decisions. Never consult the test labels.
    with checkpoints() as saver:
        graph = workflow(saver)
        for case in cases[20:]:
            if case.id in reserved:
                continue
            if case.risk == "HIGH":
                action, reason = "ESCALATED", "Verify authorization through an independent channel."
            elif case.risk == "LOW":
                action, reason = (
                    "CONFIRMED_LEGITIMATE",
                    "Simulated customer confirmed this purchase.",
                )
            else:
                continue
            review(graph, case.id, Review(decision=action, notes=reason, reviewer="Demo reviewer"))

    with Session() as db:
        records = [detail(case.id, db).model_dump(mode="json") for case in cases]
    for record in records:
        if not record["report"] or (
            record["review"] and record["review"]["reviewer"] != "Demo reviewer"
        ):
            raise ValueError("Unexpected report or review in demo data")
        for step in record["trace"]:
            step.pop("actor_id", None)
    # Keep several completed offline reports unassigned so visitors can replay the workflow.
    reserve = [record for record in records if record["id"] in reserved]
    if len(reserve) != 18:
        raise ValueError("Need six example payments per risk band")
    items = [r for r in records if r not in reserve]
    metadata = info().model_dump(mode="json")
    benchmark = json.loads(Path("docs/results/holdout/summary.json").read_text())
    if metadata["metadata"]["version"] != benchmark["version"] or not benchmark["full_holdout"]:
        raise ValueError("Holdout summary does not match the model")
    metadata["environment"] = "GitHub Pages · offline replay"
    target = Path("frontend/demo/portfolio.json")
    target.parent.mkdir(exist_ok=True)
    target.write_text(
        json.dumps(
            dict(cases=items, reserve=reserve, info=metadata, benchmark=benchmark),
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(len(items), "cases and", len(reserve), "investigations ready")


if __name__ == "__main__":
    export()
