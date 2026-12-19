"""Backtests and tuning of PREREG-1211.md.

  uv run --directory <repo>/IndexSelectionV2 python -B <this folder>/bt.py base
  ... bt.py screen <r1201|old> [arm ...]    BT-23a, 3 seeds, the Dec 1 keywords on that index
  ... bt.py confirm <arm ...>               BT-24 and BT-23b, 6 seeds

Results go to out/bt-<command>-<index>.jsonl, one line per arm, so a rerun skips what is done.
"""
import json
import sys
import time

import numpy as np
from exp import FEATURES, GROUPS, D, Data, line, score

OUT = D / "out"


def draws(n=16, seed=20261211):
    """The random search of arm 3: (name, settings) pairs, drawn once."""
    rng = np.random.default_rng(seed)
    out = []
    for k in range(n):
        lr, trees = [(0.05, 500), (0.03, 800), (0.1, 250)][rng.integers(3)]
        p = {"num_leaves": int(rng.choice([15, 31, 63])),
             "min_data_in_leaf": int(rng.choice([50, 100, 200, 400])),
             "feature_fraction": float(rng.choice([0.4, 0.6, 0.8])),
             "lambda_l2": float(rng.choice([1, 5, 20])), "learning_rate": lr}
        out.append((f"rs{k:02d}", {"params": p, "trees": trees}))
    return out


def arms():
    """Every arm as {name: fit arguments}; `plan` names the training set of the arm."""
    a = {"base": {}, "placebo": {"placebo": True},
         "xendcg": {"params": {"objective": "rank_xendcg"}},
         "old15": {"params": {"num_leaves": 15, "lambdarank_truncation_level": 20}, "trees": 250},
         **{f"trunc{t}": {"params": {"lambdarank_truncation_level": t}} for t in (10, 13, 20, 30, 50)},
         "graded": {"label": "graded"}, "nonorm": {"params": {"lambdarank_norm": False}},
         **dict(draws()),
         **{f"seeds{n}": {"seeds": n} for n in (1, 6, 12)},
         "golden_w": {"weight": "golden"},
         "with_old": {"plan": "both"}, "only_old": {"plan": "old"}, "with_dec8": {"plan": "dec8"},
         **{f"hist_{n}": {"hist": n} for n in ("n20", "n100", "s05", "s20")},
         **{f"depth{d}": {"depth": d} for d in (100, 300, 400)},
         **{f"drop_{g.split()[0].lower()}": {"features": [f for f in FEATURES if f not in cols]}
            for g, cols in GROUPS.items()}}
    return a


def plan_of(data, name, test):
    """The training parts of BT-23a for one arm, given the fold's keyword mask."""
    other = "old" if test == "r1201" else "r1201"

    def plan(mask):
        own = [(test, mask & data.is23)]
        if name == "both" and other in data.states:
            return [*own, (other, mask & data.is23)]
        if name == "old":
            return [("old", mask & data.is23)]
        if name == "dec8":
            extra = [("new", data.dec8), ("old", data.dec8)]
            if "r1201" in data.states:
                extra.append(("r1201", data.dec8))
            return [*own, *extra]
        return own
    return plan


def done(path):
    if not path.exists():
        return {}
    return {o["arm"]: o for o in map(json.loads, path.read_text().splitlines())}


def base(data):
    """Bundle E's recipe again: Dec 1 on the old index, tested on Dec 8."""
    t = time.time()
    tops, _, x = data.heldout([("old", data.dec1)], "new", data.is24)
    old, _, _ = data.heldout([("old", data.dec1)], "old", data.is24)
    formula = {p: json.loads((D / "data" / "new-list" / f"tops-{p}.json").read_text())["formula"]
               for p in ("new", "old")}
    e = data.ev[24]
    print(f"E recipe: new {e.cov(tops, 'head'):.2f} (log 17.01), old {e.cov(old, 'head'):.2f} "
          f"(log 14.53); formula new {e.cov(formula['new'], 'head'):.2f} (13.29), "
          f"old {e.cov(formula['old'], 'head'):.2f} (10.94); drift new {data.drift(x, 'new', data.is24)}"
          f" ({time.time() - t:.0f} s)", flush=True)
    placebo, _, _ = data.heldout([("old", data.dec1)], "new", data.is24, placebo=True)
    print(f"placebo (labels shuffled in each keyword): new {e.cov(placebo, 'head'):.2f}", flush=True)
    cv = data.cv(lambda m: [("old", m & data.is23)], "old", data.is23, seeds=2)
    print(f"Dec 1 on old, 5 folds, 2 seeds: all {data.ev[23].cov(cv, 'all'):.2f} (log 15.22) "
          f"{score(data, cv, 23)} ({time.time() - t:.0f} s)", flush=True)


def screen(data, test, names):
    path = OUT / f"bt-screen-{test}.jsonl"
    have, every = done(path), arms()
    ref = have.get("base", {}).get("tops")
    for name in names or every:
        if name in have:
            continue
        t = time.time()
        args = dict(every[name])
        if "depth" in args and test != "r1201":
            continue
        plan = plan_of(data, args.pop("plan", ""), test)
        args.setdefault("seeds", 3)
        with data.variant(args.pop("hist", None), args.pop("depth", None)):
            tops = data.cv(plan, test, data.is23, **args)
        row = {"arm": name, "cov": score(data, tops, 23), "seconds": round(time.time() - t),
               "args": {k: v for k, v in args.items() if k != "features"}, "tops": tops}
        if ref is not None:
            row["vs_base"] = {g: line(data.ev[23], tops, ref, g) for g in ("head", "random", "all")}
        ref = ref if ref is not None else tops
        with path.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(f"{name:<12} {row['cov']} vs base {row.get('vs_base', {}).get('all', '-')} "
              f"({row['seconds']} s)", flush=True)


