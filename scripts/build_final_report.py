"""Final research report (English docx) for the Graph Mining final project.
Numbers: results/attacks/cgl_baselines/summary.json (paper-budget isolation, all methods) plus the earlier TACO-only
experiments recorded in docs/最終完整報告.md (10% budget, budget sweep, 10% isolation).
Run from repo root: ../scratchpad-venv/bin/python scripts/build_final_report.py (needs python-docx)."""
import json
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

OUT = 'results/attacks/presentation/115062556_GraphMining_FinalReport_EN.docx'
FONT = 'Times New Roman'
G = json.load(open('results/attacks/cgl_baselines/summary.json'))
gk, ga = G['kindle'], G['ACM']
ORDER = ('TACO', 'ER', 'Fine-tune', 'SSM', 'EWC', 'TWP (λ=10000)', 'TWP (λ=100)')
SHOW = {'TWP (λ=10000)': 'TWP (λ=10⁴)', 'TWP (λ=100)': 'TWP (λ=100)'}
ATKS = ('T-SPEAR', 'LoReTTA', 'TGA', 'MemFreeze')


def pp(x):
    return f"{x['delta']:+.2f}".replace('-', '−') + ('*' if x['sig'] else '')


def rel(x, c):
    r = 100 * x['delta'] / c
    return (f"{r:+.1f}%" if abs(r) < 1 else f"{r:+.0f}%").replace('-', '−')


doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.0); sec.top_margin = Cm(1.9); sec.bottom_margin = Cm(1.8)
st = doc.styles['Normal']; st.font.name = FONT; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
st.paragraph_format.line_spacing = 1.12; st.paragraph_format.space_after = Pt(3)


def run(p, text, size=None, bold=None, italic=None, color=None):
    r = p.add_run(text); r.font.name = FONT; r._r.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), FONT)
    if size: r.font.size = Pt(size)
    if bold is not None: r.bold = bold
    if italic is not None: r.italic = italic
    if color: r.font.color.rgb = color
    return r


def para(text, bold_prefix=None, align=None, indent=True, size=None, after=None):
    p = doc.add_paragraph()
    if indent: p.paragraph_format.first_line_indent = Cm(0.74)
    if align: p.alignment = align
    if after is not None: p.paragraph_format.space_after = Pt(after)
    if bold_prefix: run(p, bold_prefix, size=size, bold=True)
    run(p, text, size=size)
    return p


def bullet(text, bold_prefix=None):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.9); p.paragraph_format.first_line_indent = Cm(-0.4)
    p.paragraph_format.space_after = Pt(1.5)
    run(p, '• ')
    if bold_prefix: run(p, bold_prefix, bold=True)
    run(p, text)


def h1(text):
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(8); p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    run(p, text, size=13, bold=True)


def h2(text):
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    run(p, text, size=10.5, bold=True)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr(); sh = OxmlElement('w:shd')
    sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), hexcolor); tcPr.append(sh)


def table(rows, widths, size=9, caption=None, note=None):
    if caption:
        p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        run(p, caption, size=9, bold=True)
    t = doc.add_table(rows=len(rows), cols=len(rows[0])); t.style = 'Table Grid'; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    tblPr = t._tbl.tblPr; lay = OxmlElement('w:tblLayout'); lay.set(qn('w:type'), 'fixed'); tblPr.append(lay)
    for j, w in enumerate(widths): t.columns[j].width = Cm(w)
    for i, row in enumerate(rows):
        trPr = t.rows[i]._tr.get_or_add_trPr(); cs = OxmlElement('w:cantSplit'); trPr.append(cs)
        for j, val in enumerate(row):
            c = t.cell(i, j); c.width = Cm(widths[j])
            c.text = ''
            lines = str(val).split('\n')
            for k, line in enumerate(lines):
                p = c.paragraphs[0] if k == 0 else c.add_paragraph()
                p.paragraph_format.space_after = Pt(0); p.paragraph_format.line_spacing = 1.0
                if i < len(rows) - 1: p.paragraph_format.keep_with_next = True
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
                run(p, line, size=size - (1 if k > 0 else 0), bold=(i == 0), color=RGBColor(0x7F, 0x7F, 0x7F) if (k > 0 and i > 0) else None)
            if i == 0: shade(c, 'D9E2F3')
    if note:
        p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(1); p.paragraph_format.space_after = Pt(4)
        run(p, note, size=8.5, color=RGBColor(0x59, 0x59, 0x59))
    else:
        doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return t


