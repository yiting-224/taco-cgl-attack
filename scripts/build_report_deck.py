"""Report deck in the style of results/attacks/presentation/Graph_Mining_Checkpoint2v2.pptx (its masters,
layouts, table style, 微軟正黑體, short titles + one-line bullet headline + table/figure, first-person notes).
All numbers come from figure_data.json (scripts/make_presentation_figures.py) and
results/attacks/cgl_baselines/summary.json (scripts/plot_cgl_baselines.py). Units: Δ = attack − clean in
percentage points (pp); relative change = ΔAF / clean AF.
Run from repo root:
  .venv-taco/bin/python scripts/make_presentation_figures.py && .venv-taco/bin/python scripts/plot_cgl_baselines.py \
  && .venv-taco/bin/python scripts/build_report_deck.py
"""
import copy, json
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.oxml.ns import qn

PRES = 'results/attacks/presentation/'
REF = PRES + 'Graph_Mining_Checkpoint2v2.pptx'
OUT = PRES + 'TACO_投毒實驗報告.pptx'
FIG = PRES + 'figures/'
FONT = '微軟正黑體'
GREY = RGBColor(0x7F, 0x7F, 0x7F)
D = json.load(open(PRES + 'figure_data.json'))
G = json.load(open('results/attacks/cgl_baselines/summary.json'))

prs = Presentation(REF)
for sid in list(prs.slides._sldIdLst):            # keep masters/layouts/theme, drop the reference slides
    prs.part.drop_rel(sid.rId); prs.slides._sldIdLst.remove(sid)
L_TITLE, L_OBJ = prs.slide_layouts[0], prs.slide_layouts[1]


# ---------- helpers ----------
def font(run, size=None, bold=None, color=None):
    run.font.name = FONT
    rPr = run._r.get_or_add_rPr()
    for tag in ('a:ea',):
        e = rPr.find(qn(tag))
        if e is None:
            e = rPr.makeelement(qn(tag), {}); rPr.append(e)
        e.set('typeface', FONT)
    if size is not None: run.font.size = Pt(size)
    if bold is not None: run.font.bold = bold
    if color is not None: run.font.color.rgb = color


def slide_number(slide, layout):
    for ph in layout.placeholders:
        if ph.placeholder_format.type == PP_PLACEHOLDER.SLIDE_NUMBER:
            slide.shapes._spTree.append(copy.deepcopy(ph._element))


def notes(slide, text):
    tf = slide.notes_slide.notes_text_frame; tf.text = text
    for p in tf.paragraphs:
        for r in p.runs: font(r)


def new_slide(title, bullets=()):
    """bullets: list of (text, level, bold, size)."""
    s = prs.slides.add_slide(L_OBJ)
    s.shapes.title.text = title
    for r in s.shapes.title.text_frame.paragraphs[0].runs: font(r, bold=True)
    body = s.placeholders[1]
    if bullets:
        # same position as the reference deck's content box; anchor top so tables/figures can sit below
        body.left, body.top, body.width, body.height = Inches(0.92), Inches(1.77), Inches(11.5), Inches(5.0)
        tf = body.text_frame; tf.vertical_anchor = MSO_ANCHOR.TOP
        for i, (t, lvl, bold, size) in enumerate(bullets):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.level = lvl
            p.space_before = Pt(8 if lvl == 0 else 3)
            r = p.add_run(); r.text = t; font(r, size=size, bold=bold)
    else:
        body._element.getparent().remove(body._element)
    slide_number(s, L_OBJ)
    return s


def table(slide, rows, left, top, col_w, row_h=0.55, size=20, hsize=None):
    shp = slide.shapes.add_table(len(rows), len(rows[0]), Inches(left), Inches(top),
                                 Inches(sum(col_w)), Inches(row_h * len(rows)))
    t = shp.table                                   # python-pptx default = 中等樣式 2 - 輔色 1, as in the reference
    for j, w in enumerate(col_w): t.columns[j].width = Inches(w)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            c = t.cell(i, j); c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.margin_left = c.margin_right = Inches(0.08)
            lines = str(val).split('\n')
            for k, line in enumerate(lines):
                p = c.text_frame.paragraphs[0] if k == 0 else c.text_frame.add_paragraph()
                p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
                r = p.add_run(); r.text = line
                small = k > 0
                font(r, size=(hsize or size) if i == 0 else (size - 4 if small else size),
                     bold=True if i == 0 else None, color=GREY if (small and i > 0) else None)
    return t


