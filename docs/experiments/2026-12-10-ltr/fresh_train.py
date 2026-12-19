"""Does the re-ranking need training data from an index as fresh as the one it will serve?

  uv run --directory <repo>/IndexSelectionV2 python -B <this folder>/fresh_train.py <dir with fresh.npz>

`old`: the 11-29 list, body on 81 % of its pages. `new`: the 12-06 list with the same text store, 52 %.
`cut`: `old` with only the body text it had 22 h after its swap, the state of the Dec 1 build (features only,
same candidates). The selection model of the 12-06 list was fitted on Dec 1's golden URLs, so Dec 1 keywords
on `new` leak their answers through the list rank; that arm is here to show the damage. Leak-free: Dec 1 on
`old` and `cut`, Dec 8 on all three. The arms are compared on Dec 1 folds first; Dec 8 is read afterwards.
"""
import json, sys, time, zlib
from pathlib import Path

import lightgbm as lgb
import numpy as np

from isel import ltr

D, S = Path(__file__).resolve().parent, Path(sys.argv[1])
sys.path.insert(0, str(D))
from ev import Ev, topk  # noqa: E402

PARAMS = dict(objective="lambdarank", learning_rate=0.05, num_leaves=31, min_data_in_leaf=100,
              feature_fraction=0.6, bagging_fraction=0.8, bagging_freq=1, lambda_l2=5,
              lambdarank_truncation_level=100, verbose=-1, num_threads=6, deterministic=True, force_row_wise=True)
z, meta = np.load(S / "fresh.npz"), json.loads((S / "fresh.json").read_text())
names, hosts = meta["kw"], meta["hosts"]
E = {b: Ev(str(D), b) for b in (23, 24)}
for e in E.values():                 # a doc in an index is on its list, so a hit is always indexed
    for r in e.rows:
        r["idx"] = True
F = list(ltr.FEATURES)
BUILD = 1796665080.0                 # 2026-12-07 17:38Z, the text both indexes hold
FRESH = 1796060280.0                 # 2026-11-30 17:38Z, 22 h after the 11-29 swap
P = {}
for p in ("old", "new"):
    has = z[f"{p}_at"] < BUILD
    P[p] = {"x": np.column_stack([z[f"{p}_x"], has]), "y": z[f"{p}_y"], "kw": z[f"{p}_kw"], "id": z[f"{p}_id"],
            "has": has, "at": z[f"{p}_at"], "title": z[f"{p}_title"], "bm25": z[f"{p}_bm25"]}
ALL = F + ["has_body"]
I = {f: ALL.index(f) for f in ALL}


def without(d, gone):
    """`d` with the body and description of the docs in `gone` taken away."""
    x, bm = d["x"].copy(), d["bm25"].astype(np.float64)
    bm[gone, 1:3] = 0
    best = (bm * [2, 1, 1, 2, 1]).max(axis=1)
    x[gone, I["bb"]] = 0
    x[:, I["tx"]], x[:, I["fb"]] = best, best * (1 + 0.3 * np.log1p(np.expm1(d["x"][:, I["lp"]].astype(np.float64))))
    x[gone, I["has_body"]] = 0
    for f in ("bb", "tx", "fb"):
        top = np.zeros(len(names))
        np.maximum.at(top, d["kw"], x[:, I[f]])
        x[:, I["n_" + f]] = x[:, I[f]] / np.maximum(top, 1e-6)[d["kw"]]
    return {**d, "x": x, "has": d["has"] & ~gone}


same = without(P["old"], np.zeros(len(P["old"]["y"]), bool))["x"]
assert np.abs(same - P["old"]["x"]).max() < 1e-3, np.abs(same - P["old"]["x"]).max()
P["cut"] = without(P["old"], P["old"]["at"] >= FRESH)
is23, is24 = (np.array([k in set(E[b].kws) for k in names]) for b in (23, 24))
dec1 = is23 & ~is24
fold = np.array([zlib.crc32(("f" + k).encode()) % 5 for k in names])
HIST, NOBODY = [f for f in F if f not in ltr.LINK_FEATURES], [f for f in F if f not in ("bb", "n_bb")]
ARMS = {"old (bundle E)": (("old",), F), "cut": (("cut",), F), "old + cut": (("old", "cut"), F),
        "old + cut, has_body": (("old", "cut"), ALL), "old, has_body": (("old",), ALL), "old, no body features": (("old",), NOBODY),
        "old + cut, no links": (("old", "cut"), HIST), "LEAK: new": (("new",), F)}
