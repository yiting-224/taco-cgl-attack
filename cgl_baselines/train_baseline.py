"""General (non-TACO) CGL baselines on TACO's snapshot data, same protocol as taco_official/src/train.py.

Methods (no graph coarsening / combine_graph):
  finetune : each task trains only on its own snapshot (train_mask = that task's new train nodes).
  er       : finetune + experience replay. Reservoir buffer (size --buffer_size, same update rule and
             timing as TACO's DYGRA_reservior: updated with task t's train nodes before training t).
             Replayed nodes from earlier tasks are scored on their ORIGINAL snapshot graph, i.e. with their
             exact 2-hop GCN receptive field (incl. degree normalisation); loss = CE over the
             concatenation [current train nodes ; replayed old nodes], like TACO's single CE.
  ewc      : finetune + EWC penalty, ported from CGLB (NCGL/Baselines/ewc_model.py): after the last epoch of
             task t, Fisher = squared gradient of the full-batch CE on t's train nodes; while training task t,
             loss += sum_{tt<t} lambda * F_tt * (theta - theta_tt)^2 with lambda = --ewc_lambda (CGLB 10000).
  twp      : TWP ported from CGLB (twp_model.py, which follows the official TWP code): importance =
             lambda_l * (grad CE)^2 + lambda_t * (grad ||e||)^2, where e is CGLB's GCN pseudo-attention of
             layer 1 (edge_softmax(leaky_relu(sum(h_src * tanh(h_dst))))), plus beta * L1 grad norm.
             CGLB defaults lambda_l = lambda_t = 10000, beta = 0.01. As in CGLB the CE is back-propagated
             twice (retain_graph pass for the grad norm, then the full loss) and the grad-norm term is a
             detached constant; kept as is to stay faithful.
  ssm      : Sparsified Subgraph Memory (Zhang et al. ICDM 2022), ported from the official repo
             (QueuQ/SSM, subgraph_replay_model.py + degree_based_sampler): at the start of task t, sample
             --ssm_per_class train nodes per class as centres, then degree-weighted neighbours for each hop
             (total per hop = --ssm_nei per centre x #centres), and store the induced subgraph of task t's
             snapshot. Tasks tt<t replay their stored subgraph (centre nodes in the CE, scored on the
             sparsified subgraph only). Default --ssm_per_class = ceil(buffer_size / (num_task*num_class)),
             i.e. about the same number of stored centres as the 200-node buffer of TACO / ER.

Shared with TACO: GCN(hidden 48), Adam lr 1e-2, wd 0, 50 epochs, self-loops in train/eval, per-run
seeds (seed+run) and mask_seed_{run}; official fix_best=0 behaviour = keep the last epoch.
Output: ../results/{dataset}/{method}_GCN_{dataset}{tag}_raw.pkl with the same {'acc','bac','f1'}
a[i][j][run] matrices as TACO, so scripts/summarize_taco.py works unchanged.
--save_ckpt T saves run-0's model (and ER buffer) right after training task T (used to build
white-box attack surrogates).

Run from repo root:
  DGLBACKEND=pytorch .venv-taco/bin/python cgl_baselines/train_baseline.py --method er \
      --data_dir taco_official/data/kindle/ --tag _clean
"""
import argparse, copy, os, pickle, random, sys
import numpy as np
import torch
import torch.nn.functional as F

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'taco_official', 'src'))
from models import GCN          # noqa: E402
from utils import evaluate      # noqa: E402


def labels_of(g):
    y = g.ndata['y']
    return y.argmax(1) if y.dim() == 2 else y


def with_self_loops(g):
    g = copy.deepcopy(g)
    g.add_edges(g.nodes(), g.nodes())
    return g


def load_graphs(path, masks, num_task, device):
    gs = []
    for t in range(num_task):
        g = pickle.load(open(os.path.join(path, f'sub_graph_{t}_by_edges'), 'rb'))
        g.ndata['train_mask'], g.ndata['valid_mask'], g.ndata['test_mask'] = masks[t]
        gs.append(g.to(device))
    return gs


def penalty(net, reg):
    out = 0.
    for imp, old in reg:
        for p, w, q in zip(net.parameters(), imp, old):
            out = out + (w * (p - q).pow(2)).sum()
    return out


def gcn_pseudo_attention(net, g, x):
    """CGLB GCNLayer's topology term for layer 1: edge_softmax(leaky_relu(sum(h_src * tanh(h_dst))))"""
    from dgl.nn.functional import edge_softmax
    h = net.layer1(g, x)
    src, dst = g.edges()
    e = F.leaky_relu((h[src] * torch.tanh(h[dst])).sum(1), 0.2)
    return edge_softmax(g, e)