def caption(slide, text, top, left=0.92, width=11.5, size=16):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(0.45))
    tf = tb.text_frame; tf.word_wrap = True
    r = tf.paragraphs[0].add_run(); r.text = text; font(r, size=size, color=GREY)


def picture(slide, path, left, top, width=None, height=None):
    kw = {}
    if width: kw['width'] = Inches(width)
    if height: kw['height'] = Inches(height)
    return slide.shapes.add_picture(path, Inches(left), Inches(top), **kw)


def pp(x, star=True):
    return f"{x['delta']:+.2f}".replace('-', '−') + ('*' if star and x['sig'] else '')


def rel(x, clean_af):
    return f"{100 * x['delta'] / clean_af:+.0f}%".replace('-', '−')


UNIT = '單位：Δ = 攻擊 − clean，百分點（pp）；* = Holm 校正後顯著'
METRIC_NOTE = ('\n\n（指標）AP 是最終平均表現，約等於 LA 減 AF，AP 掉了不一定是遺忘。AF 是學過之後被忘掉多少。'
               'LA 是剛學完時的分數。要看是 LA 掉（學不好）還是 AF 升（學完被忘）。'
               'Δ 是攻擊組減 clean 組，單位是百分點；相對變化是 ΔAF 除以 clean 的 AF。')

# ---------- 1 title ----------
s = prs.slides.add_slide(L_TITLE)
s.shapes.title.text = 'Individual Meeting 1202'
s.placeholders[1].text = '資工所 蔡宜庭 115062556'
for ph in (s.shapes.title, s.placeholders[1]):
    for p in ph.text_frame.paragraphs:
        for r in p.runs: font(r)
slide_number(s, L_TITLE)
notes(s, '我把已發表的四種圖投毒攻擊移植到持續圖學習方法 TACO 上，測試它們能不能讓 TACO 發生災難性遺忘。'
         '這次報告整理目前做過的五個實驗，最後一個實驗把 TACO 換成一般的持續圖學習方法，用來找出 TACO 抗遺忘的原因。')

# ---------- 2 question + metrics + units ----------
s = new_slide('研究問題與指標', [
    ('已發表的圖投毒攻擊移植到 TACO 的節點分類後，能否造成災難性遺忘？', 0, False, 22),
    ('指標（皆為 F1 × 100）', 0, False, 22),
    ('AP：最終平均表現', 1, False, 18),
    ('AF：學過之後掉了多少 ← 遺忘', 1, True, 18),
    ('LA：剛學完時的表現', 1, False, 18),
    ('AP ≈ LA − AF；只有 AF 顯著上升才算遺忘', 1, False, 18),
    ('單位', 0, False, 22),
    ('Δ = 攻擊 − clean，單位為百分點（pp）', 1, False, 18),
    ('相對變化 = ΔAF ÷ clean AF（例：clean AF 3.52、ΔAF +4.91 pp → 相對 +139%）', 1, False, 18),
])
notes(s, '研究問題是：把原本針對連結預測的圖投毒攻擊，移植到 TACO 的節點分類上，能不能讓它發生災難性遺忘。'
         '我用三個指標：AP 是最後的平均表現，AF 是學過之後被忘掉多少，LA 是剛學完時的分數，AP 大約等於 LA 減 AF。'
         '所以 AP 掉了不一定是遺忘，要看是 LA 掉，也就是學不好，還是 AF 升，也就是學完被忘。'
         '單位方面，AP、AF、LA 都是 F1 乘以 100；表格裡的 Δ 是攻擊組減 clean 組，單位是百分點。'
         '有些地方我會另外標相對變化，就是 ΔAF 除以 clean 的 AF，用來看遺忘量變成幾倍。')

# ---------- 3 attacks ----------
s = new_slide('五個攻擊')
table(s, [['攻擊', '方式', '論文原始預算'],
          ['T-SPEAR', '代理模型挑跨類別、最不可能發生的邊來加', '30% 邊'],
          ['LoReTTA', 'PageRank 刪重要邊＋度數保持補邊', '30% 擾動率'],
          ['TGA', '損失梯度挑最傷的邊來加／刪', '每目標 ≤10 次'],
          ['MemFreezing', '集中在持久樞紐節點注入跨類別邊', '5% 節點'],
          ['隨機', '每任務加 10% 隨機邊（對照）', '—']],
      0.92, 1.93, [2.4, 6.6, 2.5], row_h=0.72, size=20)