SHOW['TWP (λ=10000)'] = 'TWP (λ=10⁴)'
# ------------------------------------------------------------------ title
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after = Pt(1)
run(p, 'Can Graph Poisoning Attacks Cause Catastrophic Forgetting in Continual Graph Learning? A Case Study on TACO', size=16, bold=True)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after = Pt(4)
run(p, 'Yi-Ting Tsai (115062556), Institute of Computer Science and Engineering  |  Graph Mining Final Project (Research Paper)  |  December 2026', size=9.5)

h1('Abstract')
para('Continual graph learning (CGL) trains a model on a sequence of graph tasks while trying not to forget earlier ones. TACO (NeurIPS 2024) reduces forgetting by storing a coarsened replay graph, '
     'but it is only evaluated on clean data. Graph poisoning attacks such as T-SPEAR, LoReTTA, TDAP and MemFreezing were designed for link prediction on temporal graphs and only measure prediction degradation, not cross-task forgetting. '
     'We port these four attacks to TACO’s time-split snapshot graphs for node classification and propose a forgetting-isolation protocol (train earlier tasks cleanly, poison only the last task, evaluate on clean graphs) '
     'that separates “learned badly” (low learning accuracy, LA) from “actually forgot” (high average forgetting, AF). '
     'On Kindle and ACM, with each paper’s original budget, none of the four attacks significantly increases TACO’s AF. '
     'To tell whether the attacks are useless or TACO is robust, we attack five general CGL methods (Fine-tune, ER, SSM, EWC, TWP) with the same poisoned data. '
     'On Kindle, every method except TWP with its default regularization strength (which cannot learn new tasks) shows a significant AF increase under all four attacks (relative +10% to +252%), whereas TACO does not. '
     'The attacks are therefore not useless, and TACO’s protection most plausibly comes from its coarsening step (the exact mechanism is unverified). '
     'On ACM, general CGL methods already forget heavily, and 10 runs cannot separate the methods.', indent=False)

h1('1  Introduction')
h2('1.1  Base paper: TACO and its assumptions')
para('Graphs often grow over time, and CGL splits them into sequential tasks; a model trained on a new task tends to forget old ones (catastrophic forgetting). '
     'TACO [1] follows Combine → Reduce → Generate: it aligns the stored coarsened graph with the new task graph and trains on the combination; merges connected nodes whose first-layer GNN embeddings are similar (RePro); '
     'and generates weighted super-nodes as the replay content for the next task, with node fidelity preservation (NFP) to keep minority classes. '
     'TACO assumes there is no adversary and relies on node labels and GNN embeddings to decide which nodes to merge. The original paper does not test robustness on poisoned graphs, which is the gap we address.')
h2('1.2  Motivation and research questions')
para('Graph poisoning attacks (T-SPEAR [2], LoReTTA [4], TDAP [3], MemFreezing [5]) target continuous- or discrete-time graphs and measure link-prediction or single-snapshot degradation. '
     'Degradation on a temporal graph is not the same as forgetting old tasks in CGL. We ask:')
bullet('After being ported to TACO’s snapshot-graph node classification, can these attacks cause catastrophic forgetting (higher AF)?', 'RQ1  ')
bullet('If not, are the attacks themselves ineffective, or is TACO robust?', 'RQ2  ')
h2('1.3  Contributions')
bullet('We re-design four published poisoning attacks for CGL snapshot-graph node classification (Section 3.2).', 'C1  ')
bullet('We propose a forgetting-isolation evaluation and decompose AP into AF and LA, so that “learned badly” is not mistaken for forgetting (Section 3.3).', 'C2  ')
bullet('We compare TACO with five general CGL methods under the same poisoned data to answer RQ2 (Sections 3.4 and 4.3).', 'C3  ')