BASE = "old (bundle E)"


def fit(parts, features, seeds):
    """`parts`: (index, keywords kept)."""
    x, y, g = [], [], []
    cols = [ALL.index(f) for f in features]
    for p, keep in parts:
        d = P[p]
        gold = np.bincount(d["kw"], weights=d["y"], minlength=len(names)) > 0
        rows = (keep & gold)[d["kw"]]
        x.append(d["x"][rows][:, cols])
        y.append(d["y"][rows])
        g.append(np.unique(d["kw"][rows], return_counts=True)[1])
    x, y, g = np.vstack(x), np.concatenate(y), np.concatenate(g)
    return [lgb.train({**PARAMS, "seed": s}, lgb.Dataset(x, y, group=g, feature_name=list(features)), 500) for s in range(seeds)]


def predict(boosters, x, features):
    return np.sum([b.predict(x[:, [ALL.index(f) for f in features]], raw_score=True, num_threads=6) for b in boosters], axis=0)


def tops(p, rows, score):
    d, out = P[p], {}
    at = np.flatnonzero(rows)
    for part in np.split(np.arange(len(at)), np.flatnonzero(np.diff(d["kw"][at])) + 1):
        own = d["id"][at[part]].tolist()
        out[names[d["kw"][at[part[0]]]]] = [str(i) for i in topk(own, [hosts[str(i)] for i in own], score[part], 3)]
    return out


def line(e, a, b, tag):
    d, lo, hi, lost, won = e.delta(a, b, tag)
    return f"{d:+.2f} [{lo:+.2f}, {hi:+.2f}] -{lost}/+{won}"


def drift(parts, features, x):
    tr = np.vstack([P[q]["x"][keep[P[q]["kw"]]] for q, keep in parts]).astype(np.float64)
    move = {f: abs(x[:, I[f]].mean(dtype=np.float64) - tr[:, I[f]].mean()) / tr[:, I[f]].std() for f in features}
    worst = max(move, key=move.get)
    return f"{worst} {move[worst]:.2f}"


def expected():
    """`new`'s Dec 8 candidates with the body text a list gets in 22 h: the pages new on the list take it at the
    rate of their rank band after the 11-29 swap, with the body scores of other candidates of the keyword."""
    d, rng = P["new"], np.random.default_rng(1)
    listed = set(json.loads((S / "in-1129.json").read_text()))
    fresh = ~d["has"] & np.array([str(i) not in listed for i in d["id"].tolist()])
    rank = 1e9 / np.expm1(d["x"][:, I["lp"]].astype(np.float64)) - 1
    rate = np.select([rank < 1e6, rank < 4e6, rank < 16e6], [0.577, 0.575, 0.508], 0.139)
    gets = fresh & (rng.random(len(rank)) < rate)
    x = d["x"].copy()
    x[gets, I["has_body"]] = 1
    for n in np.unique(d["kw"][gets]):
        rows = np.flatnonzero(d["kw"] == n) if n in wanted else []
        give = [r for r in rows if gets[r]]
        donors = [r for r in rows if d["has"][r]]
        if give and donors:
            x[np.ix_(give, [I["bb"], I["n_bb"]])] = d["x"][np.ix_(rng.choice(donors, len(give)), [I["bb"], I["n_bb"]])]
    return x, fresh, gets


wanted = set(np.flatnonzero(is24).tolist())