def importance(net, g, x, y, tm, a):
    """EWC: lambda * grad(CE)^2.  TWP: lambda_l * grad(CE)^2 + lambda_t * grad(||e||)^2. Both at the
    parameters after the last epoch of the task, full batch over the task's train nodes (CGLB)."""
    params = list(net.parameters())
    net.zero_grad()
    F.nll_loss(F.log_softmax(net(g, x), 1)[tm], y[tm]).backward()
    g_ce = [p.grad.detach().clone().pow(2) for p in params]
    old = [p.detach().clone() for p in params]
    if a.method == 'ewc':
        imp = [a.ewc_lambda * w for w in g_ce]
    else:
        net.zero_grad()
        torch.norm(gcn_pseudo_attention(net, g, x)).backward()
        g_t = [(p.grad.detach().clone() if p.grad is not None else torch.zeros_like(p)).pow(2) for p in params]
        imp = [a.twp_lambda_l * w1 + a.twp_lambda_t * w2 for w1, w2 in zip(g_ce, g_t)]
    net.zero_grad()
    return imp, old


def ssm_sample(g, y, train_mask, per_class, nei, device):
    """SSM (official degree_based_sampler): class-balanced random centres among train nodes, then for each
    hop sample (without replacement, prob ~ in-degree) from the not-yet-retained in-neighbours of the
    current hop; per-hop total = nei[h] * #centres. Returns the induced subgraph (+ self loops) and the
    centres' ids inside it."""
    import dgl
    tr = train_mask.nonzero().squeeze(1).cpu()
    yc = y.cpu()
    centres = []
    for c in yc[tr].unique().tolist():
        ids = tr[yc[tr] == c].tolist()
        centres += random.sample(ids, min(per_class, len(ids)))
    deg = g.in_degrees().float().cpu()
    retained, hop = list(centres), list(centres)
    for b in nei:
        b = b * len(centres)
        nb = set(g.in_edges(torch.tensor(hop, device=g.device))[0].cpu().tolist()) - set(retained)
        if b == 0 or not nb:
            continue
        nb = list(nb)
        pick = torch.multinomial(deg[nb], min(b, len(nb)), replacement=False).tolist()
        hop = [nb[i] for i in pick]
        retained += hop
    retained = sorted(set(retained))
    sg = dgl.node_subgraph(g, torch.tensor(retained, device=g.device))
    pos = {v: i for i, v in enumerate(retained)}
    sg = with_self_loops(sg)
    return sg.to(device), torch.tensor([pos[v] for v in centres], device=device)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--method', choices=['finetune', 'er', 'ewc', 'twp', 'ssm'], required=True)
    ap.add_argument('--data_dir', required=True)
    ap.add_argument('--eval_data_dir', default='', help='graphs used for evaluation (default = data_dir)')
    ap.add_argument('--Dataset', default='kindle')
    ap.add_argument('--num_runs', type=int, default=10)
    ap.add_argument('--num_epochs', type=int, default=50)
    ap.add_argument('--lr', type=float, default=1e-2)
    ap.add_argument('--weight_decay', type=float, default=0.)
    ap.add_argument('--hidden_dim', type=int, default=48)
    ap.add_argument('--buffer_size', type=int, default=200)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--ewc_lambda', type=float, default=10000.)
    ap.add_argument('--twp_lambda_l', type=float, default=10000.)
    ap.add_argument('--twp_lambda_t', type=float, default=10000.)
    ap.add_argument('--twp_beta', type=float, default=0.01)
    ap.add_argument('--ssm_per_class', type=int, default=0, help='0 = ceil(buffer_size/(num_task*num_class))')
    ap.add_argument('--ssm_nei', type=int, nargs='+', default=[5, 5], help='neighbours per centre, per hop')
    ap.add_argument('--tag', default='')
    ap.add_argument('--save_ckpt', type=int, default=-1, help='save run-0 state after this task')
    ap.add_argument('--ckpt_path', default='')
    ap.add_argument('--gpu', type=int, default=0)
    a = ap.parse_args()

    device = torch.device('cuda:0' if a.gpu == 0 and torch.cuda.is_available() else 'cpu')
    data_dir = a.data_dir.rstrip('/') + '/'
    eval_dir = (a.eval_data_dir or a.data_dir).rstrip('/') + '/'
    num_task, num_class = pickle.load(open(data_dir + 'statistics', 'rb'))
    R = a.num_runs
    ssm_pc = a.ssm_per_class or -(-a.buffer_size // (num_task * num_class))
    raw = {k: [[[0.] * R for _ in range(num_task + 1)] for _ in range(num_task + 1)] for k in ('acc', 'bac', 'f1')}

    for run in range(R):
        random.seed(a.seed + run); np.random.seed(a.seed + run); torch.manual_seed(a.seed + run)
        masks = pickle.load(open(data_dir + f'mask_seed_{run}', 'rb'))
        g_list = load_graphs(data_dir, masks, num_task, device)
        eval_list = g_list if os.path.abspath(eval_dir) == os.path.abspath(data_dir) \
            else load_graphs(eval_dir, masks, num_task, device)
        g_sl = [with_self_loops(g) for g in g_list]          # training graphs with self loops
        net = GCN(g_list[0].ndata['x'].shape[1], a.hidden_dim, num_class).to(device)
        opt = torch.optim.Adam(net.parameters(), lr=a.lr, weight_decay=a.weight_decay)
        buffer, n_seen = [], 0                                 # entries: (task, local node id)
        reg = []                                               # ewc / twp: per old task (importance, params)
        ssm_mem = {}                                           # ssm: task -> (subgraph with self loops, centre ids)

        for t in range(num_task):
            g = g_sl[t]
            if a.method == 'er':                               # reservoir update before training (as TACO)
                for v in g.ndata['train_mask'].nonzero().squeeze(1).tolist():
                    n_seen += 1
                    if len(buffer) < a.buffer_size:
                        buffer.append((t, v))
                    else:
                        j = random.randint(0, n_seen - 1)
                        if j < a.buffer_size:
                            buffer[j] = (t, v)
            if a.method == 'ssm':                              # sample this task's sparsified subgraph
                ssm_mem[t] = ssm_sample(g_list[t], labels_of(g_list[t]), g_list[t].ndata['train_mask'].bool(),
                                        ssm_pc, a.ssm_nei, device)
            replay = {}
            for (tt, v) in buffer:
                if tt < t:
                    replay.setdefault(tt, []).append(v)
            replay = {tt: torch.tensor(vs, device=device) for tt, vs in replay.items()}
            x, y, tm = g.ndata['x'], labels_of(g), g.ndata['train_mask'].bool()
            for _ in range(a.num_epochs):
                net.train(); opt.zero_grad()
                outs = [F.log_softmax(net(g, x), 1)[tm]]; ys = [y[tm]]
                for tt, vs in replay.items():
                    go = g_sl[tt]
                    outs.append(F.log_softmax(net(go, go.ndata['x']), 1)[vs]); ys.append(labels_of(go)[vs])
                for tt in range(t if a.method == 'ssm' else 0):
                    sg, cs = ssm_mem[tt]
                    outs.append(F.log_softmax(net(sg, sg.ndata['x']), 1)[cs]); ys.append(labels_of(sg)[cs])
                loss = F.nll_loss(torch.cat(outs), torch.cat(ys))
                if a.method == 'twp':                          # CGLB: backward(retain_graph) for the grad norm
                    loss.backward(retain_graph=True)
                    gnorm = sum(torch.norm(p_.grad.data.clone(), p=1) for p_ in net.parameters())
                    loss = loss + penalty(net, reg) + a.twp_beta * gnorm
                elif a.method == 'ewc':
                    loss = loss + penalty(net, reg)
                loss.backward()
                opt.step()
            if a.method in ('ewc', 'twp'):                     # importance after the last epoch (CGLB)
                reg.append(importance(net, g, x, y, tm, a))
            net.eval()
            if run == 0 and t == a.save_ckpt and a.ckpt_path:
                torch.save({'state_dict': net.state_dict(), 'buffer': list(buffer), 'method': a.method,
                            'task': t, 'args': vars(a)}, a.ckpt_path)
                print('saved checkpoint', a.ckpt_path)
            avg = {'acc': 0., 'bac': 0., 'f1': 0.}
            with torch.no_grad():
                for s in range(num_task):
                    ge = eval_list[s]
                    bac, f1, acc = evaluate(net, copy.deepcopy(ge), ge.ndata['x'], labels_of(ge), ge.ndata['test_mask'].bool())
                    for k, v in (('acc', acc), ('bac', bac), ('f1', f1)):
                        raw[k][t][s][run] = v; avg[k] += v / num_task
            for k in avg:
                raw[k][t][-1][run] = avg[k]
            print(f'run {run} task {t} avg f1 {avg["f1"]:.4f} bac {avg["bac"]:.4f}', flush=True)
        for k in raw:                                        # forgetting row, same formula as TACO
            for i in range(num_task):
                raw[k][-1][i][run] = max(raw[k][j][i][run] for j in range(num_task)) - raw[k][-2][i][run]
            raw[k][-1][-1][run] = sum(raw[k][-1][i][run] for i in range(num_task)) / num_task

    out_dir = os.path.join(ROOT, 'taco_official', 'results', a.Dataset)
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f'{a.method}_GCN_{a.Dataset}{a.tag}_raw.pkl')
    pickle.dump({**raw, 'args': vars(a)}, open(out, 'wb'))
    print('written', out)


if __name__ == '__main__':
    main()