h1('2  Related Work')
para('Continual graph learning. CGLB [6] provides benchmark tasks and common methods for CGL. Replay-based methods include ER [10], which stores a few old nodes, and SSM [7], which stores old nodes together with sparsified neighbor subgraphs. '
     'Regularization-based methods include EWC [9], which limits changes to parameters important for old tasks, and TWP [8], which additionally protects parameters important for the graph topology. '
     'TACO [1] is replay-based but stores a coarsened graph. These methods are evaluated on clean data.')
para('Poisoning attacks on temporal graphs. T-SPEAR [2] injects fake edges into a continuous-time graph before training under four unnoticeability constraints (edge count, time distribution, recent-node activity, per-node concentration), and proposes the defense T-SHIELD. '
     'LoReTTA [4] is a surrogate-free black-box attack that removes high-impact edges and then inserts fake edges that respect temporal and degree statistics. '
     'TDAP [3] targets discrete-time graphs, limits the perturbation by the natural change between adjacent snapshots, and selects edge flips by gradients (TGA, TD-PGD). '
     'MemFreezing [5] injects fake events so that node memories enter a “frozen” state, making the attack persistent.')
para('Positioning. We do not propose a new attack algorithm. We port these four attacks to continual graph learning and design an evaluation that distinguishes forgetting from learning failure; '
     'unlike the original papers, we measure cross-task forgetting.')

h1('3  Method: Porting Attacks to CGL and Measuring Forgetting')
h2('3.1  Setting and threat model')
para('TACO splits data by time into T snapshot tasks G₁,…,G_T that are learned sequentially. The attacker may only modify the edges of the poisoned task’s training graph (features and labels are untouched) '
     'and generates the poisoned data on an independent surrogate GCN trained on the clean task graph with its training labels. The attacker does not know which CGL method the defender uses and has no access to its parameters; '
     'this is a transfer (gray-box) setting. Evaluation is always on unpoisoned graphs, so we measure only the effect of training-time poisoning.')
h2('3.2  Porting the four attacks (C1)')
table([['Attack', 'Original setting', 'Change when ported to snapshot-graph node classification'],
       ['T-SPEAR', 'CTDG link prediction\ngray-box, surrogate TGN, add-only', 'Use the surrogate GCN’s confidence to pick the “least likely to be connected” cross-class node pairs and add edges; cap the number of added edges per node (the per-node concentration constraint)'],
       ['LoReTTA', 'CTDG link prediction\nblack-box, remove then replace', 'Remove high-PageRank edges, then rewire while preserving every node’s degree; no surrogate model and no labels'],
       ['TGA (TDAP)', 'DTDG link prediction, node classification\nwhite-box, gradient', 'Use the gradient of the surrogate GCN’s loss w.r.t. edge weights to flip the most harmful edges (add or delete); snapshots are edge-disjoint, so the TDAP budget is of the same order as the task’s edge count and we use a per-task budget instead'],
       ['MemFreezing', 'TGNN with node memory\nwhite-box, persistent', 'TACO has no per-node memory, so we concentrate injected cross-class edges (chosen by surrogate predictions) on high-degree nodes that persist across tasks, as a structural analogue of “freezing”']],
      [2.6, 4.2, 10.2], caption='Table 1  The four ported attacks')
para('All four attacks output the same format (the edges added and removed for the poisoned task), so every defender can consume the same poisoned data. The original budgets are listed in Table 2.')
h2('3.3  Forgetting-isolation evaluation (C2)')
para('Let a_{i,j} be the F1 (×100) on task j after training on task i. Following the official TACO code, AP = (1/T) Σⱼ a_{T,j}; AF = (1/T) Σⱼ (maxᵢ a_{i,j} − a_{T,j}); and LA = (1/T) Σⱼ a_{j,j}, so AP is approximately LA minus AF. '
     'A drop in AP may only mean that the model learned badly from the start (lower LA), not that it forgot. If every task is poisoned the two are mixed, '
     'so we train the earlier tasks cleanly and poison only the last task (task 4 for Kindle, task 9 for ACM). The old tasks are then learned well, and any later drop can only come from cross-task interference. '
     'We say an attack causes forgetting if Δ AF = AF(attack) − AF(no attack) is significantly above zero, and we also check Δ LA to exclude learning failure.')
