"""Build the advisor PPT from lobster_template.pptx (Kindle main study + ACM cross-dataset check).
Run from repo root:  .venv-taco/bin/python scripts/build_presentation.py
Outputs results/attacks/presentation/TACO_投毒穩健性_報告.pptx and 講稿.md (speaker notes export).
"""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn

BLUE=RGBColor(0x5B,0x9B,0xD5); ORANGE=RGBColor(0xED,0x7D,0x31)
DK=RGBColor(0x44,0x54,0x6A); GREY=RGBColor(0xA5,0xA5,0xA5)
GREEN=RGBColor(0x70,0xAD,0x47); WHITE=RGBColor(0xFF,0xFF,0xFF)
LTBLUE=RGBColor(0xDE,0xEA,0xF6); LTGREY=RGBColor(0xF2,0xF2,0xF2)
EA="Microsoft JhengHei"
FIG="results/attacks/presentation/figures/"
OUTDIR="results/attacks/presentation/"

prs=Presentation("lobster_template.pptx")
L_TITLE=prs.slide_layouts[0]; L_ONLY=prs.slide_layouts[5]

def set_ea(run):
    rPr=run._r.get_or_add_rPr()
    e=rPr.find(qn('a:ea'))
    if e is None:
        e=rPr.makeelement(qn('a:ea'),{}); rPr.append(e)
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

def add_title_only(title):
    s=prs.slides.add_slide(L_ONLY)
    s.shapes.title.text=title
    for r in s.shapes.title.text_frame.paragraphs[0].runs: style(r,size=30,bold=True,color=DK)
    return s

def txt(slide,l,t,w,h,lines):
    tb=slide.shapes.add_textbox(Inches(l),Inches(t),Inches(w),Inches(h)); tf=tb.text_frame
    tf.word_wrap=True
    for i,(t_,lvl,sz,bold,col) in enumerate(lines):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        p.level=lvl; p.space_after=Pt(4)
        r=p.add_run(); r.text=t_; style(r,size=sz,bold=bold,color=col)
    return tb

def add_table(slide,l,t,w,h,data,col_w=None,fs=12,header_fs=12,highlight_rows=None):
    rows=len(data); cols=len(data[0])
    gt=slide.shapes.add_table(rows,cols,Inches(l),Inches(t),Inches(w),Inches(h)).table
    if col_w:
        for j,cw in enumerate(col_w): gt.columns[j].width=Inches(cw)
    highlight_rows=highlight_rows or {}
    for i,row in enumerate(data):
        for j,val in enumerate(row):
            c=gt.cell(i,j); c.margin_left=Inches(0.05); c.margin_right=Inches(0.05)
            c.margin_top=Inches(0.02); c.margin_bottom=Inches(0.02)
            c.vertical_anchor=MSO_ANCHOR.MIDDLE
            p=c.text_frame.paragraphs[0]; c.text_frame.word_wrap=True
            p.alignment=PP_ALIGN.CENTER if j>0 else PP_ALIGN.LEFT
            r=p.add_run(); r.text=str(val)
            c.fill.solid()
            if i==0:
                style(r,size=header_fs,bold=True,color=WHITE); c.fill.fore_color.rgb=DK
            else:
                c.fill.fore_color.rgb=highlight_rows.get(i, WHITE if i%2 else LTGREY)
                style(r,size=fs,color=DK)
    return gt

# ---------- 1: Title ----------
s=prs.slides.add_slide(L_TITLE)
s.shapes.title.text="TACO 持續圖學習的投毒穩健性"
for r in s.shapes.title.text_frame.paragraphs[0].runs: style(r,size=36,bold=True,color=DK)
sub=s.placeholders[1]
sub.text="四種已發表攻擊 + 隨機對照的節點分類移植\n能否造成災難性遺忘？（Kindle 主實驗 + ACM 跨資料集驗證）"
for p in sub.text_frame.paragraphs:
    for r in p.runs: style(r,size=18,color=BLUE)
