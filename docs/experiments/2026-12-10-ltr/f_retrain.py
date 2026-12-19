"""Retrains the Dec 15 bundles (F) on three leak-free sets and checks them.

  uv run --directory <repo>/IndexSelectionV2 python -B <this folder>/f_retrain.py <dir with fresh.npz> bundles <root> <day>
  ... f_retrain.py <dir with fresh.npz> cv

The sets: Dec 1 and Dec 8 on the old index (11-29 list, 8 days of recrawl), and Dec 8 on the new index (12-06
list, no recrawl yet). The 12-06 list was fitted on Dec 1's golden URLs, so the Dec 8 keywords that Dec 1 also
had stay out of the new index's set.
bundles: F-links and F-hist under <root>, read back with isel.ltr; scores, top 10s and drift are checked.
cv:      5 folds of Dec 8 keywords, 6 seeds, tested on both indexes, against the current F.
"""
import json
import pickle
import sys
import time
from pathlib import Path

import fresh_train as t  # reads sys.argv[1]
import lightgbm as lgb
import numpy as np
import pyarrow.parquet as pq
import sklearn
from ltr_data import RECIPE, recorded

from isel import ltr
from isel.textindex import cap_hosts

P, COL = t.P, t.I
SEEDS, TREES = 6, 500
OLD, NEW = "isel-text-20261207t173855567372z", "isel-text-r1208-20261210t111832332180z"
SETS = {"links": t.F, "hist": t.HIST}
PLANS = {"F now": lambda k: [("old", t.dec1), ("old", k)],
         "F + Dec 8 new": lambda k: [("old", t.dec1), ("old", k), ("new", k)],
         "F + Dec 8 new, no Dec 1 keywords": lambda k: [("old", t.dec1), ("old", k), ("new", k & ~t.is23)]}
CHOSEN = "F + Dec 8 new, no Dec 1 keywords"
BROKEN = {"body BM25 = 0": ["bb", "n_bb"], "title BM25 = 0": ["bt", "n_bt"], "url_words BM25 = 0": ["bu", "n_bu"],
          "list rank = 0": ["lp"], "lang empty": ["lang_share", "en"], "no inlinks": ["lnin", "lnext"],
          "no history": ["h_all", "h_hp", "h_knn", "h_knn_hp"]}
ON = {p: t.is24[P[p]["kw"]] for p in ("old", "new", "cut")}


def states():
    """Dec 8's candidates in the index states a Dec 15 batch may meet."""
    soon, _, _ = t.expected()
    return {"0 h (new index as rebuilt)": P["new"]["x"][ON["new"]], "22 h (expected Dec 15)": soon[ON["new"]],
            "22 h on the old list": P["cut"]["x"][ON["cut"]], "8 days (old index)": P["old"]["x"][ON["old"]]}


def repo_tops(bundle, p, urls):
    """Top 10s as isel.ltr.rerank orders them: summed raw scores, ties by id, then cap_hosts."""
    d, rows = P[p], np.flatnonzero(ON[p])
    x = d["x"][rows][:, [COL[f] for f in bundle.features]]
    scores = np.sum([b.predict(x, raw_score=True, num_threads=6) for b in bundle.boosters], axis=0)
    out = {}
    for part in np.split(np.arange(len(rows)), np.flatnonzero(np.diff(d["kw"][rows])) + 1):
        ids = [str(i) for i in d["id"][rows[part]].tolist()]
        order = sorted(range(len(part)), key=lambda n: (-scores[part[n]], int(ids[n])))
        out[t.names[d["kw"][rows[part[0]]]]] = cap_hosts(
            [{"_id": ids[n], "_source": {"url": urls[rows[part[n]]]}} for n in order], RECIPE.host_cap, 10)
    return out, scores


def drift(bundle, x):
    return ltr.check_drift(bundle, x[:, [COL[f] for f in bundle.features]], 99.0)


def broken(x, gone):
    y = x.copy()
    y[:, [COL[c] for c in gone]] = 0
    return y


