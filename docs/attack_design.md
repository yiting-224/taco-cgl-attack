# 攻擊實驗設計文件

日期：2026-11-13　狀態：草稿

本文件分成兩部分：

- **第 1–3 節（攻擊設計）**：由研究者依照兩篇論文與官方程式碼撰寫，並與指導教授討論後定稿。這裡只列出待決定的問題和參考位置。
- **第 4–5 節（評估與防禦對照）**：已填入，和攻擊如何產生無關，只要求攻擊資料符合第 6 節的介面。

---

## 1. 威脅模型（待研究者撰寫）

需要回答的問題：

- 攻擊者知道什麼：TACO 的演算法？骨幹模型（GCN）？超參數？各任務的資料？訓練 / 驗證 / 測試 mask？
- 攻擊者能修改哪些任務的資料：全部、只有某些任務，或只有最新任務？
- 能修改什麼：邊、節點特徵、標籤？
- 預算如何定義：分母是哪一個量，每個任務分開算還是全部任務合計？
- 攻擊目標：讓舊任務的表現下降（遺忘），還是讓當前任務的表現下降？

參考：T-SPEAR 論文第 3 節；LoReTTA 論文的 threat model 段落。

## 2. 四個不可察覺約束在快照圖設定下的對應（待研究者撰寫）

| 原始約束 | CTDG 原始定義（依論文填寫） | 快照圖設定下的對應（待定） | 第 4.4 節對應的檢查 |
|---|---|---|---|
| 預算 | | | 邊數變化比例 |
| 時間分布 | | | 各任務邊數比例、新舊節點邊的比例 |
| 端點範圍 | | | 端點所屬年份分布 |
| 單節點擾動上限 | | | 每個節點被改動的邊數最大值與分布 |

需要特別說明的地方：快照圖內沒有連續時間戳，只有「年份」這個粒度（見 `kindle-data-preprocessing/1-build_graph.py`：每條邊連接當年新書與 ≤ 當年的相關書）。

參考位置：`../ref/T-spear-shield/tatk/attacker.py`、`../ref/LoReTTA/DyGLib/attack_data.py`。

## 3. 兩種方法的最小改動與理由（待研究者撰寫）

- T-SPEAR：原本依賴 TGN 代理模型與連結預測分數，在 TACO 設定下要改成什麼？為什麼？
- LoReTTA：原本是不用代理模型的流程，哪些步驟可以直接沿用、哪些需要改？為什麼？
- 兩者共同的改動：輸出格式需符合第 6 節的介面。

---

## 4. 評估方式

### 4.1 實驗組

| 組別 | tag | 說明 |
|---|---|---|
| Clean | `_official` | 已完成：F1-AP 81.65 ± 0.23、F1-AF 3.14 ± 0.15、BACC-AP 77.00 ± 0.53、BACC-AF 2.35 ± 0.64 |
| T-SPEAR（改良版） | `_tspear_<設定>` | 待實作 |
| LoReTTA（改良版） | `_loretta_<設定>` | 待實作 |
| 同預算隨機對照 | `_random_<設定>` | 兩篇論文都有的基本對照，用來區分「攻擊策略的效果」和「單純加入雜訊的效果」 |

所有組別都使用和 clean baseline 完全相同的設定：Kindle、GCN、DYGRA、reduction rate 0.5、buffer 200、50 epochs、`--seed 0`、mask seed 0–9（10 runs），而且**不開** `--fix_best` / `--fix_cast`。每組約 21 分鐘（RTX 3050）。

若要確認結論不受官方 bug 影響，可以在 `--fix_best 1 --fix_cast 1` 下再跑一次 clean 與兩種攻擊，作為補充結果。

### 4.2 指標

令 a[i][j] 為訓練完任務 i 後在任務 j 測試集上的分數，T = 5。

- **AP** = (1/T) Σ_j a[T−1][j]
- **AF（官方定義，主要報告）** = (1/T) Σ_j (max_i a[i][j] − a[T−1][j])
  - 注意：官方程式碼在 i < j 時也會取到 a[i][j]（模型還沒看過任務 j 的分數），所以這個 max 也包含了這些位置。
