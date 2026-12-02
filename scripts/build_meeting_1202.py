"""Individual Meeting 1202 deck: the general-CGL comparison only (plus attack budgets), in the style of
results/attacks/presentation/Graph_Mining_Checkpoint2v2.pptx (its masters, layouts, table style, 微軟正黑體,
short titles + one-line headline + table/figure, casual first-person notes).
Numbers come from results/attacks/cgl_baselines/summary.json (scripts/plot_cgl_baselines.py);
general CGL = Fine-tune, ER, SSM, EWC, TWP (CGLB default lambda 10000 and lambda 100).
Units: Δ = attack − no attack in percentage points (pp); relative change = ΔAF / no-attack AF.
Run from repo root:
  .venv-taco/bin/python scripts/plot_cgl_baselines.py && .venv-taco/bin/python scripts/build_meeting_1202.py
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
OUT = PRES + 'Individual Meeting 1202.pptx'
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



# ---------- 1 title ----------
s = prs.slides.add_slide(L_TITLE)
s.shapes.title.text = 'Individual Meeting 1202'
s.placeholders[1].text = '資工所 蔡宜庭 115062556'
for ph in (s.shapes.title, s.placeholders[1]):
    for p in ph.text_frame.paragraphs:
        for r in p.runs: font(r)
slide_number(s, L_TITLE)
notes(s, '這次報告的是 Checkpoint 2 之後，跟老師討論完決定要做的那個實驗：把 TACO 換成一般的持續圖學習方法，看看攻擊會不會有效。')

# ---------- 2 recap ----------
s = new_slide('上次討論到哪', [
    ('Checkpoint 2：把四個投毒攻擊搬到 TACO 上', 0, False, 22),
    ('T-SPEAR、LoReTTA、TGA、MemFreezing，做節點分類', 1, False, 18),
    ('試了 10% 預算、加到 100%、只毒最後一個任務、各論文原始預算', 1, False, 18),
    ('結果：TACO 幾乎都不會被打到遺忘', 1, True, 18),
    ('留下來的問題', 0, False, 22),
    ('是攻擊本身就沒用？還是 TACO 的保護真的很好？', 1, True, 18),
    ('這次要做的：拿同一份毒化資料去打一般的 CGL，看會不會忘', 1, False, 18),
])
notes(s, '先幫老師回顧一下。上次 Checkpoint 2，我把四個投毒攻擊，T-SPEAR、LoReTTA、TGA、MemFreezing，搬到 TACO 的節點分類上。'
         '預算從 10% 試到 100%，也做了只毒最後一個任務的遺忘隔離，最後還換成各論文原本的預算，結果 TACO 幾乎都沒有被打到遺忘。'
         '那時候跟老師討論，留下一個問題：攻擊沒效，到底是攻擊本身就打不動，還是 TACO 擋得好？'
         '所以這次我就拿同一份毒化資料，去打一般的持續圖學習方法，看看會不會忘。')

# ---------- 3 what I did ----------
s = new_slide('這次做了什麼', [
    ('想法：毒化資料不變，只換掉防守方', 0, False, 22),
    ('一般 CGL 也不會忘 → 攻擊本身就沒用', 1, False, 18),
    ('一般 CGL 會忘 → 是 TACO 擋下來的', 1, False, 18),
    ('換上五個一般 CGL（都沒有 TACO 的粗化合併）', 0, False, 22),
    ('Fine-tune、ER、SSM、EWC、TWP，都是 TACO 論文裡比較過的 baseline', 1, False, 18),
    ('其他設定都跟 TACO 一樣', 0, False, 22),
    ('GCN、超參數、seed、資料切分都相同', 1, False, 18),
    ('只毒最後一個任務、各論文原始預算、10 runs、Kindle + ACM', 1, False, 18),
])
notes(s, '做法很簡單：毒化資料完全不動，只把防守方換掉。如果一般方法也不會忘，那就是攻擊本身沒用；如果一般方法會忘，那就是 TACO 擋下來的。'
         '我一開始先做了 Fine-tune 和 ER，後來又補了 SSM、EWC、TWP，這五個都是 TACO 論文裡拿來比較的 baseline，而且都沒有 TACO 的粗化合併。'
         '模型、超參數、seed、資料切分、評估方式，全部都跟 TACO 一樣。'
         '一樣只毒最後一個任務，所以舊任務掉分就只會是遺忘。')

# ---------- 3b methods ----------
s = new_slide('比較的方法')
table(s, [['方法', '類型', '怎麼防遺忘'],
          ['TACO', '粗化合併', '把舊任務的圖粗化後，併進新任務的圖一起訓練'],
          ['Fine-tune', '無', '每個任務直接接著訓練（下界）'],
          ['ER', '重放', '存 200 個舊節點，在原本的快照上一起訓練'],
          ['SSM', '子圖重放', '存舊節點＋稀疏化的鄰居子圖，一起訓練'],
          ['EWC', '正則化', '限制對舊任務重要的參數不要變'],
          ['TWP', '正則化', '同時保護對任務、對拓撲結構重要的參數']],
      0.92, 1.85, [2.0, 1.9, 7.6], row_h=0.6, size=18)
caption(s, 'EWC、TWP 照 CGLB 的實作；SSM 照官方實作。TWP 跑兩個版本：CGLB 預設 λ=10000，以及 λ=100', 6.3, size=14)
notes(s, '這頁是這次比較的方法。TACO 是把舊任務的圖粗化之後併進新的圖一起訓練。'
         'Fine-tune 什麼都不做，是下界。ER 和 SSM 是重放類：ER 存 200 個舊節點，跟 TACO 的 buffer 一樣大，而且在原本的快照上算，保留完整的兩跳鄰居；'
         'SSM 是存舊節點加上稀疏化的鄰居子圖，中心節點總數也差不多 200 個。'
         'EWC 和 TWP 是正則化類：EWC 限制對舊任務重要的參數不要變，TWP 再多考慮對拓撲結構重要的參數。'
         'EWC、TWP 是照 CGLB 這個 benchmark 的實作移植的，SSM 照它的官方程式。'
         'TWP 用 CGLB 的預設強度，在 Kindle 上會綁得太緊、新任務學不起來，所以我另外跑了一個比較弱的 λ=100 版本。')

# ---------- 3c attacks and budgets ----------
# edge counts: undirected, self-loops excluded, from taco_official/data/*_paper_*/perturbation_log.pkl
s = new_slide('攻擊與預算')
table(s, [['攻擊', '論文原始預算', '怎麼改邊', 'Kindle 改動邊數', 'ACM 改動邊數'],
          ['T-SPEAR', '被毒任務邊數的 30%', '只加邊：挑最不可能相連的點對', '加 15,036（30%）', '加 13,645（30%）'],
          ['LoReTTA', '30% 擾動率', '依 PageRank 刪邊，再改接到別的節點（度數不變）',
           '刪 15,036、加 15,033\n共 60%', '刪 13,645、加 13,643\n共 60%'],
          ['TGA', '每個目標舊節點\n最多改 10 次連結', '依梯度方向加邊或刪邊',
           '加 66,180、刪 16,590\n共 165%', '加 92,774、刪 11,751\n共 230%'],
          ['MemFreezing', '5% 節點當受害者\n每個加 10 條邊', '只加邊：連到一直存在的 hub 節點',
           '加 9,210（18%）', '加 13,750（30%）']],
      0.6, 1.85, [1.75, 2.35, 3.6, 2.2, 2.2], row_h=0.85, size=15, hsize=16, head_h=0.55)
caption(s, '只毒最後一個任務（Kindle task 4、ACM task 9）；毒化資料由獨立的代理 GCN 產生，所有方法用同一份\n'
           '邊數為無向邊；百分比 = 相對被毒任務原本的邊數（Kindle 50,123 條、ACM 45,486 條）', 6.0, left=0.6, width=12.1, size=14)
notes(s, '這頁是四個攻擊用的預算，都是照各自論文原本的設定，跟 Checkpoint 2 最後那組是同一份資料。'
         'T-SPEAR 加被毒任務邊數 30% 的邊；LoReTTA 是 30% 的擾動率，先刪邊再改接，所以刪跟加各 30%；'
         'TGA 是每個被鎖定的舊節點最多改 10 次連結；MemFreezing 是挑 5% 的節點當受害者，每個加 10 條邊。'
         '右邊兩欄是實際改了幾條邊，百分比是相對被毒任務原本的邊數。'
         'TGA 因為是照節點算預算，換成邊數之後比較多，Kindle 大概是原本邊數的 1.65 倍、ACM 是 2.3 倍。'
         'MemFreezing 也是照節點算，所以兩個資料集的比例不一樣。'
         '這些毒化資料都是用一個獨立的代理 GCN 產生的，這次所有方法都打同一份。')

# ---------- 4 how to read ----------
s = new_slide('怎麼看結果', [
    ('AF：學過的任務後來掉了多少分（越高 = 忘越多）', 0, False, 22),
    ('LA：每個任務剛學完時的分數（看有沒有學起來）', 0, False, 22),
    ('Δ AF = 有攻擊 − 沒攻擊', 0, False, 22),
    ('單位是百分點（pp），F1 × 100；每個方法都跟自己沒被攻擊時比', 1, False, 18),
    ('相對變化 = Δ AF ÷ 沒攻擊時的 AF', 0, False, 22),
    ('例：沒攻擊 AF 3.52、Δ AF +4.91 pp → 相對 +139%，忘的量變成 2 倍多', 1, False, 18),
    ('* = 顯著（成對 t 檢定 + Wilcoxon，Holm 校正）', 0, False, 22),
])
notes(s, '看結果之前先講一下怎麼讀。AF 是學過的任務後來掉了多少分，越高代表忘越多；LA 是每個任務剛學完的分數，用來看模型有沒有學起來。'
         'Δ AF 是有攻擊減沒攻擊，單位是百分點，每個方法都跟自己沒被攻擊的時候比。'
         '因為每個方法本來忘的量不一樣，我另外算了相對變化，就是 Δ AF 除以沒攻擊時的 AF，這樣比較看得出忘的量變成幾倍。'
         '星號代表兩種檢定校正後都顯著。')

# ---------- 5/6 result tables ----------
ORDER = ('TACO', 'ER', 'Fine-tune', 'SSM', 'EWC', 'TWP (λ=10000)', 'TWP (λ=100)')
SHOW = {'TWP (λ=10000)': 'TWP（λ=10⁴）', 'TWP (λ=100)': 'TWP（λ=100）'}
ATKS = ('T-SPEAR', 'LoReTTA', 'TGA', 'MemFreeze')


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


gk = G['kindle']
sig_k = [m for m in ORDER[1:] if all(gk[m][n]['AF(code)']['sig'] and gk[m][n]['AF(code)']['delta'] > 0 for n in ATKS)]
ft = gk['Fine-tune']['TGA']; tw = gk['TWP (λ=10000)']
s = new_slide('結果：Kindle', [('一般 CGL 幾乎都被打到忘，TACO 不會', 0, True, 24)])
result_table(s, gk)
caption(s, f"TWP（λ=10⁴）沒被打忘，但 LA 只有 {tw['clean']['LA']:.1f}（其他約 85）→ 綁太緊，新任務學不起來\n"
           'TACO 列 = 上次同一份毒化資料的結果', 6.33, size=13)
notes(s, '先看 Kindle。表格每一列是一個方法。前兩欄是沒被攻擊時的 AF 和 LA，單位是 F1 乘 100；後面四欄是被攻擊後 AF 多了幾個百分點，括號裡是相對變化，正的代表忘更多。'
         f"ER、Fine-tune、SSM、EWC，還有 λ=100 的 TWP，這 {len(sig_k)} 個方法四個攻擊全部顯著，大概多忘 0.3 到 0.7 個百分點，相對約 10% 到 43%；"
         f"TGA 最明顯，Fine-tune 多了 {ft['AF(code)']['delta']:.2f}，相對 {rel(ft['AF(code)'], gk['Fine-tune']['clean']['AF(code)'])}，忘的量變成兩倍多。"
         f"而且 LA 只掉 1 個百分點左右，所以是真的忘掉，不是學不好。"
         '第一列 TACO 是上次同一份資料的結果，四個攻擊都不顯著。'
         f"唯一的例外是 CGLB 預設強度的 TWP：它也沒被打忘，但是它的 LA 只有 {tw['clean']['LA']:.1f}，其他方法都在 85 左右，"
         '代表它把參數綁得太緊，新任務根本學不起來，自然也沒什麼可以忘。把強度調到 100 讓它學得起來之後，就跟其他方法一樣被打忘了。'
         'TACO 不一樣的地方是：它學得跟其他方法一樣好，LA 84.8，但被打了也不會忘。')

ga = G['ACM']
ew = ga['EWC']['LoReTTA']['AF(code)']
s = new_slide('結果：ACM', [('一般 CGL 本來就忘很多，攻擊幾乎都不顯著', 0, True, 24)])
result_table(s, ga)
caption(s, f"唯一顯著上升：EWC＋LoReTTA {pp(ew)} pp（相對 {rel(ew, ga['EWC']['clean']['AF(code)'])}）；TACO 的兩個 * 都是遺忘變少\n"
           '多數一般 CGL 沒攻擊 AF 15–22（TACO 9.4），各 run 差很大，10 runs 測不出這麼小的差別', 6.33, size=13)
notes(s, 'ACM 的情況不一樣。大部分一般方法沒被攻擊就已經忘很多，AF 大概 15 到 22，TACO 只有 9.4，而且每個 run 差很多。'
         f"攻擊的效果大多只有零點幾到一個多百分點，被 run 之間的差異蓋掉了。唯一顯著上升的是 EWC 被 LoReTTA 打，多了 {ew['delta']:.2f}，相對只有 {rel(ew, ga['EWC']['clean']['AF(code)'])}。"
         'TACO 那列有兩個顯著，但都是負的，代表遺忘變少，不是攻擊成功。'
         'TWP 預設強度在 ACM 上一樣學不起來，LA 只有 65.7。'
         '所以 ACM 上還是沒辦法區分 TACO 和一般方法，要分出來可能要跑更多 runs。')

# ---------- 7 figure ----------
s = new_slide('一張圖看結果')
picture(s, 'results/attacks/cgl_baselines/figures/all_cgl_forgetting.png', 0.92, 1.95, width=11.5)
caption(s, '左 Kindle、右 ACM｜縱軸 = 被攻擊後 AF 增加幾個百分點（pp，正 = 忘更多）｜誤差棒 95% CI｜* = 顯著', 6.35, size=14)
notes(s, '這張圖把所有方法放在一起。左邊 Kindle，藍色的 TACO 和深藍色的 TWP 預設版都貼在 0 附近，其他方法都明顯在 0 以上，TGA 特別高；'
         '右邊 ACM 的誤差棒都很長，大多跨過 0，所以不顯著。')

# ---------- 8 conclusion ----------
s = new_slide('結論', [
    ('攻擊不是沒用，是 TACO 擋下來了', 0, True, 22),
    ('Kindle 上，同一份資料打一般 CGL 幾乎都會忘，打 TACO 不會', 1, False, 18),
    ('重放、子圖重放、正則化都擋不住', 0, False, 22),
    ('ER、SSM、EWC、TWP（λ=100）都被打到顯著遺忘，跟 Fine-tune 同一個量級', 1, False, 18),
    ('保護主要來自粗化合併；是粗化裡哪個機制，尚未驗證', 1, False, 18),
    ('TWP 預設版不會忘，但新任務學不起來；TACO 學得好又不會被打忘', 0, False, 20),
    ('ACM 上分不出來：一般 CGL 本來就忘很多，10 runs 不夠', 0, False, 20),
    ('限制：攻擊者用自己的代理模型，不知道防守方是誰（白箱版還沒做）', 0, False, 18),
])
notes(s, '結論。第一，攻擊不是沒用：同一份毒化資料，在 Kindle 上打一般方法幾乎都會造成顯著遺忘，打 TACO 就不會，所以是 TACO 擋下來的。'
         '第二，不管是重放舊節點的 ER、重放子圖的 SSM，還是保護參數的 EWC、TWP，都一樣被打到顯著遺忘，程度跟什麼都不做的 Fine-tune 在同一個量級，EWC 稍微少一點。'
         '所以 TACO 的保護不是來自 buffer、也不是來自重放子圖或參數正則化，而是主要來自粗化合併。不過粗化裡面到底是哪個部分在保護，我還沒有驗證。'
         '第三，TWP 預設版雖然不會被打忘，但它是靠綁死參數，新任務學不起來；TACO 是學得好又不會被打忘。'
         '第四，ACM 上一般方法本來就忘很多，分不出差別。'
         '最後一個限制：這些毒化資料是用獨立的代理模型做的，攻擊者不知道防守方是誰；如果直接拿目標方法當代理，也就是白箱攻擊，效果可能會更強，這部分還沒做。')


prs.save(OUT)
out = ['# Individual Meeting 1202 — 講稿\n']
for i, sl in enumerate(prs.slides, 1):
    out.append(f'\n## 投影片 {i}：{sl.shapes.title.text}\n\n{sl.notes_slide.notes_text_frame.text.strip()}\n')
open(PRES + 'Individual Meeting 1202_講稿.md', 'w').write('\n'.join(out))
print('slides:', len(prs.slides), '->', OUT)
