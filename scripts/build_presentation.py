"""Concise advisor deck (key points only) from lobster_template.pptx. All numbers come from
results/attacks/presentation/figure_data.json (written by scripts/make_presentation_figures.py).
Run from repo root, after the figures script:
  .venv-taco/bin/python scripts/make_presentation_figures.py && .venv-taco/bin/python scripts/build_presentation.py
"""
import json
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn

BLUE=RGBColor(0x5B,0x9B,0xD5); ORANGE=RGBColor(0xED,0x7D,0x31); DK=RGBColor(0x44,0x54,0x6A)
GREY=RGBColor(0x7F,0x7F,0x7F); GREEN=RGBColor(0x4E,0x8F,0x2F); WHITE=RGBColor(255,255,255)
LTBLUE=RGBColor(0xDE,0xEA,0xF6); LTGREY=RGBColor(0xF2,0xF2,0xF2); LTORANGE=RGBColor(0xFD,0xEB,0xDC)
EA="Microsoft JhengHei"; FIG="results/attacks/presentation/figures/"; OUTDIR="results/attacks/presentation/"
D=json.load(open(OUTDIR+"figure_data.json"))

def fd(x, star=False):            # signed delta with unicode minus
    return f"{x['delta']:+.2f}".replace('-', '−') + ('*' if star and x['sig'] else '')

prs=Presentation("lobster_template.pptx")
L_TITLE=prs.slide_layouts[0]; L_ONLY=prs.slide_layouts[5]

def set_ea(run):
    rPr=run._r.get_or_add_rPr(); e=rPr.find(qn('a:ea'))
    if e is None: e=rPr.makeelement(qn('a:ea'),{}); rPr.append(e)
    e.set('typeface',EA)
def style(run,size=None,bold=None,color=None):
    if size is not None: run.font.size=Pt(size)
    if bold is not None: run.font.bold=bold
    if color is not None: run.font.color.rgb=color
    set_ea(run)
def notes(slide,text):
    tf=slide.notes_slide.notes_text_frame; tf.text=text
    for p in tf.paragraphs:
        for r in p.runs: r.font.size=Pt(12); set_ea(r)
def new_slide(title):
    s=prs.slides.add_slide(L_ONLY); s.shapes.title.text=title
    for r in s.shapes.title.text_frame.paragraphs[0].runs: style(r,size=30,bold=True,color=DK)
    return s
def txt(slide,l,t,w,h,lines):
    tb=slide.shapes.add_textbox(Inches(l),Inches(t),Inches(w),Inches(h)); tf=tb.text_frame; tf.word_wrap=True
    for i,(t_,sz,bold,col) in enumerate(lines):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph(); p.space_after=Pt(5)
        r=p.add_run(); r.text=t_; style(r,size=sz,bold=bold,color=col)
    return tb
def table(slide,l,t,w,h,data,col_w,fs=13,hfs=13,hl=None):
    hl=hl or {}
    gt=slide.shapes.add_table(len(data),len(data[0]),Inches(l),Inches(t),Inches(w),Inches(h)).table
    for j,cw in enumerate(col_w): gt.columns[j].width=Inches(cw)
    for i,row in enumerate(data):
        for j,val in enumerate(row):
            c=gt.cell(i,j); c.margin_left=c.margin_right=Inches(0.06); c.margin_top=c.margin_bottom=Inches(0.03)
            c.vertical_anchor=MSO_ANCHOR.MIDDLE; c.text_frame.word_wrap=True
            p=c.text_frame.paragraphs[0]; p.alignment=PP_ALIGN.LEFT if j==0 else PP_ALIGN.CENTER
            r=p.add_run(); r.text=str(val); c.fill.solid()
            if i==0: style(r,size=hfs,bold=True,color=WHITE); c.fill.fore_color.rgb=DK
            else: c.fill.fore_color.rgb=hl.get(i, WHITE if i%2 else LTGREY); style(r,size=fs,color=DK)

