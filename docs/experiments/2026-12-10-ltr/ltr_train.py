"""Trains and checks the `isel.ltr` bundles on data/ltr.npz (made by ltr_data.py).

Run in the repo's environment:
  uv run --directory <repo>/IndexSelectionV2 python -B <this folder>/ltr_train.py cv
  ... ltr_train.py bundles <out dir> <day>

cv:       5-fold CV by keyword on Dec 1, and Dec 1 -> Dec 8, for both feature sets.
bundles:  E = trained on Dec 1 without Dec 8's keywords (rehearsal; its Dec 8 score is honest),
          F = trained on both batches (for Dec 15). Each with and without the link features.
"""

import json
import sys
import time
import zlib
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pyarrow.parquet as pq
import sklearn

from isel import ltr

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D))
from ev import Ev, topk  # noqa: E402
from ltr_data import RECIPE, recorded  # noqa: E402

PARAMS = dict(objective="lambdarank", learning_rate=0.05, num_leaves=31, min_data_in_leaf=100,
              feature_fraction=0.6, bagging_fraction=0.8, bagging_freq=1, lambda_l2=5,
              lambdarank_truncation_level=100, verbose=-1, num_threads=6, deterministic=True,
              force_row_wise=True)
TREES, SEEDS = 500, 6
SETS = {"links": ltr.FEATURES, "hist": (*ltr.TEXT_FEATURES, *ltr.HISTORY_FEATURES)}
MIN_DEC8 = 14.2              # the plan's gate for a retrained model

z, meta = np.load(D / "data" / "ltr.npz"), json.loads((D / "data" / "ltr.json").read_text())
x, y, kw, ids, names = z["x"], z["y"], z["kw"], z["id"], meta["kw"]
assert tuple(meta["features"]) == ltr.FEATURES
E = {b: Ev(str(D), b) for b in (23, 24)}
of_batch = {b: np.isin(kw, [n for n, k in enumerate(names) if k in set(E[b].kws)]) for b in E}
only23 = of_batch[23] & ~of_batch[24]
fold = np.array([zlib.crc32(("f" + k).encode()) % 5 for k in names])[kw]


def fit(rows, features, seeds):
    has_gold = np.bincount(kw[rows], weights=y[rows], minlength=len(names)) > 0
    rows = rows & has_gold[kw]
    cols = [ltr.FEATURES.index(f) for f in features]
    group = np.unique(kw[rows], return_counts=True)[1]
    return [lgb.train({**PARAMS, "seed": s}, lgb.Dataset(
        x[rows][:, cols], y[rows], group=group, feature_name=list(features)), TREES)
        for s in range(seeds)]


def score(boosters, rows, features):
    cols = [ltr.FEATURES.index(f) for f in features]
    return np.sum([b.predict(x[rows][:, cols], raw_score=True, num_threads=6) for b in boosters], axis=0)


def hosts():
    if not hasattr(hosts, "of"):
        hosts.of = {int(c.id): ltr.host_path(c.url)[0] for _, _, cands in recorded() for c in cands}
    return hosts.of


def tops(rows, scores):
    of, out, at = hosts(), {}, np.flatnonzero(rows)
    for part in np.split(np.arange(len(at)), np.flatnonzero(np.diff(kw[at])) + 1):
        own = ids[at[part]].tolist()
        out[names[kw[at[part[0]]]]] = [str(i) for i in topk(own, [of[i] for i in own], scores[part], RECIPE.host_cap)]
    return out


def against(e, got, base, tag):
    d, lo, hi, lost, won = e.delta(got, base, tag)
    return f"{e.cov(got, tag):.2f}, vs B0 {d:+.2f} [{lo:+.2f}, {hi:+.2f}] -{lost}/+{won}"


def b0(batch):
    b = json.loads((D / "out" / "base.json").read_text())["B0"]
    return {k: [str(i) for i in b[k]] for k in E[batch].kws if k in b}


def cv():
    for name, features in SETS.items():
        t, s = time.time(), np.zeros(len(y))
        for f in range(5):
            test = of_batch[23] & (fold == f)
            s[test] = score(fit(of_batch[23] & (fold != f), features, 2), test, features)
        got = tops(of_batch[23], s[of_batch[23]])
        for tag in ("random", "head", "all"):
            print(f"Dec 1 CV {name} {tag}: {against(E[23], got, b0(23), tag)}", flush=True)
        got = tops(of_batch[24], score(fit(only23, features, SEEDS), of_batch[24], features))
        print(f"Dec 1 -> Dec 8 {name} head: {against(E[24], got, b0(24), 'head')} ({time.time() - t:.0f} s)", flush=True)


def bundles(root, day):
    golden = ltr.history_rows(pq.read_table(D / "data" / "golden.parquet"), RECIPE.history_batch)
    out = {}
    for kind, rows in (("E", only23), ("F", np.ones(len(y), bool))):
        for name, features in SETS.items():
            boosters = fit(rows, features, SEEDS)
            got = tops(of_batch[24], score(boosters, of_batch[24], features))
            notes = {"kind": kind, "trained_on": [23] if kind == "E" else [23, 24],
                     "index": "isel-text-20261207t173855567372z", "params": PARAMS, "trees": TREES,
                     "keywords": len(np.unique(kw[rows])), "rows": int(rows.sum()), "positives": int(y[rows].sum()),
                     "versions": {"lightgbm": lgb.__version__, "numpy": np.__version__, "sklearn": sklearn.__version__}}
            cols = [ltr.FEATURES.index(f) for f in features]
            out[f"{kind}-{name}"] = saved = ltr.save_bundle(
                Path(root), day, RECIPE, features, x[rows][:, cols], boosters, golden, notes)
            (D / "out" / f"ltr-{saved}.tops.json").write_text(json.dumps(got, ensure_ascii=False))
            cov = E[24].cov(got, "head")
            print(f"{kind}-{name}: {saved}, Dec 8 head {cov:.2f}{' (in training)' if kind == 'F' else ''}", flush=True)
            assert kind == "F" or name == "hist" or cov >= MIN_DEC8, f"{cov:.2f} is below the gate {MIN_DEC8}"
    (Path(root) / "bundles.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    cv() if sys.argv[1] == "cv" else bundles(*sys.argv[2:])