h2('3.4  Same-data comparison (C3)')
para('To answer RQ2 we replace the defender with five general CGL methods while keeping everything else (GCN, hyperparameters, seeds, splits, evaluation) identical to TACO and using the same poisoned data: '
     'Fine-tune (train on each task in turn; the lower bound), ER (a 200-node reservoir buffer computed on the original snapshot, keeping the full two-hop neighborhood), '
     'SSM (old nodes plus sparsified neighbor subgraphs, about 200 center nodes), and EWC and TWP (CGLB implementations, default λ = 10⁴). '
     'TWP with the default strength cannot learn new tasks on Kindle, so we additionally report λ = 100 and list both. '
     'These methods are implemented in a new training program; the official TACO code is not modified.')
h2('3.5  Statistics')
para('Each setting has 10 runs (mask seeds 0–9). Each method is compared with its own no-attack runs using a paired t-test and a Wilcoxon signed-rank test, with Holm correction over the four attacks within each (method, dataset). '
     '“*” means both corrected p-values are below 0.05. We also report the relative change = Δ AF / no-attack AF, because the methods’ baseline forgetting differs a lot.')

h1('4  Experiments')
h2('4.1  Setup')
para('We use the datasets of the TACO paper: Kindle (5 tasks, 6 classes) and ACM (10 tasks, 4 classes), with a GCN backbone, reduction rate 0.5, buffer size 200 and 50 epochs. '
     'Our reproduction of clean TACO on Kindle gives F1-AP 81.65 ± 0.23 and F1-AF 3.14 ± 0.15 (the original paper reports 82.97 / 4.91; see Section 5). The main experiments use each paper’s original budget:')
table([['Attack', 'Original budget', 'Kindle edges changed (task 4)', 'ACM edges changed (task 9)'],
       ['T-SPEAR', '30% of edges (add only)', 'add 15,036 (30%)', 'add 13,645 (30%)'],
       ['LoReTTA', '30% perturbation (remove then replace)', 'remove 15,036, add 15,033 (60%)', 'remove 13,645, add 13,643 (60%)'],
       ['TGA', '≤ 10 link changes per target old node', 'add 66,180, remove 16,590 (165%)', 'add 92,774, remove 11,751 (230%)'],
       ['MemFreezing', '5% of nodes × 10 edges each', 'add 9,210 (18%)', 'add 13,750 (30%)']],
      [2.6, 5.0, 4.7, 4.7], caption='Table 2  Attack budgets (undirected edges; percentages are relative to the poisoned task’s original edges: Kindle 50,123, ACM 45,486)',
      note='TGA and MemFreezing budgets are defined per node; converted to edges the proportions differ, so the four attacks’ actual strengths are not directly comparable.')
h2('4.2  TACO under attack (RQ1)')
para('Experiment 1: 10% budget, tasks 1–4 poisoned.', indent=False)
table([['(Kindle, Δ vs. clean)', 'Δ AP', 'Δ AF', 'Δ LA', 'Forgetting?'],
       ['Random edges (control)', '−0.18', '−0.20', '−0.39*', 'No'],
       ['T-SPEAR', '−0.26', '+0.26', '−0.00', 'No'],
       ['LoReTTA', '−0.12', '+0.05', '−0.08', 'No'],
       ['TGA', '−0.83*', '−0.03', '−0.87*', 'No (learned badly)'],
       ['MemFreezing', '−0.10', '−0.04', '−0.14*', 'No']],
      [5.2, 2.6, 2.6, 2.6, 4.0], caption='Table 3  10% budget, tasks 1–4 poisoned (no attack: AP 81.65, AF 3.14, LA 84.76; units pp; * = significant)')