- **AF（標準定義，補充報告）** = (1/(T−1)) Σ_{j<T−1} (max_{j≤i<T−1} a[i][j] − a[T−1][j])
- 兩種定義已經實作在 `scripts/summarize_taco.py`，F1 和 BACC 都要報告。
- **F1 的種類**：官方 `utils.evaluate` 算的是 weighted F1，論文寫的是 macro F1。主要結果沿用 weighted，以便和 clean baseline 直接比較。如果需要 macro F1，要在 `evaluate` 加一個預設關閉的開關，另外回傳 macro F1，並存進 raw pkl（目前 pkl 只存純量，事後無法重算）。

### 4.3 統計比較

- 10 個 run 和 clean 共用 mask seed 與 `--seed`，所以可以做**成對比較**：第 r 個攻擊 run 對第 r 個 clean run。
- 每個指標報告：mean ± std、相對 clean 的差 Δ（含 95% 信賴區間）、成對 t 檢定與 Wilcoxon signed-rank 的 p 值。
  - n = 10 時，Wilcoxon 雙尾最小 p 約 0.002。
  - 多個攻擊設定同時比較時，用 Holm 法校正。
- 判讀標準要在跑實驗前先定好，例如：「F1-AF 上升，且成對檢定 p < 0.05，且 Δ 大於 clean 的 2 個標準差，才算攻擊造成遺忘」。
- **區分「遺忘」與「當前任務變差」**：
  - 完整報告 F1 矩陣，和 `docs/progress_notes.md` 第 6.2 節的 clean 矩陣逐格比較。
  - 分開報告兩個量：被修改任務本身的分數 a[t][t]（學習階段是否受影響），以及舊任務在之後的下降量 a[t][j] − a[T−1][j]（遺忘）。AF 上升可能來自前者，不一定代表後者。
- **評估用的圖**：TACO 評估時用的是 `g_list[test_slot]`，也就是各任務原始的圖。被修改的任務要用乾淨版還是被修改版的圖來評估，會影響結果的意義。兩種都報，哪一種作為主結果，由第 1 節的威脅模型決定。

### 4.4 不可察覺性的統計檢查

對每個任務 t，比較乾淨的 `sub_graph_{t}_by_edges` 和被修改版本。這部分只做量測，不參與擾動的產生。

| 檢查項目 | 方法 | 報告 |
|---|---|---|
| 邊數變化 | 計數 | 新增 / 刪除 / 淨變化，佔原邊數的比例 |
| 度分布 | 兩樣本 KS 檢定 | KS 統計量 D、p 值 |
| 每節點被改動的邊數 | 分布描述 | 最大值、99 百分位、受影響節點比例 |
| 端點所屬年份 | 卡方檢定（用 `node_idxs` 對應回年份） | χ²、p 值、Cramér's V |
| 端點特徵相似度（詞袋 x 的 cosine） | KS 檢定 | D、p 值 |
| 標籤同質性（同類別邊的比例） | 比例差的檢定 | 兩者的比例、差值 |
| 局部結構（平均聚類係數） | 描述統計 | 兩者數值 |

注意事項：

- 圖很大（每個任務 1 萬到 7 萬條邊），p 值很容易就非常小。所以**以效果量（D、V、比例差）為主**，p 值為輔，並事先訂好門檻，例如 D < 0.05。
- 「同類別邊的比例」和「端點特徵相似度」也是很多防禦用來偵測的訊號（見第 5 節）。如果這兩項的差異很明顯，防禦就容易奏效。這可以作為攻擊和防禦結果之間的連結。
- 已實作為 `scripts/check_stealth.py`：輸入乾淨與被修改的資料目錄，每個任務輸出一列到 `<ptb>/stealth.csv`。
  - 所有統計都在「簡單無向圖」上計算（重複邊與反向邊合併、去掉自迴圈）。官方的 Kindle 圖有重複邊，例如任務 0 的 33,478 條有向邊中有 12,394 條重複。
  - 新增與刪除的邊由兩張圖直接比對得出，**不依賴**攻擊自己寫的 `perturbation_log.pkl`。
  - 有兩種比較：圖層級（乾淨圖對被修改圖），以及邊層級（新增的邊對乾淨的邊）。邊層級比較更敏感，因為圖層級的兩個樣本大部分是重疊的。
- **檢查腳本的健全性測試**（隨機對照，rate 0.1、任務 1–4、seed 0）：新增的邊特徵 cosine 對乾淨邊 KS D = 0.38–0.43，新增邊的同質性 0.22–0.28（乾淨邊 0.90–0.93），整張圖的同質性下降約 6 個百分點，平均聚類係數從 0.30–0.38 降到 0.24–0.31。也就是說，隨機加邊在這些指標上很容易被看出來，檢查腳本確實分辨得出差異。