def bundles(root, day):
    t0, root = time.time(), Path(root)
    golden = ltr.history_rows(pq.read_table(t.D / "data" / "golden.parquet"), RECIPE.history_batch)
    names = json.loads((root / "bundles.json").read_text())
    old = {k: names.get(f"F0-{k}", names[f"F-{k}"]) for k in SETS}
    parts = PLANS[CHOSEN](t.is24)
    new = pickle.loads((t.S / "cands-new.pkl").read_bytes())
    old_cands = {kw: cands for kw, _, cands in recorded()}
    urls = {"new": [c.url for k in t.names for c in new.get(k, ([], []))[1]],
            "old": [c.url for k in t.names for c in old_cands.get(k, [])]}
    assert all(len(urls[p]) == len(P[p]["y"]) for p in urls)
    made = {}
    for kind, features in SETS.items():
        boosters = t.fit(parts, features, SEEDS)
        cols = [COL[f] for f in features]
        x = np.vstack([P[q]["x"][keep[P[q]["kw"]]][:, cols] for q, keep in parts])
        sets = [{"index": OLD if q == "old" else NEW, "batch": "Dec 1" if keep is t.dec1 else "Dec 8",
                 "keywords": len(np.unique(P[q]["kw"][keep[P[q]["kw"]]])), "rows": int(keep[P[q]["kw"]].sum()),
                 "positives": int(P[q]["y"][keep[P[q]["kw"]]].sum())} for q, keep in parts]
        notes = {"kind": "F", "trained_on": [23, 24], "sets": sets, "rule": CHOSEN, "params": t.PARAMS,
                 "trees": TREES, "versions": {"lightgbm": lgb.__version__, "numpy": np.__version__, "sklearn": sklearn.__version__}}
        made[kind] = name = ltr.save_bundle(root, day, RECIPE, features, x, boosters, golden, notes)
        b, prev = ltr.load_bundle(root, name), ltr.load_bundle(root, old[kind])
        meta, prev_meta = (json.loads((root / n / "meta.json").read_text()) for n in (name, old[kind]))
        print(f"\nF-{kind}: {name} ({time.time() - t0:.0f} s); sets {sets}")
        print("  recipe, features and history as in the current F:", meta["recipe"] == prev_meta["recipe"],
              b.features == prev.features, meta["files"]["history.parquet"] == prev_meta["files"]["history.parquet"])
        for p in ("new", "old"):
            got, scores = repo_tops(b, p, urls[p])
            mine = t.predict(boosters, P[p]["x"][ON[p]], features)
            ev = t.tops(p, ON[p], mine)
            same = sum(got[k] == ev[k] for k in ev)
            prev_tops, _ = repo_tops(prev, p, urls[p])
            print(f"  Dec 8 on {p}: scores read back max diff {np.abs(scores - mine).max():.2g}; top 10s equal {same}/{len(ev)};"
                  f" in training {t.E[24].cov(got, 'head'):.2f} (current F {t.E[24].cov(prev_tops, 'head'):.2f})", flush=True)
    names |= {f"F0-{k}": old[k] for k in SETS} | {f"F-{k}": made[k] for k in SETS}
    (root / "bundles.json").write_text(json.dumps(names, indent=2))
    xs = states()
    loaded = {f"{k}{s}": ltr.load_bundle(root, n) for s, src in (("", made), (" (now)", old)) for k, n in src.items()}
    print("\n## drift: the feature that moved most, in training sd")
    for label, x in xs.items():
        print(f"  {label:<28}", "  ".join(f"{k} {drift(b, x)['sd']:.2f} {drift(b, x)['feature']}" for k, b in loaded.items()))
    print("\n## one input broken: lowest drift over the four states")
    for label, gone in BROKEN.items():
        low = {k: min(drift(b, broken(x, gone))["sd"] for x in xs.values())
               for k, b in loaded.items() if set(gone) & set(b.features)}
        print(f"  {label:<20}", "  ".join(f"{k} {v:.2f}" for k, v in low.items()))
    print(f"done {time.time() - t0:.0f} s")


def cv():
    t0 = time.time()
    formula = {p: json.loads((t.S / f"tops-{p}.json").read_text())["formula"] for p in ("new", "old")}
    for kind, features in SETS.items():
        res = {p: {} for p in ("new", "old")}
        for name, plan in PLANS.items():
            if kind == "hist" and name == "F + Dec 8 new":
                continue
            s = {p: np.zeros(len(P[p]["y"])) for p in res}
            for f in range(5):
                b = t.fit(plan(t.is24 & (t.fold != f)), features, SEEDS)
                for p in res:
                    test = (t.is24 & (t.fold == f))[P[p]["kw"]]
                    s[p][test] = t.predict(b, P[p]["x"][test], features)
            for p, got in res.items():
                got[name] = t.tops(p, ON[p], s[p][ON[p]])
            print(f"{kind} {name:<34}", " | ".join(
                f"{p}: {t.E[24].cov(res[p][name], 'head'):.2f}, vs formula {t.line(t.E[24], res[p][name], formula[p], 'head')},"
                f" vs F now {t.line(t.E[24], res[p][name], res[p]['F now'], 'head')}" for p in res), f"({time.time() - t0:.0f} s)", flush=True)


if __name__ == "__main__":
    cv() if sys.argv[2] == "cv" else bundles(*sys.argv[3:])
