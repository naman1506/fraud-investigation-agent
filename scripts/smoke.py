"""End-to-end check through HTTP. Leaves one explicitly escalated synthetic case."""

import argparse
import os
import time
from getpass import getpass
from uuid import uuid4

import httpx


def smoke(url):
    with httpx.Client(base_url=url.rstrip("/") + "/api/v1/", timeout=60) as http:

        def read(path):
            return http.get(path).raise_for_status().json()

        http.headers["X-Workspace"] = "active"

        def login(role):
            username = os.getenv(role.upper() + "_LOGIN", role)
            password = os.getenv(role.upper() + "_PASSWORD") or getpass(
                f"Passphrase for {username}: "
            )
            reply = http.post("auth/login", json={"username": username, "password": password})
            assert reply.status_code == 200 and reply.json()["role"] == role, f"Sign in as {role}"

        login("analyst")
        for endpoint in ["model/info", "metrics", "evaluations", "transactions", "cases?limit=2"]:
            read(endpoint)
        transaction = read("transactions?limit=1")[0]["transaction_id"]
        headers = {"Idempotency-Key": uuid4().hex}
        case = (
            http.post("cases/investigate", json={"transaction_id": transaction}, headers=headers)
            .raise_for_status()
            .json()
        )
        path = "cases/" + case["id"]
        for _ in range(180):
            snapshot = read(path)
            if snapshot["status"] not in ["QUEUED", "INVESTIGATING"]:
                break
            time.sleep(1)
        assert snapshot["status"] == "AWAITING_REVIEW", snapshot["status"]
        assert read(path + "/trace") == snapshot["trace"]
        assert read(path + "/report") == snapshot["report"]
        decision = {
            "decision": "ESCALATED",
            "notes": "Synthetic restart verification",
        }
        assert http.post(path + "/review", json=decision).status_code == 403
        login("reviewer")
        http.post(path + "/review", json=decision).raise_for_status()
        assert http.post(path + "/review", json=decision).status_code == 409
        assert read(path)["status"] == "ESCALATED"
        http.post("auth/logout").raise_for_status()
        assert http.get("metrics").status_code == 401
        print(case["id"], "login, analyst restriction, gate, report, review and logout verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    smoke(parser.parse_args().url)