---

## 5. 防禦對照

### 5.1 接入點

在 `taco_official/src/train.py` 的任務迴圈中，`g = g_list[train_slot]` 之後、`update_er_buffer` 與 `combine_graph` 之前：

```
g = g_list[train_slot]
if defense.uses_filter(args):                         # 新增；--defense none 時不執行
    g, st = defense.filter_edges(g, gcl.net, train_slot, args)   # 回傳過濾後的複本，g_list 不變
er_buffer = gcl.update_er_buffer(g)
combined_g, c2n, n2c = combine_graph(g, ...)
```

評估迴圈改讀 `eval_g_list`。沒有 `--eval_data_dir` 時，它就是同一個 `g_list`，行為和官方相同。因為過濾回傳的是複本，評估用的圖不會被過濾。

- 防禦程式碼放在新檔 `taco_official/src/defense.py`，`train.py` 只加一行呼叫和參數，並標記 `# [patch]`。新增參數 `--defense`，預設 `none`，即官方行為。
- 防禦只處理「當前任務的新圖」。舊任務的資訊已經進入粗化圖 `coarsened_g`，在這裡不處理。
- 防禦只套用在訓練時。評估用的圖依照第 4.3 節的規則決定，不做過濾。
- 若攻擊包含刪邊，過濾類防禦無法把邊補回來，結果討論時要說明這點。

### 5.2 方法

| 名稱 | `--defense` | 作法 | 對應文獻 |
|---|---|---|---|
| 無 | `none` | 官方行為 | — |
| 特徵相似度過濾 | `feat` | 對每條邊算端點詞袋特徵 x 的 cosine（或 Jaccard），低於門檻 τ 的邊移除 | GCN-Jaccard（Wu et al., IJCAI 2019） |
| 嵌入相似度過濾（T-SHIELD 類比） | `emb` | 用「訓練完上一個任務的模型」算節點隱藏表示，端點 cosine 低於門檻的邊移除。任務 0 沒有先前的模型，改用 `feat` 或不過濾 | T-SHIELD 的邊過濾 |
| 嵌入過濾 + 時間平滑 | `emb+smooth` | 在上一列之外，訓練時加入平滑損失（見 5.3） | T-SHIELD 的 temporal smoothness |

**Kindle 上特徵相似度過濾的限制**（2026-11-13 實測，乾淨圖）：節點特徵是書名在 457 個詞上的詞頻。每個任務有 15–20% 的節點特徵全零，20–33% 的邊至少有一端特徵全零（這些邊沒有定義相似度，實作上一律保留）。在有定義的邊中，45–60% 的 cosine 剛好等於 0，中位數只有 0–0.24。因此 `feat` 只要 τ > 0，就會刪掉大約一半的真實邊。它只能當作參考下限，主要的防禦對照是 `emb`。

**T-SHIELD 原始作法**（依官方程式碼 `../ref/T-spear-shield/tatk/utils_train.py` 的 `robust_train_model_link_pred_v2`）：

- 邊過濾：每個 batch 用受害模型自己的連結預測分數，sigmoid 低於門檻就移除。門檻隨 epoch 以 cosine 排程從 `threshold_s=0.6` 升到 `threshold_e=0.9`。另有 `cosine` 變體，改用端點嵌入的 cosine，門檻 0.5。
- 時間平滑：對之前出現過的節點，加上損失項 −exp(−θ·Δt)·cos(h_now, h_before)，乘上係數 `temporal`；預設 θ = 0.01。

**對應到 TACO 時的差異**：

1. TACO 做節點分類，沒有連結預測頭，所以採用 T-SHIELD 的 `cosine` 變體，也就是嵌入相似度。這是最接近原作法、又不需要額外訓練預測頭的對應。
2. 原作法每個 epoch 重新過濾。在 TACO 中，過濾後要重建 `combined_g`，所以先做「每個任務過濾一次」。每個 epoch 過濾的版本列為後續選項。
3. 門檻排程：只過濾一次就沒有 epoch 排程，改成依「移除比例」或固定門檻掃描（例如 τ ∈ {0.1, 0.2, 0.3}），並報告完整曲線。

### 5.3 時間平滑項如何接進 TACO

實作時的定義（`defense.DYGRA_reservior_smooth`）：