tb=s.shapes.add_textbox(Inches(0.9),Inches(6.4),Inches(11.5),Inches(0.8))
tb.text_frame.text="資料集 Kindle、ACM ｜ GCN / DYGRA（TACO, NeurIPS 2024）｜ 每組 10 runs ｜ 2026-11"
for r in tb.text_frame.paragraphs[0].runs: style(r,size=13,color=GREY)
notes(s,"這份報告檢驗一個問題：把四篇已發表的動態圖／對抗投毒攻擊，移植到 TACO 這個持續圖學習框架的節點分類設定後，能不能讓模型發生災難性遺忘。主實驗在 Kindle 資料集，最後再用 TACO 原論文的第二個資料集 ACM 做跨資料集驗證，確認結論不是單一資料集的偶然。所有實驗都用 GCN backbone、DYGRA 方法，每組重複 10 次。先講方法，再講遇到的實驗困難與解法，最後是結果與結論。")

# ---------- 2: Method ----------
s=add_title_only("研究問題與方法")
txt(s,0.6,1.3,6.3,5.4,[
 ("研究問題",0,18,True,BLUE),
 ("已發表攻擊原本針對 CTDG 的連結預測；移植到 TACO 依時間切分的快照圖「節點分類」後，能否造成災難性遺忘？",0,15,False,DK),
 ("統一設定",0,18,True,BLUE),
 ("Kindle（5 任務）主實驗；ACM（10 任務）跨資料集驗證",1,14,False,DK),
 ("GCN｜DYGRA｜reduction 0.5｜buffer 200｜每組 10 runs",1,14,False,DK),
 ("攻擊預算 = 該任務去重無向邊的 10%",1,14,False,DK),
 ("雙評估：① eval 乾淨（量訓練投毒）② eval 被投毒圖（含推論退化）",1,14,False,DK),
])
txt(s,7.2,1.3,5.6,5.4,[
 ("三個指標",0,18,True,ORANGE),
 ("AP = 各任務最終 F1 平均（整體表現）",1,14,False,DK),
 ("AF = 學過後下降量（← 遺忘的直接指標）",1,14,True,ORANGE),
 ("LA = 各任務剛學完當下的分數（學習品質）",1,14,False,DK),
 ("關係： AP ≈ LA − AF",0,15,True,DK),
 ("判準",0,18,True,ORANGE),
 ("災難性遺忘 = AF 顯著上升；",1,14,False,DK),
 ("若只有 LA 掉、AF 不動 → 是「學得差」，不是「遺忘」",1,14,False,DK),
])
notes(s,"方法重點有三個。第一，威脅模型：這些攻擊本來是在連續時間動態圖上做連結預測的，我們把它們改寫成在 TACO 的快照圖上做節點分類。第二，評估方式我們刻意用兩種：一種在乾淨的圖上評估，單純量訓練時投毒的傷害；另一種在被投毒的圖上評估，額外包含測試時鄰居也被改掉的推論退化。第三，也是整份研究方法論的核心——我們除了看平均表現 AP，一定同時拆出 AF 和 LA。AF 是遺忘的直接指標，LA 是剛學完的品質。因為 AP 約等於 LA 減 AF，一個攻擊就算把 AP 拉低，也必須看它是拉低 LA（學不好）還是拉高 AF（學完被忘）——只有後者才是災難性遺忘。主實驗用 Kindle，5 個任務；ACM 有 10 個任務，用來驗證結論能否跨資料集成立。")

# ---------- 3: Attacks ----------
s=add_title_only("五個攻擊方法（移植要點）")
data=[["攻擊","威脅模型","移植到 TACO 節點分類的核心做法"],
 ["隨機對照","下界","每任務加 10% 均勻隨機邊"],
 ["T-SPEAR\n(AAAI'24)","灰箱・代理","GCN 代理打分，加高信心的跨類別邊"],
 ["LoReTTA\n(AAAI'26)","無代理・兩階段","PageRank 移除高影響邊 + 度數保持重接線（淨變化~0.2%）"],
 ["TGA\n(KDD'23)","白箱・梯度","用損失梯度 dL/dw 挑最傷的邊翻轉（可加可刪）"],
 ["MemFreezing\n(ICML'25)","集中・凍結","鎖定持久樞紐節點，集中注入跨類別邊以凍結其表示"]]
