"""Summarise TACO raw result pickles (written by patched taco_official/src/train.py).

a[i][j][run] = metric on task j after training task i (i, j < T).
AP  = mean_j a[T-1][j]
AF  (official code) = mean_{j<T} ( max_{i<T} a[i][j] - a[T-1][j] )
AF  (standard)      = mean_{j<T-1} ( max_{j<=i<T-1} a[i][j] - a[T-1][j] )
"""
import glob
import pickle
import sys

import numpy as np


def metrics(raw):
    a = np.array(raw)[:-1, :-1, :]  # drop the summary row / column -> [T, T, runs]
    T = a.shape[0]
    ap = a[T - 1].mean(0)
    af_code = (a.max(0) - a[T - 1]).mean(0)
    af_std = np.stack([a[j:T - 1, j].max(0) - a[T - 1, j] for j in range(T - 1)]).mean(0)
    return ap, af_code, af_std


def fmt(x):
    return f"{100 * x.mean():6.2f} ± {100 * x.std():5.2f}"


paths = sys.argv[1:] or sorted(glob.glob("taco_official/results/kindle/*_raw.pkl"))
print(f"{'run':55s} {'metric':4s} {'AP':>15s} {'AF(code)':>15s} {'AF(std)':>15s}")
for p in paths:
    d = pickle.load(open(p, "rb"))
    for m in ("f1", "bac"):
        ap, afc, afs = metrics(d[m])
        print(f"{p.split('/')[-1][:55]:55s} {m:4s} {fmt(ap):>15s} {fmt(afc):>15s} {fmt(afs):>15s}")