- **對象**：粗化後的超節點。下一個任務的 combined graph 中，前 Nc 個節點正好是上一個任務粗化出來的 Nc 個超節點（`combine_graph` 把新節點接在後面）。所以平滑項作用在這 Nc 個節點上，不必再透過 `c2n` 對應回原始節點。
- **h_before**：`train.py` 在每個任務結束、做粗化前，已經算出 `node_hidden_features`。粗化矩陣 C（Nc × N）把多個節點合併成一個超節點，取 C 的二值化並逐列正規化後，h_before = C̄ · node_hidden_features，也就是每個超節點所含節點表示的平均。不需要額外的前向傳播。
- **h_now**：`observe()` 中，模型在當前 combined graph 上前 Nc 個節點的隱藏表示（會多一次前向傳播，GCN 全圖計算的成本很小）。
- **損失**：L = CE + λ · mean_j (1 − cos(h_now(j), h_before(j)))。T-SHIELD 的權重是 exp(−θ·Δt)，但在這裡每個超節點都恰好在「上一個任務」被嵌入過，Δt 全部等於 1，這個權重是常數，已經併入 λ，所以沒有 θ 參數。
- **實作方式**：在 `defense.py` 中繼承 `DYGRA_reservior`，覆寫 `observe()`，不修改 `gcl_methods.py` 原檔。`train.py` 在粗化之後呼叫 `gcl.set_reference(C, node_hidden_features)`。
- 這個平滑項的作用很接近 CGL 本身的「知識保留」正則化（例如 LwF 類方法），結果討論時可以一併說明。

### 5.4 防禦的評估

- **乾淨資料上的代價**：每種防禦都要在 clean 資料上跑一次，報告 AP / AF 相對 clean baseline 的變化。防禦不能讓沒有被攻擊時的表現明顯變差。
- **過濾的精確率與召回率**：需要攻擊輸出「新增了哪些邊」的記錄（見第 6 節），用來算被移除的邊中有多少是攻擊加入的。
- **恢復比例** = (AP_防禦 − AP_攻擊) / (AP_clean − AP_攻擊)，AF 也用同樣方式計算。
- **實驗格**：{clean, T-SPEAR, LoReTTA, random} × {none, feat, emb, emb+smooth} = 16 組，每組約 21 分鐘，共約 5.6 小時，可以分批在背景執行。

---

## 6. 攻擊資料介面（攻擊實作需滿足）

讓第 4、5 節的程式和攻擊實作分開，攻擊程式只要產生以下檔案：

```
taco_official/data/kindle_<attack>_<設定>/
├── statistics                  # 直接複製乾淨版
├── mask_seed_{0..9}            # 直接複製乾淨版（mask 不變）
├── sub_graph_{t}_by_edges      # 被修改的 DGL graph，ndata 欄位和乾淨版完全相同
└── perturbation_log.pkl        # {t: {'added': LongTensor[2, k], 'removed': LongTensor[2, m]}}
                                #   以全域 node_idxs 表示
```

- `train.py` 會新增 `--data_dir` 參數（預設 `../data/{Dataset}/`），用來讀取上面的目錄。這個改動和攻擊無關。
- 節點數、節點順序、`node_idxs`、`new_nodes_mask`、`x`、`y` 都要和乾淨版一致；若第 1 節決定也修改特徵或標籤，要另外記錄在 log 中。
- `perturbation_log.pkl` 給第 4.4 節的不可察覺性檢查，以及第 5.4 節的精確率與召回率使用。

## 7. 待辦

| 項目 | 負責 | 狀態 |
|---|---|---|
| 第 1–3 節攻擊設計 | 研究者 + 指導教授 | 待撰寫 |
| 攻擊實作（輸出第 6 節格式） | 研究者 | 待開始 |
| `train.py` 加 `--data_dir`、`--eval_data_dir`、`--defense` | Claude | 完成，已通過回歸與冒煙測試（見 progress_notes 第 9 節） |
| `scripts/check_stealth.py` | Claude | 完成 |
| `summarize_taco.py` 加成對檢定、Holm 校正、LA、`--matrix` | Claude | 完成 |
| `defense.py`（feat / emb / smooth / emb+smooth） | Claude | 完成，已用隨機對照資料做冒煙測試 |
| `scripts/make_random_perturbation.py`（同預算隨機對照） | Claude | 完成 |
| 完整實驗：隨機對照 × 4 種防禦 + clean × 4 種防禦（防禦代價），10 runs | Claude | 完成，見 progress_notes 第 10 節、`results/random_control/` |
| `--defense emb` 的 τ 掃描 | Claude | 完成，τ = 0.7 |