notes(s, '四個攻擊原本都是針對連結預測設計的，我把它們移植到 TACO 的節點分類上，再加一個隨機加邊的對照組。'
         '所有攻擊的代理模型都是另外訓練的 GCN，攻擊者不知道防守方用的是哪個持續學習方法。'
         '右邊是各論文原本的預算，實驗 4 和實驗 5 用的就是這些預算。'
         'T-SPEAR 在實驗 1 用的是「兩端高信心、預測類別不同」的邊，後來依原論文改成挑代理模型認為最不可能發生的邊。')

# ---------- 4 experiments overview ----------
s = new_slide('實驗', [
    ('實驗設定', 0, False, 22),
    ('實驗 1：5 個攻擊，毒任務 1–4，預算 10% 邊，10 runs，在乾淨圖上評估（Kindle）', 1, False, 17),
    ('實驗 2：TGA、LoReTTA 預算 10% → 100%（Kindle）', 1, False, 17),
    ('實驗 3：前面任務乾淨訓練，只毒最後一個任務（Kindle + ACM）', 1, False, 17),
    ('實驗 4：同實驗 3，改用各論文原始預算（Kindle + ACM）', 1, False, 17),
    ('實驗 5：同實驗 4 的毒化資料，改打一般 CGL（Fine-tune、ER）（Kindle + ACM）', 1, False, 17),
    ('資料集', 0, False, 22),
    ('Kindle（5 任務、6 類）', 1, False, 17),
    ('ACM（10 任務、4 類），TACO 原論文第二個資料集', 1, False, 17),
])
notes(s, '一開始的實驗 1 是 5 個攻擊、毒任務 1 到 4、預算 10% 的邊，想測一般預算下會不會造成遺忘。結果效果不好，所以做了實驗 2，把預算加大。'
         '加大之後發現只是學不好，不是遺忘，所以調整成實驗 3：前面任務乾淨訓練，只毒最後一個任務。'
         '實驗 4 是把統一的 10% 預算換成各論文原本的預算。'
         '前面四個實驗都顯示 TACO 很抗，所以實驗 5 把 TACO 換成一般的持續圖學習方法，看看抗性是從哪裡來的。'
         '資料集用的是 TACO 原論文的兩個資料集。')

# ---------- 5 exp 1 ----------
M = D['kindle_main_vs_clean']; c = D['kindle_clean']
s = new_slide('實驗 1', [('沒有攻擊讓 TACO 遺忘（Kindle）', 0, False, 24)])
rows = [['', 'AP', 'Δ AP (pp)', 'Δ AF (pp)', 'Δ LA (pp)', '遺忘?']]
for n, lab in (('random', '隨機'), ('T-SPEAR', 'T-SPEAR'), ('LoReTTA', 'LoReTTA'), ('TGA', 'TGA'), ('MemFreeze', 'MemFreezing')):
    m = M[n]; forgot = m['AF(code)']['delta'] > 0 and m['AF(code)']['sig']
    rows.append([lab, f"{D['kindle_main'][n]['AP']:.2f}", pp(m['AP']), pp(m['AF(code)']), pp(m['LA']), '是' if forgot else '不明顯'])
table(s, rows, 0.92, 2.44, [2.2, 1.5, 1.7, 1.7, 1.7, 1.4], row_h=0.57)
caption(s, f"clean：AP {c['AP']:.2f}｜AF {c['AF(code)']:.2f}｜LA {c['LA']:.2f}", 5.95)
caption(s, UNIT, 6.4, size=14)
notes(s, 'Kindle 主實驗。看 Δ AF 這一欄，五個攻擊都沒有顯著上升。'
         f"TGA 是唯一顯著降低 AP 的，掉 {abs(M['TGA']['AP']['delta']):.2f} 個百分點，但它的 LA 掉了 {abs(M['TGA']['LA']['delta']):.2f} 個百分點，"
         '幾乎全部的降幅都是學得差，AF 沒有升。所以 AP 下降不等於遺忘。' + METRIC_NOTE)

# ---------- 6 exp 2 ----------
B = D['budget_sweep']
def sweep(a):
    a10, a100 = B[a]['10']['AF(code)'], B[a]['100']['AF(code)']
    d = a100 - a10
    return f"{a}：AF {a10:.2f} → {a100:.2f}（{d:+.2f} pp，相對 {100*d/a10:+.0f}%）".replace('-', '−')
