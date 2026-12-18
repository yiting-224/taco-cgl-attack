"""Final project deck (10-minute video), same style as the Individual Meeting 1202 deck; in the style of
results/attacks/presentation/Graph_Mining_Checkpoint2v2.pptx (its masters, layouts, table style, 微軟正黑體,
short titles + one-line headline + table/figure, casual first-person notes).
Numbers come from results/attacks/cgl_baselines/summary.json (scripts/plot_cgl_baselines.py);
general CGL = Fine-tune, ER, SSM, EWC, TWP (CGLB default lambda 10000 and lambda 100).
Units: Δ = attack − no attack in percentage points (pp); relative change = ΔAF / no-attack AF.
Run from repo root:
  .venv-taco/bin/python scripts/build_final_deck.py
"""
import copy, json
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.oxml.ns import qn

PRES = 'results/attacks/presentation/'
REF = PRES + 'Graph_Mining_Checkpoint2v2.pptx'
OUT = PRES + 'Graph Mining Final Project.pptx'
FIG = PRES + 'figures/'
FONT = '微軟正黑體'
GREY = RGBColor(0x7F, 0x7F, 0x7F)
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


def table(slide, rows, left, top, col_w, row_h=0.55, size=20, hsize=None, head_h=None):
    shp = slide.shapes.add_table(len(rows), len(rows[0]), Inches(left), Inches(top),
                                 Inches(sum(col_w)), Inches(row_h * len(rows)))
    t = shp.table                                   # python-pptx default = 中等樣式 2 - 輔色 1, as in the reference
    for j, w in enumerate(col_w): t.columns[j].width = Inches(w)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(head_h if (i == 0 and head_h) else row_h)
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
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(0.33 * (text.count('\n') + 1)))
    tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.TOP; tf.auto_size = MSO_AUTO_SIZE.NONE
    for k, line in enumerate(text.split('\n')):
        p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
        r = p.add_run(); r.text = line; font(r, size=size, color=GREY)


def picture(slide, path, left, top, width=None, height=None):
    kw = {}
    if width: kw['width'] = Inches(width)
    if height: kw['height'] = Inches(height)
    return slide.shapes.add_picture(path, Inches(left), Inches(top), **kw)


def pp(x, star=True):
    return f"{x['delta']:+.2f}".replace('-', '−') + ('*' if star and x['sig'] else '')


def rel(x, clean_af):
    r = 100 * x['delta'] / clean_af
    return (f"{r:+.1f}%" if abs(r) < 1 else f"{r:+.0f}%").replace('-', '−')



ORDER = ('TACO', 'ER', 'Fine-tune', 'SSM', 'EWC', 'TWP (λ=10000)', 'TWP (λ=100)')
SHOW = {'TWP (λ=10000)': 'TWP（λ=10⁴）', 'TWP (λ=100)': 'TWP（λ=100）'}
ATKS = ('T-SPEAR', 'LoReTTA', 'TGA', 'MemFreeze')
gk, ga = G['kindle'], G['ACM']


def result_table(s, R):
    rows = [['方法', '沒攻擊 AF\n(F1×100)', '沒攻擊 LA\n(F1×100)',
             *(f'{a}\nΔ AF pp（相對）' for a in ('T-SPEAR', 'LoReTTA', 'TGA', 'MemFreezing'))]]
    for m in ORDER:
        c = R[m]['clean']
        rows.append([SHOW.get(m, m), f"{c['AF(code)']:.2f}", f"{c['LA']:.2f}",
                     *(f"{pp(R[m][n]['AF(code)'])} ({rel(R[m][n]['AF(code)'], c['AF(code)'])})" for n in ATKS)])
    caption(s, '沒攻擊 AF / LA：沒被攻擊時的遺忘量 / 每個任務剛學完的分數（F1 × 100）\n'
               '攻擊欄：被攻擊後 AF 增加幾個百分點（pp，正 = 忘更多）；括號 = 相對變化 = Δ AF ÷ 沒攻擊 AF；* = 顯著',
            2.5, size=13)
    table(s, rows, 0.92, 3.15, [2.15, 1.25, 1.25, 1.75, 1.75, 1.75, 1.75], row_h=0.36, size=14, hsize=13, head_h=0.6)


