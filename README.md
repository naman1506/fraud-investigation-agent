# Fraud Investigation Agent

[**Open the interactive demo**](https://naman1506.github.io/fraud-investigation-agent/) · [Try a payment](https://naman1506.github.io/fraud-investigation-agent/#/new) · [Explore the 4,500-payment benchmark](https://naman1506.github.io/fraud-investigation-agent/#/analytics) · [Architecture](docs/architecture.md)

**Try it in a minute.** Open **New investigation**, choose a payment, and inspect a blue evidence citation. Use **Switch to reviewer** on that report, choose **Escalate**, add a reason and confirm. The decision appears in the case history. Refresh to reset your private copy.

The public demo replays synthetic investigations computed by the offline Python workflow. It includes XGBoost scores, SHAP explanations, retrieved evidence and the measured holdout results. Decisions stay in memory in your tab. The [full local installation](#open-the-demo) supports manual transactions, fresh scoring, authenticated staff accounts and durable decisions.

Investigate a suspicious synthetic payment from its first alert through a recorded human decision. The dashboard exposes the payment history, calibrated XGBoost probability, SHAP factors, evidence, cited report and graph trace. The case pauses at review and survives an API restart. An analyst opens an investigation. An independent reviewer signs in, records a decision and explains it.

**Simulation only.** All customer, device, merchant and payment histories are generated locally. This portfolio project is not a certified banking platform. Use synthetic inputs only.

## Open the demo

From the repository root with Docker Desktop running, use Linux containers.

```sh
docker compose build
docker compose up -d --wait --wait-timeout 300
docker compose exec api python -m scripts.users create analyst --role analyst
docker compose exec api python -m scripts.users create reviewer --role reviewer
```

The first build downloads the CPU ML stack and embedding weights, trains the model, indexes the archive, and benchmarks the three methods. At runtime the API migrates and seeds a persistent database. In offline mode a fresh database gets up to 140 interrupted investigations with simulated arrival dates. Allow time for backfill. Open [FraudLens](http://localhost:8080), [API explorer](http://localhost:8000/docs) or [health](http://localhost:8000/health). Stop with `docker compose down`.

Choose two different passphrases of 15–256 characters at the prompts. Create the accounts once per database. The commands are interactive and print only the username, role and status. The demo includes synthetic alerts. It has no default logins.

1. Sign in as **analyst**. Select **New investigation**, choose a synthetic transaction and start the case. Save the case ID.
2. Inspect the SHAP factors, tool history and cited evidence. When the case reaches **Awaiting review**, sign out.
3. Sign in as **reviewer**, find that case in **Human review**, select a decision, add notes and confirm. Reload to see the signed decision. Reviewers can also work on the seeded cases.
4. **Evaluation** shows stored comparisons. **Settings** shows the provider, model, queue depth, worker count and recent HTTP latency.

The default fake provider uses a deterministic planner. In live Gemini mode the model selects each next tool using accumulated evidence and proposes structured report indicators. The graph validates both. See [security](docs/security.md) before enabling external access.

### Open the saved 4,500-payment run on this Windows machine

The existing native SQLite database already contains the complete evaluation. Docker uses its own database and starts with a smaller benchmark. For the native workspace stop Compose if running, then use PowerShell from the project root. The two account commands are only needed on first use.

```powershell
docker compose stop
$env:PYTHONPATH = "backend;."
.venv\Scripts\python.exe -m scripts.users create analyst --role analyst
.venv\Scripts\python.exe -m scripts.users create reviewer --role reviewer
.venv\Scripts\python.exe -m uvicorn app.main:app --no-access-log
```

Run `npm run dev --prefix frontend` in a second terminal. On [localhost:5173](http://localhost:5173), sign in and open **Evaluation**. Select **4,500 payments**. The historical scores are also available directly in the [results directory](docs/results/holdout).

## Local installation

Use Python 3.11, Node 24, npm and a network connection for initial dependency and MiniLM downloads. Run from the repository root. The workspace path may contain spaces. The backend imports three top-level packages, app under backend, data and scripts. Use the Python path below in each new shell. No cloud service is needed for the default configuration.

### Windows PowerShell with uv

```powershell
uv venv --python 3.11
uv pip install -r backend/requirements.txt
uv pip check
$env:PYTHONPATH = "backend;."
npm ci --prefix frontend
.venv\Scripts\python -m scripts.bootstrap
.venv\Scripts\python -m scripts.users create analyst --role analyst
.venv\Scripts\python -m scripts.users create reviewer --role reviewer
.venv\Scripts\python -m scripts.evaluate --size 500 --seed 42
.venv\Scripts\python -m uvicorn app.main:app --no-access-log
```

In a second PowerShell terminal run `npm run dev --prefix frontend`. Open [localhost:5173](http://localhost:5173). For an existing trained workspace with a seeded ledger, start the API and Vite directly. To reuse an existing virtual environment, skip creation. The API defaults to [localhost:8000](http://localhost:8000/health). Use localhost consistently for CORS.

### Linux and macOS

```sh
python3.11 -m venv .venv
source .venv/bin/activate
export PYTHONPATH="backend:."
# Linux x86-64 CPU wheels
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.13.0
python -m pip install -r backend/requirements.txt
python -m pip check
npm ci --prefix frontend
python -m scripts.bootstrap
python -m scripts.users create analyst --role analyst
python -m scripts.users create reviewer --role reviewer
python -m scripts.evaluate --size 500 --seed 42
python -m uvicorn app.main:app --no-access-log
```

For macOS skip the Linux CPU wheel command. Run `npm run dev --prefix frontend` separately. With GNU Make and an activated environment the equivalent targets are `make install setup evaluate`, `make api` and `make web`. Windows can use the module commands directly.

### Individual operations

The bootstrap command performs the generation, training, index build, migration, ledger seed and optional demo. Use a fresh DATABASE_URL and matching artifacts for different data. A running service caches artifacts until restart.

```sh
python -m data.generator --size 30000 --seed 42 --fraud-rate .035 --customers 500 --merchants 140 --devices 900
python -m scripts.train
python -m scripts.build_index
python -m alembic upgrade head
python -m scripts.seed
python -m scripts.demo
python -m scripts.evaluate --size 500 --seed 42
```

The agent and tests use the ledger database. Keep the train, seed, retrieval and evaluation inputs consistent. The archive contains 450 synthetic reviews. The optional demo samples risk bands, performs genuine graph calls and leaves each case paused. It skips nonempty queues. See the [generator specification](data/README.md).

## Architecture

```mermaid
flowchart LR
  Web[React · TypeScript · Vite] -->|Axios + TanStack Query| API[FastAPI v1]
  API --> SQL[(SQLAlchemy ledger and audit)]
  SQL --> Jobs[Investigation workers with renewable leases]
  Jobs --> Agent[LangGraph StateGraph]
  Agent --> ML[XGBoost · calibration · SHAP]
  Agent <--> Plan[Gemini via LangChain or deterministic planner]
  Agent <--> Tools[Six read-only tools]
  Tools --> SQL
  Tools --> Search[Sentence Transformers · FAISS]
  Search --> Docs[Original policies and past case archive]
  Agent <--> Check[(SQLite or PostgreSQL checkpoints)]
  Agent --> Gate[Pause for independent review]
  Gate --> Web
```

```mermaid
flowchart TD
  A([START]) --> B[Load transaction]
  B --> C[Score and explain]
  C --> D[Initialize]
  D --> P[Select next tool]
  P -->|Available| T[Execute and register evidence]
  T -->|Budget remaining| P
  T -->|Tool cap| V[Validate evidence]
  P -->|Finish or unavailable| V
  V --> W[Validate cited report or require manual investigation]
  W --> H[interrupt]
  H -->|Reviewer resumes| F[Validate review and persist decision]
  F --> Z([END])
```

Cases use one persistent thread each. The agent can inspect customer, device and merchant histories, compare velocity windows, find similar archived decisions and consult written policies. Tool results carry independent IDs. Claim fields must exist on successful evidence records. Report rendering copies the registered value, preserving provenance. Invalid citations trigger bounded retries. Incomplete investigations still require a person to review. Read the [architecture and recovery design](docs/architecture.md).

### Repository map

| Path | Responsibility |
| --- | --- |
| backend/app/api, schemas, services | Routes, validation, SQL transactions, recovery and decision handling |
| backend/app/agent | Typed graph, structured model adapters, tools, evidence registry and reports |
| backend/app/core, db, models, backend/alembic | Configuration, HTTP limits, persistence and versioned migrations |
| backend/app/ml, retrieval | Feature contract, prediction, rules, FAISS and local encoder |
| backend/tests | Model, graph, citation, failure, concurrency and API tests |
| frontend/src | React Router pages, Axios, query caching, forms, TypeScript contracts, Recharts, Lucide and Sonner |
| data | Seeded generator and five original policies |
| scripts | Training, indexing, migration bootstrap, demo, benchmarks and smoke checks |
| docs/results | Measured offline JSON and CSV reports |
| artifacts | Generated model, FAISS, local SQL, checkpoints and fresh runs. Ignored by Git |
| .github/workflows, backend/Dockerfile, frontend/Dockerfile | CI, Compose, Render and Vercel deployment support |

## Model and benchmark

Training sorts 30,000 events chronologically. The first 65% fits the imputer and positive-weighted XGBoost candidates. The next 10% calibrates margins with logistic regression. The next 10% selects tree depth by average precision and threshold by F1. The last 15% stays held out. Settings shows validation scores and gain importance. Tree SHAP contributions explain the classifier margin before calibration. Their signs indicate score direction. Correlation does not establish causes.

The [full chronological holdout](docs/results/holdout/summary.json) contains 4,500 synthetic payments and 151 frauds. XGBoost detected 71 with 188 false positives. The offline hybrid detected 73 with 201 false positives. ML had the highest F1 (0.3463 versus 0.3435 hybrid). All 4,500 investigations paused for review. See the [evaluation protocol](docs/evaluation.md), [individual scores](docs/results/holdout/paired.csv) and [aggregate metrics](docs/results/holdout/scores.csv). The hybrid score is an experiment. Only a reviewer can record a final case decision.

Reproduce the full run with `python -m scripts.evaluate --full-holdout --seed 42 --output artifacts/holdout`. This also adds a run to the Evaluation page. New Docker images run a separate 500-payment sample at build time. The [earlier 500-payment pilot](docs/results/summary.json) remains available.

## Configuration

Optional templates are [backend/.env.example](backend/.env.example) and [frontend/.env.example](frontend/.env.example). Copy to the corresponding .env on the first setup if custom values are needed. Environment variables override local files. The default fake mode needs no key.

| Variables | Purpose |
| --- | --- |
| DATABASE_URL | File SQLite locally. Use the managed PostgreSQL URL for persistent deployment |
| LLM_PROVIDER, GEMINI_MODEL, GOOGLE_API_KEY | Choose fake or gemini. Only gemini requires the server-side key |
| EMBEDDING_MODEL, MODEL_PATH, FAISS_INDEX_PATH | Local embedding model, trusted model bundle, paired indexes. Rebuild after changes |
| MAX_TOOL_CALLS, MAX_LLM_RETRIES, TOOL_TIMEOUT, LLM_TIMEOUT | Six distinct tools maximum. Bounded retries and timeouts in seconds |
| CORS_ORIGINS, RATE_LIMIT | Exact comma-separated browser origins and per-client POST limit per minute |
| APP_ENV, LOG_LEVEL, DEMO_QUEUE | Runtime metadata, logging and fake-mode historical queue backfill |
| INPUT_PER_MILLION, OUTPUT_PER_MILLION | Configurable estimated token prices, USD per million tokens |
| SESSION_HOURS, IDLE_MINUTES, SECURE_COOKIES | Session lifetime, inactivity limit and HTTPS cookie policy |
| INVESTIGATION_WORKERS, LEASE_SECONDS, MAX_JOB_ATTEMPTS | Local worker count, claim lifetime and recovery limit |
| VITE_API_BASE_URL | Only frontend setting. Include /api/v1 in the public URL |

### One-payment Gemini check

For native use, put `GOOGLE_API_KEY` in the ignored `backend/.env`, set `LLM_PROVIDER=gemini` and set `GEMINI_MODEL` to a structured-output model enabled for your project. Use a synthetic workspace with available quota and permission to incur any API charges. Restart the API and workers after changing provider. A single investigation can involve several model calls. In a configured Python shell run:

```sh
python -m scripts.evaluate --size 1 --allow-live --output artifacts/gemini-smoke
```

Inspect the provider, usage, retries, completion, citations and the row in paired.csv. A manual fallback alone cannot establish a successful Gemini response. Use fake mode for CI. See [provider data flow](docs/security.md).

## REST API

Open [Swagger](http://localhost:8000/docs) for schema validation and requests. [ReDoc](http://localhost:8000/redoc) renders the OpenAPI contract. All case routes use /api/v1. Numeric timestamps in the UI are UTC. Synthetic ledger time and investigation time are separate.

| Method | Path | Behavior |
| --- | --- | --- |
| GET | /health, /ready | SQL and provider probe, then readiness and retrieval status |
| POST | /api/v1/auth/login, /api/v1/auth/logout | Create or revoke an HTTP-only cookie session |
| GET | /api/v1/auth/session | Authenticated user and role |
| GET | /api/v1/operations | Local HTTP statistics, SQL queue gauges and worker count |
| GET, POST | /api/v1/transactions | Available payment IDs or validated manual synthetic input |
| POST | /api/v1/cases/investigate | Enqueue a unique transaction. Returns 202 and a case ID |
| GET | /api/v1/cases | Search with q, status, risk, sort, direction, page and limit |
| GET | /api/v1/cases/{case_id} | Status, transaction, prediction, evidence, usage, report, audit and review |
| GET | /api/v1/cases/{case_id}/trace | Time-ordered graph and analyst events |
| GET | /api/v1/cases/{case_id}/report | Validated findings. 404 when unavailable |
| POST | /api/v1/cases/{case_id}/review | Resume a paused thread once. Conflicting decisions return 409 |
| GET | /api/v1/metrics | Real queue counters and daily activity. Optional days filter |
| GET | /api/v1/model/info | Safe model and runtime metadata |
| GET | /api/v1/evaluations | Latest stored paired runs, newest first |

Use a session cookie for all business routes. POSTs require `X-Workspace: active`. Analysts create payments and investigations. Reviewers decide cases submitted by others. See the [authenticated examples](docs/api.md).

Pass a unique Idempotency-Key when creating payments or investigations. Replaying the same successful request returns the same entity. Reusing a key for a different input returns 409. Validation errors return 422 and a correlation ID. Use a fresh transaction from the list to try this in the explorer.

```json
{"transaction_id":"TX0030000"}
```

After the case reaches AWAITING_REVIEW, submit a review using one of the schema's three decisions. The server records the reviewer's authenticated identity.

```json
{"decision":"ESCALATED","notes":"Check whether the device is shared before clearing this synthetic payment."}
```

## Verification

Use the setup above before running the suite. Start the API for the HTTP and optional browser-contract tests. The smoke script creates one synthetic investigation and explicitly escalates it under a test identity.

```sh
python -m ruff check backend scripts data
python -m ruff format --check backend scripts data
python -m alembic check
python -m pytest -q
python -m scripts.check_postgres
python -m scripts.smoke
python -m scripts.contract_tests
npm run typecheck --prefix frontend
npm test --prefix frontend
npm run build --prefix frontend
npm audit --prefix frontend
```

Run the smoke check with the analyst and reviewer passphrases. It escalates one synthetic case. The contract runner provisions and disables a temporary analyst in the same database as the local API. It needs a stored evaluation. The PostgreSQL check uses a temporary Docker container. The default frontend suite uses mocks.

## Deployment and portfolio walkthrough

[Deployment instructions](docs/deployment.md) cover Docker, persistent managed PostgreSQL, manual Render setup, Vercel rewrites and CORS. The default API runs two investigation workers. PostgreSQL supports a separate worker process. See [security and operator commands](docs/security.md) for account provisioning, revocation and provider data flow.

For screenshots, run the offline demo and benchmark. Capture Dashboard at desktop width, then Case detail with a citation open, the review dialog before confirming, and Evaluation with the run selector visible. Capture the offline mode badge and synthetic disclosure. Keep local secrets and environment files out of the frame. Use the generated UI only. No hosted deployment is required.

Remaining deployment work includes host-specific TLS and cookie checks, restore drills and sustained load tests. Model validation beyond this synthetic ledger requires independent evaluation of report relevance, temporal drift and delayed outcomes.


### Local audit

The [verification record](docs/verification.md) covers the executed checks, container runs, measured timings and scope. The [authenticated walkthrough](docs/api.md) follows an investigation from intake to a signed decision. Start both local services before opening the SPA. Cold model and index initialization can take a minute. Check /ready before submitting a case.