para('None of the attacks significantly increases AF. The only attack that significantly lowers AP, TGA (−0.83), does so almost entirely through LA (−0.87): the model learned badly rather than forgot.')
para('Experiment 2: larger budgets. Raising TGA’s and LoReTTA’s budgets from 10% to 100% makes AP and LA decrease monotonically, but AF decreases too (TGA 3.11 → 2.48; LoReTTA 3.18 → 1.66; LA falls to 80.16 and 78.71). '
     'The larger the budget, the worse the model learns from the start and the less there is to forget, so no budget elicits forgetting.', indent=False)
para('Experiment 3: forgetting isolation (10% budget). With only the last task poisoned, the gradient attack TGA elicits the only significant forgetting signal (Kindle Δ AF +0.17*, about 5% relative, Δ LA only −0.14), which is tiny and far from catastrophic; '
     'on ACM the four attacks’ Δ AF lies between −0.11 and +0.19 and none is significant.', indent=False)
para('Experiment 4: forgetting isolation with the original budgets (Table 4). The conclusion is unchanged: on both datasets none of the four attacks significantly increases AF, and the two significant ACM results (TGA, MemFreezing) point toward less forgetting.', indent=False)
rows = [['Attack', 'Kindle\nΔ AP', 'Kindle\nΔ AF', 'Kindle\nΔ LA', 'ACM\nΔ AP', 'ACM\nΔ AF', 'ACM\nΔ LA']]
for a, name in (('T-SPEAR', 'T-SPEAR'), ('LoReTTA', 'LoReTTA'), ('TGA', 'TGA'), ('MemFreeze', 'MemFreezing')):
    rows.append([name, *(pp(gk['TACO'][a][m]) for m in ('AP', 'AF(code)', 'LA')), *(pp(ga['TACO'][a][m]) for m in ('AP', 'AF(code)', 'LA'))])
table(rows, [3.2, 2.3, 2.3, 2.3, 2.3, 2.3, 2.3],
      caption='Table 4  TACO, original budgets, only the last task poisoned (pp, F1 × 100; no-attack AF: Kindle 3.14, ACM 9.41; * = significant)')

h2('4.3  Same poisoned data against general CGL methods (RQ2)')


def cmp_table(R, cap, note):
    rows = [['Method', 'No-attack\nAF', 'No-attack\nLA', 'T-SPEAR\nΔ AF (rel.)', 'LoReTTA\nΔ AF (rel.)', 'TGA\nΔ AF (rel.)', 'MemFreezing\nΔ AF (rel.)']]
    for m in ORDER:
        c = R[m]['clean']
        rows.append([SHOW.get(m, m), f"{c['AF(code)']:.2f}", f"{c['LA']:.2f}",
                     *(f"{pp(R[m][a]['AF(code)'])} ({rel(R[m][a]['AF(code)'], c['AF(code)'])})" for a in ATKS)])
    table(rows, [2.5, 1.5, 1.5, 2.9, 2.9, 2.9, 2.9], size=8.5, caption=cap, note=note)


cmp_table(gk, 'Table 5  Kindle: Δ AF (pp) and relative change per method under the same poisoned data (original budgets, only task 4 poisoned)',
          'No-attack AF / LA = forgetting / learning accuracy without attack (F1 × 100); relative change = Δ AF / no-attack AF; * = significant. The TACO row is the same data against TACO.')
ft = gk['Fine-tune']['TGA']['AF(code)']
para(f"On Kindle, ER, Fine-tune, SSM, EWC and TWP (λ=100) show a significant AF increase under all four attacks: T-SPEAR, LoReTTA and MemFreezing cause about 0.3–0.7 pp more forgetting, and TGA is strongest "
     f"(Fine-tune {ft['delta']:+.2f} pp, {rel(ft, gk['Fine-tune']['clean']['AF(code)'])} relative). Δ LA is only about −1 pp, so this is genuine forgetting. The same poisoned data does not significantly increase TACO’s AF under any of the four attacks. "
     'ER behaves like Fine-tune, so TACO’s robustness does not come from a 200-node replay buffer; SSM (subgraph replay) and EWC and TWP (λ=100) (regularization) are also pushed into significant forgetting. '
     f"The one exception is TWP (λ=10⁴): it is not forgetting more, but its no-attack LA is only {gk['TWP (λ=10000)']['clean']['LA']:.1f} (about 85 for the others), "
     'i.e. the parameters are held so tightly that new tasks cannot be learned, which is not real robustness.')