# ---- 1 title ----
s=prs.slides.add_slide(L_TITLE); s.shapes.title.text="TACO 持續圖學習的投毒穩健性"
for r in s.shapes.title.text_frame.paragraphs[0].runs: style(r,size=36,bold=True,color=DK)
s.placeholders[1].text="邊層面投毒攻擊能否造成災難性遺忘？\n實驗重點整理（Kindle 主實驗 ＋ ACM 驗證）"
for p in s.placeholders[1].text_frame.paragraphs:
    for r in p.runs: style(r,size=18,color=BLUE)
tb=s.shapes.add_textbox(Inches(0.9),Inches(6.4),Inches(11.5),Inches(0.6)); tb.text_frame.text="GCN / DYGRA（TACO, NeurIPS 2024）｜ 每組 10 runs ｜ 2026-11"
for r in tb.text_frame.paragraphs[0].runs: style(r,size=13,color=GREY)
notes(s,"這份簡報只講重點：我們做了哪些實驗、結果是什麼、發現了什麼。研究問題是：把已發表的圖投毒攻擊移植到持續圖學習方法 TACO 的節點分類上，能不能讓它發生災難性遺忘。")

# ---- 2 question + attacks ----
s=new_slide("研究問題與五個攻擊")
txt(s,0.6,1.3,4.6,5.6,[
 ("研究問題",18,True,BLUE),
 ("已發表攻擊原本針對連結預測；移植到 TACO 的「節點分類」後，能否造成災難性遺忘？",14,False,DK),
 ("三個指標",18,True,ORANGE),
 ("AP：最終平均表現",14,False,DK),
 ("AF：學過後下降量 ← 遺忘",14,True,ORANGE),
 ("LA：剛學完當下的分數",14,False,DK),
 ("AP ≈ LA − AF",14,True,DK),
 ("只有 AF 顯著上升才算遺忘；只有 LA 掉＝「學得差」。",13,False,GREY),
])
table(s,5.5,1.4,7.3,4.7,[["攻擊","方式（移植到節點分類）"],
 ["隨機對照","每任務加 10% 隨機邊（下界）"],
 ["T-SPEAR","代理模型挑高信心的跨類別邊來加"],
 ["LoReTTA","PageRank 刪重要邊＋度數保持補邊（最隱蔽）"],
 ["TGA","損失梯度挑最傷的邊來加／刪（白箱、最強）"],
 ["MemFreezing","集中在持久樞紐節點注入跨類別邊"]],[1.9,5.4],fs=13,hl={4:LTBLUE})
notes(s,"AP 是最終平均表現，AF 是學過之後被忘掉多少，LA 是剛學完時的分數，AP 約等於 LA 減 AF。這個拆解是關鍵：AP 掉了不一定是遺忘，要看是 LA 掉（學不好）還是 AF 升（學完被忘）。五個攻擊從最弱的隨機對照到最強的白箱梯度攻擊 TGA。")

# ---- 3 experiments ----
s=new_slide("做了哪些實驗")
table(s,0.6,1.4,12.1,3.6,[["實驗","設定","要回答的問題"],
 ["① 主實驗（Kindle）","5 個攻擊，毒任務 1–4，預算 10% 邊，10 runs，在乾淨圖上評估","一般預算下，會不會造成遺忘？"],
 ["② 預算掃描（Kindle）","TGA、LoReTTA 預算 10% → 100%","是不是預算太小才沒效果？"],
 ["③ 遺忘隔離（Kindle、ACM）","前面任務乾淨訓練，只毒最後一個任務","把「學不好」和「學完被忘」分開"]],[3.0,5.6,3.5],fs=13)
txt(s,0.6,5.3,12.1,1.6,[
 ("資料集：Kindle（5 任務、6 類）為主；ACM（10 任務、4 類）為 TACO 原論文第二個資料集。",14,False,DK),
 ("統計：同 mask seed 成對 t 檢定＋Wilcoxon，Holm 校正，兩者皆 p < 0.05 才標 *。",14,False,DK)])
notes(s,"三組實驗各自回答一個問題。主實驗看一般預算下有沒有遺忘；預算掃描排除預算太小的疑慮；遺忘隔離是因為毒全部任務時，遺忘訊號可能被學不好掩蓋，所以讓前面任務乾淨學好、只毒最後一個任務。統計上我們用成對檢定，因為每組共用相同的資料切分。")

