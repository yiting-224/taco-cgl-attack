"""[patch] Defense baselines for TACO (docs/attack_design.md section 5). Not part of the official code.

All entry points are no-ops when --defense none (the default), so train.py keeps official behaviour.

  --defense feat        drop edges whose endpoint raw-feature similarity < --def_tau   (GCN-Jaccard style)
  --defense emb         drop edges whose endpoint hidden-embedding cosine < --def_tau, embeddings from
                        the model trained on the previous task (T-SHIELD 'cosine' variant analogue)
  --defense emb+smooth  emb filtering + temporal smoothness loss on coarsened super-nodes
                        (T-SHIELD temporal smoothness analogue), weight --def_lambda
  --defense smooth      smoothness loss only
"""
import copy

import numpy as np
import torch
import torch.nn.functional as F

from gcl_methods import DYGRA_reservior

DEFENSES = ['none', 'feat', 'emb', 'smooth', 'emb+smooth']


def add_args(parser):
    parser.add_argument('--defense', type=str, default='none', choices=DEFENSES)
    parser.add_argument('--def_tau', type=float, default=0.5, help='similarity threshold for edge filtering')
    parser.add_argument('--def_sim', type=str, default='cosine', choices=['cosine', 'jaccard'],
                        help='similarity used by --defense feat')
    parser.add_argument('--def_t0', type=str, default='none', choices=['none', 'feat'],
                        help='emb filtering has no previous model on task 0: skip it, or fall back to feat')
    parser.add_argument('--def_lambda', type=float, default=1.0, help='weight of the smoothness loss')


def uses_filter(args):
    return args.defense in ('feat', 'emb', 'emb+smooth')


def uses_smooth(args):
    return args.defense in ('smooth', 'emb+smooth')


def _feat_similarity(x, src, dst, kind):
    x = x.float()
    if kind == 'jaccard':
        b = (x > 0).float()
        inter = (b[src] * b[dst]).sum(1)
        union = ((b[src] + b[dst]) > 0).float().sum(1)
        return inter / union.clamp_min(1)
    xn = x / x.norm(dim=1, keepdim=True).clamp_min(1e-12)
    return (xn[src] * xn[dst]).sum(1)


@torch.no_grad()
def _hidden(net, g):
    gg = copy.deepcopy(g)
    gg.add_edges(gg.nodes(), gg.nodes())
    was_training = net.training
    net.eval()
    net.return_hidden = True
    h = net(gg, gg.ndata['x'])
    net.return_hidden = False
    net.train(was_training)
    return h


def filter_edges(g, net, train_slot, args):
    """Return (filtered copy of g, stats dict). g itself is never modified.

    Edges where an endpoint has an all-zero vector (no similarity defined) are kept.
    Similarities are symmetric, so both directions of an undirected edge are removed together.
    """
    src, dst = g.edges()
    mode = args.defense if args.defense == 'feat' else 'emb'
    if mode == 'emb' and train_slot == 0:
        if args.def_t0 == 'none':
            return g, {'task': train_slot, 'mode': 'skip', 'removed': 0, 'num_edges': g.num_edges()}
        mode = 'feat'

    if mode == 'feat':
        x = g.ndata['x']
        defined = (x.float().sum(1) > 0)
        sim = _feat_similarity(x, src, dst, args.def_sim)
    else:
        if not hasattr(net, 'return_hidden'):
            raise ValueError('--defense emb needs a backbone with return_hidden (GCN / GAT)')
        h = _hidden(net, g)
        hn = h / h.norm(dim=1, keepdim=True).clamp_min(1e-12)
        sim = (hn[src] * hn[dst]).sum(1)
        defined = h.norm(dim=1) > 0
    keep_undefined = ~(defined[src] & defined[dst])
    remove = (sim < args.def_tau) & ~keep_undefined
    eids = remove.nonzero().squeeze(1)

    g_f = copy.deepcopy(g)
    if eids.numel() > 0:
        g_f.remove_edges(eids)

    nidx = g.ndata['node_idxs']
    stats = {'task': train_slot, 'mode': mode, 'removed': int(eids.numel()), 'num_edges': g.num_edges(),
             'removed_global': torch.stack([nidx[src[eids]], nidx[dst[eids]]]).cpu()}
    return g_f, stats


def filter_precision_recall(stats, added_global):
    """Compare removed edges with the attack's added edges (both in global node_idxs, any direction)."""
    def keyset(e):
        e = e.cpu().numpy()
        a, b = np.minimum(e[0], e[1]), np.maximum(e[0], e[1])
        return set(zip(a.tolist(), b.tolist()))
    removed = keyset(stats['removed_global']) if stats['removed'] > 0 else set()
    added = keyset(added_global) if added_global is not None and added_global.numel() > 0 else set()
    tp = len(removed & added)
    return {'removed_undirected': len(removed), 'added_undirected': len(added), 'tp': tp,
            'precision': tp / len(removed) if removed else float('nan'),
            'recall': tp / len(added) if added else float('nan')}


class DYGRA_reservior_smooth(DYGRA_reservior):
    """DYGRA_reservior + temporal smoothness on the coarsened super-nodes.

    After task t-1 is coarsened, every super-node j of the coarsened graph gets
    h_before[j] = mean of the (previous-task) hidden embeddings of the clusters merged into it.
    While training task t, the first Nc nodes of the combined graph are exactly those super-nodes,
    and we add  lambda * mean_j (1 - cos(h_now[j], h_before[j])).
    T-SHIELD weights each term by exp(-theta * dt); here every super-node was embedded exactly one task
    earlier (dt = 1 for all), so that weight is a constant and is absorbed into lambda.
    """

    def __init__(self, model, opt, num_class, buffer_size, args):
        super().__init__(model, opt, num_class, buffer_size, args)
        self.lam = args.def_lambda
        self.h_before = None

    def set_reference(self, C, node_hidden_features):
        C = C.tocsr().astype(np.float64)
        C.data[:] = 1.0
        C = C.multiply(1.0 / np.maximum(C.sum(1), 1)).tocoo()  # row-normalised membership matrix
        Ct = torch.sparse_coo_tensor(np.vstack([C.row, C.col]), C.data, C.shape, dtype=torch.float32,
                                     device=node_hidden_features.device)
        self.h_before = (Ct @ node_hidden_features.float()).detach()

    def observe(self, g_list, t, loss_func):
        g = copy.deepcopy(g_list[t])
        g.add_edges(g.nodes(), g.nodes())
        features = g.ndata['x']
        labels = torch.max(g.ndata['y'], 1).indices
        train_mask = g.ndata['train_mask']
        self.net.train()
        self.net.zero_grad()

        output = F.log_softmax(self.net(g, features), 1)
        loss = loss_func(output[train_mask], labels[train_mask])
        if t > 0 and self.h_before is not None and self.lam > 0:
            self.net.return_hidden = True
            h_now = self.net(g, features)
            self.net.return_hidden = False
            nc = self.h_before.shape[0]
            loss = loss + self.lam * (1 - F.cosine_similarity(h_now[:nc], self.h_before, dim=1)).mean()
        loss.backward()
        self.opt.step()
