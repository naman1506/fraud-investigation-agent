# Paired evaluation

Run from the repository root after training, migration, seeding and indexing. See the README for the Python path. The default is offline. A live run uses the configured provider and can incur charges.

```sh
python -m scripts.evaluate --full-holdout --seed 42 --output artifacts/holdout
```

The last 15% of payments form the chronological holdout. Full mode includes all payments from TX0025501 through TX0030000. The script checks the training-file digest and unique transaction IDs. A smaller run uses a seeded sample without replacement and restores chronological order. Each method receives the same payments. Outcomes stay with the scorer. A separate in-memory graph reaches the review interrupt for each payment and drops its checkpoint. SQL stores a summary for the Evaluation page. The command above writes paired.csv, scores.csv and summary.json to artifacts/holdout.

### Frozen prediction protocol

* Rules count six signals, including velocity, unfamiliar device, region difference, amount deviation, merchant prior and rapid tiny payments. Two or more trigger an alert. Score equals the signal fraction.
* ML uses the calibrated probability at the validation F1 threshold. Risk bands use 0.4 times the threshold and the threshold itself.
* Hybrid starts with that same probability. Only in the band [0.5 × threshold, 2 × threshold) can advice change it. A flag doubles the score with a cap of 1. A clear halves it. Escalation, unavailable reports and more extreme model predictions leave it unchanged. This ranking score is uncalibrated. The cutoff is the ML cutoff. All three systems predict the generator's binary fraud label. Human review is outside this classification experiment.

### Full offline holdout

The [summary](results/holdout/summary.json) records the dataset hash, version, seed and date bounds. Of 4,500 synthetic payments, 151 were labeled fraudulent (3.36%). The [paired file](results/holdout/paired.csv) includes the scores for each payment. [Aggregate metrics](results/holdout/scores.csv) use average precision for PR-AUC.

| Method | Precision | Recall | F1 | FPR | PR-AUC | TN / FP / FN / TP | Mean / median ms |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Rules | .2381 | .2318 | .2349 | .0258 | .1166 | 4237 / 112 / 116 / 35 | .006 / .005 |
| XGBoost | .2741 | .4702 | .3463 | .0432 | .2696 | 4161 / 188 / 80 / 71 | 26.53 / 24.11 |
| Hybrid, offline | .2664 | .4834 | .3435 | .0462 | .2674 | 4148 / 201 / 78 / 73 | 48.66 / 43.11 |

With the cutoff fixed at 0.105912, the hybrid added 15 alerts and removed zero. Two additional frauds were caught and 13 legitimate payments were flagged. XGBoost had the highest F1 and average precision. The hybrid minus ML F1 difference was −0.00281. A paired payment-level bootstrap with 2,000 draws gave a 95% percentile interval from −0.01389 to +0.01120. It spans zero. Repeated customers and related payments can make these draws dependent. The interval only describes sensitivity within this synthetic cohort.

### Report quality and budget

All 4,500 cases reached the review gate with a report. There were 11,484 tool calls, zero logged tool failures and 11,484 citations to valid evidence fields. A citation check confirms that a field exists on a successful result. Independent reviewers still need to assess relevance and interpretation. No Gemini requests were made. The [500-payment pilot](results/summary.json) and the demo queue are separate from these measurements.

Rules and ML timing starts with an already loaded payment. ML includes imputation, calibration and SHAP. Hybrid time covers a fresh graph invocation through the review gate including ledger load, scoring, tool queries, retrieval and checkpoints. The offline encoder and indexes are loaded before timing. The first ML call includes SHAP initialization. The hybrid measurements cover each fresh thread through its interrupt. Caching, CPU contention and scheduling affect latency. This is a serial benchmark. Collection includes no analyst wait or network delivery to the browser.

Fake mode used zero model tokens and cost $0. Live estimates use reported input and output tokens multiplied by INPUT_PER_MILLION and OUTPUT_PER_MILLION respectively, divided by one million and summed in USD. Defaults are editable simulation assumptions, not verified provider prices. Unknown usage suppresses the cost estimate. Review invoices separately. Changing the provider, policies, tool budget, artifacts or thresholds defines a new experiment. Preserve the historical reports when doing so.
