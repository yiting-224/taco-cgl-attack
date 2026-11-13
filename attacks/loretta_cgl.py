"""LoReTTA adapted to TACO's snapshot-graph node-classification CGL setting.

Design: docs/attack_design.md sections 1-2 and 3b. This produces a poisoned copy of the task graphs
in the attack-data interface (section 6); it does NOT touch the official TACO training logic.

Faithful-to-LoReTTA choices (see section 3b). LoReTTA is surrogate-free and two-stage:
  remove     sparsify by deleting the top-k most important edges. LoReTTA ranks edges by temporal
             PageRank / structural importance (EL_sparsify strategies). A within-task snapshot has no
             finer timestamp, so this degrades to the static structural variant EL_sparsify already
             offers: score edge (u,i) by PR(u)+PR(i) on the task's undirected graph, remove the top k.
  replace    add back the same k edges with a degree-preserving reconnection. LoReTTA uses a
             Havel-Hakimi degree graph + node mapping; the net effect is "each endpoint that lost d
             edges regains d edges to different, non-existent partners". We implement the equivalent,
             exactly degree-preserving configuration-model stub rewiring (reject self-loops, existing
             edges and duplicates). Total stubs = 2k is even, so the global degree distribution is
             preserved -- the property that keeps LoReTTA stealthy on the degree axis.
  budget     k = round(rate * |E_t|) undirected edges removed and k re-added (net |E| unchanged),
             same denominator as T-SPEAR and the random control.

No surrogate model and no labels are used: the harm to node classification is emergent (removed
high-PageRank edges are mostly homophilous hub edges; random reconnection is mostly cross-class).

Usage (repo root, .venv-taco, DGLBACKEND=pytorch):
  python attacks/loretta_cgl.py --rate 0.1 --tasks 1 2 3 4 --seed 0 --strategy pagerank
"""
import argparse
import os
import pickle
import shutil
from collections import Counter

import networkx as nx
import numpy as np
import torch
import dgl


def unique_undirected(src, dst, n):
    a, b = torch.minimum(src, dst), torch.maximum(src, dst)
    keep = a != b
    return torch.unique(a[keep] * n + b[keep])


