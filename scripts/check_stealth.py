"""Unnoticeability statistics: clean vs perturbed task graphs (docs/attack_design.md 4.4).

Measurement only. Every statistic is computed on the simple undirected graph (duplicate / reverse
edges collapsed, self loops dropped). Two kinds of comparison per task:

  graph level  clean graph vs perturbed graph      (what an observer of the whole snapshot sees)
  edge level   inserted edges vs clean edges       (do the new edges look like real ones?)

Effect sizes (KS D, Cramer's V, proportion differences) are the primary numbers; with 10^4-10^5
edges p-values are almost always tiny. Added / removed edges are derived from the graphs themselves,
not from perturbation_log.pkl, so the check does not trust the attack's own bookkeeping.

Usage (from repo root, .venv-taco, DGLBACKEND=pytorch):
  python scripts/check_stealth.py --ptb taco_official/data/kindle_random_r0.1_t1234_s0
"""
import argparse
import csv
import os
import pickle

import networkx as nx
import numpy as np
import torch
from scipy import stats


def load(d, t):
    return pickle.load(open(os.path.join(d, f'sub_graph_{t}_by_edges'), 'rb'))


def edge_keys(g):
    n = g.num_nodes()
    s, d = g.edges()
    a, b = torch.minimum(s, d), torch.maximum(s, d)
    keep = a != b
    return torch.unique(a[keep] * n + b[keep]).numpy()


def split(keys, n):
    return keys // n, keys % n


def degrees(keys, n):
    a, b = split(keys, n)
    return np.bincount(np.concatenate([a, b]), minlength=n)


def feat_cos(x, a, b):
    """cosine of raw bag-of-words features; NaN where an endpoint has an all-zero vector."""
    x = x.float()
    norm = x.norm(dim=1)
    c = (x[a] * x[b]).sum(1) / (norm[a] * norm[b]).clamp_min(1e-12)
    c[(norm[a] == 0) | (norm[b] == 0)] = float('nan')
    return c.numpy()


def two_prop_p(k1, n1, k2, n2):
    if min(n1, n2) == 0:
        return float('nan')
    p = (k1 + k2) / (n1 + n2)
    se = np.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    return float(2 * stats.norm.sf(abs(k1 / n1 - k2 / n2) / se)) if se > 0 else float('nan')


def cramers_v(table):
    table = table[:, table.sum(0) > 0]
    if table.shape[1] < 2 or (table.sum(1) == 0).any():
        return float('nan'), float('nan'), float('nan')
    chi2, p, _, _ = stats.chi2_contingency(table)
    v = np.sqrt(chi2 / (table.sum() * (min(table.shape) - 1)))
    return float(chi2), float(p), float(v)


def avg_clustering(keys, n):
    a, b = split(keys, n)
    G = nx.Graph()
    G.add_nodes_from(range(n))
    G.add_edges_from(zip(a.tolist(), b.tolist()))
    return nx.average_clustering(G)


def node_year_map(clean_dir, num_task):
    """global node idx -> index of the task in which the node is new (-1 if never new in an LCC)."""
    year = {}
    for t in range(num_task):
        g = load(clean_dir, t)
        new = g.ndata['new_nodes_mask'].bool()
        for i in g.ndata['node_idxs'][new].tolist():
            year.setdefault(i, t)
    return year


def ks(x, y):
    x, y = x[~np.isnan(x)], y[~np.isnan(y)]
    if len(x) == 0 or len(y) == 0:
        return float('nan'), float('nan')
    r = stats.ks_2samp(x, y)
    return float(r.statistic), float(r.pvalue)


def check_task(gc, gp, t, year, num_task, clustering):
    n = gc.num_nodes()
    assert gp.num_nodes() == n and torch.equal(gc.ndata['node_idxs'], gp.ndata['node_idxs']), \
        f'task {t}: node set / order differs from the clean graph (violates the data interface)'
    kc, kp = edge_keys(gc), edge_keys(gp)
    added, removed = np.setdiff1d(kp, kc), np.setdiff1d(kc, kp)
    row = {'task': t, 'edges_clean': len(kc), 'edges_ptb': len(kp), 'added': len(added), 'removed': len(removed),
           'change_ratio': (len(added) + len(removed)) / max(len(kc), 1)}
    if len(added) + len(removed) == 0:
        return row

    # graph level
    dc, dp = degrees(kc, n), degrees(kp, n)
    row['deg_ks_D'], row['deg_ks_p'] = ks(dc.astype(float), dp.astype(float))
    changed = degrees(np.concatenate([added, removed]), n)
    row['node_changed_max'] = int(changed.max())
    row['node_changed_p99'] = float(np.percentile(changed[changed > 0], 99))
    row['node_affected_frac'] = float((changed > 0).mean())

    y = gc.ndata['y']
    if y.dim() == 2:
        y = y.argmax(1)
    y = y.numpy()

    def homophily(keys):
        a, b = split(keys, n)
        return int((y[a] == y[b]).sum()), len(keys)

    hc, hp = homophily(kc), homophily(kp)
    row['homophily_clean'], row['homophily_ptb'] = hc[0] / hc[1], hp[0] / max(hp[1], 1)
    row['homophily_diff'] = row['homophily_ptb'] - row['homophily_clean']
    row['homophily_p'] = two_prop_p(*hc, *hp)
    if clustering:
        row['clustering_clean'], row['clustering_ptb'] = avg_clustering(kc, n), avg_clustering(kp, n)

    # edge level: inserted edges vs clean edges
    x = gc.ndata['x']
    ca, cb = split(kc, n)
    cos_clean = feat_cos(x, torch.from_numpy(ca), torch.from_numpy(cb))
    row['cos_undefined_clean'] = float(np.isnan(cos_clean).mean())
    if len(added):
        aa, ab = split(added, n)
        cos_add = feat_cos(x, torch.from_numpy(aa), torch.from_numpy(ab))
        row['cos_undefined_added'] = float(np.isnan(cos_add).mean())
        row['cos_mean_clean'], row['cos_mean_added'] = float(np.nanmean(cos_clean)), float(np.nanmean(cos_add))
        row['cos_ks_D'], row['cos_ks_p'] = ks(cos_add, cos_clean)
        ha = homophily(added)
        row['homophily_added'] = ha[0] / ha[1]

        nidx = gc.ndata['node_idxs'].numpy()
        K = num_task + 1  # last bin: year unknown

        def year_counts(a, b):
            ys = [year.get(int(i), -1) for i in np.concatenate([nidx[a], nidx[b]])]
            return np.bincount([v if v >= 0 else num_task for v in ys], minlength=K)

        row['year_chi2'], row['year_p'], row['year_cramers_v'] = cramers_v(
            np.stack([year_counts(ca, cb), year_counts(aa, ab)]))
    if len(removed):
        hr = homophily(removed)
        row['homophily_removed'] = hr[0] / hr[1]
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--clean', default='taco_official/data/kindle')
    ap.add_argument('--ptb', required=True)
    ap.add_argument('--out', default='', help='CSV path; default <ptb>/stealth.csv')
    ap.add_argument('--no_clustering', action='store_true', help='skip average clustering (slowest step)')
    args = ap.parse_args()

    num_task, _ = pickle.load(open(os.path.join(args.clean, 'statistics'), 'rb'))
    year = node_year_map(args.clean, num_task)
    rows = [check_task(load(args.clean, t), load(args.ptb, t), t, year, num_task, not args.no_clustering)
            for t in range(num_task)]
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    out = args.out or os.path.join(args.ptb, 'stealth.csv')
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
    print('written to', out)


if __name__ == '__main__':
    main()