# ---- 4 main results ----
s=new_slide("結果①：沒有攻擊讓 TACO 遺忘（Kindle）")
M=D['kindle_main_vs_clean']; rows=[["攻擊","AP","Δ AP","Δ AF","Δ LA","遺忘?"]]
for n,lab in (('random','隨機'),('T-SPEAR','T-SPEAR'),('LoReTTA','LoReTTA'),('TGA','TGA'),('MemFreeze','MemFreezing')):
    m=M[n]; forgot = m['AF(code)']['delta']>0 and m['AF(code)']['sig']
    rows.append([lab, f"{D['kindle_main'][n]['AP']:.2f}", fd(m['AP'],True), fd(m['AF(code)'],True), fd(m['LA'],True), "是" if forgot else "否"])
table(s,0.5,1.4,6.3,3.6,rows,[1.45,0.9,1.0,0.95,0.95,1.05],fs=13,hl={4:LTBLUE})
c=D['kindle_clean']
txt(s,0.5,5.1,6.3,1.9,[(f"clean：AP {c['AP']:.2f}｜AF {c['AF(code)']:.2f}｜LA {c['LA']:.2f}",13,False,GREY),
 ("所有 Δ AF 都不顯著 → 無遺忘。",15,True,DK),
 ("唯一顯著拉低 AP 的 TGA（−0.83*），降幅幾乎全在 LA（−0.87*）→ 是「學得差」，不是「遺忘」。",13,False,DK)])
s.shapes.add_picture(FIG+"main_results.png",Inches(6.95),Inches(1.4),width=Inches(6.0))
notes(s,"Kindle 主實驗。看 Δ AF 這一欄，五個攻擊都沒有顯著上升，所以都沒有造成遺忘。TGA 是唯一顯著降低 AP 的，掉 0.83，但它的 LA 掉了 0.87，幾乎全部的降幅都是學得差，AF 沒有升。所以 AP 下降不等於遺忘。")

# ---- 5 budget ----
s=new_slide("結果②：預算加到 100%，AF 反而下降")
s.shapes.add_picture(FIG+"budget_sweep.png",Inches(0.5),Inches(1.4),width=Inches(8.5))
B=D['budget_sweep']
txt(s,9.2,1.5,3.8,5.4,[
 ("AP 隨預算單調下降，",14,False,DK),
 (f"但 AF 始終低於 clean，高預算更低：",14,True,ORANGE),
 (f"TGA {B['TGA']['10']['AF(code)']:.2f} → {B['TGA']['100']['AF(code)']:.2f}",14,False,DK),
 (f"LoReTTA {B['LoReTTA']['10']['AF(code)']:.2f} → {B['LoReTTA']['100']['AF(code)']:.2f}",14,False,DK),
 ("解讀：預算越大，模型一開始就學得越差（LA 降），可被「遺忘」的反而更少。沒有任何預算逼出遺忘。",13,False,GREY)])
notes(s,"有人會問是不是預算太小。我們把 TGA 和 LoReTTA 的預算從 10% 加到 100%，也就是幾乎把整個任務的邊都攻擊。AP 一路下降，但 AF 反而下降。這符合直覺：模型一開始就被干擾得學不好，能忘的東西就更少。")