cmp_table(ga, 'Table 6  ACM: Δ AF (pp) and relative change per method under the same poisoned data (original budgets, only task 9 poisoned)',
          'Format as in Table 5. On ACM, general CGL methods already have no-attack AF of 15–22 (TACO 9.4) with large run-to-run variance (95% CI of Δ AF about ±1.2–1.6 pp for ER and Fine-tune).')
ew = ga['EWC']['LoReTTA']['AF(code)']
para(f"On ACM only EWC + LoReTTA is significant ({pp(ew)} pp, {rel(ew, ga['EWC']['clean']['AF(code)'])} relative); everything else is not, and TACO’s two significant results point toward less forgetting. "
     'Because general CGL methods already forget a lot on ACM and runs vary widely, 10 runs cannot detect differences this small, so ACM cannot separate TACO from the general methods.')
doc.add_picture('results/attacks/cgl_baselines/figures/all_cgl_forgetting.png', width=Cm(15.5))
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after = Pt(3)
run(p, 'Figure 1  Δ AF per method and attack (left: Kindle, right: ACM; error bars: 95% CI; * = significant)', size=9, bold=True)
para('Sanity check: the TGA poisoned data was generated with the mask-seed-0 split, which equals the split of run 0, and Fine-tune’s run 0 is unusually large (AF 18.2). '
     'Excluding run 0, TGA’s Δ AF is +3.78 for Fine-tune and +3.06 for ER (p < 1e-8), and every attacked run’s AF exceeds all clean runs, so the conclusion does not depend on one run.', indent=False)

h1('5  Discussion and Limitations')
bullet('On Kindle the same poisoned data causes significant forgetting in general CGL methods but not in TACO, and ER (replay), SSM (subgraph replay) and EWC/TWP (regularization) all fail to resist it, '
       'so the most plausible source of TACO’s protection is coarsening/merging. Whether it is super-nodes diluting individual edges, merging of old graph structure, or something else is not verified, because we did not ablate the coarsening.', 'Strength of the conclusion.  ')
bullet('The poisoned data comes from an independent surrogate GCN, so the attacker does not know the defender. A white-box version (using the target method itself as the surrogate) was not run and might be stronger.', 'Not white-box.  ')
bullet('Budgets follow each paper’s original setting; TGA changes about 1.65–2.3× the original edge count and the others fewer, so attack strengths are not comparable with each other.', 'Different budgets.  ')
bullet('We only test node classification with GCN; the original attacks mostly target link prediction, which we have not ported. GAT and GIN from the TACO paper are also untested.', 'Scope.  ')
bullet('On ACM, general CGL methods forget heavily with high variance, and 10 runs cannot separate the methods; more runs or another dataset would be needed.', 'Statistical power.  ')
bullet('Our clean TACO on Kindle gives F1-AP 81.65 / AF 3.14 versus 82.97 / 4.91 in the paper (the paper reports macro-F1, while the official evaluation code computes weighted F1, and we use the official code as is). '
       'All comparisons use the clean runs under identical conditions, so the gap does not affect the interpretation of Δ.', 'Reproduction gap.  ')
bullet('TWP with CGLB’s default strength cannot learn new tasks on Kindle, so we also report λ = 100; both versions are listed rather than only the one favorable to the conclusion.', 'Hyperparameter choice.  ')

