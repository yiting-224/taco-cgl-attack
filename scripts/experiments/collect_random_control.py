"""Collect random-control results into results/random_control/ (summary.txt, defense_stats.csv).

Run from repo root with .venv-taco after random_control_grid.sh (partial results are fine).
"""
import csv
import glob
import os
import pickle
import subprocess
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'results', 'random_control')
BASE = os.path.join(ROOT, 'results', 'taco_reproduction', 'DYGRA_GCN_kindle_reduction_0.5_official_raw.pkl')
ORDER = ['random_none', 'random_none_evalptb', 'random_emb', 'random_smooth', 'random_embsmooth', 'random_feat',
         'clean_emb', 'clean_smooth', 'clean_embsmooth', 'clean_feat']


def main():
    found = {os.path.basename(p).split('_rc_')[1].replace('_raw.pkl', ''): p
             for p in glob.glob(os.path.join(OUT, 'raw', '*_rc_*_raw.pkl'))}
    paths = [found[k] for k in ORDER if k in found]
    if not paths:
        sys.exit('no results yet')
    summ = os.path.join(ROOT, 'scripts', 'summarize_taco.py')
    txt = subprocess.run([sys.executable, summ, '--baseline', BASE] + paths, capture_output=True, text=True, check=True).stdout
    mats = ''.join(subprocess.run([sys.executable, summ, '--matrix', 'f1', p], capture_output=True, text=True,
                                  check=True).stdout for p in [BASE] + paths)
    with open(os.path.join(OUT, 'summary.txt'), 'w') as f:
        f.write(txt + '\nF1 matrices (mean over runs, %)\n' + mats)
    print(txt)

    rows = []
    for k in ORDER:
        if k not in found:
            continue
        stats = pickle.load(open(found[k], 'rb')).get('defense_stats', [])
        for t in sorted({s['task'] for s in stats}):
            ss = [s for s in stats if s['task'] == t]
            row = {'config': k, 'task': t, 'mode': ss[0]['mode'], 'runs': len(ss),
                   'removed_directed_mean': np.mean([s['removed'] for s in ss]),
                   'num_edges': ss[0]['num_edges']}
            for m in ('removed_undirected', 'tp', 'precision', 'recall'):
                vals = [s[m] for s in ss if m in s]
                row[m + '_mean'] = float(np.nanmean(vals)) if vals else ''
            rows.append(row)
    if rows:
        keys = list(dict.fromkeys(k for r in rows for k in r))
        with open(os.path.join(OUT, 'defense_stats.csv'), 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)


if __name__ == '__main__':
    main()
