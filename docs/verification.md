# Verification record

The tests below used synthetic payments and the offline provider. The [full run](results/holdout/summary.json) records the model version, synthetic ledger hash, seed and cohort. The earlier [500-payment pilot](results/summary.json) has its own [environment snapshot](results/python-environment.txt). Use the [README](../README.md) for installation and test commands.

| Check | Measured locally |
| --- | --- |
| Python 3.11 | 57 tests passed, including login, session expiry, revocation, role changes, independent review, duplicate submissions, agent interrupts, tool outages and stale claims |
| Web client | Nine tests passed, including two contract checks against an authenticated API and a sign-out and account-switch regression test. TypeScript and the Vite production build passed |
| Dependencies and schema | Ruff checks and format, uv pip check, Alembic check and Compose validation passed. The installed Python dependency scan and npm audit reported zero known vulnerabilities at scan time |
| PostgreSQL 16 | An isolated container applied migrations, seeded 30,000 rows, reopened a paused graph, recorded an escalation and passed the schema comparison |
| Standalone worker | A second temporary PostgreSQL 16 instance served an API with INVESTIGATION_WORKERS=0 plus a separate two-worker process. The HTTP smoke check reached the interrupt, returned 403 for the submitting analyst, resumed under the reviewer account, rejected the duplicate with 409 and returned 401 after sign-out |
| Containers | Built the API and Nginx images. Compose started both. The SPA evaluation URL returned 200, the unauthenticated cases route returned 401, and readiness reported available retrieval |
| Authenticated HTTP | Temporary operators signed in. The analyst reached the gate, read the report and received 403 on review. The reviewer escalated, a repeated decision returned 409, and a protected request after logout returned 401. The two test accounts were disabled |
| Worker recovery | An expired job was reclaimed, the stale owner could not commit, and bounded recovery was enforced |
| Offline holdout | Recomputed the three confusion matrices from 4,500 unique [paired records](results/holdout/paired.csv). Checked the dataset hash, all review gates and all 11,484 evidence links. See [analysis](evaluation.md) |

## Local concurrency exercise

The [captured load report](results/load.json) covers 20 synthetic payments with six concurrent clients, two embedded workers and SQLite. Each case was submitted, polled to the gate, reviewed with a separate account and read back. All 20 completed in 7.844 seconds (2.55 cases/s). The service observed 131 requests, zero server errors and zero rate limits. The queue drained. P95 request acceptance was 2.219 seconds, time from submission through the review gate was 4.609 seconds, and review plus read-back was 0.735 seconds. The p95 values cover different stages.

Reproduce on a disposable local database with LLM_PROVIDER=fake and DEMO_QUEUE=false. Run `python -m scripts.bootstrap --runtime` after building the artifacts, create the two roles and start Uvicorn on port 8100. Provide ANALYST_LOGIN, ANALYST_PASSWORD, REVIEWER_LOGIN and REVIEWER_PASSWORD through the test process environment. Run `python -m scripts.load_test --url http://localhost:8100 --size 20 --clients 6`. The script persists synthetic decisions. The short sample includes local polling and simulated escalations. Use it to detect regressions. Sustained throughput, tail behavior at high load and human handling time require separate measurements.

## Scope

The default planner and local embedding index ran offline. Real Gemini tool selection, token accounting and report quality require provider access. Hosted CI, production backup restoration, Render and Vercel remain unverified. The evaluation measures classifier results and structural report checks. A blinded review with a relevance rubric would be needed to measure interpretation quality.

The recommended Uvicorn command disables access logs. Middleware records route templates, status, latency and correlation IDs. The request headers and passphrases used by test operators are excluded from this record.
