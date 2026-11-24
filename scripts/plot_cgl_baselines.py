"""TACO vs general CGL (ER, Fine-tune): forgetting isolation (poison only the last task, paper budgets,
eval clean) on Kindle and ACM. Same poisoned data for all three methods; each method is compared to its
own clean run (paired, joint Holm over the 4 attacks). Writes results/attacks/cgl_baselines/summary.json
and figures/taco_vs_cgl_forgetting.png. Run from repo root: .venv-taco/bin/python scripts/plot_cgl_baselines.py"""
import json, os, pickle, sys
import numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
sys.path.insert(0, 'scripts')
from summarize_taco import metrics, paired, holm
OUT = 'results/attacks/cgl_baselines/'; os.makedirs(OUT + 'figures', exist_ok=True)
load = lambda p: metrics(pickle.load(open(p, 'rb'))['f1'])
ATK = ('T-SPEAR', 'LoReTTA', 'TGA', 'MemFreeze'); KEY = ('tspear', 'loretta', 'tdga', 'memfreeze')
PF = 'results/attacks/paper_forgetting/raw/'
TACO = {'kindle': ('taco_official/results/kindle/DYGRA_GCN_kindle_reduction_0.5_official_raw.pkl',
                   PF + 'DYGRA_GCN_kindle_reduction_0.5_kpaper_{}_raw.pkl'),
        'ACM': ('results/attacks/acm_forgetting/raw/DYGRA_GCN_ACM_reduction_0.5_acmfg_clean_raw.pkl',
                PF + 'DYGRA_GCN_ACM_reduction_0.5_apaper_{}_raw.pkl')}
COL = (('TACO', '#5B9BD5'), ('ER', '#ED7D31'), ('Fine-tune', '#A5A5A5'))


def analyse(ds):
    clean, pat = TACO[ds]
    methods = {'TACO': (load(clean), {a: load(pat.format(k)) for a, k in zip(ATK, KEY)})}
    for m, lab in (('er', 'ER'), ('finetune', 'Fine-tune')):
        methods[lab] = (load(f'{OUT}raw/{m}_GCN_{ds}_clean_raw.pkl'),
                        {a: load(f'{OUT}raw/{m}_GCN_{ds}_xfer_{k}_raw.pkl') for a, k in zip(ATK, KEY)})
    res = {}
    for lab, (base, atk) in methods.items():
        res[lab] = {'clean': {k: float(100 * base[k].mean()) for k in ('AP', 'AF(code)', 'LA')}}
        for k in ('AP', 'AF(code)', 'LA'):
            r = {a: paired(m[k], base[k]) for a, m in atk.items()}
            pt, pw = holm([x[2] for x in r.values()]), holm([x[3] for x in r.values()])
            for (a, x), p1, p2 in zip(r.items(), pt, pw):
                res[lab].setdefault(a, {})[k] = dict(delta=100 * x[0], ci=100 * x[1], p_t=float(p1), p_w=float(p2),
                                                     sig=bool(p1 < .05 and p2 < .05))
    return res


dss = [d for d in ('kindle', 'ACM') if os.path.exists(f'{OUT}raw/er_GCN_{d}_xfer_memfreeze_raw.pkl')]
res = {d: analyse(d) for d in dss}
json.dump(res, open(OUT + 'summary.json', 'w'), indent=1)
fig, axes = plt.subplots(1, len(dss), figsize=(7.2 * len(dss), 4.6), squeeze=False)
for ax, ds in zip(axes[0], dss):
    w, x = .26, np.arange(len(ATK))
    for i, (lab, col) in enumerate(COL):
        v = [res[ds][lab][a]['AF(code)']['delta'] for a in ATK]; ci = [res[ds][lab][a]['AF(code)']['ci'] for a in ATK]
        s = [res[ds][lab][a]['AF(code)']['sig'] for a in ATK]
        ax.bar(x + (i - 1) * w, v, w, yerr=ci, capsize=3, color=col, label=lab, error_kw=dict(ecolor='#44546A', lw=1))
        for j in range(len(ATK)):
            y = v[j] + ci[j] + .08 if v[j] >= 0 else v[j] - ci[j] - .08
            ax.text(x[j] + (i - 1) * w, y, f'{v[j]:+.2f}' + ('*' if s[j] else ''), ha='center',
                    va='bottom' if v[j] >= 0 else 'top', fontsize=7)
    ax.axhline(0, color='#44546A', lw=.8); ax.set_xticks(x); ax.set_xticklabels(ATK)
    last = 4 if ds == 'kindle' else 9
    ax.set_title(f'{"Kindle" if ds == "kindle" else ds}: poison task {last} only (paper budgets)', fontweight='bold', color='#44546A')
    ax.legend(frameon=False)
axes[0][0].set_ylabel('Δ AF vs own clean (F1 pts, 95% CI)')
plt.tight_layout(); plt.savefig(OUT + 'figures/taco_vs_cgl_forgetting.png', dpi=160)
for ds in dss:
    for lab in res[ds]:
        print(ds, lab, 'clean', {k: round(v, 2) for k, v in res[ds][lab]['clean'].items()})
        for a in ATK:
            print('    ', a, {k: (round(d['delta'], 2), round(d['ci'], 2), 'SIG' if d['sig'] else 'ns') for k, d in res[ds][lab][a].items()})
