"""Data and helpers of the 12-11 backtests and tuning (PREREG-1211.md).

States, each one batch's keywords on one index:
  S1 Dec 1 x r1201, S2 Dec 1 x old, S3 Dec 8 x r1208 ("new"), S4 Dec 8 x old, S5 Dec 8 x r1201.
A part of a training set is (index, keyword mask); the mask picks keywords in `NAMES`.
"""
import json
import zlib
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import lightgbm as lgb
import numpy as np
from ev import Ev, topk
from isel import ltr

D = Path(__file__).resolve().parent
NEW, R1201 = D / "data" / "new-list", D / "data" / "r1201"
FEATURES = list(ltr.FEATURES)
HIST = [f for f in FEATURES if f not in ltr.LINK_FEATURES]
PARAMS = {"objective": "lambdarank", "learning_rate": 0.05, "num_leaves": 31,
          "min_data_in_leaf": 100, "feature_fraction": 0.6, "bagging_fraction": 0.8,
          "bagging_freq": 1, "lambda_l2": 5, "lambdarank_truncation_level": 100, "verbose": -1,
          "num_threads": 6, "deterministic": True, "force_row_wise": True}
TREES = 500
GROUPS = {
    "BM25": ["bt", "bb", "bu", "tx", "fb", "n_bt", "n_bb", "n_bu", "n_tx", "n_fb"],
    "title and URL words": ["cov_t", "cov_u", "ex_t", "st_t", "len_t", "ratio_t", "ntok"],
    "list rank": ["lp"],
    "URL shape": ["depth", "url_len", "has_q", "is_root", "digits"],
    "language": ["same_script", "lang_share", "en"],
    "host history": ["h_all", "h_script", "h_hp", "h_pos", "h_knn", "h_knn_hp"],
    "inlinks": ["lnin", "lnext"],
}
COL = {f: n for n, f in enumerate(FEATURES)}


@dataclass
class State:
    x: np.ndarray
    y: np.ndarray
    kw: np.ndarray
    id: np.ndarray
    graded: np.ndarray = field(default=None)


def _graded(names, kw, ids, rows):
    """3 for a golden URL at Google position 1-3, 2 at 4-6, 1 at 7-10, else 0."""
    best = {}
    for r in rows:
        for i in r["ids"]:
            key = (r["kw"], int(i))
            best[key] = min(best.get(key, 99), r["g"])
    g = np.array([best.get((names[k], int(i)), 99) for k, i in zip(kw, ids, strict=True)])
    return np.select([g <= 3, g <= 6, g <= 10], [3, 2, 1], 0).astype(np.int8)


def _hist_at(z, p, depth):
    raise SystemExit(f"history arms are built at the recipe's depth only, not {p} at {depth}")