# ---------- 1 title ----------
s = prs.slides.add_slide(L_TITLE)
s.shapes.title.text = 'Graph Mining Final Project'
s.placeholders[1].text = '資工所 蔡宜庭 115062556'
for ph in (s.shapes.title, s.placeholders[1]):
    for p in ph.text_frame.paragraphs:
        for r in p.runs: font(r)
slide_number(s, L_TITLE)
notes(s, '大家好，我是蔡宜庭。這是我的 Research Paper：研究圖投毒攻擊，能不能讓持續圖學習的模型發生災難性遺忘。')

# ---------- 2 research question ----------
s = new_slide('研究問題與動機', [
    ('Base paper：TACO（NeurIPS 2024）', 0, False, 22),
    ('持續圖學習（CGL）的防遺忘方法：學新任務時，不要忘掉舊任務', 1, False, 18),
    ('缺口', 0, False, 22),
    ('TACO 只在乾淨資料上測過，沒有人測過訓練資料被投毒會怎樣', 1, False, 18),
    ('圖投毒攻擊（T-SPEAR、LoReTTA 等）針對時間圖的連結預測，量的是預測變差，不是跨任務遺忘', 1, False, 18),
    ('研究問題', 0, False, 22),
    ('把這些攻擊搬到 CGL，能造成災難性遺忘嗎？', 1, True, 18),
    ('如果不能：是攻擊本身沒用，還是 TACO 擋得好？', 1, True, 18),
])
notes(s, '我的 Base paper 是 TACO，NeurIPS 2024，是一個持續圖學習的方法，目標是模型一個任務接一個任務學的時候，不要忘掉舊任務。'
         '但是 TACO 只在乾淨的資料上測過，沒有人測過，如果訓練資料被投毒，它會不會忘得更嚴重。'
         '另一方面，現有的圖投毒攻擊，像 T-SPEAR、LoReTTA，都是針對時間圖的連結預測，量的是預測變差，並不是跨任務的遺忘。'
         '所以我的研究問題是：把這些攻擊搬到持續圖學習上，能不能造成災難性遺忘？如果不能，我還想知道，是攻擊本身沒用，還是 TACO 擋得好。')

# ---------- 3 TACO ----------
s = new_slide('Base paper：TACO 在做什麼', [
    ('問題：圖依時間切成任務，學新任務會忘舊任務', 0, False, 22),
    ('只存舊節點的重放，會丟掉舊任務的圖結構', 1, False, 18),
    ('方法：Combine → Reduce → Generate', 0, False, 22),
    ('Combine：把上一輪存的粗化圖和新任務的圖接在一起訓練', 1, False, 18),
    ('Reduce：把相連、嵌入相近的節點合併（RePro）', 1, False, 18),
    ('Generate：合併成加權的 super-node，存起來給下一個任務重放', 1, False, 18),
    ('假設與限制：沒有攻擊者；依賴標籤和 GNN 嵌入來決定怎麼合併', 0, False, 22),
    ('我重現的結果（Kindle，GCN，10 runs）：F1-AP 81.65、F1-AF 3.14', 0, False, 22),
])
notes(s, '先簡單說 TACO。它處理的問題是，圖依時間切成一個個任務，模型學新任務會忘掉舊任務。'
         '只存舊節點的重放，會把舊任務的圖結構丟掉，所以 TACO 存的是粗化過的圖。'
         '它每個任務做三步：Combine，把上一輪存的粗化圖跟新任務的圖接起來一起訓練；Reduce，把相連、而且嵌入相近的節點合併；Generate，合成加權的 super-node，存給下一個任務重放。'
         '它的假設是沒有攻擊者，而且合併要依賴標籤跟 GNN 的嵌入，這正是可能被攻擊的地方。'
         '我先在 Kindle 上用官方程式碼重現了，F1-AP 81.65、F1-AF 3.14，當作乾淨的基準。')

