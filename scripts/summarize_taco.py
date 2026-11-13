"""Summarise TACO raw result pickles (written by patched taco_official/src/train.py).

a[i][j][run] = metric on task j after training task i (i, j < T).
AP  = mean_j a[T-1][j]
AF  (official code) = mean_{j<T} ( max_{i<T} a[i][j] - a[T-1][j] )
AF  (standard)      = mean_{j<T-1} ( max_{j<=i<T-1} a[i][j] - a[T-1][j] )
LA  (learning acc.) = mean_j a[j][j]      -- separates "task learned badly" from "task forgotten"

Usage:
  python scripts/summarize_taco.py [pkl ...]
  python scripts/summarize_taco.py --baseline CLEAN.pkl OTHER.pkl ...   # paired tests vs baseline
  python scripts/summarize_taco.py --matrix f1 X.pkl                    # mean a[i][j] matrix

Paired tests (docs/attack_design.md 4.3) pair run r of each file with run r of the baseline; this is
valid because all configurations share mask seeds and --seed. Holm correction is applied per
(metric, measure) across the compared files.
"""
import argparse
import glob
import pickle

import numpy as np
from scipy import stats

MEASURES = ('AP', 'AF(code)', 'AF(std)', 'LA')


def metrics(raw):
    a = np.array(raw)[:-1, :-1, :]  # drop the summary row / column -> [T, T, runs]
    T = a.shape[0]
    ap = a[T - 1].mean(0)
    af_code = (a.max(0) - a[T - 1]).mean(0)
    af_std = np.stack([a[j:T - 1, j].max(0) - a[T - 1, j] for j in range(T - 1)]).mean(0)
    la = np.stack([a[j, j] for j in range(T)]).mean(0)
    return dict(zip(MEASURES, (ap, af_code, af_std, la)))


def fmt(x):
    return f"{100 * x.mean():6.2f} ± {100 * x.std():5.2f}"


def holm(pvals):
    p = np.asarray(pvals, dtype=float)
    order = np.argsort(p)
    adj = np.empty_like(p)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p) - rank) * p[i]))
        adj[i] = running
    return adj


def paired(x, base):
    d = x - base
    n = len(d)
    ci = stats.t.ppf(0.975, n - 1) * d.std(ddof=1) / np.sqrt(n) if n > 1 else float('nan')
    p_t = stats.ttest_rel(x, base).pvalue if n > 1 else float('nan')
    try:
        p_w = stats.wilcoxon(x, base).pvalue
    except ValueError:  # all differences zero
        p_w = 1.0
    return d.mean(), ci, p_t, p_w


def name(p):
    n = p.split('/')[-1].replace('_raw.pkl', '')
    prefix = 'DYGRA_GCN_kindle_reduction_0.5_'
    return n[len(prefix):] if n.startswith(prefix) and len(n) > len(prefix) else n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('paths', nargs='*')
    ap.add_argument('--baseline', default='')
    ap.add_argument('--matrix', default='', choices=['', 'f1', 'bac', 'acc'])
    args = ap.parse_args()
    paths = args.paths or sorted(glob.glob("taco_official/results/kindle/*_raw.pkl"))
    data = {p: pickle.load(open(p, "rb")) for p in ([args.baseline] if args.baseline else []) + paths}

    if args.matrix:
        for p in paths:
            a = np.array(data[p][args.matrix])[:-1, :-1, :].mean(2) * 100
            print(name(p))
            for i, row in enumerate(a):
                print(f"  after task {i}: " + " ".join(f"{v:6.2f}" if j <= i else "     -" for j, v in enumerate(row)))
        return

    print(f"{'run':50s} {'metric':4s} " + " ".join(f"{m:>15s}" for m in MEASURES))
    for p in data:
        for m in ("f1", "bac"):
            r = metrics(data[p][m])
            print(f"{name(p)[:50]:50s} {m:4s} " + " ".join(f"{fmt(r[k]):>15s}" for k in MEASURES))

    if not args.baseline:
        return
    others = [p for p in paths if p != args.baseline]
    print(f"\nPaired vs baseline {name(args.baseline)} (Δ in points, 95% CI; p: paired t / Wilcoxon, Holm-adjusted)")
    for m in ("f1", "bac"):
        base = metrics(data[args.baseline][m])
        for k in MEASURES:
            res = []
            for p in others:
                x = metrics(data[p][m])[k]
                if len(x) != len(base[k]):
                    raise ValueError(f'{p}: {len(x)} runs vs baseline {len(base[k])}; cannot pair')
                res.append(paired(x, base[k]))
            if not res:
                continue
            pt_adj, pw_adj = holm([r[2] for r in res]), holm([r[3] for r in res])
            for p, r, a1, a2 in zip(others, res, pt_adj, pw_adj):
                print(f"  {m:4s} {k:9s} {name(p)[:45]:45s} Δ {100 * r[0]:+6.2f} ± {100 * r[1]:5.2f}"
                      f"   p_t {a1:.4f}   p_w {a2:.4f}")


if __name__ == '__main__':
    main()
