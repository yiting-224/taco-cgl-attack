"""Gradient-guided snapshot attack with legacy rate/TDAP and TGA budgets.

rate (default): preserve the existing global round(rate * |E|) budget, or
--eps TDAP-inspired budget, with legacy candidate sampling and gradient ranking.
paper: TGA-inspired per-target limit of 10 link modifications (add/remove each
cost one), adapted from original target links to ALL OLD nodes, defined by
new_nodes_mask=False. Every modified edge must touch an old node; a modification
between two old nodes consumes one unit from BOTH target counters. No global
edge-rate limit applies. Candidate pool sampling and loss-gradient ranking are
retained; removals respect --min_deg (default 1). --forget still controls whether
the gradient loss focuses on old nodes. Paper mode rejects --eps.
This is a snapshot node-classification adaptation, not original temporal TGA.
Output uses the existing global-node-ID added/removed log interface.

Usage: DGLBACKEND=pytorch .venv-taco/bin/python attacks/tdga_cgl.py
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
import dgl
from dgl.nn import GraphConv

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
    gg = dgl.add_self_loop(gg)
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
    return net, x, y


def edge_weighted_logits(net, n, cand_uv, cand_w, x, device):
    """Forward the trained GCN with a differentiable weight on each undirected candidate edge.

    cand_uv: LongTensor[2, C] undirected candidate edges; cand_w: FloatTensor[C] leaf weights.
    Self-loops get weight 1. Both directed copies of a candidate share its weight."""
    a, b = cand_uv[0], cand_uv[1]
    src = torch.cat([a, b, torch.arange(n, device=device)])
    dst = torch.cat([b, a, torch.arange(n, device=device)])
    ew = torch.cat([cand_w, cand_w, torch.ones(n, device=device)])
    g = dgl.graph((src, dst), num_nodes=n)
    h = F.relu(net.layer1(g, x, edge_weight=ew))
    return net.layer2(g, h, edge_weight=ew)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='taco_official/data/kindle')
    ap.add_argument('--out', default='')
    ap.add_argument('--rate', type=float, default=0.1, help='per-task budget = rate * |E_t| (default)')
    ap.add_argument('--budget_mode', choices=['rate', 'paper'], default='rate',
                    help='rate: reproduce legacy attack; paper: use paper-adapted budget')
    ap.add_argument('--eps', type=float, default=0.0, help='if >0, use TDAP budget eps * dA_t instead')
    ap.add_argument('--tasks', type=int, nargs='+', default=[1, 2, 3, 4])
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--pool_mult', type=float, default=5.0, help='non-edge candidate pool = pool_mult * budget')
    ap.add_argument('--min_deg', type=int, default=1, help='never let a removal drop an endpoint below this degree')
    ap.add_argument('--forget', action='store_true',
                    help='forgetting-oriented: aim the gradient at OLD (carried-over) nodes loss, so poisoning '
                         'the attacked task maximally interferes with already-learned tasks (use with --tasks 4)')
    ap.add_argument('--epochs', type=int, default=100)
    ap.add_argument('--lr', type=float, default=0.01)
    ap.add_argument('--gpu', type=int, default=0)
    args = ap.parse_args()
    if args.budget_mode == 'paper' and args.eps != 0:
        ap.error('--eps is only supported in rate mode')
    if args.budget_mode == 'paper' and (args.min_deg < 1 or args.pool_mult < 0):
        ap.error('paper mode requires --min_deg >=1 and --pool_mult >=0')

    device = torch.device('cuda:0' if args.gpu == 0 and torch.cuda.is_available() else 'cpu')
    num_task, num_class = pickle.load(open(os.path.join(args.src, 'statistics'), 'rb'))
    tasks = args.tasks
    btag = f"eps{args.eps}" if args.eps > 0 else f"r{args.rate}"
    if args.budget_mode == 'paper':
        btag = 'paper_old_per_target10'
    tag = f"tdga_{btag}_t{''.join(map(str, tasks))}_s{args.seed}" + ('_forget' if args.forget else '')
    out = args.out or f"{args.src.rstrip('/')}_{tag}"
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(args.src):
        if f == 'statistics' or f.startswith('mask_seed_'):
            shutil.copy(os.path.join(args.src, f), out)
    train_mask0 = pickle.load(open(os.path.join(args.src, 'mask_seed_0'), 'rb'))

    rng = np.random.default_rng(args.seed)
    prev_global = None
    log = {}
    for t in range(num_task):
        g = pickle.load(open(os.path.join(args.src, f'sub_graph_{t}_by_edges'), 'rb'))
        n = g.num_nodes()
        src, dst = g.edges()
        uu = unique_undirected(src, dst, n)
        existing = set(uu.tolist())
        nidx = g.ndata['node_idxs']
        cur_global = set((torch.minimum(nidx[src.long()], nidx[dst.long()]).long() * 100_000_000
                          + torch.maximum(nidx[src.long()], nidx[dst.long()]).long())[src != dst].tolist())
        if t in tasks:
            target_mask = ~g.ndata['new_nodes_mask'].bool().cpu().numpy()
            target_used = np.zeros(n, dtype=np.int64)
            if args.budget_mode == 'paper':
                k = 10 * int(target_mask.sum())  # upper bound; target-target flips cost twice
            elif args.eps > 0:
                dA = len(existing) + (len(prev_global) if prev_global is not None else 0)
                k = int(round(args.eps * dA))
            else:
                k = int(round(args.rate * len(existing)))
            if args.budget_mode == 'rate':
                k = max(1, min(k, len(existing)))
            if args.budget_mode == 'paper' and k == 0:
                log[t] = {'added': torch.zeros(2, 0, dtype=torch.long),
                          'removed': torch.zeros(2, 0, dtype=torch.long)}
                print(f'task {t}: |E|={len(existing)} budget k=0 targets=0 per_target=10 '
                      'added=0 removed=0 max_target_mods=0 mode=paper')
                prev_global = cur_global
                pickle.dump(g, open(os.path.join(out, f'sub_graph_{t}_by_edges'), 'wb'))
                continue

            net, x, y = train_surrogate(g, num_class, train_mask0[t][0], args.epochs, args.lr, device, args.seed)
            # candidate edges: all existing (removal) + sampled non-edges (addition)
            exist_uv = torch.stack([uu // n, uu % n]).to(device)
            n_pool = int(args.pool_mult * k)
            if args.budget_mode == 'paper':
                pa = torch.from_numpy(rng.choice(np.flatnonzero(target_mask), size=2 * n_pool)).to(device)
            else:
                pa = torch.from_numpy(rng.integers(0, n, size=2 * n_pool)).to(device)
            pb = torch.from_numpy(rng.integers(0, n, size=2 * n_pool)).to(device)
            lo, hi = torch.minimum(pa, pb), torch.maximum(pa, pb)
            pkey = lo * n + hi
            exist_t = torch.tensor(sorted(existing), device=device)
            mask = (lo != hi) & ~torch.isin(pkey, exist_t)
            pkey = torch.unique(pkey[mask])[:n_pool]
            pool_uv = torch.stack([pkey // n, pkey % n])
            n_exist = exist_uv.shape[1]
            cand_uv = torch.cat([exist_uv, pool_uv], 1)
            w = torch.cat([torch.ones(n_exist, device=device), torch.zeros(pool_uv.shape[1], device=device)])
            w = w.clone().requires_grad_(True)
            if args.forget:  # aim at old (carried-over) nodes -> maximise interference with learned tasks
                lm = (~g.ndata['new_nodes_mask'].bool()).to(device)
                if int(lm.sum()) == 0:
                    lm = train_mask0[t][0].to(device)
            else:
                lm = train_mask0[t][0].to(device)
            out_logits = F.log_softmax(edge_weighted_logits(net, n, cand_uv, w, x, device), 1)
            loss = F.nll_loss(out_logits[lm], y[lm])
            grad = torch.autograd.grad(loss, w)[0]
            # score: removal (existing, want grad<0) -> -grad ; addition (non-edge, grad>0) -> +grad
            score = torch.empty_like(grad)
            score[:n_exist] = -grad[:n_exist]
            score[n_exist:] = grad[n_exist:]
            score_np = score.detach().cpu().numpy()
            cu = cand_uv.cpu().numpy()
            order = np.argsort(-score_np)  # all candidates, best first
            # running undirected degree, to forbid removals that would isolate a node
            und_deg = np.zeros(n, dtype=np.int64)
            np.add.at(und_deg, cu[0, :n_exist], 1)
            np.add.at(und_deg, cu[1, :n_exist], 1)
            add_keys, rem_keys = [], []
            for idx in order:
                if len(add_keys) + len(rem_keys) >= k or score_np[idx] <= 0:
                    break
                u, v = int(cu[0, idx]), int(cu[1, idx])
                if args.budget_mode == 'paper':
                    endpoints = [vtx for vtx in (u, v) if target_mask[vtx]]
                    if not endpoints or any(target_used[vtx] >= 10 for vtx in endpoints):
                        continue
                if idx < n_exist:  # removal: keep both endpoints at degree >= min_deg afterwards
                    if und_deg[u] > args.min_deg and und_deg[v] > args.min_deg:
                        rem_keys.append(u * n + v); und_deg[u] -= 1; und_deg[v] -= 1
                    else:
                        continue
                else:  # addition
                    add_keys.append(u * n + v); und_deg[u] += 1; und_deg[v] += 1
                if args.budget_mode == 'paper':
                    target_used[endpoints] += 1

            # apply removal (all directed copies of a removed undirected pair)
            a_all = torch.minimum(src, dst).long(); b_all = torch.maximum(src, dst).long()
            ekey = a_all * n + b_all
            if rem_keys:
                rem_mask = torch.isin(ekey, torch.tensor(sorted(rem_keys), dtype=torch.long)) & (src != dst)
                g = dgl.remove_edges(g, rem_mask.nonzero(as_tuple=True)[0])
            if add_keys:
                ak = torch.tensor(sorted(add_keys), dtype=torch.long)
                aa, ab = ak // n, ak % n
                g.add_edges(torch.cat([aa, ab]), torch.cat([ab, aa]))

            nidx = g.ndata['node_idxs']
            def to_log(keys):
                if not keys:
                    return torch.zeros(2, 0, dtype=torch.long)
                kk = torch.tensor(sorted(keys), dtype=torch.long)
                return torch.stack([nidx[kk // n], nidx[kk % n]])
            log[t] = {'added': to_log(add_keys), 'removed': to_log(rem_keys)}
            print(f'task {t}: |E|={len(existing)} budget k={k} flips: add={len(add_keys)} remove={len(rem_keys)} '
                  f'(budget={"paper per-target10" if args.budget_mode == "paper" else "TDAP eps"+str(args.eps) if args.eps>0 else "rate"+str(args.rate)}) '
                  f'added={len(add_keys)} removed={len(rem_keys)} '
                  f'targets={int(target_mask.sum())} max_target_mods={int(target_used.max())} '
                  f'target_units_used={int(target_used.sum())}')
        prev_global = cur_global
        pickle.dump(g, open(os.path.join(out, f'sub_graph_{t}_by_edges'), 'wb'))
    pickle.dump(log, open(os.path.join(out, 'perturbation_log.pkl'), 'wb'))
    print('written to', out)


if __name__ == '__main__':
    main()
