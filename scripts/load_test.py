"""Bounded HTTP exercise against a disposable offline ledger. Creates synthetic escalations."""

import argparse
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from statistics import median
from uuid import uuid4

import httpx


def measure(url, size, workers):
    endpoint = httpx.URL(url)
    if (
        endpoint.host not in ("localhost", "127.0.0.1", "::1")
        or not 1 <= size <= 100
        or not 1 <= workers <= 16
    ):
        raise ValueError("Use loopback, 1–100 payments and 1–16 clients")
    stats = []

    @contextmanager
    def connect(role):
        http = httpx.Client(
            base_url=url.rstrip("/") + "/api/v1/",
            timeout=120,
            trust_env=False,
            headers={"X-Workspace": "active"},
        )
        result = http.post(
            "auth/login",
            json=dict(
                username=os.environ[role + "_LOGIN"], password=os.environ[role + "_PASSWORD"]
            ),
        )
        if result.status_code != 200 or result.json()["role"] != role.lower():
            raise RuntimeError(f"Cannot sign in as {role}")
        if http.get("model/info").raise_for_status().json()["provider"] != "fake":
            raise ValueError("Performance checks require offline mode")
        try:
            yield http
        finally:
            http.close()

    with connect("ANALYST") as analyst, connect("REVIEWER") as reviewer:
        selected = analyst.get(f"transactions?limit={size}").raise_for_status().json()
        assert len(selected) == size

        def exercise(payment):
            start = time.monotonic()
            payment_id = payment["transaction_id"]
            case = (
                analyst.post(
                    "cases/investigate",
                    headers={"Idempotency-Key": uuid4().hex},
                    json={"transaction_id": payment_id},
                )
                .raise_for_status()
                .json()
            )
            path = "cases/" + case["id"]
            accepted = time.monotonic()
            while time.monotonic() - accepted < 180:
                item = reviewer.get(path).raise_for_status().json()
                if item["status"] not in {"QUEUED", "INVESTIGATING"}:
                    break
                time.sleep(0.25)
            assert item["status"] == "AWAITING_REVIEW" and item["report"]
            assert all(r["ok"] for r in item["evidence"])
            ready = time.monotonic()
            choice = {"decision": "ESCALATED", "notes": "Synthetic capacity verification."}
            response = reviewer.post(path + "/review", json=choice).raise_for_status().json()
            assert response["reviewer"] == os.environ["REVIEWER_LOGIN"]
            after = reviewer.get(path).raise_for_status().json()
            assert after["status"] == "ESCALATED" and after["transaction_id"] == payment_id
            return {
                "accept_ms": 1000 * (accepted - start),
                "analyst_gate_ms": 1000 * (ready - start),
                "review_and_read_ms": 1000 * (time.monotonic() - ready),
            }

        started = time.monotonic()
        try:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                stats = list(pool.map(exercise, selected))
            elapsed = time.monotonic() - started
            summary = reviewer.get("operations").raise_for_status().json()
        finally:
            analyst.post("auth/logout")
            reviewer.post("auth/logout")
    result = dict(
        completed=len(stats),
        concurrency=workers,
        provider="fake",
        seconds=elapsed,
        completed_per_second=len(stats) / elapsed,
        operations=summary,
    )
    for metric in stats[0]:
        readings = sorted(r[metric] for r in stats)
        result[metric] = dict(
            median=median(readings),
            p95=readings[(95 * len(readings) - 1) // 100],
            maximum=readings[-1],
        )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", default="http://localhost:8100")
    p.add_argument("--size", type=int, default=20)
    p.add_argument("--clients", type=int, default=6)
    p.add_argument("--output", type=Path, default=Path("artifacts/load.json"))
    args = p.parse_args()
    stats = measure(args.url, args.size, args.clients)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(stats, indent=2))
    print(json.dumps(stats, indent=2))