# ---------- 4 four attacks ----------
s = new_slide('要搬過來的四個攻擊')
table(s, [['攻擊', '原本的設定', '攻擊者知道什麼', '怎麼打'],
          ['T-SPEAR\n(AAAI 2024)', '連續時間圖\n連結預測', '灰箱：用代理模型', '加假邊，要符合四個不可察覺的限制'],
          ['LoReTTA\n(AAAI 2026)', '連續時間圖\n連結預測', '黑箱：不用模型', '刪重要的邊，再補假邊並保持度數'],
          ['TGA / TDAP\n(KDD 2023)', '離散時間圖\n連結預測、節點分類', '白箱：用梯度', '依梯度選邊翻轉，擾動量跟著圖的變化量'],
          ['MemFreezing\n(ICML 2025)', '時間圖神經網路\n邊預測、節點分類', '白箱：知道模型參數', '注入假邊，讓節點的記憶「凍結」並持續']],
      0.92, 1.85, [2.3, 2.7, 2.6, 3.9], row_h=0.85, size=16, hsize=17, head_h=0.55)
caption(s, '四個都只量預測變差（MRR、AUC、Accuracy），沒有量跨任務的遺忘', 6.2, size=14)
notes(s, '這是我要搬過來的四個攻擊。T-SPEAR 是灰箱，用代理模型挑假邊；LoReTTA 是黑箱，不用任何模型，先刪掉重要的邊，再補假邊，而且保持每個節點的度數；'
         'TGA，也就是 TDAP 那篇，是白箱，用梯度挑要翻轉的邊；MemFreezing 也是白箱，注入假邊讓節點的記憶凍結，而且攻擊會持續。'
         '它們原本多半是連結預測，而且只量預測變差，沒有量跨任務的遺忘，所以不能直接拿來用。')

# ---------- 5 extension: port ----------
s = new_slide('我的延伸：把攻擊搬到 CGL 節點分類')
table(s, [['攻擊', '搬到 TACO 的快照圖節點分類時，改了什麼'],
          ['T-SPEAR', '用代理 GCN 的信心，挑「最不可能相連」的跨類別節點對來加邊'],
          ['LoReTTA', '依 PageRank 刪重要的邊，再用保持度數的方式改接'],
          ['TGA', '用代理 GCN 的損失梯度，挑最傷的邊來加或刪；預算改成跟其他攻擊一致'],
          ['MemFreezing', '沒有逐節點記憶，改成集中到跨任務持續存在的 hub 節點，注入跨類別邊']],
      0.92, 1.85, [2.3, 9.2], row_h=0.75, size=18, hsize=18, head_h=0.55)
caption(s, '每個任務是一張快照圖；毒化資料由獨立的代理 GCN 產生（攻擊者不知道 TACO 的內部）\n'
           '四個攻擊輸出同一種格式（加了哪些邊、刪了哪些邊），所有防守方都吃同一份', 5.9, size=14)
notes(s, '這是我的第一個延伸：把四個攻擊重新設計成適合持續圖學習的節點分類。'
         'T-SPEAR 改成用代理 GCN 的信心，挑最不可能相連的跨類別節點對加邊；LoReTTA 照 PageRank 刪邊，再用保持度數的方式改接；'
         'TGA 用代理 GCN 的損失梯度挑最傷的邊，可以加也可以刪；MemFreezing 因為 TACO 沒有逐節點的記憶，我改成集中打跨任務都會出現的 hub 節點。'
         '所有的毒化資料都是用獨立的代理 GCN 產生，所以攻擊者不知道 TACO 的內部。四個攻擊輸出同一種格式，後面所有的方法都吃同一份。')

