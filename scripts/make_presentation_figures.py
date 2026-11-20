"""Compute every number/figure used in the summary deck directly from the raw result pickles.
Run from repo root: .venv-taco/bin/python scripts/make_presentation_figures.py
Writes results/attacks/presentation/figures/*.png and figure_data.json (the deck reads the JSON).
"""
import json, os, pickle, sys
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, 'scripts')
from summarize_taco import metrics, paired, holm

R = 'results/attacks/'
K = 'DYGRA_GCN_kindle_reduction_0.5_'
OUT = R + 'presentation/figures/'; os.makedirs(OUT, exist_ok=True)
BLUE='#5B9BD5'; ORANGE='#ED7D31'; GREY='#A5A5A5'; GREEN='#70AD47'; DK='#44546A'
plt.rcParams.update({'font.size':12,'axes.edgecolor':DK,'axes.linewidth':1})

def load(path):
    return metrics(pickle.load(open(path, 'rb'))['f1'])
def mean100(m, k): return float(100 * m[k].mean())

clean_k = load('taco_official/results/kindle/' + K + 'official_raw.pkl')
main = {  # Kindle main experiment, train on poisoned graph, eval on clean graph
    'random':    load('results/random_control/raw/' + K + 'rc_random_none_raw.pkl'),
    'T-SPEAR':   load(R + 'tspear/raw/' + K + 'tspear_main_raw.pkl'),
    'LoReTTA':   load(R + 'loretta/raw/' + K + 'loretta_main_raw.pkl'),
    'TGA':       load(R + 'tdga/raw/' + K + 'tdga_main_raw.pkl'),
    'MemFreeze': load(R + 'memfreeze/raw/' + K + 'memfreeze_main_raw.pkl'),
}

def compare(base, others):
    """paired deltas (points) vs base, Holm across `others`, for AP / AF(code) / LA."""
    out = {}
    for k in ('AP', 'AF(code)', 'LA'):
        res = {n: paired(m[k], base[k]) for n, m in others.items()}
        pt = holm([r[2] for r in res.values()]); pw = holm([r[3] for r in res.values()])
        for (n, r), a, b in zip(res.items(), pt, pw):
            out.setdefault(n, {})[k] = dict(delta=100*r[0], ci=100*r[1], p_t=float(a), p_w=float(b),
                                            sig=bool(a < .05 and b < .05))
    return out

data = {'kindle_clean': {k: mean100(clean_k, k) for k in ('AP','AF(code)','LA')}}
data['kindle_main'] = {n: {k: mean100(m, k) for k in ('AP','AF(code)','LA')} for n, m in main.items()}
data['kindle_main_vs_clean'] = compare(clean_k, main)

# budget sweep (TGA / LoReTTA), 10% comes from the main experiment
sweep = {}
for atk, key, mainkey in (('TGA','tdga','TGA'), ('LoReTTA','loretta','LoReTTA')):
    pts = {10: main[mainkey]}
    for b in ('0.2','0.3','0.5','1.0'):
        pts[int(float(b)*100)] = load(f'{R}budget_sweep/raw/{K}sweep_{key}_r{b}_raw.pkl')
    sweep[atk] = {str(b): {k: mean100(m, k) for k in ('AP','AF(code)','LA')} for b, m in sorted(pts.items())}
data['budget_sweep'] = sweep

# Kindle forgetting isolation (poison task 4 only) vs the same official clean baseline
fk = {n: load(f'{R}forgetting/raw/{K}forget_{f}_raw.pkl') for n, f in
      (('T-SPEAR','tspear_t4'), ('LoReTTA','loretta_t4'), ('MemFreeze','memfreeze_t4'),
       ('TGA','tdga_t4'), ('TGA-forget','tdga_t4_forget'))}
data['kindle_forget'] = compare(clean_k, fk)
# ACM forgetting isolation (poison task 9 only), baseline = clean ACM run
A = 'DYGRA_GCN_ACM_reduction_0.5_acmfg_'
clean_a = load(R + 'acm_forgetting/raw/' + A + 'clean_raw.pkl')
fa = {n: load(f'{R}acm_forgetting/raw/{A}{f}_raw.pkl') for n, f in
      (('T-SPEAR','tspear_t9'), ('LoReTTA','loretta_t9'), ('TGA','tdga_t9'), ('MemFreeze','memfreeze_t9'))}
data['acm_clean'] = {k: mean100(clean_a, k) for k in ('AP','AF(code)','LA')}
data['acm_forget'] = compare(clean_a, fa)

# Paper-budget forgetting isolation (each attack at its own paper's original budget),
# poison only the last task, eval clean, vs the same clean baselines reused above.
PF = R + 'paper_forgetting/raw/'
fkp = {n: load(f'{PF}{K}kpaper_{f}_raw.pkl') for n, f in
       (('T-SPEAR','tspear'), ('LoReTTA','loretta'), ('TGA','tdga'), ('MemFreeze','memfreeze'))}
fap = {n: load(f'{PF}DYGRA_GCN_ACM_reduction_0.5_apaper_{f}_raw.pkl') for n, f in
       (('T-SPEAR','tspear'), ('LoReTTA','loretta'), ('TGA','tdga'), ('MemFreeze','memfreeze'))}
data['kindle_forget_paper'] = compare(clean_k, fkp)
data['acm_forget_paper'] = compare(clean_a, fap)
json.dump(data, open(R + 'presentation/figure_data.json', 'w'), indent=1)