s = new_slide('實驗 2', [('Budget 加到 100%，AF 反而下降（Kindle）', 0, False, 24),
                        (sweep('TGA'), 1, False, 18), (sweep('LoReTTA'), 1, False, 18)])
picture(s, FIG + 'budget_sweep.png', 0.92, 3.5, height=3.4)
notes(s, '我一開始在想是不是預算太小。所以我把 TGA 和 LoReTTA 的預算從 10% 加到 100%，也就是幾乎把整個任務的邊都攻擊。'
         'AP 一路下降，但 AF 反而下降：'
         f"{sweep('TGA')}；{sweep('LoReTTA')}。相對變化是和 10% 預算時的 AF 比。"
         '我後來才想到：模型一開始就被干擾得學不好，能忘的東西就更少。沒有任何預算逼出遺忘。' + METRIC_NOTE)

# ---------- 7 exp 3 ----------
K = D['kindle_forget']; A = D['acm_forget']; kc = D['kindle_clean']['AF(code)']
s = new_slide('實驗 3', [('遺忘隔離：只毒最後一個任務（Kindle + ACM）', 0, False, 24),
                        (f"Kindle：只有 TGA 顯著，Δ AF {pp(K['TGA']['AF(code)'])} pp（相對 {rel(K['TGA']['AF(code)'], kc)}），遠非災難性", 1, False, 18)])
picture(s, FIG + 'forgetting_both.png', 0.92, 3.0, height=3.5)
caption(s, '圖：Δ AF = 攻擊後 − clean，單位 pp（越高越遺忘）；誤差棒 95% CI；綠色 = 顯著', 6.55, size=14)
acm = [A[n]['AF(code)']['delta'] for n in A]
notes(s, '毒全部任務的時候，遺忘訊號可能被學不好蓋掉，所以我改成遺忘隔離：前面任務乾淨訓練、只毒最後一個任務，這樣舊任務掉分就只可能是遺忘。'
         f"Kindle 上只有梯度攻擊 TGA 逼出顯著的遺忘，Δ AF {pp(K['TGA']['AF(code)'])} 個百分點，"
         f"LA 只降 {abs(K['TGA']['LA']['delta']):.2f}，幾乎沒變，所以是真的遺忘；但相對只多了 {rel(K['TGA']['AF(code)'], kc)}。"
         f"ACM 上四個攻擊都不顯著（Δ AF {min(acm):+.2f} 到 {max(acm):+.2f} pp）。".replace('-', '−') +
         '不過 ACM 的信賴區間大約是 Kindle 的五倍寬，只能說沒有偵測到大幅遺忘。' + METRIC_NOTE)

# ---------- 8 exp 4 ----------
KP = D['kindle_forget_paper']; AP_ = D['acm_forget_paper']; ac = D['acm_clean']['AF(code)']
s = new_slide('實驗 4', [('換成各論文原始 Budget，結論不變', 0, False, 24),
                        ('兩個資料集、四個攻擊都沒有讓 AF 顯著上升', 0, True, 24)])
rows = [['攻擊', '原始預算', 'Kindle Δ AF (pp)', 'ACM Δ AF (pp)']]
for n, b in (('T-SPEAR', '30% 邊'), ('LoReTTA', '30% 擾動'), ('TGA', '每目標≤10'), ('MemFreeze', '5% 節點')):
    rows.append([n, b, f"{pp(KP[n]['AF(code)'])}\n相對 {rel(KP[n]['AF(code)'], kc)}", f"{pp(AP_[n]['AF(code)'])}\n相對 {rel(AP_[n]['AF(code)'], ac)}"])
table(s, rows, 0.92, 3.2, [2.2, 2.0, 2.6, 2.6], row_h=0.6)
caption(s, f"clean AF：Kindle {kc:.2f}、ACM {ac:.2f}｜ACM 的兩個 * 方向是遺忘減少｜* = Holm 校正後顯著", 6.55, size=14)
notes(s, '先前所有實驗統一用 10% 預算，這是我們最大的方法學限制。這一組把遺忘隔離實驗改成每個攻擊用它自己論文的原始預算：'
         'T-SPEAR 三成邊、LoReTTA 三成擾動率、TGA 每個目標最多十次、MemFreezing 五趴節點，這些都比 10% 大很多。'
         '結果兩個資料集、四個攻擊，沒有任何一個讓 AF 顯著上升。'
         f"Kindle 上 TGA 的遺忘點估計最大，{pp(KP['TGA']['AF(code)'])} 個百分點、相對 {rel(KP['TGA']['AF(code)'], kc)}，但不顯著。"
         'ACM 上 TGA 和 MemFreezing 的兩個顯著值是負的，代表遺忘減少，不是攻擊成功。'
         '所以換成更大的原始預算，結論完全不變。' + METRIC_NOTE)

