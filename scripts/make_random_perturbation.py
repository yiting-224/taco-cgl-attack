"""Random-edge control data (docs/attack_design.md 4.1, 'same-budget random control').

For each selected task t, insert k = round(rate * |E_t|) undirected edges between uniformly random
node pairs of the task graph (no self loops, no existing edges, no duplicates); |E_t| = number of
unique undirected edges. Output follows the attack data interface (docs/attack_design.md section 6).

Usage (from repo root, .venv-taco, DGLBACKEND=pytorch):
  python scripts/make_random_perturbation.py --rate 0.1 --tasks 1 2 3 4 --seed 0
"""
import argparse
import os
import pickle
import shutil

import numpy as np
import torch


def unique_undirected(src, dst, n):
    a, b = torch.minimum(src, dst), torch.maximum(src, dst)
    keep = a != b
    return torch.unique(a[keep] * n + b[keep])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='taco_official/data/kindle')
    ap.add_argument('--out', default='')
    ap.add_argument('--rate', type=float, required=True)
    ap.add_argument('--tasks', type=int, nargs='+', default=None, help='default: all tasks')
    ap.add_argument('--seed', type=int, default=0)
    args = ap.parse_args()

    num_task, _ = pickle.load(open(os.path.join(args.src, 'statistics'), 'rb'))
    tasks = args.tasks if args.tasks is not None else list(range(num_task))
    out = args.out or f"{args.src.rstrip('/')}_random_r{args.rate}_t{''.join(map(str, tasks))}_s{args.seed}"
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
            existing = set(unique_undirected(src, dst, n).tolist())
            k = int(round(args.rate * len(existing)))
            chosen = set()
            while len(chosen) < k:
                u = rng.integers(0, n, size=2 * (k - len(chosen)) + 16)
                v = rng.integers(0, n, size=u.shape[0])
                for a, b in zip(np.minimum(u, v).tolist(), np.maximum(u, v).tolist()):
                    key = a * n + b
                    if a != b and key not in existing and key not in chosen:
                        chosen.add(key)
                        if len(chosen) == k:
                            break
            keys = torch.tensor(sorted(chosen), dtype=torch.long)
            a, b = keys // n, keys % n
            g.add_edges(torch.cat([a, b]), torch.cat([b, a]))
            nidx = g.ndata['node_idxs']
            log[t] = {'added': torch.stack([nidx[a], nidx[b]]), 'removed': torch.zeros(2, 0, dtype=torch.long)}
            print(f'task {t}: |E| = {len(existing)} undirected, added {k}')
        pickle.dump(g, open(os.path.join(out, f'sub_graph_{t}_by_edges'), 'wb'))
    pickle.dump(log, open(os.path.join(out, 'perturbation_log.pkl'), 'wb'))
    print('written to', out)


if __name__ == '__main__':
    main()