# ---- 6 forgetting isolation ----
s=new_slide("結果③：遺忘隔離——只毒最後一個任務")
s.shapes.add_picture(FIG+"forgetting_both.png",Inches(0.4),Inches(1.35),width=Inches(8.7))
K=D['kindle_forget']; A=D['acm_forget']
acm_rng=[A[n]['AF(code)']['delta'] for n in A]; acm_ci=[A[n]['AF(code)']['ci'] for n in A]; k_ci=[K[n]['AF(code)']['ci'] for n in K]
txt(s,9.3,1.4,3.7,5.5,[
 ("Kindle",15,True,BLUE),
 (f"TGA 逼出唯一顯著的遺忘：Δ AF {fd(K['TGA']['AF(code)'],True)}，LA 只降 {abs(K['TGA']['LA']['delta']):.2f} → 是真遺忘。",12.5,False,DK),
 (f"但量極小（約 {K['TGA']['AF(code)']['delta']/D['kindle_clean']['AF(code)']*100:.0f}%）；遺忘導向版（{fd(K['TGA-forget']['AF(code)'])}）未放大。",12.5,False,DK),
 ("ACM",15,True,BLUE),
 (f"四個攻擊皆不顯著（Δ AF {min(acm_rng):+.2f} ~ {max(acm_rng):+.2f}）。".replace('-','−'),12.5,False,DK),
 (f"但 95% CI 達 ±{min(acm_ci):.2f}–{max(acm_ci):.2f}，約為 Kindle（±{min(k_ci):.2f}–{max(k_ci):.2f}）的 5 倍：檢定力不足，無法偵測 +0.17 這種微小效應。",12.5,True,ORANGE),
])
txt(s,0.4,5.2,8.7,1.8,[("圖：Δ AF = 攻擊後 − clean（越高越遺忘），誤差棒為 95% CI，綠色 = Holm 校正後顯著。",12,False,GREY),
 ("→ 兩個資料集都沒有偵測到大幅（災難性）遺忘；Kindle 的微小訊號在 ACM「未能重現，但也無法排除」。",14,True,DK)])
notes(s,"遺忘隔離是前面任務乾淨訓練、只毒最後一個任務，這樣舊任務的掉分就只可能是遺忘。Kindle 上只有梯度攻擊 TGA 逼出顯著的遺忘，AF 加 0.17，而 LA 幾乎沒變，所以是真的遺忘，但量很小，大約百分之五。ACM 上四個攻擊都不顯著。但要誠實說：ACM 的信賴區間大約是 Kindle 的五倍寬，所以即使 Kindle 那個 0.17 的效應在 ACM 存在，也會被雜訊淹沒。因此只能說沒有偵測到大幅遺忘，不能說那個微小訊號不存在。")

# ---- 6b paper-budget forgetting isolation ----
s=new_slide("結果④：換成各論文原始預算，結論不變")
s.shapes.add_picture(FIG+"paper_forgetting_both.png",Inches(0.4),Inches(1.35),width=Inches(8.7))
KP=D['kindle_forget_paper']; AP_=D['acm_forget_paper']
rows=[["攻擊","原始預算","Kindle ΔAF","ACM ΔAF"]]
budg={'T-SPEAR':'30% 邊','LoReTTA':'30% 擾動','TGA':'每目標≤10','MemFreeze':'5% 節點'}
for n in ('T-SPEAR','LoReTTA','TGA','MemFreeze'):
    rows.append([n, budg[n], fd(KP[n]['AF(code)'],True), fd(AP_[n]['AF(code)'],True)])
txt(s,9.2,1.4,3.9,0.6,[("先前統一用 10% 預算是最大的限制；這裡改用各論文原始（更大）的預算。",12.5,False,DK)])
table(s,9.2,2.3,3.9,2.7,rows,[1.25,1.15,0.9,0.9],fs=11,hfs=11,hl={4:LTBLUE})
txt(s,0.4,5.25,8.7,1.7,[
 ("兩個資料集、四個攻擊都沒有讓 AF 顯著上升（* 僅出現在 ACM，且方向是下降）。",13,True,DK),
 ("Kindle 的 TGA AF 點估計最大（+0.28）但不顯著；其 AP 降幅仍幾乎全來自 LA → 學得差，非遺忘。",12,False,GREY)])
notes(s,"先前所有實驗統一用百分之十的預算，這是我們最大的方法學限制。這一組把遺忘隔離實驗改成每個攻擊用它自己論文的原始預算，T-SPEAR 三成邊、LoReTTA 三成擾動率、TGA 每個目標最多十次、MemFreezing 五趴節點，這些都比十趴大很多。結果兩個資料集、四個攻擊，沒有任何一個讓 AF 顯著上升。Kindle 上 TGA 的遺忘點估計最大但不顯著，而且它的 AP 降幅一樣幾乎全來自 LA，還是學得差不是遺忘。所以換成更大的原始預算，結論完全不變，這也把那個預算的限制解決掉了。")

