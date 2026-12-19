"""Latency of one keyword search on the live index, by the formula and by the re-ranking.

  docker exec -i <rank container> python - [keywords] < search_latency.py

Read-only, one request at a time. The formula path is `textindex.search`. The re-ranking
path is `ltr.rerank` for one keyword, with the bundle that needs no inlink export.
"""
import json
import random
import sys
import time

import numpy as np
import pyarrow.parquet as pq
from isel import ltr, textindex
from isel.config import load_config

CONFIGS = ["isel.toml", "container.toml", "text_index/host2.toml", "december-2026.toml"]
GOLDEN_DAY, BUNDLE, SEED = "2026-12-15", "20261211-dbda12df8eeb", 20261218
KEYWORDS = int(sys.argv[1]) if len(sys.argv) > 1 else 300

cfg = load_config([f"/app/config/{name}" for name in CONFIGS])
t = cfg.text_index
client = textindex.OpenSearch(t.url, t.timeout_s, t.retries, t.backoff_s)
tops = pq.read_table(f"/work/rank/{GOLDEN_DAY}.tops.parquet")
index = json.loads(tops.schema.metadata[b"isel"])["index"]
saved = {r["keyword"]: r["ids"] for r in tops.to_pylist() if r["scorer"] == "formula"}
keywords = random.Random(SEED).sample(sorted(saved), KEYWORDS)


def report(name, ms):
    p50, p95, p99 = np.percentile(ms, [50, 95, 99])
    print(f"{name:32s} n={len(ms)} p50={p50:.0f} p95={p95:.0f} p99={p99:.0f} max={max(ms):.0f} ms")


def timed(call, *args):
    started = time.perf_counter()
    out = call(*args)
    return out, 1e3 * (time.perf_counter() - started)


def formula(label):
    walls, same = [], 0
    for keyword in keywords:
        (ids, _), ms = timed(textindex.search, client, t, keyword, index)
        walls.append(ms)
        same += ids == saved[keyword]
    report(label, walls)
    print(f"  top 10 equal to the official record: {same} / {len(keywords)}")
    return walls


def rank(keyword, tokens, cands, parts):
    x, ms = timed(lambda: np.hstack([
        ltr.text_features(bundle.recipe, keyword, tokens, cands),
        bundle.history.features(keyword, cands)])[:, columns])
    parts["features"].append(ms)
    scores, ms = timed(lambda: np.sum([
        b.predict(x, raw_score=True, num_threads=cfg.ltr.num_threads)
        for b in bundle.boosters], axis=0))
    parts["model"].append(ms)
    order = sorted(range(len(cands)), key=lambda n: (-scores[n], int(cands[n].id)))
    return textindex.cap_hosts([{"_id": cands[n].id, "_source": {"url": cands[n].url}}
                                for n in order], bundle.recipe.host_cap, t.k)


formula("formula, first pass")
bundle = ltr.load_bundle(cfg.work_dir / ltr.LTR_DIR, BUNDLE)
names = (*ltr.TEXT_FEATURES, *ltr.HISTORY_FEATURES)
columns = [names.index(f) for f in bundle.features]
totals, parts, tokens_of = [], {"candidates": [], "features": [], "model": []}, {}
for keyword in keywords:
    started = time.perf_counter()
    (tokens, cands), ms = timed(ltr.candidates, client, t, bundle.recipe, index, keyword)
    parts["candidates"].append(ms)
    if cands:
        rank(keyword, tokens, cands, parts)
    totals.append(1e3 * (time.perf_counter() - started))
    tokens_of[keyword] = len(tokens)
report("re-ranking, no inlinks", totals)
for name, ms in parts.items():
    report(f"  {name}", ms)
second = formula("formula, second pass")
for low, high in ((1, 1), (2, 2), (3, 4), (5, 999)):
    ms = [w for k, w in zip(keywords, second, strict=True) if low <= tokens_of[k] <= high]
    if ms:
        report(f"  formula, {low}-{high} tokens", ms)
