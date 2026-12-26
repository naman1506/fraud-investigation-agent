# Security boundary

This private simulation accepts synthetic payments only. Keep personal data and payment credentials out of forms, notes and configuration. Both roles can see the entire synthetic ledger. The installation is a single workspace.

## Accounts and decisions

Use a trusted terminal connected to the same DATABASE_URL as the API. On Windows replace python with .venv\Scripts\python after setting PYTHONPATH as in the README. For Docker prefix these commands with docker compose exec api.

```sh
python -m scripts.users create analyst --role analyst
python -m scripts.users create reviewer --role reviewer
```

Choose separate passphrases of 15–256 characters. The shell prompts twice without echoing. For automation feed a protected pipe to --password-stdin. Run the following commands individually as needed.

```sh
python -m scripts.users revoke analyst
python -m scripts.users reset analyst
python -m scripts.users role analyst --role reviewer
python -m scripts.users disable reviewer
```

Revoke ends all sessions. Reset changes the passphrase, unlocks and enables the account. Each operator action revokes existing sessions and creates an access event. Public registration is closed. Use an individual account per person. Role changes preserve the submitting account ID.

| Action | Analyst | Reviewer |
| --- | --- | --- |
| Read ledger, cases, reports, metrics, settings and evaluations | Yes | Yes |
| Create payment or launch investigation | Yes | No |
| Decide someone else's pending case | No | Yes |
| Decide one's own case, including after a role change | No | No |

The server checks permissions on every protected route. It derives the reviewer from the session, rejects a forged reviewer field and binds the identity to the audit event and decision. Account and access tables are writable by the database operator. Use a separate restricted archive for tamper-resistant retention.

## Sign-in and sessions

Argon2id protects passphrases. Five consecutive failed attempts lock the account for five minutes. The login route also enforces a per-client budget. The database stores a digest of each random session token. Cookies use HttpOnly, SameSite=Strict and path /. Secure mode adds HTTPS-only transport and the __Host- prefix. Sessions expire after eight hours or 30 idle minutes by default. Logout revokes the database session. The SPA clears cached case data on sign-out and signals other tabs.

All business endpoints require a session. Public probes expose limited status. POST requests require X-Workspace set to active. Browser origins must match the configured allowlist exactly. Use localhost consistently in development. Production mode requires HTTPS origins and enables secure cookies. For cross-origin browser access, use HTTPS hosts on the same site, such as app.example.org and api.example.org. Production deployment instructions are in [the release guide](deployment.md).

## Input, retrieval and model boundaries

* The API accepts bounded payment fields and known synthetic entities. Correlation IDs are generated server side. Error handlers drop raw payloads. The recommended server command disables access logs so queries stay out of them. Avoid debug logging and external tracing for sensitive inputs.
* Live mode requires a server-side Google API key. Free-form descriptions and notes stay outside prompts. Retrieved prose stays in the evidence panel. The model receives selected structured metadata and numeric observations. Schema validation constrains tool names, time windows, available evidence and recommendations. Raw generated prose cannot become a factual claim. A valid citation establishes provenance, not whether the interpretation is right.
* The human gate accepts exactly one allowed decision with an identity and substantive notes. It runs behind a database status claim. The model cannot call the review endpoint. The API has no generic agent execution or checkpoint-resume endpoint.
* The per-client rolling POST budget is local to one process. Configure trusted proxies, shared edge quotas, request-size limits and TLS at an Internet boundary. The in-process budget resets at restart. Restrict CORS to exact origins. Use a private database and protect the checkpoint tables as carefully as the application ledger.
* Only load trusted local joblib and FAISS artifacts. Rebuild them from the repository, restrict write access, pin the embedding snapshot in controlled deployments and review dependency changes. Model downloads occur during initial setup. Offline serving uses the cached encoder. LangChain tracing must remain disabled unless you have approved that separate data destination.
* Unit and integration tests send fabricated bypass, secret-disclosure, override and citation instructions, invalid tool arguments and reviewer payloads. They exercise outages, CORS, timeouts, repeated choices, rate limits and concurrent claims. These are targeted regression tests. Before handling sensitive workloads, commission a security assessment covering identity integration, isolation, backups and operational controls in the intended environment.