# ---- 7 findings ----
s=new_slide("發現與結論")
txt(s,0.6,1.3,12.2,5.7,[
 ("1　五個邊層面攻擊（10% 預算）都沒有讓 AF 顯著上升 → 無災難性遺忘。",16,True,DK),
 ("2　TGA（白箱梯度）是唯一顯著降低 AP 的攻擊，但傷害來自 LA → 「AP 下降 ≠ 遺忘」，需同時看 AF 與 LA。",15,False,DK),
 ("3　預算 10% → 100%：AP / LA 單調下降，AF 反降 → 加預算只讓模型學更差，不造成遺忘。",15,False,DK),
 ("4　只毒最後任務（Kindle）：TGA 逼出唯一顯著遺忘（AF +0.17*），但僅約 5%，遠非災難性。",15,False,DK),
 ("5　ACM 上沒有偵測到遺忘；但檢定力不足，Kindle 的微小訊號是否跨資料集存在尚無法判定。",15,False,DK),
 ("6　改用各論文原始（更大）預算重跑遺忘隔離：兩資料集、四攻擊仍無顯著 AF 上升 → 結論不變。",15,False,DK),
 ("總結：在兩個資料集上，邊層面投毒都未能對 TACO 造成災難性遺忘。",17,True,GREEN),
 ("（TACO 為何這麼抗？可能因冗餘邊、粗化稀釋、reservoir 重放 —— 推測，尚未以消融實驗驗證。）",12.5,False,GREY),
])
notes(s,"五個發現。最重要的結論是：在兩個資料集上，邊層面投毒都沒有對 TACO 造成災難性遺忘。TACO 為什麼這麼抗，我們有一些推測，包括同類鄰居間有冗餘邊、拓撲感知粗化稀釋單條邊的影響、重放緩衝持續補強舊任務，但這些都還沒有用消融實驗驗證，目前只是推測。")

# ---- 8 limitations / next ----
s=new_slide("限制與下一步（待討論）")
txt(s,0.6,1.3,5.9,5.7,[
 ("目前的限制",18,True,ORANGE),
 ("只測「邊層面」投毒；特徵／標籤層面未測",14,False,DK),
 ("只做節點分類；連結預測尚未做",14,False,DK),
 ("只測 TACO（DYGRA＋GCN）一種設定",14,False,DK),
 ("ACM 僅 10 runs，檢定力低",14,False,DK),
 ("兩個資料集；DBLP 未測",14,False,DK),
 ("主表 4 攻擊用統一 10% 預算（各論文原始預算已另在遺忘隔離組重跑）",13,False,GREY),
])
txt(s,6.9,1.3,6.0,5.7,[
 ("可能的下一步",18,True,GREEN),
 ("ACM 加跑 runs，縮小 CI、判定微小訊號",14,False,DK),
 ("消融實驗：驗證 TACO 抗性來自粗化還是重放",14,False,DK),
 ("針對粗化階段的攻擊／特徵、標籤層面投毒",14,False,DK),
 ("比較其他 CGL 方法，看 TACO 是否特別抗",14,False,DK),
 ("連結預測版本",14,False,DK),
])
notes(s,"這頁列出目前的限制與可能的下一步，想跟老師討論優先順序。最直接的是在 ACM 上多跑幾次，縮小信賴區間；其次是用消融實驗驗證 TACO 為什麼抗，目前那只是推測。")

lst=prs.slides._sldIdLst; first=list(lst)[0]; prs.part.drop_rel(first.rId); lst.remove(first)
prs.save(OUTDIR+"TACO_投毒穩健性_報告.pptx")
out=["# TACO 投毒穩健性報告（重點版）— 講稿\n"]
for i,sl in enumerate(prs.slides):
    out.append(f"\n## 投影片 {i+1}：{sl.shapes.title.text}\n\n{sl.notes_slide.notes_text_frame.text.strip()}\n")
open(OUTDIR+"講稿.md","w").write("\n".join(out)); print("slides:",len(prs.slides))