add_table(s,0.6,1.5,12.1,4.6,data,col_w=[2.0,2.1,8.0],fs=14,header_fs=14,highlight_rows={4:LTBLUE})
txt(s,0.6,6.3,12,0.8,[("四個是已發表攻擊的忠實移植；TGA 是唯一白箱梯度攻擊（表中藍底），理論上最強。",0,13,False,GREY)])
notes(s,"這是五個攻擊的總覽。隨機對照是下界，用來確認「隨便亂加邊」不會造成遺忘。T-SPEAR 是灰箱，訓練一個 GCN 代理，專門加兩端信心高、但類別不同的邊去混淆。LoReTTA 最特別，它不需要代理，先用 PageRank 移除影響力最大的邊，再用度數保持的方式重接回去，所以整體邊數幾乎不變、非常隱蔽。TGA 是唯一的白箱梯度攻擊，直接對損失算梯度，挑對損失傷害最大的邊來加或刪，理論上最強，待會可以看到它確實是 Kindle 上唯一打出效果的。MemFreezing 來自記憶型時序圖網路，它的想法是把擾動集中在少數持久樞紐節點上，去凍結它們攜帶的跨任務記憶。")

# ---------- 4: Difficulties ----------
s=add_title_only("實驗方法上遇到的困難與解決")
data=[["困難（實驗方法）","解決方式"],
 ["「AP 下降」被誤讀為「遺忘」——\n不確定是學不好還是真遺忘","拆出 LA 與 AF 並同時呈現；\nAP≈LA−AF，看 AF 才算遺忘"],
 ["TGA 刪邊造成孤立節點（每任務 287–953 個），\n導致 TACO 的 pygsp 粗化卡住 > 20 分鐘/run","加連通性保護 --min_deg 1，\n刪邊不讓端點變孤立；回到 ~150–340 秒"],
 ["10 run 波動大，單組比較不可靠","成對 t 檢定 + Wilcoxon + Holm 校正，\n10 run 共用 mask seed"],
 ["毒全部任務時，遺忘訊號被 LA 下降掩蓋","遺忘隔離：前面任務乾淨訓練，\n只毒最後一個任務"],
 ["ACM 官方下載連結失效；官方 LCC 腳本是\n純 Python O(N·E)，大圖要數小時","改用有效鏡像（lfs.aminer.cn）；\nLCC 改 scipy 向量化，輸出相同、秒級完成"]]
add_table(s,0.6,1.3,12.1,5.5,data,col_w=[6.3,5.8],fs=12.5,header_fs=14)
notes(s,"這頁是實驗方法本身遇到的五個困難。第一個是概念上的陷阱：攻擊讓 AP 掉下來，很容易直接說「造成遺忘」，但這是錯的；解法就是前面說的 LA/AF 拆解。第二個是工程困難：TGA 刪邊會製造大量孤立節點，每個任務多達兩百到九百多個，讓 TACO 的 pygsp 頻譜粗化卡住，一個 run 要超過二十分鐘；我診斷出是孤立點造成的，加了連通性保護，刪邊時不讓任何端點度數掉到零，時間就回到正常。第三個是統計可靠度：10 次重複波動不小，所以用成對 t 檢定加 Wilcoxon，再做 Holm 校正。第四個最關鍵：毒所有任務時，遺忘的微弱訊號會被 LA 下降蓋掉，所以設計了遺忘隔離實驗——前面任務乾淨訓練，只毒最後一個任務。第五個是補 ACM 資料集時遇到的：官方的下載連結已經失效，我找到有效的鏡像；另外官方的最大連通元件腳本是純 Python，在大圖上要跑好幾個小時，我改成 scipy 向量化版本，輸出完全相同但秒級完成，這只是前處理加速，不影響 TACO 模型本身。")

# ---------- 5: Main results ----------
s=add_title_only("Kindle 主結果：乾淨評估下，沒有攻擊造成遺忘")
data=[["實驗","AP","Δ AP","AF","Δ AF","遺忘?"],
 ["clean","81.65","—","3.14","—","—"],
 ["隨機","81.47","−0.18","2.94","−0.20","否"],
 ["T-SPEAR","81.39","−0.26","3.40","+0.26","否"],
 ["LoReTTA","81.52","−0.12","3.18","+0.05","否"],
 ["TGA","80.82","−0.83*","3.11","−0.03","否"],
 ["MemFreeze","81.54","−0.10","3.10","−0.04","否"]]
