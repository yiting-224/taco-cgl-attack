"""T-SPEAR adapted to TACO's snapshot-graph node-classification CGL setting.

Design: docs/attack_design.md sections 1-3. This produces a poisoned copy of the task graphs
in the attack-data interface (section 6); it does NOT touch the official TACO training logic.

Faithful-to-T-SPEAR choices (see section 3):
  surrogate      per-task GCN node classifier (same backbone family as the victim), trained once on
                 the clean task graph with mask_seed_0's train split. Replaces T-SPEAR's TGN link head.
  edge score     s(u,v) = conf(u) * conf(v) * 1[pred(u) != pred(v)], from the surrogate's softmax.
                 Analogue of "lowest link probability but still plausible": connect two confidently,
                 differently classified nodes so message passing mixes incompatible signals.
  selection      candidate pool (oversampled random pairs) + greedy by score with a per-node cap on
                 added edges -- directly enforces the per-node perturbation constraint (T-SPEAR used
                 Hungarian matching to approximate the same thing).
  budget         round(rate * |E_t|) undirected edges per task, |E_t| = unique undirected edges.

Timestamp / edge-feature KDE sampling from T-SPEAR is dropped: snapshots have no finer timestamp and
Kindle edges have no features (section 3, item 4).

Usage (repo root, .venv-taco, DGLBACKEND=pytorch):
  python attacks/tspear_cgl.py --rate 0.1 --tasks 1 2 3 4 --seed 0 --cap_mult 4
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
    gg = copy.deepcopy(g).to(device)
    gg.add_edges(gg.nodes(), gg.nodes())  # self loops, as in TACO's observe()
    x = gg.ndata['x'].float()
    y = gg.ndata['y']
    y = y.argmax(1) if y.dim() == 2 else y
    tm = train_mask.to(device)
    net.train()
    for _ in range(epochs):
        opt.zero_grad()
        out = F.log_softmax(net(gg, x), 1)
        F.nll_loss(out[tm], y[tm]).backward()
        opt.step()
    net.eval()
    with torch.no_grad():
        prob = F.softmax(net(gg, x), 1)
    conf, pred = prob.max(1)
    return pred.cpu(), conf.cpu()


def select_edges(n, existing, pred, conf, k, cap, pool_factor, rng, restrict=None):
    """Greedy T-SPEAR-style selection: high conf(u)*conf(v) cross-class pairs, per-node cap on additions."""
    pool_sz = max(int(k * pool_factor) + 64, 1)
    nodes = restrict if restrict is not None else np.arange(n)
    cand = {}
    tries = 0
    while len(cand) < pool_sz and tries < 40:
        u = nodes[rng.integers(0, len(nodes), size=2 * pool_sz)]
        v = nodes[rng.integers(0, len(nodes), size=2 * pool_sz)]
        a, b = np.minimum(u, v), np.maximum(u, v)
        for ai, bi in zip(a.tolist(), b.tolist()):
            key = ai * n + bi
            if ai != bi and key not in existing and key not in cand and pred[ai] != pred[bi]:
                cand[key] = float(conf[ai] * conf[bi])
        tries += 1
    if not cand:
        return []
    order = sorted(cand, key=cand.get, reverse=True)
    deg = np.zeros(n, dtype=np.int64)
    chosen = []
    for key in order:
        a, b = key // n, key % n
        if deg[a] < cap and deg[b] < cap:
            chosen.append(key)
            deg[a] += 1
            deg[b] += 1
            if len(chosen) == k:
                break
    return chosen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='taco_official/data/kindle')
    ap.add_argument('--out', default='')
    ap.add_argument('--rate', type=float, default=0.1)
    ap.add_argument('--tasks', type=int, nargs='+', default=[1, 2, 3, 4])
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--cap_mult', type=float, default=4.0, help='per-node added-edge cap = cap_mult * (2k/n)')
    ap.add_argument('--pool_factor', type=int, default=40)
    ap.add_argument('--epochs', type=int, default=100)
    ap.add_argument('--lr', type=float, default=0.01)
    ap.add_argument('--new_only', action='store_true', help='restrict endpoints to new nodes of the task')
    ap.add_argument('--gpu', type=int, default=0)
    args = ap.parse_args()

    device = torch.device('cuda:0' if args.gpu == 0 and torch.cuda.is_available() else 'cpu')
    num_task, num_class = pickle.load(open(os.path.join(args.src, 'statistics'), 'rb'))
    tasks = args.tasks
    tag = f"tspear_r{args.rate}_t{''.join(map(str, tasks))}_s{args.seed}_c{args.cap_mult}"
    out = args.out or f"{args.src.rstrip('/')}_{tag}"
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(args.src):
        if f == 'statistics' or f.startswith('mask_seed_'):
            shutil.copy(os.path.join(args.src, f), out)
    train_mask0 = pickle.load(open(os.path.join(args.src, 'mask_seed_0'), 'rb'))  # per-task [train,valid,test]

    rng = np.random.default_rng(args.seed)
    log = {}
    for t in range(num_task):
        g = pickle.load(open(os.path.join(args.src, f'sub_graph_{t}_by_edges'), 'rb'))
        if t in tasks:
            n = g.num_nodes()
            src, dst = g.edges()
            existing = set(unique_undirected(src, dst, n).tolist())
            k = int(round(args.rate * len(existing)))
            cap = max(1, int(round(args.cap_mult * 2 * k / n)))
            pred, conf = train_surrogate(g, num_class, train_mask0[t][0], args.epochs, args.lr, device, args.seed)
            pred, conf = pred.numpy(), conf.numpy()
            restrict = g.ndata['new_nodes_mask'].bool().nonzero().squeeze(1).numpy() if args.new_only else None
            keys = select_edges(n, existing, pred, conf, k, cap, args.pool_factor, rng, restrict)
            if keys:
                keys = torch.tensor(keys, dtype=torch.long)
                a, b = keys // n, keys % n
                g.add_edges(torch.cat([a, b]), torch.cat([b, a]))
                nidx = g.ndata['node_idxs']
                added = torch.stack([nidx[a], nidx[b]])
                cross = (pred[a.numpy()] != pred[b.numpy()]).mean()
                print(f'task {t}: |E|={len(existing)} budget k={k} selected={len(keys)} cap={cap} '
                      f'cross-class={cross:.3f}')
            else:
                added = torch.zeros(2, 0, dtype=torch.long)
                print(f'task {t}: |E|={len(existing)} budget k={k} selected=0 (empty candidate pool)')
            log[t] = {'added': added, 'removed': torch.zeros(2, 0, dtype=torch.long)}
        pickle.dump(g, open(os.path.join(out, f'sub_graph_{t}_by_edges'), 'wb'))
    pickle.dump(log, open(os.path.join(out, 'perturbation_log.pkl'), 'wb'))
    print('written to', out)


if __name__ == '__main__':
    main()
