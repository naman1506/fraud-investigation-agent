"""Isolated migration and durable workflow smoke test on a throwaway loopback container."""

import os
import secrets
import subprocess
import sys
import time
from uuid import uuid4


def call(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=180).strip()


def main():
    name = "fraud-test-" + uuid4().hex[:10]
    key = secrets.token_hex(20)
    os.environ["POSTGRES_PASSWORD"] = key
    call(
        "run",
        "-d",
        "--rm",
        "--name",
        name,
        "-e",
        "POSTGRES_PASSWORD",
        "-p",
        "127.0.0.1::5432",
        "postgres:16-alpine",
    )
    try:
        for _ in range(40):
            if (
                subprocess.run(
                    ["docker", "exec", name, "pg_isready", "-h", "127.0.0.1", "-U", "postgres"],
                    capture_output=True,
                ).returncode
                == 0
            ):
                break
            time.sleep(1)
        port = call("port", name, "5432/tcp").split(":")[-1]
        os.environ["DATABASE_URL"] = f"postgresql://postgres:{key}@127.0.0.1:{port}/postgres"
        os.environ["LLM_PROVIDER"] = "fake"
        os.environ["DEMO_QUEUE"] = "false"
        for module in (["scripts.bootstrap", "--runtime"], ["alembic", "check"]):
            subprocess.run([sys.executable, "-m", *module], check=True)
        from app.agent.graph import checkpoints, workflow
        from app.agent.schemas import Review
        from app.db.session import Session
        from app.services.cases import detail, enqueue, review, run

        with Session.begin() as db:
            case, _ = enqueue(db, "TX0029000", None)
        with checkpoints() as saver:
            run(workflow(saver), case.id)
        with Session() as db:
            result = detail(db, case.id)
            assert result["status"] == "AWAITING_REVIEW" and result["report"], result["status"]
        with checkpoints() as saver:
            review(
                workflow(saver),
                case.id,
                Review(decision="ESCALATED", reviewer="Smoke Test", notes="Test restart"),
            )
        with Session() as db:
            assert detail(db, case.id)["status"] == "ESCALATED"
        subprocess.run([sys.executable, "-m", "alembic", "check"], check=True)
        print("Postgres migrations, seeding and restart passed")
    finally:
        call("stop", name)


if __name__ == "__main__":
    main()
