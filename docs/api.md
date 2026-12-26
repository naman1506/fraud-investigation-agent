# Analyst API walkthrough

Start the local offline API and provision the two users in the README. Open /docs for schemas. The SPA handles the cookie and the X-Workspace header. The command below exercises a complete synthetic investigation against localhost, prompts for each password, checks role enforcement and records one escalation.

```sh
python -m scripts.smoke --url http://localhost:8000
```

## Requests from other clients

Use /api/v1 as the base. Preserve the HTTP-only session cookie in a private cookie jar. Include `X-Workspace: active` on every POST, including sign-in and sign-out. Browser clients use credentials and an exact allowed origin. Replace CASE with the returned case ID.

1. POST /auth/login with username and password as JSON. GET /auth/session verifies the current account and role. A revoked or expired session returns 401.
2. As an analyst, GET /transactions?limit=2 and choose an available transaction_id. POST /cases/investigate with the body below and a fresh Idempotency-Key. Expect HTTP 202. Reusing the same key for a different payment returns 409.

```json
{"transaction_id":"TX0030000"}
```

3. GET /cases/CASE until AWAITING_REVIEW or FAILED. GET /cases/CASE/trace gives the graph and SQL events. GET /cases/CASE/report returns 404 if a validated report is unavailable. Inspect the underlying evidence and missing tools in that case.
4. POST /auth/logout. Sign in as an independent reviewer using the same login endpoint. POST /cases/CASE/review once with the following body to escalate. Notes require 3–1,500 characters. Allowed decisions are CONFIRMED_FRAUD, CONFIRMED_LEGITIMATE and ESCALATED. The server supplies the reviewer.

```json
{"decision":"ESCALATED","notes":"Check the synthetic customer's device history before clearance."}
```

5. GET /cases/CASE and verify the reviewer and final status. An unauthorized role or self-review returns 403. A duplicate final review returns 409. A reviewer field in the request returns 422. POST /auth/logout revokes the session.

GET /operations returns worker counts, HTTP counters and queue statistics. GET /metrics returns dashboard data. GET /evaluations returns stored comparison runs.

Status values are QUEUED, INVESTIGATING, AWAITING_REVIEW, CONFIRMED_FRAUD, CONFIRMED_LEGITIMATE, ESCALATED and FAILED. A case with no validated findings remains eligible for human review after a model or retrieval outage. A scoring or storage exception can produce FAILED. The duplicate-transaction guard still applies. Check the audit trail and process logs before operator recovery.

The number of returned records per page is at most 100. Sorting accepts created, id, amount, probability and status. Metrics chart dates use UTC and missing days count as zero. Dashboard totals reflect the selected creation period. The queue, alert badges and recent-case table are workspace-wide. Use the high-risk filter for a risk band and the status filter for reviewer outcomes. Null predictions are expected while a case is running.