add_table(s,0.5,1.5,6.2,4.4,data,col_w=[1.5,0.9,1.0,0.9,1.0,0.9],fs=12.5,header_fs=12,highlight_rows={5:LTBLUE})
s.shapes.add_picture(FIG+"main_results.png",Inches(6.9),Inches(1.4),width=Inches(6.1))
txt(s,0.5,6.1,12.3,1.1,[
 ("五組 AF 都沒有顯著上升 → 沒有邊層面攻擊能讓 TACO 遺忘。",0,15,True,DK),
 ("唯一顯著拉低 AP 的 TGA（−0.83*），完全來自 LA 下降、AF 持平 → 是「學得差」不是「遺忘」。",0,13,False,GREY)])
notes(s,"這是 Kindle 的主結果，在乾淨圖上評估。看 AF 這一欄：五組相對 clean 的變化都不顯著，沒有一個打星號，代表沒有任何攻擊讓遺忘指標上升。右邊長條圖藍色是 AP 變化、橘色是 AF 變化，橘色幾乎貼著零線。唯一真的把 AP 拉低而且顯著的是 TGA，掉了 0.83；但它的 AF 是持平甚至微降的，掉的全是 LA——也就是 TGA 讓模型一開始就學得差，而不是學完後忘記。這印證了方法論：AP 下降不等於遺忘。這一頁基本回答了研究主問題：在 10% 預算下，邊層面投毒打不動 TACO 的抗遺忘能力。")

# ---------- 6: Budget ----------
s=add_title_only("補充實驗一：加大預算也不會造成遺忘")
s.shapes.add_picture(FIG+"budget_sweep.png",Inches(0.7),Inches(1.5),width=Inches(8.4))
txt(s,9.3,1.7,3.6,5,[
 ("做法",0,16,True,BLUE),
 ("把最強的 TGA 與最隱蔽的 LoReTTA，預算從 10% 一路掃到 100%。",0,13,False,DK),
 ("觀察",0,16,True,ORANGE),
 ("AP / LA 隨預算單調下降，",0,13,False,DK),
 ("但 AF 不升反降（TGA 3.14→2.48、LoReTTA →1.66）。",0,13,True,ORANGE),
 ("推論",0,16,True,GREEN),
 ("預算越大只是讓模型越學不好，能被遺忘的反而更少。沒有任何預算逼出遺忘。",0,13,False,DK),
])
notes(s,"有人會問：是不是預算太小才沒效果？所以我們做了預算掃描，把 TGA 和 LoReTTA 的每任務預算從 10% 一路加到 100%。左圖是 AP，隨預算單調下降，符合預期。但關鍵是右圖 AF——它不但沒上升，反而往下掉，TGA 從 3.14 掉到 2.48，LoReTTA 更掉到 1.66。推論很直接：預算越大，模型一開始就被干擾到學不好，LA 掉得越多，「學得好、後來才忘」能發生的空間就越小，AF 自然更低。結論是：不管給多少預算，邊層面投毒都不會製造遺忘。")

# ---------- 7: Forgetting isolation (Kindle) ----------
s=add_title_only("補充實驗二：遺忘隔離——Kindle 逼出唯一的遺忘訊號")
s.shapes.add_picture(FIG+"forgetting.png",Inches(0.6),Inches(1.5),width=Inches(7.6))
data=[["設定 (毒 task4)","ΔAF","ΔLA"],
 ["T-SPEAR / LoReTTA / MemFreeze","≈0","≈0"],
 ["TGA（梯度）","+0.17*","−0.14*"],
 ["TGA-forget（對準舊任務）","+0.11","−0.02"]]
