"""T-SPEAR adapted to snapshot-graph node classification (no TACO changes).

rate (default): preserve the legacy round(rate * unique undirected edges) budget,
confidence-product cross-class ranking, candidate sampling and per-node cap.
paper: add floor(0.30 * unique undirected non-self edges). Train the clean-task
GCN classifier, then a symmetric link head on its frozen hidden embeddings using
clean edges and sampled non-edges. Rank plausible sampled non-self, absent pairs
by LOWEST predicted link probability, with the existing per-node addition cap.
All snapshot nodes (or --new_only nodes) are plausible endpoints; no timestamps
or temporal KDE exist here. This is a link-scoring snapshot adaptation, not TGN.
Tags distinguish paper mode from all legacy outputs. Logs use global node IDs.

Usage: DGLBACKEND=pytorch .venv-taco/bin/python attacks/tspear_cgl.py
       --src taco_official/data/kindle --tasks 4 --seed 0 --budget_mode paper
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


def train_surrogate(g, num_class, train_mask, epochs, lr, device, seed, link_head=False):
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
    if not link_head:
        return pred.cpu(), conf.cpu()
    # Freeze node embeddings; fit an actual undirected link/non-link classifier.
    with torch.no_grad():
        h = F.normalize(F.relu(net.layer1(gg, x)), dim=1)
    n = g.num_nodes()
    src, dst = g.edges()
    existing = set(unique_undirected(src, dst, n).tolist())
    rng = np.random.default_rng(seed)
    positives = np.array(sorted(existing), dtype=np.int64)
    if len(positives) == 0:
        raise ValueError('Cannot train link scorer without clean non-self edges')
    positives = rng.choice(positives, min(20000, len(positives)), replace=False)
    negatives = set()
    for _ in range(40):
        if len(negatives) >= len(positives):
            break
        u, v = rng.integers(0, n, size=(2, 2 * len(positives)))
        for a, b in zip(np.minimum(u, v), np.maximum(u, v)):
            key = int(a * n + b)
            if a != b and key not in existing:
                negatives.add(key)
    negatives = np.array(sorted(negatives), dtype=np.int64)
    if len(negatives) == 0:
        raise ValueError('Cannot train link scorer without clean non-edges')
    negatives = rng.choice(negatives, min(len(positives), len(negatives)), replace=False)
    positives = positives[:len(negatives)]
    keys = torch.as_tensor(np.concatenate([positives, negatives]), device=device)
    ha, hb = h[keys // n], h[keys % n]
    features = torch.cat([ha * hb, (ha - hb).abs()], dim=1)
    labels = torch.cat([torch.ones(len(positives)), torch.zeros(len(negatives))]).to(device)
    head = torch.nn.Linear(features.shape[1], 1).to(device)
    optimizer = torch.optim.Adam(head.parameters(), lr=lr)
    for _ in range(epochs):
        optimizer.zero_grad()
        F.binary_cross_entropy_with_logits(head(features).squeeze(1), labels).backward()
        optimizer.step()
    # NumPy batched scoring avoids retaining huge candidate tensors on the GPU.
    return pred.cpu(), conf.cpu(), (h.cpu().numpy(),
        head.weight.detach().cpu().numpy().ravel(), float(head.bias.detach().cpu().item()))


def select_edges(n, existing, pred, conf, k, cap, pool_factor, rng, restrict=None, link_model=None):
    """Legacy high confidence or paper low link probability; cap each endpoint."""
    if link_model is not None and (k <= 0 or n < 2 or (restrict is not None and len(restrict) < 2)):
        return []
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
            if ai != bi and key not in existing and key not in cand and (link_model is not None or pred[ai] != pred[bi]):
                cand[key] = float(conf[ai] * conf[bi])
        tries += 1
    if not cand:
        return []
    if link_model is None:
        order = sorted(cand, key=cand.get, reverse=True)
    else:
        h, weight, bias = link_model
        keys = list(cand)
        for start in range(0, len(keys), 8192):
            batch = np.asarray(keys[start:start + 8192])
            ha, hb = h[batch // n], h[batch % n]
            features = np.concatenate([ha * hb, np.abs(ha - hb)], axis=1)
            logits = features @ weight + bias
            # sigmoid is monotone: ascending logits == ascending link probability.
            for key, score in zip(batch.tolist(), logits.tolist()):
                cand[key] = score
        order = sorted(cand, key=cand.get)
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
    ap.add_argument('--budget_mode', choices=['rate', 'paper'], default='rate',
                    help='rate: reproduce legacy attack; paper: use paper-adapted budget')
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
    if args.budget_mode == 'paper':
        tag = f"tspear_paper_r0.3_linkprob_t{''.join(map(str, tasks))}_s{args.seed}_c{args.cap_mult}"
        if args.new_only:
            tag += '_newonly'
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
            k = (int(0.30 * len(existing)) if args.budget_mode == 'paper'
                 else int(round(args.rate * len(existing))))
            cap = max(1, int(round(args.cap_mult * 2 * k / n)))
            result = train_surrogate(g, num_class, train_mask0[t][0], args.epochs,
                                     args.lr, device, args.seed, link_head=args.budget_mode == 'paper')
            pred, conf = result[:2]
            link_model = result[2] if args.budget_mode == 'paper' else None
            pred, conf = pred.numpy(), conf.numpy()
            restrict = g.ndata['new_nodes_mask'].bool().nonzero().squeeze(1).numpy() if args.new_only else None
            keys = select_edges(n, existing, pred, conf, k, cap, args.pool_factor, rng, restrict, link_model)
            if keys:
                keys = torch.tensor(keys, dtype=torch.long)
                a, b = keys // n, keys % n
                g.add_edges(torch.cat([a, b]), torch.cat([b, a]))
                nidx = g.ndata['node_idxs']
                added = torch.stack([nidx[a], nidx[b]])
                cross = (pred[a.numpy()] != pred[b.numpy()]).mean()
                print(f'task {t}: |E|={len(existing)} budget k={k} selected={len(keys)} cap={cap} '
                      f'cross-class={cross:.3f} mode={args.budget_mode} added={len(keys)} removed=0')
            else:
                added = torch.zeros(2, 0, dtype=torch.long)
                print(f'task {t}: |E|={len(existing)} budget k={k} selected=0 added=0 removed=0 (empty candidate pool or zero budget)')
            log[t] = {'added': added, 'removed': torch.zeros(2, 0, dtype=torch.long)}
        pickle.dump(g, open(os.path.join(out, f'sub_graph_{t}_by_edges'), 'wb'))
    pickle.dump(log, open(os.path.join(out, 'perturbation_log.pkl'), 'wb'))
    print('written to', out)


if __name__ == '__main__':
    main()
