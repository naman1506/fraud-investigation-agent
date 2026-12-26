# Architecture and invariants

## From event to decision

FastAPI accepts synthetic identifiers or a constrained payment form. It creates a case in a short transaction. A worker claims it with a conditional update, loads the ledger snapshot and evaluates an artifact that couples a feature contract to an imputer, XGBoost classifier and logistic calibrator. The graph persists after every step. The application stores tool calls, evidence, a validated report if available and an audit trail in one SQL transaction on interruption.

LangGraph makes selection, bounded evidence gathering, failure routing and the durable review gate explicit. Every case has its own checkpoint thread. A fresh process can inspect the next node and existing interrupts. Workers poll for queued rows and expired claims, including those left by a restart. Interrupted investigations can restore the paused snapshot even if the previous process stopped before writing the SQL report.

```mermaid
sequenceDiagram
 participant UI as React
 participant API as FastAPI
 participant SQL as Ledger and cases
 participant G as LangGraph
 participant CP as Checkpoints
 UI->>API: Investigate synthetic transaction
 API->>SQL: Unique case and queue audit
 API-->>UI: 202 with case ID
 API->>G: Background job, thread = case ID
 loop Up to six distinct tools
 G->>SQL: Read previous activity or retrieve documents
 G->>CP: Save evidence and trace
 end
 G->>CP: interrupt for reviewer
 G->>SQL: Store findings and mark awaiting review
 UI->>API: Reviewer session, decision and notes
 API->>SQL: Claim awaiting case
 API->>G: Command(resume=review)
 G->>CP: Finalize checkpoint
 API->>SQL: Commit decision and status transition
 API-->>UI: Recorded review
```

The case update and graph checkpoint use separate connections. A compare-and-set update serializes reviews. If the checkpoint advances and the SQL transaction rolls back, the same exact decision can complete reconciliation. Another decision receives a conflict. SQL constraints protect case, report and decision uniqueness. SQLite and the adjacent checkpoint file must be backed up together. PostgreSQL uses the same logical database with separate LangGraph tables. Alembic owns application tables, the saver owns checkpoint migrations.

## Agent loop

The Gemini planner uses LangChain messages and the Google integration with structured Plan and Draft schemas. It sees state after every call. It can change its next choice and stop. The fake provider uses a deterministic evidence-dependent priority policy with offline report construction. It enables runs without API budget. A provider error never switches modes. Each tool receives the case-bound ID and a validated time window. The planner cannot select customer or merchant IDs, submit SQL or change case status. Limits cover repeated calls, depth, provider retries and timeouts.

| Tool | Calculation and evidence |
| --- | --- |
| Customer | Prior count, average, last five spend, recent frequency, regions and amount ratio |
| Device | Familiarity, usage, unique accounts, sharing, last observation |
| Merchant | Category, preassigned risk, prior payment count and historical disputes |
| Similar cases | MiniLM descriptions and exact cosine retrieval against a synthetic archive. Filters decision timestamps before taking top matches |
| Policy | Semantic search over five original markdown policies with IDs and excerpts |
| Velocity | Count, total, merchant and device diversity, region transitions and hourly rate for 15, 60 or 1,440 minutes |

FAISS inner product on normalized local embeddings keeps cosine search inspectable. Searching the small archive completely before filtering avoids discarding eligible older hits. Larger deployments need a time-partitioned index. Policy text and archived summaries are shown as evidence. The model sees only selected match metadata. Retrieval failures become failed tool records.

The report writer chooses references to existing evidence fields. Code rejects repeated, failed or unknown citations, and renders facts from the registry. Recommendations and confidence are judgments. The model score, timestamp and missing tools come from trusted state. An exhausted report retry budget still allows a human to investigate manually.

## Operations

The SQL ledger owns the queue. Two workers run inside the API by default. A conditional claim records a unique lease ID, attempt count and deadline. A heartbeat extends that deadline every third of the lease. When a worker dies another worker can reclaim the row and inspect the checkpoint. Only the current lease holder can publish the case result. A provider mismatch or exhausted attempts marks the case failed. Interrupted external calls may run again, which can add provider cost.

Use a single process for SQLite. With PostgreSQL set INVESTIGATION_WORKERS=0 on the API and start python -m scripts.worker with a positive count and the same artifacts, database and provider. Monitor /api/v1/operations for backlog, expired leases, failures and p95 latency. HTTP statistics cover one API process. The SQL gauges cover the database. The tool deadline bounds the caller's wait. A running thread can outlive that deadline. Evidence tasks use a separate pool with read-only interfaces.

Case creation dates in the optional demo are synthetic arrival times, sampled over two weeks to exercise the charts. Investigation timestamps and measured durations come from real executions. The queue oversamples high risk and does not measure classifier performance. All demo cases wait for explicit review.