# ---------- 9 exp 5, Kindle ----------
gk = G['kindle']
s = new_slide('實驗 5', [('換成一般 CGL，Kindle 上就會遺忘', 0, False, 24)])
rows = [['Δ AF (pp)', 'TACO', 'ER', 'Fine-tune'],
        ['clean AF', *(f"{gk[m]['clean']['AF(code)']:.2f}" for m in ('TACO', 'ER', 'Fine-tune'))]]
for n in ('T-SPEAR', 'LoReTTA', 'TGA', 'MemFreeze'):
    rows.append([n, *(f"{pp(gk[m][n]['AF(code)'])}\n相對 {rel(gk[m][n]['AF(code)'], gk[m]['clean']['AF(code)'])}"
                      for m in ('TACO', 'ER', 'Fine-tune'))])
table(s, rows, 0.92, 2.44, [2.4, 2.6, 2.6, 2.6], row_h=0.6, size=18)
caption(s, '同一份毒化資料（實驗 4），防守方換成沒有粗化合併的 Fine-tune、ER', 6.2, size=14)
caption(s, '* = Holm 校正後顯著；相對 = ΔAF ÷ 該方法的 clean AF', 6.55, size=14)
ft = gk['Fine-tune']['TGA']
notes(s, '前面四個實驗都顯示 TACO 很抗，我想知道這個抗性是從哪裡來的。'
         '所以我把防守方換成兩個一般的持續學習方法：Fine-tune 完全沒有防遺忘機制，ER 有和 TACO 一樣大小的重放 buffer，但兩者都沒有 TACO 的粗化合併。'
         '毒化資料和實驗 4 完全相同，超參數、seed、評估方式也都和 TACO 一樣，每個方法都和自己的 clean 比。'
         '結果在 Kindle 上差異很明顯：四個攻擊在 ER 和 Fine-tune 上都讓遺忘顯著上升，同樣的資料打 TACO 都不顯著。'
         f"梯度攻擊 TGA 讓 Fine-tune 的 AF 多了 {ft['AF(code)']['delta']:.2f} 個百分點，相對 {rel(ft['AF(code)'], gk['Fine-tune']['clean']['AF(code)'])}，遺忘量變成兩倍多；"
         f"這次 AP 掉的 {abs(ft['AP']['delta']):.2f} 個百分點主要來自遺忘，LA 只掉 {abs(ft['LA']['delta']):.2f}，和 TACO 上只是學得差的情況相反。"
         'ER 和 Fine-tune 差不多，表示重放 buffer 幫助不大，TACO 的抗性主要來自粗化合併。'
         '另外，實作上 ER 的 buffer 節點大部分不在當期的快照裡，所以我讓它們在原本的快照上計算，保留完整的兩跳鄰居。'
         'TGA 的第 0 個 run 特別大，因為攻擊資料剛好用了和 run 0 一樣的資料切分；把 run 0 拿掉，結果還是很顯著。' + METRIC_NOTE)

# ---------- 10 exp 5, figure + ACM ----------
ga = G['ACM']
s = new_slide('實驗 5', [('ACM：一般 CGL 本身就忘很多，攻擊都不顯著', 0, False, 24),
                        (f"clean AF：TACO {ga['TACO']['clean']['AF(code)']:.2f}、ER {ga['ER']['clean']['AF(code)']:.2f}、"
                         f"Fine-tune {ga['Fine-tune']['clean']['AF(code)']:.2f} → 無法區分 TACO 和一般 CGL", 1, False, 18)])