def split(name):
    args = dict(arms()[name])
    return args.pop("plan", ""), args.pop("hist", None), args.pop("depth", None), args


def formulas():
    """The formula's top 10s: Dec 8 on new and old, Dec 1 and Dec 8 on r1201 (control.py)."""
    out = {p: json.loads((D / "data" / "new-list" / f"tops-{p}.json").read_text())["formula"]
           for p in ("new", "old")}
    days = json.loads((D / "data" / "r1201" / "control.json").read_text())["days"]
    out["r1201"] = days["2026-12-01"]["tops"] | days["2026-12-08"]["tops"]
    return out


def confirm(data, names):
    """BT-23a with 6 seeds, BT-24 and BT-23b for arm 0 and `names`."""
    path = OUT / "bt-confirm.jsonl"
    have, f = done(path), formulas()
    base_row = have.get("base")
    for name in ["base", *names]:
        if name in have:
            continue
        t = time.time()
        plan, hist, depth, args = split(name)
        args.setdefault("seeds", 6)
        features = args.get("features", FEATURES)
        row = {"arm": name, "args": {k: v for k, v in args.items() if k != "features"},
               "features": len(features)}
        with data.variant(hist, depth):
            row["t23a"] = data.cv(plan_of(data, plan, "r1201"), "r1201", data.is23, **args)
            train24 = {"": [("r1201", data.dec1)], "both": [("r1201", data.dec1), ("old", data.dec1)],
                       "old": [("old", data.dec1)]}.get(plan)
            if train24:
                boosters, x = data.fit(train24, **args)
                for p in ("new", "old"):
                    take = data.rows(p, data.is24)
                    row[f"t24_{p}"] = data.tops(p, take, data.predict(boosters, p, take, features))
                row["drift_new"] = data.drift(x, "new", data.is24, features)
            train23b = [("new", data.dec8), ("old", data.dec8)]
            if plan == "dec8":
                train23b.append(("r1201", data.dec8))
            boosters, _ = data.fit(train23b, **args)
            take = data.rows("r1201", data.is23)
            row["t23b"] = data.tops("r1201", take, data.predict(boosters, "r1201", take, features))
        row["seconds"] = round(time.time() - t)
        with path.open("a") as fh:
            fh.write(json.dumps(row) + "\n")
        base_row = base_row or row
        report(data, row, base_row, f)


def pooled(data, a23, b23, a24, b24):
    """RankCov change over Dec 1 (all) and Dec 8 (head) together, keywords resampled."""
    num, den, total, n = 0, 0, 0.0, 0
    for ev, a, b, tag in ((data.ev[23], a23, b23, "all"), (data.ev[24], a24, b24, "head")):
        d = ev.hits(a, tag) - ev.hits(b, tag)
        dk = np.bincount(ev.own[tag], weights=d, minlength=len(ev.kws))
        num = num + dk[ev.idx].sum(1)
        den = den + ev.nk[tag][ev.idx].sum(1)
        total, n = total + d.sum(), n + len(d)
    lo, hi = np.percentile(100 * num / den, [2.5, 97.5])
    return f"{100 * total / n:+.2f} [{lo:+.2f}, {hi:+.2f}]"


def report(data, row, base_row, f):
    e23, e24 = data.ev[23], data.ev[24]
    out = [f"## {row['arm']} ({row['seconds']} s)"]
    for key, label in (("t23a", "BT-23a S1, 5 folds"), ("t23b", "BT-23b S1, Dec 8 only")):
        cov = {g: round(float(e23.cov(row[key], g)), 2) for g in e23.tags}
        out.append(f"  {label:<24} {cov}; vs formula on r1201 "
                   f"{ {g: line(e23, row[key], f['r1201'], g) for g in e23.tags} }; vs arm 0 "
                   f"{ {g: line(e23, row[key], base_row[key], g) for g in (*e23.tags, 'all')} }")
    for p, state in (("new", "S3"), ("old", "S4")):
        key = f"t24_{p}"
        if key in row:
            out.append(f"  BT-24 {state} ({p:<3})          head {e24.cov(row[key], 'head'):.2f}; "
                       f"vs formula {line(e24, row[key], f[p], 'head')}; "
                       f"vs arm 0 {line(e24, row[key], base_row[key], 'head')}")
    if "t24_new" in row:
        out.append(f"  pooled vs arm 0 (BT-23a all + BT-24 S3): "
                   f"{pooled(data, row['t23a'], base_row['t23a'], row['t24_new'], base_row['t24_new'])};"
                   f" drift on S3 {row['drift_new'][0]} {row['drift_new'][1]:.2f}")
    print("\n".join(out), flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1]
    data = Data()
    if cmd == "base":
        base(data)
    elif cmd == "screen":
        screen(data, sys.argv[2], sys.argv[3:])
    elif cmd == "confirm":
        confirm(data, sys.argv[2:])
    elif cmd == "report":
        rows = done(OUT / "bt-confirm.jsonl")
        for r in rows.values():
            report(data, r, rows["base"], formulas())
    else:
        raise SystemExit(__doc__)
