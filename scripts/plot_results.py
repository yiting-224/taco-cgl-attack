"""Plot attack/defense results: AP & AF bars (vs clean) and per-task F1-matrix heatmaps.

Usage (repo root, .venv-taco):
  python scripts/plot_results.py --out results/attacks/tspear/figures \
      --baseline results/taco_reproduction/DYGRA_GCN_kindle_reduction_0.5_official_raw.pkl \
      --label "T-SPEAR r0.1" \
      main=results/attacks/tspear/raw/..._tspear_main_raw.pkl \
      emb=results/attacks/tspear/raw/..._tspear_emb_raw.pkl ...

Each positional arg is name=path. Metric reported is F1 (weighted); AF uses the official-code
definition (see summarize_taco.py). Bars show mean over runs with std error bars.
"""
import argparse
import os
import pickle

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def mats(raw):
    a = np.array(raw)[:-1, :-1, :]  # [T, T, runs]
    T = a.shape[0]
    ap = a[T - 1].mean(0)
    af = (a.max(0) - a[T - 1]).mean(0)
    return ap, af, a.mean(2)  # ap[runs], af[runs], mean F1 matrix [T,T]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--baseline', required=True)
    ap.add_argument('--label', default='attack')
    ap.add_argument('items', nargs='+', help='name=path.pkl')
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    runs = {'clean': pickle.load(open(args.baseline, 'rb'))['f1']}
    order = ['clean']
    for it in args.items:
        name, path = it.split('=', 1)
        runs[name] = pickle.load(open(path, 'rb'))['f1']
        order.append(name)
    data = {k: mats(v) for k, v in runs.items()}

    # AP / AF bars
    fig, axes = plt.subplots(1, 2, figsize=(max(7, 1.1 * len(order) + 3), 4.2))
    x = np.arange(len(order))
    for ax, idx, title, lo in ((axes[0], 0, 'Average Performance (F1-AP) ↑', True),
                               (axes[1], 1, 'Average Forgetting (F1-AF) ↓', False)):
        means = [100 * data[k][idx].mean() for k in order]
        errs = [100 * data[k][idx].std() for k in order]
        colors = ['#4C78A8'] + ['#F58518'] * (len(order) - 1)
        ax.bar(x, means, yerr=errs, capsize=3, color=colors)
        ax.axhline(means[0], ls='--', lw=0.8, color='#4C78A8', alpha=0.7)
        ax.set_xticks(x)
        ax.set_xticklabels(order, rotation=30, ha='right', fontsize=8)
        ax.set_title(title, fontsize=10)
        ax.set_ylabel('%')
        ax.grid(axis='y', alpha=0.3)
        lo_v = min(means) - max(errs) - 1
        ax.set_ylim(lo_v if lo else 0, max(means) + max(errs) + 1)
    fig.suptitle(f'{args.label} vs clean (10 runs, eval on clean graphs)', fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(args.out, 'ap_af.png'), dpi=130)
    plt.close(fig)

    # F1 matrix heatmaps (clean + each config)
    T = data['clean'][2].shape[0]
    n = len(order)
    fig, axes = plt.subplots(1, n, figsize=(2.3 * n + 1, 2.8), squeeze=False)
    for j, k in enumerate(order):
        M = 100 * data[k][2]
        axp = axes[0][j]
        im = axp.imshow(np.tril(M), vmin=70, vmax=92, cmap='viridis')
        for r in range(T):
            for c in range(r + 1):
                axp.text(c, r, f'{M[r, c]:.0f}', ha='center', va='center', color='w', fontsize=7)
        axp.set_title(k, fontsize=9)
        axp.set_xticks(range(T))
        axp.set_yticks(range(T))
        axp.set_xlabel('test task', fontsize=8)
        if j == 0:
            axp.set_ylabel('after training task', fontsize=8)
    fig.colorbar(im, ax=axes[0].tolist(), fraction=0.025, label='F1 %')
    fig.suptitle(f'{args.label}: per-task F1 (row = after training task i, col = test task j)', fontsize=10)
    fig.savefig(os.path.join(args.out, 'f1_matrix.png'), dpi=130, bbox_inches='tight')
    plt.close(fig)
    print('wrote', os.path.join(args.out, 'ap_af.png'), 'and f1_matrix.png')


if __name__ == '__main__':
    main()