picture(s, 'results/attacks/cgl_baselines/figures/taco_vs_cgl_forgetting.png', 0.92, 3.0, width=11.4)
caption(s, '圖：左 Kindle、右 ACM；Δ AF 單位 pp，誤差棒 95% CI，* = 顯著', 6.68, size=14)
notes(s, '左邊是 Kindle，右邊是 ACM。ACM 的情況不一樣：一般方法本身就忘很多，'
         f"clean 的 AF 是 ER {ga['ER']['clean']['AF(code)']:.1f}、Fine-tune {ga['Fine-tune']['clean']['AF(code)']:.1f}，"
         f"TACO 只有 {ga['TACO']['clean']['AF(code)']:.1f}，而且每個 run 差很多，從 10 到 43 都有。"
         '四個攻擊在 ER 和 Fine-tune 上都不顯著，效果集中在少數幾個 run，所以 ACM 沒辦法區分 TACO 和一般方法。'
         '要說明的是，這份毒化資料是用獨立的代理模型產生的，攻擊者不知道目標方法；如果做白箱攻擊，效果只可能更強，這部分還沒做。')

# ---------- 11 conclusion ----------
s = new_slide('結論', [
    ('邊層面投毒沒有讓 TACO 發生災難性遺忘', 0, True, 21),
    ('兩個資料集、10% 與各論文原始預算都一樣；唯一顯著的是 Kindle TGA +0.17 pp（相對 +5%）', 1, False, 16),
    ('AP 下降 ≠ 遺忘', 0, False, 21),
    ('TGA 讓 AP 掉，主要是 LA 掉（學不好），不是 AF 升', 1, False, 16),
    ('加大預算只會學得更差，不會更會忘', 0, False, 21),
    ('換成一般 CGL，Kindle 上就會遺忘', 0, False, 21),
    (f"TGA 在 Fine-tune 上 +{ft['AF(code)']['delta']:.2f} pp（相對 {rel(ft['AF(code)'], gk['Fine-tune']['clean']['AF(code)'])}）；ER ≈ Fine-tune → 抗性主要來自粗化合併", 1, False, 16),
    ('粗化內部是哪個機制在起作用，尚未驗證；ACM 無法區分', 1, False, 16),
])
notes(s, '總結一下。第一，邊層面投毒沒有讓 TACO 發生災難性遺忘，兩個資料集、不同預算都一樣，唯一顯著的訊號很小。'
         '第二，AP 下降不等於遺忘，要拆成 LA 和 AF 來看。第三，加大預算只會讓模型學得更差，不會更會忘。'
         '第四，把 TACO 換成一般的持續學習方法，同樣的攻擊在 Kindle 上就會造成顯著遺忘，而有沒有重放 buffer 差不多，'
         '所以 TACO 的抗性主要來自粗化合併。至於粗化裡面是哪個機制在保護舊任務，目前還沒有驗證。')

# ---------- 12 limitations / next ----------
s = new_slide('限制與下一步', [
    ('限制', 0, False, 21),
    ('只測邊層面投毒；只做節點分類', 1, False, 16),
    ('CGL 方法只測 TACO、Fine-tune、ER；GNN 只用 GCN', 1, False, 16),
    ('攻擊者不知道目標 CGL 方法（轉移設定），白箱版未做', 1, False, 16),
    ('ACM 每組 10 runs，檢定力低', 1, False, 16),
    ('下一步（待討論）', 0, False, 21),
    ('消融實驗：粗化內部哪個機制提供抗性', 1, False, 16),
    ('白箱版：以目標 CGL 方法當代理重做攻擊', 1, False, 16),
    ('針對粗化階段的攻擊／特徵、標籤層面投毒；連結預測版本', 1, False, 16),
])
notes(s, '目前的限制：只測了邊層面的投毒、只做節點分類；持續學習方法只測了三種，GNN 只用 GCN；'
         '攻擊者不知道目標方法，白箱版還沒做；ACM 每組只有 10 runs，檢定力比較低。'
         '下一步想和老師討論優先順序：可以做粗化內部的消融，確認是哪個機制在保護舊任務；'
         '也可以做白箱版本，或是直接針對粗化階段設計攻擊。')

prs.save(OUT)
out = ['# TACO 投毒實驗報告 — 講稿\n']
for i, sl in enumerate(prs.slides, 1):
    out.append(f'\n## 投影片 {i}：{sl.shapes.title.text}\n\n{sl.notes_slide.notes_text_frame.text.strip()}\n')
open(PRES + 'TACO_投毒實驗報告_講稿.md', 'w').write('\n'.join(out))
print('slides:', len(prs.slides), '->', OUT)
