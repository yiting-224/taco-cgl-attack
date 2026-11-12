"""DGL-free re-implementations of the backbones used by TACO (src/models.py).

All models take (edge_index, x) where edge_index already contains self loops
(TACO calls g.add_edges(g.nodes(), g.nodes()) before every forward pass).
"""
import math

import torch
import torch.nn as nn
import torch.nn.functional as F


def add_self_loops(edge_index, n):
    loop = torch.arange(n, device=edge_index.device)
    return torch.cat([edge_index, torch.stack([loop, loop])], 1)


def _init(module):
    for p in module.parameters():
        if p.data.ndimension() >= 2:
            nn.init.xavier_uniform_(p.data, gain=nn.init.calculate_gain("relu"))
        else:
            stdv = 1.0 / math.sqrt(p.size(0))
            p.data.uniform_(-stdv, stdv)


def gcn_adj(edge_index, n):
    """D^{-1/2} A D^{-1/2} as in dgl GraphConv(norm='both')."""
    src, dst = edge_index
    deg_out = torch.bincount(src, minlength=n).float().clamp(min=1)
    deg_in = torch.bincount(dst, minlength=n).float().clamp(min=1)
    w = deg_out[src].pow(-0.5) * deg_in[dst].pow(-0.5)
    return torch.sparse_coo_tensor(torch.stack([dst, src]), w, (n, n)).coalesce()


def mean_adj(edge_index, n):
    src, dst = edge_index
    deg_in = torch.bincount(dst, minlength=n).float().clamp(min=1)
    return torch.sparse_coo_tensor(torch.stack([dst, src]), 1.0 / deg_in[dst], (n, n)).coalesce()


class GCN(nn.Module):
    def __init__(self, input_dim, hidden_dim, output_dim):
        super().__init__()
        self.lin1 = nn.Linear(input_dim, hidden_dim, bias=False)
        self.b1 = nn.Parameter(torch.zeros(hidden_dim))
        self.lin2 = nn.Linear(hidden_dim, output_dim, bias=False)
        self.b2 = nn.Parameter(torch.zeros(output_dim))
        self.return_hidden = False
        _init(self)

    def forward(self, edge_index, x):
        A = gcn_adj(edge_index, x.shape[0])
        x1 = F.relu(torch.sparse.mm(A, self.lin1(x.float())) + self.b1)
        if self.return_hidden:
            return x1
        return torch.sparse.mm(A, self.lin2(x1)) + self.b2


class GATLayer(nn.Module):
    def __init__(self, in_dim, out_dim, heads, negative_slope=0.2):
        super().__init__()
        self.h, self.d = heads, out_dim
        self.fc = nn.Linear(in_dim, heads * out_dim, bias=False)
        self.attn_l = nn.Parameter(torch.empty(1, heads, out_dim))
        self.attn_r = nn.Parameter(torch.empty(1, heads, out_dim))
        self.bias = nn.Parameter(torch.zeros(heads * out_dim))
        self.ns = negative_slope

    def forward(self, edge_index, x):
        n = x.shape[0]
        src, dst = edge_index
        h = self.fc(x).view(n, self.h, self.d)
        el = (h * self.attn_l).sum(-1)
        er = (h * self.attn_r).sum(-1)
        e = F.leaky_relu(el[src] + er[dst], self.ns)  # [E, H]
        emax = torch.full((n, self.h), -1e30, device=x.device).scatter_reduce(
            0, dst.unsqueeze(1).expand_as(e), e, reduce="amax")
        a = torch.exp(e - emax[dst])
        denom = torch.zeros(n, self.h, device=x.device).index_add_(0, dst, a)
        a = a / denom[dst].clamp(min=1e-16)
        out = torch.zeros(n, self.h, self.d, device=x.device).index_add_(0, dst, h[src] * a.unsqueeze(-1))
        return out + self.bias.view(1, self.h, self.d)


class GAT(nn.Module):
    def __init__(self, input_dim, hidden_dim, output_dim, num_heads=8):
        super().__init__()
        self.layer1 = GATLayer(input_dim, hidden_dim, num_heads)
        self.layer2 = GATLayer(hidden_dim, output_dim, 1)
        self.return_hidden = False
        _init(self)

    def forward(self, edge_index, x):
        x1 = F.relu(self.layer1(edge_index, x.float())).mean(1)
        if self.return_hidden:
            return x1
        return self.layer2(edge_index, x1).squeeze(1)


class GIN(nn.Module):
    """GINConv(Linear, 'mean'), eps = 0."""
    def __init__(self, input_dim, hidden_dim, output_dim):
        super().__init__()
        self.lin1 = nn.Linear(input_dim, hidden_dim)
        self.lin2 = nn.Linear(hidden_dim, output_dim)
        self.return_hidden = False
        _init(self)

    def forward(self, edge_index, x):
        A = mean_adj(edge_index, x.shape[0])
        x = x.float()
        x1 = F.relu(self.lin1(x + torch.sparse.mm(A, x)))
        if self.return_hidden:
            return x1
        return self.lin2(x1 + torch.sparse.mm(A, x1))


def build_model(name, input_dim, hidden_dim, num_class, num_heads=8):
    if name == "GCN":
        return GCN(input_dim, hidden_dim, num_class)
    if name == "GAT":
        return GAT(input_dim, hidden_dim, num_class, num_heads)
    if name == "GIN":
        return GIN(input_dim, hidden_dim, num_class)
    raise ValueError(name)