add_table(s,8.5,1.7,4.4,1.9,data,col_w=[2.6,0.9,0.9],fs=11,header_fs=11,highlight_rows={2:LTBLUE})
txt(s,8.5,3.9,4.4,3,[
 ("做法：前面任務乾淨訓練，只毒最後一個任務，分離「學不好」與「學完被忘」。",0,13,False,DK),
 ("梯度攻擊逼出 Kindle 上唯一統計顯著的遺忘訊號（AF +0.17*，LA 只掉 0.14）。",0,13,True,GREEN),
 ("但量極小（相對~5%），遠非災難性；刻意的遺忘導向變體也無法放大。下一頁檢驗它是否跨資料集成立。",0,13,False,GREY),
])
notes(s,"這組是最有意思的。設計動機是：既然毒全部任務會讓遺忘訊號被 LA 下降蓋掉，那就讓前面四個任務乾淨學好，只毒最後一個任務，再回頭測全部任務。這樣任何舊任務的掉分，就只能是真正的跨任務遺忘。結果：啟發式的三個攻擊都量不到遺忘。但梯度攻擊 TGA 在這個隔離設定下逼出了 Kindle 上唯一統計顯著的遺忘訊號，AF 上升 0.17、通過校正顯著，而 LA 只掉 0.14——這是真正的遺忘，不是學不好，驗證了「先學好再攻擊」的設計。但必須誠實說兩件事：第一，量極小，相對只有約 5%，文獻裡的災難性遺忘動輒幾十分，差兩個數量級；第二，我做了對準舊任務節點的「遺忘導向」變體想放大它，結果反而更弱、不顯著。下一頁我們檢驗：這個微小訊號到第二個資料集還在不在。")

# ---------- 8: ACM cross-dataset ----------
s=add_title_only("跨資料集驗證：ACM 上連這個微小訊號都消失")
s.shapes.add_picture(FIG+"acm_vs_kindle_forgetting.png",Inches(0.5),Inches(1.4),width=Inches(7.7))
data=[["ACM（毒 task9）","ΔAF","p 未校正 (t / W)"],
 ["clean（AF=9.41）","—","—"],
 ["T-SPEAR","−0.06","0.81 / 0.63"],
 ["LoReTTA","+0.19","0.39 / 0.49"],
 ["TGA（梯度）","+0.06","0.79 / 0.85"],
 ["MemFreezing","−0.11","0.59 / 0.63"]]
add_table(s,8.4,1.5,4.5,2.6,data,col_w=[2.1,0.9,1.5],fs=11.5,header_fs=11.5,highlight_rows={4:LTBLUE})
txt(s,8.4,4.3,4.5,2.8,[
 ("做法：ACM（10 任務、4 類），前 9 個任務乾淨，只毒 task 9；其餘設定同 Kindle。",0,12.5,False,DK),
 ("四個攻擊 ΔAF 全在 ±0.2 內、p 全 ≫ 0.05；Kindle 上唯一顯著的 TGA 訊號（+0.17*）在 ACM 不複製（+0.06）。",0,12.5,True,GREEN),
 ("p 為未校正值；4 個攻擊聯合 Holm 校正後全為 1.00。ACM 的 clean AF（9.41）高且波動大（±5），但攻擊動不了它。",0,12.5,False,GREY),
])
txt(s,0.5,5.6,7.7,1.4,[
 ("→ 該訊號是 Kindle 特有、脆弱的，不是跨資料集穩健的攻擊效果；TACO 的抗遺忘能力在第二個資料集上同樣成立，而且更乾淨。",0,13,True,DK)])
notes(s,"為了確認結論不是 Kindle 單一資料集的偶然，我把遺忘隔離實驗搬到 TACO 原論文的第二個資料集 ACM。ACM 有 10 個任務、4 個類別，比 Kindle 更長；設定一樣：前面 9 個任務乾淨訓練，只毒最後一個任務 task 9，乾淨圖上評估，十次重複，成對檢定。結果很乾淨：四個攻擊的 AF 變化都在正負 0.2 以內，表上列的是未校正的 p 值，全部遠大於 0.05；四個攻擊聯合做 Holm 校正之後則全部是 1.0，沒有任何一個顯著。最重要的是——Kindle 上唯一顯著的 TGA 遺忘訊號，AF 加 0.17 打星號，到 ACM 只剩加 0.06，p 值 0.79，完全不複製。左圖灰色是 Kindle、藍色是 ACM，誤差棒是 95% 信賴區間，都跨過零線。推論：那個 Kindle 上的微小訊號是資料集特有、脆弱的，不是跨資料集穩健的攻擊效果。另外要誠實補充：ACM 的 clean AF 有 9.4，比 Kindle 高，而且 run 與 run 之間波動大到正負 5，所以我們一定要用成對檢定，同一組 mask 下比較，才有辦法偵測微小差異；即使如此也沒有偵測到。結論：TACO 對邊層面投毒的抗遺忘能力，在第二個資料集上同樣成立。")

