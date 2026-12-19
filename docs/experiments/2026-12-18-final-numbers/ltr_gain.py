"""The Dec 15 gain of the learned re-ranking over the formula, with a 95 % interval.

  docker exec -i <rank container> python - < ltr_gain.py

Read-only. Both top 10s come from `work/rank/<G>.tops.parquet`, which the rank job saved
before it wrote metricdb. Counting follows `rankjob.count_ranks` and `rankjob.tally`.
A URL shared by several keywords belongs to the first one in the bootstrap.
"""
import json
import random
from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq
from isel.urlnorm import canonicalize, lookup_urls, md5_number_lower

GOLDEN_DAY, DRAWS, SEED = "2026-12-15", 4000, 7
RANK_DIR = "/work/rank"

rows = json.loads(Path(f"{RANK_DIR}/{GOLDEN_DAY}.snapshot.json").read_text())["snapshot"]["rows"]
saved = pq.read_table(f"{RANK_DIR}/{GOLDEN_DAY}.tops.parquet").to_pydict()
tops = defaultdict(dict)
for scorer, keyword, ids in zip(saved["scorer"], saved["keyword"], saved["ids"], strict=True):
    tops["formula" if scorer == "formula" else "ltr"][keyword] = set(ids)

for tag in ("head", "random"):
    urls = {}
    for _, _, keyword, tags, url, indexed, _ in rows:
        if tag not in tags:
            continue
        key = canonicalize(url)
        ids = [str(md5_number_lower(u)) for u in lookup_urls(key)]
        seen = urls.setdefault(key, [keyword, False, False])
        for n, scorer in ((1, "formula"), (2, "ltr")):
            seen[n] |= indexed and any(i in tops[scorer].get(keyword, ()) for i in ids)
    groups = defaultdict(lambda: [0, 0, 0])      # keyword -> URLs, formula hits, LTR hits
    for keyword, formula, ltr in urls.values():
        group = groups[keyword]
        group[0] += 1
        group[1] += formula
        group[2] += ltr
    total, formula, ltr = (sum(g[n] for g in groups.values()) for n in range(3))
    rng, pool, gains = random.Random(SEED), list(groups.values()), []
    for _ in range(DRAWS):
        draw = rng.choices(pool, k=len(pool))
        gains.append(100 * sum(g[2] - g[1] for g in draw) / sum(g[0] for g in draw))
    gains.sort()
    better = sum(g[2] > g[1] for g in pool)
    worse = sum(g[2] < g[1] for g in pool)
    print(f"{tag}: {total} URLs, formula {formula}, LTR {ltr}, "
          f"gain {100 * (ltr - formula) / total:+.2f} "
          f"[{gains[int(0.025 * DRAWS)]:+.2f}, {gains[int(0.975 * DRAWS) - 1]:+.2f}] points; "
          f"keywords better {better}, worse {worse}, same {len(pool) - better - worse}")
