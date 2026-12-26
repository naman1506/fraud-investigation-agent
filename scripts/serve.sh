#!/bin/sh
set -eu
python -m scripts.bootstrap --runtime
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --no-access-log
