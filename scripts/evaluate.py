"""Paired evaluation up to the analyst gate. Never persists case outcomes."""

import argparse
import csv
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import numpy as np
from app.agent.graph import thread, workflow
from app.agent.nodes import load
from app.core.config import settings
from app.db.session import Session
from app.ml.features import dataset
from app.ml.model import bundle, predict
from app.ml.rules import hybrid, rules
from app.models.entities import Evaluation
from langgraph.checkpoint.memory import InMemorySaver
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_fscore_support,
)

from data.generator import DEFAULT


def summarize(rows, method, threshold):
    y = [r["truth"] for r in rows]
    scores = np.array([r[method] for r in rows])
    latency = [r[method + "_ms"] for r in rows]
    preds = scores >= threshold
    tn, fp, fn, tp = confusion_matrix(y, preds, labels=[0, 1]).ravel().tolist()
    p, r, f, _ = precision_recall_fscore_support(y, preds, average="binary", zero_division=0)
    return dict(
        precision=float(p),
        recall=float(r),
        f1=float(f),
        fpr=fp / max(1, fp + tn),
        pr_auc=float(average_precision_score(y, scores)) if sum(y) else None,
        tn=tn,
        fp=fp,
        fn=fn,
        tp=tp,
        mean_ms=float(np.mean(latency)),
        median_ms=float(np.median(latency)),
        threshold=threshold,
    )


def quality(rows):
    total = len(rows)
    counts = sum((Counter(r["tools"]) for r in rows), Counter())
    n = sum(counts.values())
    citations = sum(r["citations"] for r in rows)
    valid = sum(r["valid"] for r in rows)
    known = all(not r["unknown"] for r in rows)
    tokens_in = sum(r["tokens_in"] for r in rows)
    tokens_out = sum(r["tokens_out"] for r in rows)
    return dict(
        calls=n / total,
        tools=dict(counts),
        failure=sum(r["errors"] for r in rows) / n if n else None,
        validity=valid / citations if citations else None,
        completion=sum(r["completed"] for r in rows) / total,
        input_price=settings.input_per_million,
        output_price=settings.output_per_million,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        known=known,
        cost=(tokens_in * settings.input_per_million + tokens_out * settings.output_per_million)
        / 1e6
        if known
        else None,
    )


def paired_f1(rows, threshold, seed, draws=2000):
    """Resample the paired decisions together, leaving fitted thresholds fixed."""
    truth = np.asarray([row["truth"] for row in rows], dtype=bool)
    ml = np.asarray([row["ml"] >= threshold for row in rows])
    hybrid_flags = np.asarray([row["hybrid"] >= threshold for row in rows])
    rng = np.random.default_rng(seed)

    def f1(y, flag):
        return 2 * (flag & y).sum() / max(1, int(flag.sum() + y.sum()))

    differences = []
    for _ in range(draws):
        idx = rng.integers(len(rows), size=len(rows))
        differences.append(f1(truth[idx], hybrid_flags[idx]) - f1(truth[idx], ml[idx]))
    low, high = np.percentile(differences, [2.5, 97.5])
    return dict(
        delta=f1(truth, hybrid_flags) - f1(truth, ml),
        low=float(low),
        high=float(high),
        draws=draws,
        added_alerts=int((hybrid_flags & ~ml).sum()),
        removed_alerts=int((~hybrid_flags & ml).sum()),
    )