h1('6  Conclusion')
para('We ported four graph poisoning attacks to continual graph learning for node classification and measured forgetting with forgetting isolation and an AF/LA decomposition. '
     'RQ1: on Kindle and ACM with each paper’s original budget, none of the four attacks causes significant catastrophic forgetting in TACO, and even a 100% budget only makes the model learn worse. '
     'RQ2: on Kindle the same poisoned data significantly increases forgetting in Fine-tune, ER, SSM, EWC and TWP (λ=100) (relative +10% to +252%), so the attacks are not useless and TACO’s protection mainly comes from coarsening; '
     'the mechanism, and the situation on ACM, need further experiments. Future work includes a link-prediction version, white-box attacks, and attacks designed directly against the coarsening step '
     '(splitting nodes that should be merged, or merging nodes across classes).')

h1('References')
refs = [
    'X. Han, Z. Feng, and Y. Ning. A topology-aware graph coarsening framework for continual graph learning. In Advances in Neural Information Processing Systems (NeurIPS), vol. 37, pp. 132491–132523, 2024. doi:10.52202/079017-4212.',
    'D. Lee, J. Lee, and K. Shin. Spear and Shield: Adversarial attacks and defense methods for model-based link prediction on continuous-time dynamic graphs. Proceedings of the AAAI Conference on Artificial Intelligence, 38(12):13374–13382, 2024. doi:10.1609/aaai.v38i12.29239.',
    'K. Sharma, R. S. Trivedi, R. Sridhar, and S. Kumar. Temporal dynamics-aware adversarial attacks on discrete-time dynamic graph models. In Proceedings of the 29th ACM SIGKDD Conference on Knowledge Discovery and Data Mining (KDD ’23), pp. 2023–2035, 2023. doi:10.1145/3580305.3599517.',
    'H. Pal, V. S. P. Bachina, A. Gangwal, and C. Sharma. LoReTTA: A low resource framework to poison continuous time dynamic graphs. Proceedings of the AAAI Conference on Artificial Intelligence, 40(10):8224–8232, 2026. doi:10.1609/aaai.v40i10.37770.',
    'Y. Dai, L. Liu, X. Tang, Y. Zhang, and J. Yang. MemFreezing: A novel adversarial attack on temporal graph neural networks under limited future knowledge. In Proceedings of the 42nd International Conference on Machine Learning, PMLR 267:12121–12160, 2025.',
    'X. Zhang, D. Song, and D. Tao. CGLB: Benchmark tasks for continual graph learning. In Advances in Neural Information Processing Systems (NeurIPS), vol. 35, Datasets and Benchmarks Track, 2022. doi:10.52202/068431-0945.',
    'X. Zhang, D. Song, and D. Tao. Sparsified subgraph memory for continual graph representation learning. In 2022 IEEE International Conference on Data Mining (ICDM), pp. 1335–1340, 2022. doi:10.1109/ICDM54844.2022.00177.',
    'H. Liu, Y. Yang, and X. Wang. Overcoming catastrophic forgetting in graph neural networks. Proceedings of the AAAI Conference on Artificial Intelligence, 35(10):8653–8661, 2021. doi:10.1609/aaai.v35i10.17049.',
    'J. Kirkpatrick, R. Pascanu, N. Rabinowitz, J. Veness, G. Desjardins, A. A. Rusu, K. Milan, J. Quan, T. Ramalho, A. Grabska-Barwinska, D. Hassabis, C. Clopath, D. Kumaran, and R. Hadsell. Overcoming catastrophic forgetting in neural networks. Proceedings of the National Academy of Sciences, 114(13):3521–3526, 2017. doi:10.1073/pnas.1611835114.',
    'A. Chaudhry, M. Rohrbach, M. Elhoseiny, T. Ajanthan, P. K. Dokania, P. H. S. Torr, and M. Ranzato. On tiny episodic memories in continual learning. arXiv preprint arXiv:1902.10486, 2019.',
]
for i, r in enumerate(refs, 1):
    p = doc.add_paragraph(); p.paragraph_format.left_indent = Cm(0.9); p.paragraph_format.first_line_indent = Cm(-0.9)
    p.paragraph_format.space_after = Pt(1)
    run(p, f'[{i}]  {r}', size=9)

doc.save(OUT)
print('saved', OUT)
