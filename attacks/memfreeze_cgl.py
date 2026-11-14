"""MemFreezing (Dai et al., ICML 2025) adapted to TACO's snapshot-graph node-classification CGL.

Design: docs/attack_design.md sections 1-2 and 3d. Produces a poisoned copy of the task graphs
in the attack-data interface (section 6); does NOT touch the official TACO training logic.

MemFreezing's idea on memory-based TGNNs: inject fake edges that push victim nodes' *memory* into a
frozen / stale state, so the disruption is long-lasting and spreads to neighbours over time, under
limited future knowledge (the attacker does not see future interactions).

TACO has no per-node memory module, but DYGRA carries information across tasks through (a) its
reservoir buffer and (b) the topology-aware coarsening that merges nodes into persistent super-nodes.
The nodes that actually carry information forward are the *persistent* nodes -- old nodes that recur in
later snapshots. Port (see section 3d):
  target     persistent, high-influence nodes = old nodes (NOT new_nodes_mask) with the highest degree
             (most likely to be kept in the reservoir / central to coarsening, and sure to recur).
             "Limited future knowledge" = we only use task t's own graph to choose and attack.
  freeze     concentrate many edges on each target, connecting it to nodes of *different, diverse*
             (surrogate-predicted) classes. Message passing then averages the target's neighbourhood
             into a flat, non-discriminative representation: its embedding stops reflecting its true
             class -- the structural analogue of a frozen memory state.
  spread     prefer attaching targets to the task's *new* nodes, so the frozen signal is injected into
             the newest part of the graph, which is exactly what is carried into the next task.
  budget     total k_t = round(rate * |E_t|), spread over the top targets with a per-target cap (the
             cap is large on purpose -- concentration is what "freezes" a node, unlike T-SPEAR which
             spreads thinly and LoReTTA which preserves degree).

Usage (repo root, .venv-taco, DGLBACKEND=pytorch):
  python attacks/memfreeze_cgl.py --rate 0.1 --tasks 1 2 3 4 --seed 0 --cap 30
"""
import argparse
import copy
import os
import pickle
import shutil
import sys

import numpy as np
import torch
import torch.nn.functional as F
import dgl

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'taco_official', 'src'))
from models import GCN  # noqa: E402


def unique_undirected(src, dst, n):
    a, b = torch.minimum(src, dst), torch.maximum(src, dst)
    keep = a != b
    return torch.unique(a[keep] * n + b[keep])


def train_surrogate(g, num_class, train_mask, epochs, lr, device, seed):
    torch.manual_seed(seed)
    net = GCN(g.ndata['x'].shape[1], 48, num_class).to(device)
    opt = torch.optim.Adam(net.parameters(), lr=lr)
    gg = dgl.add_self_loop(copy.deepcopy(g).to(device))
    x = gg.ndata['x'].float()
    y = gg.ndata['y']; y = y.argmax(1) if y.dim() == 2 else y
    tm = train_mask.to(device)
    net.train()
    for _ in range(epochs):
        opt.zero_grad()
        out = F.log_softmax(net(gg, x), 1)
        F.nll_loss(out[tm], y[tm]).backward()
        opt.step()
    net.eval()
    with torch.no_grad():
        pred = F.softmax(net(gg, x), 1).argmax(1)
    return pred.cpu().numpy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='taco_official/data/kindle')
    ap.add_argument('--out', default='')
    ap.add_argument('--rate', type=float, default=0.1)
    ap.add_argument('--tasks', type=int, nargs='+', default=[1, 2, 3, 4])
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--cap', type=int, default=30, help='edges injected per target (concentration)')
    ap.add_argument('--epochs', type=int, default=100)
    ap.add_argument('--lr', type=float, default=0.01)
    ap.add_argument('--gpu', type=int, default=0)
    args = ap.parse_args()

    device = torch.device('cuda:0' if args.gpu == 0 and torch.cuda.is_available() else 'cpu')
    num_task, num_class = pickle.load(open(os.path.join(args.src, 'statistics'), 'rb'))
    tasks = args.tasks
    tag = f"memfreeze_r{args.rate}_t{''.join(map(str, tasks))}_s{args.seed}_c{args.cap}"
    out = args.out or f"{args.src.rstrip('/')}_{tag}"
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(args.src):
        if f == 'statistics' or f.startswith('mask_seed_'):
            shutil.copy(os.path.join(args.src, f), out)
    train_mask0 = pickle.load(open(os.path.join(args.src, 'mask_seed_0'), 'rb'))

    rng = np.random.default_rng(args.seed)
    log = {}
    for t in range(num_task):
        g = pickle.load(open(os.path.join(args.src, f'sub_graph_{t}_by_edges'), 'rb'))
        if t in tasks:
            n = g.num_nodes()
            src, dst = g.edges()
            existing = set(unique_undirected(src, dst, n).tolist())
            k = max(1, int(round(args.rate * len(existing))))
            pred = train_surrogate(g, num_class, train_mask0[t][0], args.epochs, args.lr, device, args.seed)

            deg = torch.zeros(n, dtype=torch.long).scatter_add_(0, src.long(), torch.ones_like(src, dtype=torch.long)).numpy()
            old = ~g.ndata['new_nodes_mask'].bool().numpy()          # persistent (carried-forward) nodes
            new = g.ndata['new_nodes_mask'].bool().numpy()
            # targets: persistent, highest-degree nodes; fall back to all old if too few
            old_nodes = np.where(old)[0]
            if len(old_nodes) == 0:
                old_nodes = np.arange(n)
            targets = old_nodes[np.argsort(-deg[old_nodes])]
            n_targets = int(np.ceil(k / args.cap))
            targets = targets[:n_targets]
            new_nodes = np.where(new)[0]
            all_nodes = np.arange(n)

            added = []
            budget_left = k
            for ti, v in enumerate(targets):
                if budget_left <= 0:
                    break
                cv = pred[v]
                cap_v = min(args.cap, budget_left)
                # partners: different predicted class, prefer NEW nodes (spread into next task)
                pool = np.concatenate([rng.permutation(new_nodes), rng.permutation(all_nodes)])
                chosen = []
                seen = set()
                for u in pool:
                    if len(chosen) >= cap_v:
                        break
                    if u == v or u in seen:
                        continue
                    seen.add(u)
                    a, b = (v, u) if v < u else (u, v)
                    key = a * n + b
                    if key in existing or pred[u] == cv:
                        continue
                    chosen.append(key)
                for key in chosen:
                    existing.add(key)
                    added.append(key)
                budget_left -= len(chosen)

            if added:
                ak = torch.tensor(sorted(added), dtype=torch.long)
                aa, ab = ak // n, ak % n
                g.add_edges(torch.cat([aa, ab]), torch.cat([ab, aa]))
                nidx = g.ndata['node_idxs']
                added_log = torch.stack([nidx[aa], nidx[ab]])
            else:
                added_log = torch.zeros(2, 0, dtype=torch.long)
            log[t] = {'added': added_log, 'removed': torch.zeros(2, 0, dtype=torch.long)}
            print(f'task {t}: |E|={len(existing) - len(added)} budget k={k} targets={len(targets)} '
                  f'injected={len(added)} cap={args.cap}')
        pickle.dump(g, open(os.path.join(out, f'sub_graph_{t}_by_edges'), 'wb'))
    pickle.dump(log, open(os.path.join(out, 'perturbation_log.pkl'), 'wb'))
    print('written to', out)


if __name__ == '__main__':
    main()