# ---------- 9: Conclusion ----------
s=add_title_only("實驗結論與下一步")
txt(s,0.6,1.25,12.2,5.8,[
 ("結論",0,19,True,BLUE),
 ("五個邊層面攻擊（含白箱梯度 TGA、記憶導向 MemFreezing）都無法對 TACO 造成災難性遺忘。",0,15,True,DK),
 ("TGA 是 Kindle 上唯一顯著拉低 AP 的攻擊，但傷害來自 LA（學得差）不是 AF（遺忘）——「AP 下降 ≠ 遺忘」。",1,13,False,DK),
 ("加大預算只讓模型學得更差；遺忘隔離下才逼出 Kindle 上唯一的微量遺忘訊號（AF +0.17*，非災難性）。",1,13,False,DK),
 ("ACM 驗證：四個攻擊都量不到顯著遺忘，Kindle 的微小訊號不複製 → 結論跨資料集成立。",1,13,True,GREEN),
 ("為什麼 TACO 這麼抗？",0,17,True,ORANGE),
 ("同類鄰居間有冗餘邊；拓撲感知粗化把節點併成 super-node，稀釋單條邊的影響；reservoir 重放持續補強舊任務。",1,13,False,DK),
 ("下一步",0,17,True,GREEN),
 ("攻擊應針對「粗化階段」（拆開 / 錯併 super-node），或改採特徵 / 標籤層面投毒；補 DBLP（第三個資料集）與 link prediction 評估。",1,13,False,DK),
])
notes(s,"總結。第一，主結論：五個邊層面的攻擊，包括理論最強的白箱梯度 TGA 和記憶導向的 MemFreezing，都無法對 TACO 造成災難性遺忘。TGA 在 Kindle 上雖然唯一顯著拉低 AP，但傷在 LA 不在 AF；加大預算只會讓模型學得更差；只有在遺忘隔離設定下才逼出 Kindle 上唯一的微量遺忘訊號。第二，ACM 驗證：同樣的遺忘隔離設定下，四個攻擊都量不到顯著遺忘，Kindle 上那個微小訊號沒有複製，所以結論跨資料集成立，而且在 ACM 上更乾淨。第三，為什麼 TACO 這麼抗：節點在同類鄰居間有冗餘邊，拓撲感知粗化把節點併成 super-node 稀釋單條邊的影響，reservoir 重放又持續補強舊任務。第四，下一步：要真正打動 TACO，攻擊不該停在邊層面，而應針對粗化階段，或改走特徵和標籤層面的投毒；另外還可以補 TACO 原論文的第三個資料集 DBLP，以及 link prediction 的評估。整份研究所有結果都誠實呈現，包括 Kindle 上那個微小、但在 ACM 不複製的遺忘訊號。")

# drop the template's blank starter slide (relationship too, so no orphan part)
lst=prs.slides._sldIdLst
first=list(lst)[0]
prs.part.drop_rel(first.rId)
lst.remove(first)

prs.save(OUTDIR+"TACO_投毒穩健性_報告.pptx")

# export speaker notes
lines=["# TACO 投毒穩健性報告 — 講稿（搭配投影片）\n"]
for i,sl in enumerate(prs.slides):
    lines.append(f"\n## 投影片 {i+1}：{sl.shapes.title.text}\n\n{sl.notes_slide.notes_text_frame.text.strip()}\n")
open(OUTDIR+"講稿.md","w").write("\n".join(lines))
print("slides:",len(prs.slides))