def edge_importance(keys, n, num_nodes, strategy, seed):
    """Return a score per undirected edge key; higher = more important (removed first)."""
    a = (keys // n).tolist()
    b = (keys % n).tolist()
    if strategy == 'random':
        rng = np.random.default_rng(seed)
        return rng.random(len(keys))
    G = nx.Graph()
    G.add_nodes_from(range(num_nodes))
    G.add_edges_from(zip(a, b))
    if strategy == 'degree':
        s = dict(G.degree())
    elif strategy == 'pagerank':
        s = nx.pagerank(G, max_iter=100, tol=1e-6)
    else:
        raise ValueError(f'unknown strategy {strategy}')
    return np.array([s[ai] + s[bi] for ai, bi in zip(a, b)], dtype=np.float64)


def rewire_degree_preserving(removed_keys, n, existing, rng, max_trials=400):
    """Configuration-model stub rewiring preserving each endpoint's lost degree.

    existing: set of original undirected keys (new edges must avoid all of them). Returns a set of
    new undirected keys, at most len(removed_keys)."""
    deficit = Counter()
    for key in removed_keys:
        deficit[key // n] += 1
        deficit[key % n] += 1
    stubs = []
    for node, d in deficit.items():
        stubs.extend([node] * d)
    added = set()
    target = len(removed_keys)
    for _ in range(max_trials):
        if not stubs or len(added) >= target:
            break
        rng.shuffle(stubs)
        leftover = []
        for j in range(0, len(stubs) - 1, 2):
            u, v = stubs[j], stubs[j + 1]
            if u == v:
                leftover += [u, v]
                continue
            a, b = (u, v) if u < v else (v, u)
            key = a * n + b
            if key in existing or key in added:
                leftover += [u, v]
                continue
            added.add(key)
            if len(added) >= target:
                leftover += stubs[j + 2:]
                break
        if len(stubs) % 2 == 1:
            leftover.append(stubs[-1])
        if len(leftover) == len(stubs):  # a whole pass placed nothing -> stuck
            stubs = leftover
            rng.shuffle(stubs)
            # one more shuffled pass is already covered by the loop; break if truly stuck
            if _ > 2:
                break
        stubs = leftover
    return added


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='taco_official/data/kindle')
    ap.add_argument('--out', default='')
    ap.add_argument('--rate', type=float, default=0.1)
    ap.add_argument('--tasks', type=int, nargs='+', default=[1, 2, 3, 4])
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--strategy', default='pagerank', choices=['pagerank', 'degree', 'random'],
                    help='edge-importance for the removal stage (pagerank = faithful default)')
    args = ap.parse_args()

    num_task, num_class = pickle.load(open(os.path.join(args.src, 'statistics'), 'rb'))
    tasks = args.tasks
    tag = f"loretta_r{args.rate}_t{''.join(map(str, tasks))}_s{args.seed}_{args.strategy}"
    out = args.out or f"{args.src.rstrip('/')}_{tag}"
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(args.src):
        if f == 'statistics' or f.startswith('mask_seed_'):
            shutil.copy(os.path.join(args.src, f), out)

    rng = np.random.default_rng(args.seed)
    log = {}
    for t in range(num_task):
        g = pickle.load(open(os.path.join(args.src, f'sub_graph_{t}_by_edges'), 'rb'))
        if t in tasks:
            n = g.num_nodes()
            src, dst = g.edges()
            uu = unique_undirected(src, dst, n)
            existing = set(uu.tolist())
            k = int(round(args.rate * len(existing)))
            score = edge_importance(uu, n, n, args.strategy, args.seed + t)
            order = np.argsort(-score, kind='stable')  # highest importance first
            removed_keys = uu[torch.as_tensor(order[:k].copy())].tolist()
            rset = set(removed_keys)
            added_keys = rewire_degree_preserving(removed_keys, n, existing, rng)

            # --- apply removal: drop every directed copy of a removed undirected pair ---
            a_all = torch.minimum(src, dst).long()
            b_all = torch.maximum(src, dst).long()
            ekey = a_all * n + b_all
            rem_mask = torch.isin(ekey, torch.tensor(sorted(rset), dtype=torch.long)) & (src != dst)
            eids = rem_mask.nonzero(as_tuple=True)[0]
            g = dgl.remove_edges(g, eids)

            # --- apply replacement: add new undirected edges (both directions) ---
            if added_keys:
                ak = torch.tensor(sorted(added_keys), dtype=torch.long)
                na, nb = ak // n, ak % n
                g.add_edges(torch.cat([na, nb]), torch.cat([nb, na]))

            nidx = g.ndata['node_idxs']
            rk = torch.tensor(sorted(rset), dtype=torch.long)
            ra, rb = rk // n, rk % n
            removed_log = torch.stack([nidx[ra], nidx[rb]]) if len(rk) else torch.zeros(2, 0, dtype=torch.long)
            if added_keys:
                added_log = torch.stack([nidx[na], nidx[nb]])
            else:
                added_log = torch.zeros(2, 0, dtype=torch.long)
            log[t] = {'added': added_log, 'removed': removed_log}
            print(f'task {t}: |E|={len(existing)} k={k} removed={len(rset)} readded={len(added_keys)} '
                  f'strategy={args.strategy} (net |E|={len(existing) - len(rset) + len(added_keys)})')
        pickle.dump(g, open(os.path.join(out, f'sub_graph_{t}_by_edges'), 'wb'))
    pickle.dump(log, open(os.path.join(out, 'perturbation_log.pkl'), 'wb'))
    print('written to', out)


if __name__ == '__main__':
    main()