def main():
    t = time.time()
    print("## candidates with body, %: all, golden")
    for p, d in P.items():
        for b, k in ((1, is23), (8, is24)):
            m = k[d["kw"]]
            print(f"  Dec {b} on {p}: {100 * d['has'][m].mean():.1f}, {100 * d['has'][m & (d['y'] > 0)].mean():.1f}")
    print("\n## Dec 1 folds by keyword, 2 seeds, tested on `cut` and `old`")
    cv = {}
    for arm, (parts, features) in ARMS.items():
        if arm.startswith("LEAK"):
            continue
        for p in ("cut", "old"):
            cv[arm, p] = np.zeros(len(P[p]["y"]))
        for f in range(5):
            m = fit([(q, is23 & (fold != f)) for q in parts], features, 2)
            for p in ("cut", "old"):
                test = (is23 & (fold == f))[P[p]["kw"]]
                cv[arm, p][test] = predict(m, P[p]["x"][test], features)
        for p in ("cut", "old"):
            rows = is23[P[p]["kw"]]
            cv[arm, p] = tops(p, rows, cv[arm, p][rows])
        print(f"  {arm:<24}", " | ".join(f"{p}: {E[23].cov(cv[arm, p], 'all'):.2f}, vs E {line(E[23], cv[arm, p], cv[BASE, p], 'all')}" for p in ("cut", "old")),
              f"({time.time() - t:.0f} s)", flush=True)
    formula = {p: json.loads((S / f"tops-{p}.json").read_text())["formula"] for p in ("new", "old")}
    soon, fresh, gets = expected()
    m = is24[P["new"]["kw"]]
    print(f"\n## Dec 8 on `new`: {100 * fresh[m].mean():.1f} % of the candidates are new on the list without body; 22 h of recrawl would fill {100 * gets[m].mean():.1f} %,"
          f" so {100 * (P['new']['has'] | gets)[m].mean():.1f} % would have body")
    print("\n## Dec 8 head, fitted on Dec 1 only, 6 seeds; drift = the feature that moved most, in training sd")
    got = {}
    for arm, (parts, features) in ARMS.items():
        model = fit([(q, dec1) for q in parts], features, 6)
        for p in ("new", "old", "cut"):
            rows = is24[P[p]["kw"]]
            got[arm, p] = tops(p, rows, predict(model, P[p]["x"][rows], features))
        trained = [(q, dec1) for q in parts]
        for p in ("new", "old"):
            print(f"  {arm:<24} {p}: {E[24].cov(got[arm, p], 'head'):.2f}, vs formula {line(E[24], got[arm, p], formula[p], 'head')}, "
                  f"vs E {line(E[24], got[arm, p], got[BASE, p], 'head')}, drift {drift(trained, features, P[p]['x'][is24[P[p]['kw']]])}")
        print(f"  {'':<24} expected Dec 15 state: drift {drift(trained, features, soon[m])}; body that came after 22 h is worth {line(E[24], got[arm, 'old'], got[arm, 'cut'], 'head')}", flush=True)
    print("\n## the model for Dec 15: 5 folds of Dec 8 keywords, tested on `new`, 3 seeds")
    plans = {"F now: Dec 1 old + Dec 8 old": lambda k: [("old", dec1), ("old", k)],
             "F + Dec 8 new": lambda k: [("old", dec1), ("old", k), ("new", k)],
             "F + cut": lambda k: [("old", dec1), ("cut", dec1), ("old", k), ("cut", k)],
             "Dec 1 old+cut, Dec 8 new": lambda k: [("old", dec1), ("cut", dec1), ("new", k)]}
    res = {}
    for name, plan in plans.items():
        s = np.zeros(len(P["new"]["y"]))
        for f in range(5):
            b = fit(plan(is24 & (fold != f)), F, 3)
            test = (is24 & (fold == f))[P["new"]["kw"]]
            s[test] = predict(b, P["new"]["x"][test], F)
        res[name] = tops("new", m, s[m])
        first = next(iter(res))
        full = plan(is24)
        print(f"  {name:<30} {E[24].cov(res[name], 'head'):.2f}, vs formula {line(E[24], res[name], formula['new'], 'head')}, vs F now {line(E[24], res[name], res[first], 'head')};"
              f" drift on new {drift(full, F, P['new']['x'][m])}, old {drift(full, F, P['old']['x'][is24[P['old']['kw']]])}, expected {drift(full, F, soon[m])}", flush=True)
    (S / "fresh-tops.json").write_text(json.dumps({**{f"{a}|{p}": v for (a, p), v in got.items()}, **res}, ensure_ascii=False))
    print(f"done {time.time() - t:.0f} s")


if __name__ == "__main__":
    main()