def evaluate(path, output, size, seed, allow_live=False):
    if settings.llm_provider == "gemini" and not allow_live:
        raise ValueError("Live evaluation needs explicit --allow-live for model requests")
    meta = bundle()["metadata"]
    if sha256(path.read_bytes()).hexdigest() != meta["dataset"]:
        raise ValueError("Training and evaluation files differ")
    holdout = dataset(path).iloc[meta["splits"][2] :]
    if size is None:
        size = len(holdout)
    if not 1 <= size <= len(holdout):
        raise ValueError(f"Select 1 to {len(holdout)} payments")
    sample = (
        holdout
        if size == len(holdout)
        else holdout.sample(n=size, random_state=seed).sort_values("timestamp")
    )
    if not sample.transaction_id.is_unique:
        raise ValueError("Duplicate holdout payments")
    from app.retrieval.index import warmup

    warmup()
    threshold = meta["threshold"]
    provider = settings.llm_provider
    saver = InMemorySaver()
    graph = workflow(saver)
    rows = []
    for tx, amount, label in sample[["transaction_id", "amount", "fraud_label"]].itertuples(
        index=False, name=None
    ):
        state = dict(case_id=tx, transaction_id=tx, provider=provider, evaluation=True)
        facts = load(state)["transaction"]
        if facts["amount"] != amount:
            raise ValueError("Seed the benchmark ledger")
        start = perf_counter()
        baseline = rules(facts)
        rule_ms = (perf_counter() - start) * 1000
        start = perf_counter()
        score = predict(facts)["fraud_probability"]
        ml_ms = (perf_counter() - start) * 1000
        start = perf_counter()
        result = graph.invoke(state, thread(tx))
        # The evaluator only needs this thread through the analyst gate.
        saver.delete_thread(tx)
        report = result.get("report", {})
        action = report.get("recommended_action")
        adjusted = hybrid(score, threshold, action)
        hybrid_ms = (perf_counter() - start) * 1000
        items = result["evidence"]
        claims = report.get("indicators", [])
        registry = {i["id"]: i["data"] for i in items if i["ok"]}
        valid = sum(i["field"] in registry.get(i["evidence_id"], {}) for i in claims)
        usage = result["usage"]
        rows.append(
            dict(
                transaction_id=tx,
                truth=label,
                rules=baseline,
                ml=score,
                hybrid=adjusted,
                rules_ms=rule_ms,
                ml_ms=ml_ms,
                hybrid_ms=hybrid_ms,
                action=action,
                tools=[i["tool"] for i in items],
                errors=sum(not i["ok"] for i in items),
                citations=len(claims),
                valid=valid,
                completed=bool(report and result.get("__interrupt__")),
                at_gate=bool(result.get("__interrupt__")),
                retries=usage["retries"],
                tokens_in=usage["input"],
                tokens_out=usage["output"],
                unknown=usage["unknown"] or (provider == "gemini" and not usage["input"]),
            )
        )
        if len(rows) % 250 == 0:
            print(f"{len(rows)}/{size} investigations measured", flush=True)
    systems = {
        name: summarize(rows, name, cut)
        for name, cut in dict(rules=2 / 6, ml=threshold, hybrid=threshold).items()
    }
    uid = uuid4().hex
    data = dict(
        systems=systems,
        quality=quality(rows),
        paired_f1=paired_f1(rows, threshold, seed),
        dataset_sha256=meta["dataset"],
        full_holdout=size == len(holdout),
        cohort=dict(
            holdout_size=len(holdout),
            positives=int(sample.fraud_label.sum()),
            first=str(sample.timestamp.min()),
            last=str(sample.timestamp.max()),
            first_id=sample.iloc[0].transaction_id,
            last_id=sample.iloc[-1].transaction_id,
            review_gates=sum(r["at_gate"] for r in rows),
            retries=sum(r["retries"] for r in rows),
            citations=sum(r["citations"] for r in rows),
        ),
        embedding=settings.embedding_model,
        max_tools=settings.max_tool_calls,
        provider=provider,
        version=meta["version"],
        seed=seed,
        size=size,
        run=uid,
        model=settings.gemini_model if provider == "gemini" else "offline",
    )
    output.mkdir(parents=True, exist_ok=True)
    (output / "summary.json").write_text(json.dumps(data, indent=2, allow_nan=False))
    with (output / "scores.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["system", *systems["ml"]])
        writer.writeheader()
        for name, values in systems.items():
            writer.writerow(dict(system=name, **values))
    with (output / "paired.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with Session.begin() as db:
        db.add(Evaluation(id=uid, size=size, data=data))
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DEFAULT / "transactions.csv")
    parser.add_argument("--output", type=Path, default=Path("artifacts/evaluation"))
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--size", type=int)
    group.add_argument("--full-holdout", action="store_true")
    parser.add_argument(
        "--allow-live",
        action="store_true",
        help="Permit paid Gemini requests when gemini is selected.",
    )
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    size = None if args.full_holdout else args.size if args.size is not None else 500
    evaluate(args.data, args.output, size, args.seed, args.allow_live)