# ---- Fig 1: Kindle main, dAP / dAF ----
names = list(main)
dap = [data['kindle_main_vs_clean'][n]['AP']['delta'] for n in names]
daf = [data['kindle_main_vs_clean'][n]['AF(code)']['delta'] for n in names]
sig = [data['kindle_main_vs_clean'][n]['AP']['sig'] for n in names]
x = np.arange(len(names)); w = .38
fig, ax = plt.subplots(figsize=(8.2, 4.3))
ax.bar(x-w/2, dap, w, label='Δ AP (performance)', color=BLUE)
ax.bar(x+w/2, daf, w, label='Δ AF (forgetting)', color=ORANGE)
ax.axhline(0, color=DK, lw=.8)
for i, s in enumerate(sig):
    if s: ax.text(x[i]-w/2, dap[i]-.05, '*', ha='center', va='top', fontsize=18, color=BLUE, fontweight='bold')
ax.set_xticks(x); ax.set_xticklabels(names); ax.set_ylabel('Δ vs clean (F1 %)')
ax.set_title('Kindle, clean-eval: no attack raises forgetting (AF)', fontweight='bold', color=DK)
ax.legend(frameon=False, loc='lower left'); plt.tight_layout(); plt.savefig(OUT+'main_results.png', dpi=160); plt.close()

# ---- Fig 2: budget sweep ----
fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.4, 4.1))
for atk, mk, col in (('TGA','o',BLUE), ('LoReTTA','s',ORANGE)):
    b = sorted(int(k) for k in sweep[atk])
    a1.plot(b, [sweep[atk][str(i)]['AP'] for i in b], '-'+mk, color=col, label=atk)
    a2.plot(b, [sweep[atk][str(i)]['AF(code)'] for i in b], '-'+mk, color=col, label=atk)
a1.axhline(data['kindle_clean']['AP'], ls='--', color=GREY, label='clean'); a2.axhline(data['kindle_clean']['AF(code)'], ls='--', color=GREY, label='clean')
a1.set_title('AP falls with budget', fontweight='bold', color=DK); a2.set_title('AF stays below clean (falls at high budget)', fontweight='bold', color=DK)
for a, yl in ((a1, 'F1-AP (%)'), (a2, 'F1-AF (%)')):
    a.set_xlabel('budget (% of task edges)'); a.set_ylabel(yl); a.legend(frameon=False, fontsize=11)
plt.tight_layout(); plt.savefig(OUT+'budget_sweep.png', dpi=160); plt.close()

# ---- Fig 3: forgetting isolation, Kindle (all 5) vs ACM (4), dAF with 95% CI ----
def bars(ax, d, title, cols):
    n = list(d); v = [d[i]['AF(code)']['delta'] for i in n]; ci = [d[i]['AF(code)']['ci'] for i in n]
    s = [d[i]['AF(code)']['sig'] for i in n]
    ax.bar(n, v, yerr=ci, capsize=4, color=[GREEN if t else c for t, c in zip(s, cols)], error_kw=dict(ecolor=DK, lw=1))
    for i, (val, c, t) in enumerate(zip(v, ci, s)):
        ax.text(i, val + c + .03 if val >= 0 else val - c - .03, f'{val:+.2f}' + ('*' if t else ''),
                ha='center', va='bottom' if val >= 0 else 'top', fontsize=10, fontweight='bold' if t else 'normal', color=DK)
    ax.axhline(0, color=DK, lw=.8); ax.set_title(title, fontweight='bold', color=DK, fontsize=11)
    ax.tick_params(axis='x', labelsize=9)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
bars(a1, data['kindle_forget'], 'Kindle (poison task 4 only)', [GREY]*5)
bars(a2, data['acm_forget'], 'ACM (poison task 9 only)', [BLUE]*4)
a1.set_ylabel('Δ AF vs clean (F1 pts, 95% CI)'); a1.set_ylim(-1.0, 1.0)
plt.tight_layout(); plt.savefig(OUT+'forgetting_both.png', dpi=160); plt.close()

# ---- Fig 4: paper-budget forgetting isolation, Kindle vs ACM, dAF with 95% CI ----
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
bars(a1, data['kindle_forget_paper'], 'Kindle, paper budgets (poison task 4 only)', [GREY]*4)
bars(a2, data['acm_forget_paper'], 'ACM, paper budgets (poison task 9 only)', [BLUE]*4)
a1.set_ylabel('Δ AF vs clean (F1 pts, 95% CI)'); a1.set_ylim(-1.6, 1.6)
plt.tight_layout(); plt.savefig(OUT+'paper_forgetting_both.png', dpi=160); plt.close()

# ---- print for verification ----
print('KINDLE clean', {k: round(v, 2) for k, v in data['kindle_clean'].items()})
for n, v in data['kindle_main_vs_clean'].items():
    print(f"main {n:10s}", {k: (round(x['delta'], 2), 'SIG' if x['sig'] else 'ns') for k, x in v.items()})
for title, d in (('kindle_forget', data['kindle_forget']), ('acm_forget', data['acm_forget']),
                 ('kindle_forget_paper', data['kindle_forget_paper']), ('acm_forget_paper', data['acm_forget_paper'])):
    for n, v in d.items():
        print(f"{title} {n:11s}", {k: (round(x['delta'], 2), round(max(x['p_t'], x['p_w']), 3), 'SIG' if x['sig'] else 'ns') for k, x in v.items()})
for a, d in sweep.items():
    print(a, {b: (round(v['AP'], 2), round(v['AF(code)'], 2)) for b, v in d.items()})
