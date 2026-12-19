"""Recorded candidates of Dec 1 and Dec 8 as `isel.ltr` features, and the parity check with X.npz.

Run in the repo's environment:
  uv run --directory <repo>/IndexSelectionV2 python -B <this folder>/ltr_data.py
Writes data/ltr.npz (x, y, kw, id) and data/ltr.json (feature and keyword names).
"""

import gzip
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from isel import ltr

D = Path(__file__).resolve().parent
RECIPE = ltr.Recipe(
    fields=("title^2", "description", "body", "url_words^2", "anchor"),
    minimum_should_match="2<75%",
    pools=(ltr.Pool(prior_boost=0.3, prior_depth=4500), ltr.Pool(prior_boost=1.0, prior_depth=80000)),
    pool_k=200, host_cap=3, score_digits=4, title_chars=300, lang_top=20, history_batch=21,
    ngrams=(2, 4), neighbours=50, min_similarity=0.1, script_pseudo=50.0)
POOLS = (1, 6)               # pool.py's positions of RECIPE.pools
BM25 = (0, 1, 2, 3, 4)       # pool.py's field order: title, description, body, url_words, anchor


def recorded():
    """Yields (keyword, tokens, candidates) as `ltr.candidates` returns them."""
    docs = {}
    with gzip.open(D / "data" / "pool.jsonl.gz", "rt") as fh:
        for line in fh:
            o = json.loads(line)
            if "doc" in o:
                docs[o["doc"]] = o
                continue
            pools = [[i for i, _ in o["pools"][n]][:RECIPE.pool_k] for n in POOLS]
            first = {i: n for n, i in enumerate(pools[0])}
            ids = sorted({i for p in pools for i in p} & set(o["cand"]))
            yield o["kw"], o["toks"], [ltr.Candidate(
                i, docs[i]["url"], docs[i].get("title") or "", docs[i].get("lang") or "",
                float(docs[i].get("sel_prior") or 0), tuple(o["cand"][i][n] for n in BM25),
                first.get(i)) for i in ids]


def links():
    page = pickle.load((D / "data" / "static.pkl").open("rb"))["page"]
    return {u: (a or 0, e or 0) for u, a, e in zip(page["url"], page["inl"], page["ext"], strict=True)}


def main():
    t = time.time()
    golden = pq.read_table(D / "data" / "golden.parquet")
    history = ltr.History(RECIPE, ltr.history_rows(golden, RECIPE.history_batch))
    inlinks = links()
    gold = {}
    for r in json.loads((D / "data" / "rows.json").read_text()):
        gold.setdefault(r["kw"], set()).update(r["ids"])
    print("inputs", round(time.time() - t), "s; past keywords", len(history.hosts), flush=True)
    names, x, y, kw, ids = [], [], [], [], []
    for keyword, tokens, cands in recorded():
        if not cands:
            print("no candidates:", keyword)
            continue
        x.append(np.hstack([ltr.text_features(RECIPE, keyword, tokens, cands),
                            history.features(keyword, cands),
                            ltr.link_features(inlinks, [c.url for c in cands])]))
        y += [c.id in gold.get(keyword, ()) for c in cands]
        ids += [int(c.id) for c in cands]
        kw += [len(names)] * len(cands)
        names.append(keyword)
    x = np.vstack(x)
    y, kw, ids = np.array(y, np.int8), np.array(kw, np.int32), np.array(ids, np.uint64)
    print("features", x.shape, round(time.time() - t), "s", flush=True)

    old, j = np.load(D / "data" / "X.npz"), json.loads((D / "data" / "X.json").read_text())
    at = {(j["kw"][k], i): n for n, (k, i) in enumerate(zip(old["kw"].tolist(), old["doc"].tolist(), strict=True))}
    rows = np.array([at[names[k], i] for k, i in zip(kw.tolist(), ids.tolist(), strict=True)])
    print("labels equal", bool((old["y"][rows] == y).all()), "positives", int(y.sum()))
    ox = old["X"][rows].astype(np.float64)
    # X.npz divides by the best score over prep.py's three pools; the recipe's pools may be fewer.
    for f in ("bt", "bb", "bu", "tx", "fb"):
        own = ox[:, j["F"].index(f)]
        best = np.zeros(len(names))
        np.maximum.at(best, kw, own)
        ox[:, j["F"].index("n_" + f)] = own / np.maximum(best, 1e-6)[kw]
    bad = 0
    for n, f in enumerate(ltr.FEATURES):
        gap = np.abs(ox[:, j["F"].index(f)] - x[:, n])
        if gap.max() > (1e-6 if f.startswith("n_") else 0):      # X.npz keeps float32 scores
            bad += f not in ("h_knn", "h_knn_hp")
            print(f"{f}: {int((gap > 0).sum())} rows differ, max {gap.max():.4g}, in {len(set(kw[gap > 0]))} keywords")
    print("PARITY", "FAILED" if bad else "ok: only the neighbour votes may differ")
    np.savez(D / "data" / "ltr.npz", x=x, y=y, kw=kw, id=ids)
    (D / "data" / "ltr.json").write_text(json.dumps({"features": ltr.FEATURES, "kw": names}, ensure_ascii=False))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
