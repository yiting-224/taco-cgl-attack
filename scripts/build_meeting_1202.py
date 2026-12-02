"""Individual Meeting 1202 deck: the general-CGL comparison (Fine-tune, ER) only, in the style of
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
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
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
    rows = [['', '沒攻擊 AF', '沒攻擊 LA', 'T-SPEAR', 'LoReTTA', 'TGA', 'MemFreezing']]
    for m in ORDER:
        c = R[m]['clean']
        rows.append([SHOW.get(m, m), f"{c['AF(code)']:.2f}", f"{c['LA']:.2f}",
                     *(f"{pp(R[m][n]['AF(code)'])} ({rel(R[m][n]['AF(code)'], c['AF(code)'])})" for n in ATKS)])
    table(s, rows, 0.92, 2.4, [2.15, 1.25, 1.25, 1.75, 1.75, 1.75, 1.75], row_h=0.43, size=14)


gk = G['kindle']
sig_k = [m for m in ORDER[1:] if all(gk[m][n]['AF(code)']['sig'] and gk[m][n]['AF(code)']['delta'] > 0 for n in ATKS)]
ft = gk['Fine-tune']['TGA']; tw = gk['TWP (λ=10000)']
s = new_slide('結果：Kindle', [('一般 CGL 幾乎都被打到忘，TACO 不會', 0, True, 24)])
result_table(s, gk)
caption(s, f"TWP（λ=10⁴）沒被打忘，但 LA 只有 {tw['clean']['LA']:.1f}（其他約 85）→ 綁太緊，新任務學不起來", 6.0, size=15)
caption(s, 'Δ AF 單位 pp，括號內為相對變化｜* = 顯著｜TACO 列 = 上次同一份毒化資料的結果', 6.45, size=14)
notes(s, '先看 Kindle。表格每一列是一個方法，後面四欄是四個攻擊造成的 Δ AF，括號裡是相對變化。'
         f"ER、Fine-tune、SSM、EWC，還有 λ=100 的 TWP，這 {len(sig_k)} 個方法四個攻擊全部顯著，大概多忘 0.3 到 0.7 個百分點，相對約 10% 到 43%；"
         f"TGA 最明顯，Fine-tune 多了 {ft['AF(code)']['delta']:.2f}，相對 {rel(ft['AF(code)'], gk['Fine-tune']['clean']['AF(code)'])}，忘的量變成兩倍多。"
         f"而且 LA 只掉 1 個百分點左右，所以是真的忘掉，不是學不好。"
         '第一列 TACO 是上次同一份資料的結果，四個攻擊都不顯著。'
         f"唯一的例外是 CGLB 預設強度的 TWP：它也沒被打忘，但是它的 LA 只有 {tw['clean']['LA']:.1f}，其他方法都在 85 左右，"
         '代表它把參數綁得太緊，新任務根本學不起來，自然也沒什麼可以忘。把強度調到 100 讓它學得起來之後，就跟其他方法一樣被打忘了。'
         'TACO 不一樣的地方是：它學得跟其他方法一樣好，LA 84.8，但被打了也不會忘。'
         'TGA 的第 0 個 run 特別大，因為攻擊資料剛好用了跟 run 0 一樣的資料切分；把 run 0 拿掉，結果還是很顯著。')

ga = G['ACM']
ew = ga['EWC']['LoReTTA']['AF(code)']
s = new_slide('結果：ACM', [('一般 CGL 本來就忘很多，攻擊幾乎都不顯著', 0, True, 24)])
result_table(s, ga)
caption(s, f"唯一顯著上升：EWC＋LoReTTA {pp(ew)} pp（相對 {rel(ew, ga['EWC']['clean']['AF(code)'])}）；TACO 的兩個 * 是遺忘變少", 6.0, size=15)
caption(s, '多數一般 CGL 沒攻擊 AF 15–22（TACO 9.4），各 run 差很大，10 runs 測不出這麼小的差別', 6.45, size=14)
notes(s, 'ACM 的情況不一樣。大部分一般方法沒被攻擊就已經忘很多，AF 大概 15 到 22，TACO 只有 9.4，而且每個 run 差很多。'
         f"攻擊的效果大多只有零點幾到一個多百分點，被 run 之間的差異蓋掉了。唯一顯著上升的是 EWC 被 LoReTTA 打，多了 {ew['delta']:.2f}，相對只有 {rel(ew, ga['EWC']['clean']['AF(code)'])}。"
         'TACO 那列有兩個顯著，但都是負的，代表遺忘變少，不是攻擊成功。'
         'TWP 預設強度在 ACM 上一樣學不起來，LA 只有 65.7。'
         '所以 ACM 上還是沒辦法區分 TACO 和一般方法，要分出來可能要跑更多 runs。')

# ---------- 7 figure ----------
s = new_slide('一張圖看結果')
picture(s, 'results/attacks/cgl_baselines/figures/all_cgl_forgetting.png', 0.92, 1.95, width=11.5)
caption(s, '左 Kindle、右 ACM｜Δ AF 單位 pp，誤差棒 95% CI，* = 顯著', 6.35, size=14)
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