# ---------- 6 extension: protocol ----------
s = new_slide('我的延伸：怎麼量「遺忘」', [
    ('問題：AP 掉了，不一定是遺忘', 0, False, 22),
    ('AF = 學過之後被忘掉多少；LA = 剛學完的分數；AP 約等於 LA − AF', 1, False, 18),
    ('遺忘隔離：前面任務乾淨訓練，只毒最後一個任務', 0, False, 22),
    ('舊任務先學好，最後掉的分只會是遺忘；在乾淨的圖上評估', 1, False, 18),
    ('對照：同一份毒化資料，換不同的防守方', 0, False, 22),
    ('TACO vs. 五個一般 CGL：Fine-tune、ER、SSM、EWC、TWP', 1, False, 18),
    ('Δ AF = 有攻擊 − 沒攻擊（單位 pp，F1 × 100）；10 runs 成對檢定', 0, False, 22),
])
notes(s, '第二個延伸是怎麼量遺忘。我一開始發現，攻擊如果一開始就讓模型學不好，AP 會掉，但那不是遺忘。'
         'AF 是學過之後被忘掉多少，LA 是剛學完的分數，AP 大約等於 LA 減 AF。所以我做了遺忘隔離：前面的任務都乾淨訓練，只毒最後一個任務，並且在乾淨的圖上評估，這樣舊任務掉的分，就只會是遺忘。'
         '還有一個對照：用同一份毒化資料，去打 TACO，也去打五個一般的持續圖學習方法，Fine-tune、ER、SSM、EWC、TWP。這樣才分得出是攻擊沒用，還是 TACO 擋得好。'
         '每個方法都跟自己沒被攻擊的時候比，單位是百分點，跑十次做成對檢定。')

# ---------- 7 setup / budgets ----------
s = new_slide('實驗設定與預算')
table(s, [['攻擊', '論文原始預算', 'Kindle 改動邊數', 'ACM 改動邊數'],
          ['T-SPEAR', '30% 的邊', '加 15,036（30%）', '加 13,645（30%）'],
          ['LoReTTA', '30% 擾動率', '刪 15,036、加 15,033（60%）', '刪 13,645、加 13,643（60%）'],
          ['TGA', '每個目標舊節點最多改 10 次', '加 66,180、刪 16,590（165%）', '加 92,774、刪 11,751（230%）'],
          ['MemFreezing', '5% 節點 × 每個 10 條邊', '加 9,210（18%）', '加 13,750（30%）']],
      0.6, 1.85, [1.9, 3.3, 3.55, 3.55], row_h=0.7, size=16, hsize=16, head_h=0.55)
caption(s, '資料集：Kindle（5 個任務、6 類）、ACM（10 個任務、4 類）；模型 GCN；每組 10 runs\n'
           '邊數為無向邊；百分比 = 相對被毒任務原本的邊數（Kindle 50,123、ACM 45,486）\n'
           '預算是各論文原始的設定，所以四個攻擊的實際強度不能直接比較', 5.5, left=0.6, width=12.1, size=14)
notes(s, '實驗設定。資料集用 TACO 原論文的 Kindle 和 ACM，Kindle 五個任務，ACM 十個任務，模型是 GCN，每組跑十次。'
         '預算用各個論文原始的設定：T-SPEAR 加三成的邊；LoReTTA 三成擾動率，先刪再補，所以總共改了六成；'
         'TGA 是每個目標最多改十次，換算成邊數比較多，Kindle 大概是原本邊數的 1.65 倍，ACM 是 2.3 倍；MemFreezing 是五趴的節點各加十條邊。'
         '要注意的是，這些預算是各自論文的設定，所以四個攻擊的實際強度，沒辦法直接互相比較。')

# ---------- 8 results on TACO ----------
tk, ta = gk['TACO'], ga['TACO']
s = new_slide('結果 1：沒有攻擊讓 TACO 遺忘', [('Kindle 和 ACM、四個攻擊，Δ AF 都沒有顯著上升', 0, True, 24)])
table(s, [['攻擊', 'Kindle Δ AF (pp)', 'ACM Δ AF (pp)'],
          *[[n_show, pp(tk[n]['AF(code)']), pp(ta[n]['AF(code)'])]
            for n, n_show in (('T-SPEAR', 'T-SPEAR'), ('LoReTTA', 'LoReTTA'), ('TGA', 'TGA'), ('MemFreeze', 'MemFreezing'))]],
      0.92, 2.45, [3.5, 3.5, 3.5], row_h=0.55, size=18)
