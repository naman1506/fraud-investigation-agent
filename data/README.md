# The synthetic ledger

Run from the repository root with Python 3.11. The ledger is fictional. Each ID refers exclusively to a generated entity. No card numbers, real identities or payment APIs are involved.

```sh
python -m data.generator --size 30000 --seed 42 --fraud-rate 0.035 --customers 500 --merchants 140 --devices 900 --output data/generated
```

The CSV holds the ordered events including offline outcomes. The entity file holds customers, merchants, devices and prior-dispute simulation inputs. To experiment with another seed or population, choose a separate output directory, model path, index path and a **fresh** database. Pass the same ledger to training, indexing, seeding and evaluation.

```sh
python -m data.generator --size 40000 --customers 650 --merchants 180 --devices 1200 --fraud-rate .04 --seed 100 --output data/generated/second
python -m scripts.train --data data/generated/second/transactions.csv
python -m scripts.build_index --data data/generated/second/transactions.csv
python -m alembic upgrade head
python -m scripts.seed --data data/generated/second
python -m scripts.evaluate --data data/generated/second/transactions.csv --size 500
```

### Mechanism

The generator samples region, account opening date, device ownership, spending capacity, favored merchants, merchant categories and risk. A seeded stream advances a synthetic clock, selects a profile and optionally changes its behavior. The default exact positive count is 1,050 of 30,000. A small share of ordinary payments exercise identical mechanisms. Small purchase probes, bursts, device theft, account takeover, travel, costly first visits, coordination and ordinary-looking mimicry overlap. Labels designate a simulated event mechanism. They do not establish real-world causality.

A customer accumulator supplies the previous count, mean, time gap, historical disputes, and one-hour velocity, spend and diversity. It receives the current event **after** feature extraction. The simulator assumes prior dispute indicators are already observable by the next event. This optimistic assumption omits real chargeback settlement delays. Model features are an explicit numeric allowlist. Online history tools filter strictly before the event timestamp. Manual payments use the next ledger time and the same history function. Entity IDs and regions must come from the demo vocabulary. USD is the only currency.

The archive is a deterministic sample of the first 65% of the ledger. Simulated decisions use risk signals from observable fields and become available after 24 hours. They are independent of withheld ground truth and separated from decisions made in the UI. No investigated case can retrieve itself. ID, category, channel and timestamps support joins, history and descriptions. Target and scenario fields stay outside the application database.

### Limitations

The generator compresses behavior into a few weeks, uses fixed merchant priors and coarse regional bins, and permits benign coincidences. The indexing sample and the labeled test set are separate. Even a well-calibrated synthetic model requires new validation on any different distribution. Changing CSV bytes invalidates the saved training digest. Keep generated files and model assets together.