class Data:
    def __init__(self, with_r1201=True):
        meta = json.loads((NEW / "fresh.json").read_text())
        self.names, self.hosts = meta["kw"], meta["hosts"]
        rows = json.loads((D / "data" / "rows.json").read_text())
        z = np.load(NEW / "fresh.npz")
        self.states = {p: State(z[f"{p}_x"], z[f"{p}_y"], z[f"{p}_kw"], z[f"{p}_id"])
                       for p in ("old", "new")}
        if with_r1201 and (R1201 / "r1201.npz").exists():
            r = np.load(R1201 / "r1201.npz")
            extra = json.loads((R1201 / "r1201.json").read_text())
            if extra["kw"] != self.names:
                raise SystemExit("r1201.json keywords differ from fresh.json")
            self.hosts |= extra["hosts"]
            self.states["r1201"] = State(r["x"], r["y"], r["kw"], r["id"])
        for s in self.states.values():
            s.graded = _graded(self.names, s.kw, s.id, rows)
            if not np.array_equal(s.graded > 0, s.y > 0):
                raise SystemExit("graded labels disagree with the binary ones")
        self.ev = {b: Ev(str(D), b) for b in (23, 24)}
        for e in self.ev.values():     # a candidate is in the index, so on its list
            for r in e.rows:
                r["idx"] = True
        self.is23, self.is24 = (np.array([k in set(self.ev[b].kws) for k in self.names])
                                for b in (23, 24))
        self.dec1, self.dec8 = self.is23 & ~self.is24, self.is24 & ~self.is23
        self.fold = np.array([zlib.crc32(("f" + k).encode()) % 5 for k in self.names])
        self.labels = rows

    @contextmanager
    def variant(self, hist=None, depth=None):
        """The states with the history columns of data/hist-<hist>.npz, and r1201 at `depth`."""
        saved = dict(self.states)
        try:
            if depth is not None:
                r = np.load(R1201 / f"r1201-d{depth}.npz")
                self.states["r1201"] = State(r["x"], r["y"], r["kw"], r["id"],
                                             _graded(self.names, r["kw"], r["id"], self.labels))
            if hist is not None:
                z = np.load(D / "data" / f"hist-{hist}.npz")
                cols = [COL[f] for f in ltr.HISTORY_FEATURES]
                for p, s in self.states.items():
                    x = s.x.copy()
                    x[:, cols] = z[p] if depth is None or p != "r1201" else _hist_at(z, p, depth)
                    self.states[p] = State(x, s.y, s.kw, s.id, s.graded)
            yield self
        finally:
            self.states = saved

    def rows(self, p, keep):
        return keep[self.states[p].kw]

    def fit(self, parts, features=FEATURES, params=None, seeds=6, trees=TREES, label="binary",
            weight=None, placebo=False):
        """LightGBM models, one per seed, on `parts`: (index, keyword mask) pairs.

        Keywords without a golden candidate are left out, as lambdarank learns nothing there.
        `weight` "golden" weighs each keyword by its golden candidates: RankCov counts URLs,
        while lambdarank's normalized lambdas give every keyword about the same pull.
        """
        cols = [COL[f] for f in features]
        x, y, g, pos = [], [], [], []
        rng = np.random.default_rng(20261211)
        for p, keep in parts:
            s = self.states[p]
            lab = s.graded if label == "graded" else s.y
            gold = np.bincount(s.kw, weights=s.y, minlength=len(self.names)) > 0
            take = (keep & gold)[s.kw]
            yy = lab[take].copy()
            groups = np.unique(s.kw[take], return_counts=True)[1]
            if placebo:
                start = 0
                for n in groups:
                    yy[start:start + n] = rng.permutation(yy[start:start + n])
                    start += n
            x.append(s.x[take][:, cols])
            y.append(yy)
            g.append(groups)
            pos.append(np.bincount(s.kw[take], weights=s.y[take])[np.unique(s.kw[take])])
        x, y, g, pos = np.vstack(x), np.concatenate(y), np.concatenate(g), np.concatenate(pos)
        params = {**PARAMS, **(params or {})}
        w = None
        if weight == "golden":
            w = np.repeat(pos / pos.mean(), g)
        # One Dataset per seed: its bins are drawn with the seed, as the bundles were trained.
        return [lgb.train({**params, "seed": s}, lgb.Dataset(
            x, y, group=g, weight=w, feature_name=list(features)), trees)
            for s in range(seeds)], x

    def predict(self, boosters, p, take, features=FEATURES):
        x = self.states[p].x[take][:, [COL[f] for f in features]]
        return np.sum([b.predict(x, raw_score=True, num_threads=PARAMS["num_threads"])
                       for b in boosters], axis=0)

    def tops(self, p, take, score, cap=3):
        s, out = self.states[p], {}
        at = np.flatnonzero(take)
        for part in np.split(np.arange(len(at)), np.flatnonzero(np.diff(s.kw[at])) + 1):
            if not len(part):
                continue
            own = s.id[at[part]].tolist()
            out[self.names[s.kw[at[part[0]]]]] = [
                str(i) for i in topk(own, [self.hosts[str(i)] for i in own], score[part], cap)]
        return out

    def cv(self, plan, test, keep, **fit_args):
        """Five folds by keyword: `plan(mask)` gives the parts trained without the fold."""
        s = self.states[test]
        score = np.zeros(len(s.y))
        for f in range(5):
            boosters, _ = self.fit(plan(self.fold != f), **fit_args)
            take = self.rows(test, keep & (self.fold == f))
            score[take] = self.predict(boosters, test, take, fit_args.get("features", FEATURES))
        take = self.rows(test, keep)
        return self.tops(test, take, score[take])

    def heldout(self, parts, test, keep, **fit_args):
        boosters, x = self.fit(parts, **fit_args)
        take = self.rows(test, keep)
        features = fit_args.get("features", FEATURES)
        return self.tops(test, take, self.predict(boosters, test, take, features)), boosters, x

    def drift(self, x_train, p, keep, features=FEATURES):
        x = self.states[p].x[self.rows(p, keep)][:, [COL[f] for f in features]].astype(np.float64)
        mean, sd = x_train.mean(axis=0, dtype=np.float64), x_train.std(axis=0, dtype=np.float64)
        moved = np.abs(x.mean(axis=0) - mean) / np.maximum(sd, 1e-9)
        n = int(moved.argmax())
        return features[n], float(moved[n])


def line(ev, a, b, tag):
    d, lo, hi, lost, won = ev.delta(a, b, tag)
    return f"{d:+.2f} [{lo:+.2f}, {hi:+.2f}] -{lost}/+{won}"


def score(data, tops, batch):
    ev = data.ev[batch]
    return {t: round(float(ev.cov(tops, t)), 2) for t in (*ev.tags, "all")}