caption(s, f"沒攻擊時 AF：Kindle {tk['clean']['AF(code)']:.2f}、ACM {ta['clean']['AF(code)']:.2f}（F1 × 100）｜Δ AF = 有攻擊 − 沒攻擊，單位 pp，正 = 忘更多｜* = 顯著\n"
           'ACM 兩個 * 都是負的（遺忘變少），不是攻擊成功', 5.35, size=14)
caption(s, '更早的實驗（Kindle）：預算 10% 毒全部任務、預算加到 100%，AF 都沒有上升\n'
           '預算越大，AP 和 LA 越低、AF 反而更低：模型一開始就學不好，沒有東西可以忘', 5.95, size=14)
notes(s, '先看結果。這張是各論文原始預算、只毒最後一個任務的結果，數字是 Δ AF，單位是百分點，正的代表忘更多。'
         f"Kindle 上四個攻擊的 Δ AF 都在零點三以內，沒有一個顯著；ACM 上有兩個星號，但是都是負的，代表遺忘變少，並不是攻擊成功。"
         '更早的實驗也是一樣：預算 10% 毒全部任務，沒有遺忘；把預算加到 100%，AP 和 LA 一路掉，AF 反而更低，因為模型一開始就學不好，沒有東西可以忘。'
         '所以，在 TACO 上，這四個攻擊都沒有造成災難性遺忘。')

# ---------- 9 results Kindle ----------
sig_k = [m for m in ORDER[1:] if all(gk[m][n]['AF(code)']['sig'] and gk[m][n]['AF(code)']['delta'] > 0 for n in ATKS)]
ft = gk['Fine-tune']['TGA']; tw = gk['TWP (λ=10000)']
s = new_slide('結果 2：一般 CGL 的結果（Kindle）', [('一般 CGL 幾乎都被打到忘，TACO 不會', 0, True, 24)])
result_table(s, gk)
caption(s, f"TWP（λ=10⁴）沒被打忘，但 LA 只有 {tw['clean']['LA']:.1f}（其他約 85）→ 綁太緊，新任務學不起來\n"
           'TACO 列 = 同一份毒化資料打 TACO 的結果', 6.33, size=13)
notes(s, '這是同一份毒化資料打一般方法的結果，Kindle。每一列是一個方法，前兩欄是沒被攻擊的 AF 和 LA，後面是被攻擊後 AF 多了幾個百分點，括號是相對變化。'
         f"ER、Fine-tune、SSM、EWC，還有 λ 等於 100 的 TWP，這 {len(sig_k)} 個方法，四個攻擊全部顯著。T-SPEAR、LoReTTA、MemFreezing 大概多忘零點三到零點七個百分點；"
         f"TGA 最明顯，Fine-tune 多了 {ft['AF(code)']['delta']:.2f} 個百分點，忘的量變成兩倍多，而且 LA 只掉一個百分點左右，所以是真的忘掉，不是學不好。"
         '第一列 TACO 四個攻擊都不顯著。'
         f"唯一的例外是 TWP 的預設強度，它也沒被打忘，但是它的 LA 只有 {tw['clean']['LA']:.1f}，其他方法都在 85 左右，是參數綁太緊，新任務根本學不起來，自然也沒有東西可以忘。"
         '所以在 Kindle 上，同一份毒化資料，打一般方法會造成遺忘，打 TACO 不會。')

# ---------- 10 figure ----------
ew = ga['EWC']['LoReTTA']['AF(code)']
s = new_slide('結果 3：一張圖看結果（含 ACM）')
picture(s, 'results/attacks/cgl_baselines/figures/all_cgl_forgetting.png', 0.92, 1.95, width=11.5)
caption(s, '左 Kindle、右 ACM｜縱軸 = 被攻擊後 AF 增加幾個百分點（pp，正 = 忘更多）｜誤差棒 95% CI｜* = 顯著\n'
           f"ACM：一般 CGL 沒攻擊 AF 就有 15–22（TACO 9.4），只有 EWC＋LoReTTA 顯著（{pp(ew)} pp），分不出差別", 6.1, size=14)
