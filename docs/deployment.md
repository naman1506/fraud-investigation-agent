# Release guide

Run commands from the repository root. Use the same Python path as the README. The initial download includes PyTorch, XGBoost and MiniLM. Allow several gigabytes of disk space and network access at build time. Linux images use Python 3.11, OpenMP and CPU PyTorch. The Vite bundle uses Node 22 or 24, then Nginx serves the static SPA. Docker builds never need a Gemini key.

## Public résumé demo

The [public workspace](https://naman1506.github.io/fraud-investigation-agent/) runs the Vite portfolio build on GitHub Pages. Public visitors share no live ledger, staff sessions, API keys or server. The role switch demonstrates the two screens. The full stack enforces the actual permissions on the server. The public build uses hash routes, relative assets, and a browser-only request adapter. Refreshing clears the visitor's in-memory changes. The dashboard period ends at the last synthetic case date. This curated queue includes scripted reviews and a balanced sample for replay. Read [the independent evaluation](evaluation.md) for measured performance.

Run from the repository root with Node 24. The checked-in synthetic fixture is sufficient for a Pages build.

```sh
npm ci --prefix frontend
npm test --prefix frontend
npm run demo --prefix frontend
npm exec --prefix frontend -- vite preview frontend --outDir dist-demo --port 4173
```

This repository serves the compiled frontend/dist-demo files from the root of the gh-pages branch. The source is on main. To republish after building, use `npm exec --prefix frontend --yes --package=gh-pages -- gh-pages -d frontend/dist-demo` from the project root with GitHub push access. For automatic verification and publishing, move the two YAML files from .github/workflow-templates to .github/workflows with a GitHub account authorized for workflows, then select GitHub Actions as the Pages source. For the authenticated application use the regular build and a running FastAPI server.

To regenerate the public fixture, start with trained assets matching the benchmark and a **fresh, disposable** database. Use the README Python path. The preparation command seeds and investigates the synthetic ledger. The exporter records scripted reviews in that isolated database, validates the model version and exports case responses plus the aggregate benchmark. Use a fresh database for each run.

```sh
export LLM_PROVIDER=fake DEMO_QUEUE=true HF_HUB_OFFLINE=1
export DATABASE_URL=sqlite:///artifacts/pages-synthetic.db
python -m scripts.bootstrap --runtime
python -m scripts.export_portfolio
```

## Local containers

```sh
docker compose config --quiet
docker compose build
docker compose up -d --wait --wait-timeout 300
docker compose exec api python -m scripts.users create analyst --role analyst
docker compose exec api python -m scripts.users create reviewer --role reviewer
docker compose ps
docker compose exec api python -m scripts.smoke --url http://localhost:8000
docker compose exec api python -m scripts.evaluate --full-holdout --output /srv/store/holdout
docker compose down
```

Create the accounts once per volume using separate passphrases. The smoke check saves an escalation. The optional full evaluation writes reports to the persistent volume and a run to SQL. Run it in offline mode. The image build already measures a separate 500-payment sample. Use http://localhost:8080 for the web app. The API listens on port 8000. Stop the native API before running Compose on the same ports. The named volume holds the SQLite database and checkpoints across restarts. Normal shutdown preserves it. Rebuilding replaces immutable assets. Back up the volume before changing the generator, SQL schema or model. The image creates its own benchmark on a disposable database and stores the summary alongside the runtime artifacts.

If needed, set LLM_PROVIDER, GOOGLE_API_KEY and GEMINI_MODEL in the Compose shell environment before startup. Live mode skips fake demo backfill. Native mode reads backend/.env. The frontend resolves its API URL at build time. localhost points to the browser's machine, so host the two demo containers on the same machine as the browser. The site expects history fallback for routes such as /cases and /analytics.

## Render

1. Push this repository to a repository you control. In Render create a managed PostgreSQL database. Use the same region as the web service. Keep the internal URL private. The service account needs permission to create application and LangGraph tables.
2. Create a Docker Web Service with repository root context and Dockerfile path ./backend/Dockerfile. Alternatively review render.yaml as a Blueprint. Pick a CPU instance with enough RAM for PyTorch, the encoder, SHAP, XGBoost and two concurrent cases. Start with at least 2 GB and measure memory. Use one instance. The container command migrates, seeds missing synthetic rows and starts Uvicorn on PORT. Health check is /health. Set DEMO_QUEUE=false for quick startup.
3. Set DATABASE_URL to the internal PostgreSQL URL. Both SQLAlchemy and PostgresSaver use this database. Use HTTPS origins under the same registrable domain for the UI and API. For example, route app.example.org to the frontend and api.example.org to the backend. Set CORS_ORIGINS=https://app.example.org without a trailing slash. Set APP_ENV=production and LOG_LEVEL=INFO. Set LLM_PROVIDER=fake for offline demonstration. For live selection use LLM_PROVIDER=gemini, a provisioned GEMINI_MODEL and GOOGLE_API_KEY as a Render secret. Configure request and tool budgets. Enter only synthetic data.
4. Build and deploy manually. Check /health and /ready. In a trusted service shell run the two scripts.users create commands from [account setup](security.md) against the managed database. Sign in and inspect /api/v1/model/info and /api/v1/evaluations. Submit as an analyst. Restart after the case pauses, then confirm a single independent review. In another browser profile, verify that an anonymous visitor only sees sign-in. Restrict deployment access to the intended audience.
5. Model, imputer, calibrator, FAISS files, synthetic seed inputs, encoder cache and an offline evaluation are generated at image build. They survive ephemeral runtime filesystem replacement through immutable layers. Rebuild and redeploy for new artifacts. Store all cases, reviews, evaluation records and checkpoint history in PostgreSQL. Export ad hoc evaluation files before instance replacement. Do not use ephemeral SQLite on Render.

## Vercel

1. Create a new project from the same repository. Select **frontend** as root and Vite as framework. Use Node 24, install with npm ci, build with npm run build and publish dist. The included vercel.json rewrites SPA routes.
2. With the example domains above set VITE_API_BASE_URL=https://api.example.org/api/v1 and rebuild the frontend. Set the API allowlist to the exact deployed web origin. Cookies use SameSite=Strict. Separate default Render and Vercel domains are cross-site and the browser can omit the cookie. A single HTTPS origin with a reverse proxy for /api/v1 also works.
3. Verify the mode badge, a direct case URL after reload, queue filtering and a confirmed review on synthetic data. Confirm that Settings exposes only safe configuration. Never put server credentials into a VITE_ variable.

## Native verification and troubleshooting

* Run python -m alembic current followed by python -m alembic check. The first application startup also creates separate checkpoint tables/files. Use python -m scripts.check_postgres with Docker running for a temporary, isolated PostgreSQL smoke test. The command creates and closes its own local container.
* An absent model prevents startup. Train it with the current requirements and restart the API. A missing index produces unavailable evidence. Rebuild both indexes with the configured encoder, then restart to clear caches. Build uses model download access. After setup, serving uses cached weights. No real payment network is required.
* SQL ledger seeding is idempotent for matching simulator data. Backfill preserves an existing queue. Use a new database for another dataset and regenerate all assets. The analyst thread is part of the case history, so preserve checkpoint and application data together.
* Before an upgrade take a consistent backup of the ledger and checkpoints. Restore into a test database and exercise login, queue recovery and independent review. Check compatibility before rollback. Downgrading the initial migration drops application tables.

## Worker and service checks

Start with the two local workers on one API instance. To test a separate PostgreSQL job runner after migration, set INVESTIGATION_WORKERS=0 on the API and start `python -m scripts.worker` with INVESTIGATION_WORKERS=2 on the worker. Both processes need the same database, artifacts and provider. Drain queued work before switching providers. Stop the worker gracefully to let current work finish.

Probe /health for database connectivity and /ready for access to the ledger and local worker state. A degraded retrieval response requires an index check. With external workers, inspect the worker process separately and watch the oldest queued age, failures and expired leases in Settings. Run `python -m scripts.users revoke USERNAME` to invalidate sessions after account concerns.
