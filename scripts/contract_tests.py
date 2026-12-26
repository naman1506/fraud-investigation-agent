"""Run UI contract tests with a random, revocable test principal on a local API."""

import os
import subprocess
from secrets import token_urlsafe
from urllib.parse import urlparse
from uuid import uuid4

from app.services.auth import provision


def main():
    if urlparse(os.getenv("VITE_API_BASE_URL", "http://localhost:8000/api/v1")).hostname not in (
        "localhost",
        "127.0.0.1",
    ):
        raise SystemExit("Use a local test server sharing this database")
    username = "ci-" + uuid4().hex[:10]
    password = token_urlsafe(32)
    provision(username, "create", password, "analyst")
    env = os.environ | {"VITE_TEST_API": "yes", "TEST_LOGIN": username, "TEST_PASSWORD": password}
    try:
        subprocess.run(
            ["npm.cmd" if os.name == "nt" else "npm", "test", "--prefix", "frontend"],
            env=env,
            check=True,
        )
    finally:
        provision(username, "disable")


if __name__ == "__main__":
    main()