notes(s, '這張圖把所有方法放在一起。左邊是 Kindle，TACO 和 TWP 預設版都貼在零附近，其他方法都明顯在零以上，TGA 特別高。'
         '右邊是 ACM，情況不一樣：一般方法沒被攻擊就已經忘得很多，AF 大概十五到二十二，TACO 只有九點四，而且每個 run 差很多，誤差棒都很長、大多跨過零。'
         f"只有 EWC 被 LoReTTA 打是顯著的，多了 {ew['delta']:.2f}，相對只有 {rel(ew, ga['EWC']['clean']['AF(code)'])}。所以 ACM 上我沒辦法分出 TACO 和一般方法，可能要跑更多 runs。")

# ---------- 11 conclusion ----------
s = new_slide('結論與限制', [
    ('四個攻擊都沒有讓 TACO 發生災難性遺忘（Kindle、ACM）', 0, True, 22),
    ('不是攻擊沒用：Kindle 上同一份資料打一般 CGL 會顯著遺忘', 0, True, 22),
    ('重放、子圖重放、正則化都擋不住；保護主要來自粗化合併，是哪個機制尚未驗證', 1, False, 18),
    ('貢獻：四個攻擊移植到 CGL ＋ 遺忘隔離評估 ＋ 同資料對照', 0, False, 20),
    ('限制', 0, False, 20),
    ('代理模型攻擊，不是白箱；預算依各論文，強度不能直接比較', 1, False, 18),
    ('只有節點分類、GCN；ACM 分不出差別；沒有做粗化的消融', 1, False, 18),
    ('下一步：連結預測、白箱版、直接針對粗化階段的攻擊', 0, False, 20),
])
notes(s, '最後做個結論。第一，四個攻擊在 Kindle 和 ACM 上，都沒有讓 TACO 發生災難性遺忘。'
         '第二，這不是因為攻擊沒用：Kindle 上，同一份毒化資料打一般的方法，包括重放的 ER、子圖重放的 SSM，還有正則化的 EWC 和 TWP，都會造成顯著遺忘，只有 TACO 不會。所以 TACO 的保護主要來自粗化合併，不過粗化裡面到底是哪個機制，我還沒有驗證。'
         '我的貢獻有三個：把四個攻擊移植到持續圖學習、遺忘隔離的評估方式，還有用同一份資料做的對照。'
         '限制也要講清楚：毒化資料是用代理模型做的，不是白箱攻擊；四個攻擊的預算是各論文的設定，強度不能直接比；只做了節點分類跟 GCN；ACM 上分不出差別；而且我沒有把粗化拆開做消融。'
         '下一步是做連結預測、白箱版本，還有直接針對粗化階段的攻擊。謝謝大家。')


# speaker notes = read-aloud script (results/attacks/presentation/Graph Mining Final Project_講稿_可直接唸.md)
import re
_md = open(PRES + 'Graph Mining Final Project_講稿_可直接唸.md', encoding='utf-8').read()
_parts = re.findall(r'^## 投影片 (\d+)：[^\n]*\n\n(.*?)(?=\n## |\n---|\Z)', _md, re.S | re.M)
assert len(_parts) == len(prs.slides), (len(_parts), len(prs.slides))
for _n, _txt in _parts:
    notes(prs.slides[int(_n) - 1], _txt.strip())

prs.save(OUT)
out = ['# Graph Mining Final Project — 講稿\n']
total = 0
for i, sl in enumerate(prs.slides, 1):
    txt = sl.notes_slide.notes_text_frame.text.strip(); total += len(txt)
    out.append(f'\n## 投影片 {i}：{sl.shapes.title.text}\n\n{txt}\n')
open(PRES + 'Graph Mining Final Project_講稿.md', 'w').write('\n'.join(out))
print('slides:', len(prs.slides), 'script chars:', total, '->', OUT)
