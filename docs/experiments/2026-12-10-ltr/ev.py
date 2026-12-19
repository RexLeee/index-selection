"""RankCov as rankjob.count_ranks + tally, and a keyword cluster bootstrap."""
import json
from collections import defaultdict
import numpy as np
class Ev:
    def __init__(self, D, batch, seed=20261210, draws=10000):
        rows = [r for r in json.load(open(f"{D}/data/rows.json")) if r["b"] == batch]
        self.rows = rows; self.kws = sorted({r["kw"] for r in rows}); ix = {k: i for i, k in enumerate(self.kws)}
        self.tags = ("random", "head") if batch == 23 else ("head",)
        self.st, self.own, self.nk = {}, {}, {}
        for t in (*self.tags, "all"):
            by = defaultdict(list)
            for r in rows:
                if t == "all" or t in r["tags"]: by[r["canon"]].append(r)
            self.st[t] = list(by.values()); self.own[t] = np.array([min(ix[r["kw"]] for r in rs) for rs in self.st[t]])
            self.nk[t] = np.bincount(self.own[t], minlength=len(self.kws)).astype(float)
        self.idx = np.random.default_rng(seed).integers(0, len(self.kws), size=(draws, len(self.kws)))
    def hits(self, tops, t):
        S = {k: set(v) for k, v in tops.items()}
        return np.array([any(r["idx"] and set(r["ids"]) & S.get(r["kw"], set()) for r in rs) for rs in self.st[t]], float)
    def cov(self, tops, t): return 100 * self.hits(tops, t).mean()
    def delta(self, a, b, t):
        d = self.hits(a, t) - self.hits(b, t); dk = np.bincount(self.own[t], weights=d, minlength=len(self.kws))
        bo = 100 * dk[self.idx].sum(1) / self.nk[t][self.idx].sum(1)
        return 100 * d.mean(), *np.percentile(bo, [2.5, 97.5]), int((d < 0).sum()), int((d > 0).sum())
def topk(ids, hosts, score, cap=3, k=10):
    order = np.lexsort((np.array(ids, dtype=np.uint64), -np.asarray(score))); seen, out = defaultdict(int), []
    for j in order:
        if seen[hosts[j]] < cap:
            seen[hosts[j]] += 1; out.append(ids[j])
            if len(out) == k: break
    return out
