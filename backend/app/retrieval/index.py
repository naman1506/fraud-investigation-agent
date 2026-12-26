import json
import threading
from functools import lru_cache

from app.core.config import settings


def describe(row):
    signals = [
        row["merchant_category"],
        row["channel"],
        "known device" if row["device_familiar"] else "unfamiliar device",
        "home area" if row["region"] == row["home_region"] else "travel",
        "rapid repeat" if row["velocity"] else "normal frequency",
        "high value" if row["amount"] > 3 * max(30, row["previous_average"]) else "typical spend",
        "familiar merchant" if row["merchant_known"] else "new merchant",
    ]
    return ", ".join(signals)


@lru_cache
def encoder(allow_download=False):
    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(2)
    # Runtime tools should neither download a model nor transmit a search query.
    try:
        return SentenceTransformer(settings.embedding_model, device="cpu", local_files_only=True)
    except OSError:
        if not allow_download:
            raise RuntimeError(
                "Cache the configured embedding model with scripts.build_index"
            ) from None
        return SentenceTransformer(settings.embedding_model, device="cpu")


lock = threading.Lock()


@lru_cache
def warmup():
    """Load the local weights outside the per-tool deadline and benchmark timers."""
    import logging

    failures = []
    for name in ("cases", "policies"):
        try:
            load(name)
        except Exception:
            failures.append(name)
    try:
        encode("known device, normal frequency")
    except Exception:
        failures.append("encoder")
    if failures:
        logging.warning("Retrieval resources unavailable: %s", ", ".join(failures))
    return not failures


@lru_cache(maxsize=4096)
def encode(text):
    with lock:
        return encoder().encode([text], normalize_embeddings=True, show_progress_bar=False)


def build(name, records):
    import faiss

    folder = settings.faiss_index_path
    folder.mkdir(parents=True, exist_ok=True)
    vectors = encoder(True).encode(
        [r["summary"] for r in records], normalize_embeddings=True, show_progress_bar=False
    )
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    faiss.write_index(index, str(folder / f"{name}.faiss"))
    (folder / f"{name}.json").write_text(
        json.dumps(dict(embedding=settings.embedding_model, records=records))
    )
    print(name, index.ntotal)


@lru_cache
def load(name):
    import faiss

    folder = settings.faiss_index_path
    meta = json.loads((folder / f"{name}.json").read_text())
    index = faiss.read_index(str(folder / f"{name}.faiss"))
    if index.ntotal != len(meta["records"]) or meta["embedding"] != settings.embedding_model:
        raise ValueError("Rebuild retrieval index")
    return index, meta["records"]


def search(name, query, before, k=3):
    index, records = load(name)
    scores, ids = index.search(encode(query), index.ntotal)
    results = []
    for i, score in zip(ids[0], scores[0]):
        record = records[i]
        if name == "cases" and record["decided_at"] >= before:
            continue
        results.append(dict(**record, similarity=round(float(score), 5)))
        if len(results) == k:
            break
    return results
