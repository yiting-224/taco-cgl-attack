# 攻擊實驗設計文件

日期：2026-11-13（T-SPEAR 部分 2026-11-14 補）　狀態：T-SPEAR 已設計並實作，LoReTTA 待補

本文件分成兩部分：

- **第 1–3 節（攻擊設計）**：T-SPEAR 的 CGL 版本已填入，待與指導教授確認；LoReTTA 部分仍待撰寫。
- **第 4–5 節（評估與防禦對照）**：已填入，和攻擊如何產生無關，只要求攻擊資料符合第 6 節的介面。

T-SPEAR / LoReTTA 都是已發表（AAAI 2024 / 2026）且附官方程式碼的投毒攻擊，本研究把它們移植到 TACO，目的是量測 CGL 的穩健性並發展防禦。

---

## 1. 威脅模型

本節描述 T-SPEAR CGL 版本採用的威脅模型；LoReTTA 沿用同一套，差異另於第 3 節說明。

- **攻擊者知道什麼**：灰箱。知道 TACO 演算法、骨幹是 GCN、超參數，以及各任務的圖（邊與節點特徵）。這和 T-SPEAR 原設定一致：攻擊者不知道受害模型的權重，而是自己訓練一個**代理模型**。
  - 標籤與 mask：T-SPEAR 用代理模型的預測，不用真實標籤。我們也以代理模型的預測為準。代理訓練用固定的 `mask_seed_0`（見第 3 節），不碰 10 個 run 各自的 mask，避免洩漏受害者的切分。
- **能修改哪些任務**：預設攻擊任務 1–4（和隨機對照同一組，方便直接比較）。任務 0 可選擇性納入。攻擊者只「加邊」，和 T-SPEAR 一樣，不刪邊、不改節點特徵、不改標籤。限定在訓練階段的圖；評估用的圖依第 4.3 節決定。
- **預算**：每個任務 k_t = round(rate · |E_t|) 條**無向邊**，|E_t| 是該任務去重後的無向邊數。分母與隨機對照完全相同，兩者可逐任務對比。預設 rate = 0.1。
- **攻擊目標**：同時追求 AP 下降與 AF 上升（災難性遺忘）。機制是：在任務 t 注入會誤導訊息傳遞的邊，破壞 t 當下學到的表示；這個被汙染的表示經由 TACO 的粗化進入記憶，影響後續任務 → 造成遺忘。

## 2. 四個不可察覺約束在快照圖設定下的對應

| 原始約束 | CTDG 原始定義（T-SPEAR 官方碼對應處） | 快照圖設定下的對應 | 第 4.4 節對應的檢查 |
|---|---|---|---|
| 預算 | 注入邊數 = ptb_rate · \|df\|（`attacker.py` `tot_num_ptb`） | 每任務 round(rate · \|E_t\|) 條無向邊 | 邊數變化比例 |
| 時間分布 | 每個 batch 用 KDE 擬合該 batch 時間戳再抽樣（`kde.fit(rows.time)`） | 快照內沒有更細的時間戳；對應為「注入邊只放進它被編列預算的那個任務快照」，維持各任務邊數比例不被破壞 | 各任務邊數比例、新舊節點邊的比例 |
| 端點範圍 | 候選端點只取該 batch 活躍的 src/dst 集合（`row_src_set`、`row_dst_set`） | 候選端點只取任務 t 當下圖中的節點；可選再限定在新節點（`new_nodes_mask`） | 端點所屬年份分布 |
| 單節點擾動上限 | Hungarian 配對 `linear_sum_assignment` 把擾動分散，避免重複用同一個節點 | 直接設「每個節點新增邊數上限 cap」，用貪婪選擇在加邊時強制執行（見第 3 節） | 每個節點被改動的邊數最大值與分布 |

快照圖內沒有連續時間戳，只有「年份」粒度（見 `kindle-data-preprocessing/1-build_graph.py`：每條邊連接當年新書與 ≤ 當年的相關書）。因此「時間分布」約束退化為「注入邊不跨任務、各任務邊數比例維持」。

參考位置：`../ref/T-spear-shield/tatk/attacker.py`、`../ref/LoReTTA/DyGLib/attack_data.py`。

## 3. T-SPEAR 的最小改動與理由

T-SPEAR 原本針對 **CTDG 連結預測**：用預訓練的 TGN 代理模型，對每個 batch 用 itertools.product 列出候選 (src, dst)，以代理模型的**連結機率**打分，選機率**最低**（最不可能、但仍貌似合理）的邊注入，再用 Hungarian 配對分散擾動、KDE 抽時間戳與邊特徵。

移植到 TACO（快照圖節點分類）需要四項改動：

1. **代理模型：TGN 連結預測頭 → GCN 節點分類器。** 理由：TACO 的受害模型是節點分類器，沒有連結預測頭可打分。用和受害者同族的 GCN（`models.py` 的 GCN，hidden 48）當代理，對任務 t 的圖訓練（固定用 `mask_seed_0` 的 train 集，代理訓練一次），得到每個節點的類別預測與信心。
2. **邊打分：連結機率最低 → 代理預測「跨類別且雙方都高信心」。** 理由：T-SPEAR 選的是「在乾淨分布下最不該出現、但不突兀」的邊。在節點分類裡，這對應到連接**代理預測為不同類別**的兩個節點：GCN 的訊息傳遞會把不相容的鄰居訊號混進來，破壞表示（這是結構投毒對 GCN 的既有機制）。在所有跨類別候選中，優先選**雙方信心都高**的 (u,v)：兩端各自看起來是乾淨、典型的節點（端點不突兀），但邊本身把兩個互斥的高信心類別接在一起，最具破壞性。打分 s(u,v) = conf(u)·conf(v)·1[ŷ_u ≠ ŷ_v]。
   - 這版用代理預測，不用真實標籤，忠於 T-SPEAR 的灰箱設定。另提供一個用真實標籤的上界變體（`--use_true_labels`）作對照，不是主結果。
3. **候選規模與 Hungarian → 候選池 + 貪婪的 per-node cap。** 理由：任務動輒上萬節點，完整 product（如任務 3 約 2×10⁸ 對）不可行；T-SPEAR 本身也靠分 batch 縮小。我們改成：每任務抽一個候選池（隨機節點對，過抽 `--pool_factor` 倍），打分後**貪婪**由高分往下選，選到的邊若會讓任一端點的新增邊數超過 cap 就跳過。這直接實現「單節點擾動上限」約束，也等價於 Hungarian 想達到的分散效果。cap 預設為「平均每節點新增邊數」的數倍，可調。
4. **輸出格式**：符合第 6 節。KDE 抽時間戳 / 邊特徵在此退化：快照內無連續時間戳，Kindle 邊也沒有邊特徵，故這兩步省略，僅保留「邊放進正確任務」。

### 3b. LoReTTA 的最小改動與理由

LoReTTA（AAAI 2026，`../ref/LoReTTA/`）原本也針對 **CTDG 連結預測**，但和 T-SPEAR 不同的是它**不需要代理模型**（low-resource、surrogate-free），而是兩階段的結構投毒：

1. **稀疏化（remove）**：`preprocess_data/sparsify_data.py` 的 `EL_sparsify`。用時間 PageRank / 結構重要度（`strategy` 可為 `tpr_remove`、`pagerank`、`degree`、`ts_tpr_remove_TER` 等）把邊排序，移除最重要的前 `(1-upto)` 比例。核心想法是**刪掉高影響力的邊**，直接破壞有用的結構。
2. **替換（replace）**：`hh_attack_data*.py` 的 `add_negative_samples`。用被刪邊端點的度數缺額，透過 **Havel-Hakimi 度數保持圖**（`nx.*havel_hakimi_graph`）+ 時間窗取樣（`TemporalSampler`）重新接線，加回**數量相同**但連到不同、且原本不存在的 (u,v) 的邊。因為度數序列與時間分布都被保持，所以在「度分布」「時間分布」兩個不可察覺軸上幾乎不留痕跡，但實際連通性被打亂。

移植到 TACO（快照圖節點分類）需要四項改動：

1. **移除階段的重要度：時間邊排序 → 快照內的 PageRank 邊重要度。** 理由：TACO 的快照在單一任務內沒有更細的時間戳（只有年份粒度，見第 2 節），`ts_tpr_remove_*` 這類 timestamp 級策略無法對應。退化為 `EL_sparsify` 本身就提供的靜態結構策略：在任務 t 去重後的無向圖上算 PageRank，每條邊打分 s(u,i)=PR(u)+PR(i)，移除分數最高的前 k 條。這忠於「surrogate-free、刪高影響力邊」的核心。
2. **替換階段：Havel-Hakimi + 時間窗 → 度數保持的 stub 重接線（configuration model）。** 理由：HH 圖加上 `create_node_mapping` 的淨效果，就是「讓每個被刪邊的節點，用**相同的度數缺額**重新接到別的節點」。在快照上我把它實作成等價、而且更直接保證度數守恒的做法：把每個端點依其被刪邊數放入 stub 清單，洗牌後兩兩配對，拒絕自環、已存在邊、重複邊，必要時重試。因為刪了 k 條無向邊 → 總 stub = 2k（偶數），每個節點恰好「失去 d 條、補回 d 條」，**全域度分布精確保持**。時間窗約束在快照上自動滿足：同任務的節點本就共享該任務的時間切片，只在任務內重接線即不跨任務。
3. **surrogate-free，不用標籤。** 和 LoReTTA 一致：移除與替換都只用結構（PageRank、度數），不訓練代理、不看標籤。對節點分類造成的傷害是**附帶效果**：被刪的高 PageRank 邊多半是連接樞紐的同類邊（對分類有用），補回的隨機重接線在多類別圖上大多會變成跨類別邊，兩者合起來破壞訊息傳遞。這也是 LoReTTA 和 T-SPEAR 的關鍵差異——T-SPEAR 只加邊、會抬高度數（可被偵測），LoReTTA 刪＋補、度數守恒（更隱蔽），而且真的刪掉了有用結構。
4. **預算與輸出**：每任務移除 k = round(rate · |E_t|) 條、再補回同樣 k 條（淨邊數不變），分母與 T-SPEAR、隨機對照相同，三者可逐任務對比。輸出符合第 6 節：`perturbation_log` 同時記 `removed`（被刪的 k 條）與 `added`（補回的 k 條）。


### 3c. Temporal Dynamics-Aware（TGA / TD-PGD，Sharma et al. KDD 2023）的最小改動與理由

這篇針對**離散時間動態圖（DTDG）**，正好是 TACO 的快照設定。兩個貢獻：(1) **TDAP 約束**——每個快照的擾動量 ≤ ε·dA_t，dA_t = ‖A_t − A_{t-1}‖ 是相鄰快照的結構變化量，讓擾動「混進」自然演化、不破壞演化趨勢；(2) **TGA / TD-PGD**——用受害模型的**梯度**挑選最能增加下游損失的邊翻轉（白箱），TGA 是貪婪版、TD-PGD 是投影梯度版。同時在連結預測與節點分類上測過。

移植到 TACO（快照圖節點分類）需要三項改動：

1. **TDAP 預算在 TACO 上退化為每任務預算。** 理由：實測 TACO 的快照是**邊不重疊的增量切片**（相鄰任務共享邊 = 0，見 progress_notes 第 13 節），所以 dA_t = ‖A_t − A_{t-1}‖ = |E_t| + |E_{t-1}|，TDAP 給的預算與 |E_t| 同階、沒有鑑別度。為了和 T-SPEAR / LoReTTA / 隨機**同預算直接比較**，主實驗用 k_t = round(rate·|E_t|)（預設 rate 0.1）；另提供 `--eps` 跑真正的 TDAP 預算 k_t = round(ε·dA_t) 作對照。
2. **梯度導引選邊（TGA）：受害模型梯度 → GCN 代理的損失梯度。** 理由：直接對 TACO 全管線（粗化 + reservoir）求邊梯度很複雜；用與受害者同族的 GCN 代理（hidden 48，訓練同 T-SPEAR）。把每條候選邊（所有既有邊供「刪」、取樣的非邊池供「加」）接上一個連續權重 w，前向用 `GraphConv(..., edge_weight=w)`，對節點分類損失反傳得 dL/dw。翻轉打分：既有邊取 −dL/dw（dL/dw<0 代表刪掉會抬高損失）、非邊取 +dL/dw（>0 代表加上會抬高損失），取分數最高的前 k_t 條翻轉。**這是本攻擊和前兩者的關鍵差異：用損失梯度挑「最傷」的邊，而非啟發式分數（T-SPEAR 用信心、LoReTTA 用 PageRank）。**
3. **可加可刪、白箱用標籤。** TGA 原本是白箱、用下游任務損失（真實標籤）。攻擊者投毒的是訓練資料、TACO 本就用訓練標籤，所以代理也用 `mask_seed_0` 的 train 標籤算損失，忠於白箱設定。輸出符合第 6 節，`perturbation_log` 同記 `added` 與 `removed`。

### 3d. MemFreezing（Dai et al., ICML 2025）的最小改動與理由

MemFreezing 針對**記憶型 TGNN**：注入假節點／邊，把受害節點的 **memory 推進「凍結」狀態**（更新趨近停滯），汙染會長時間持續並沿圖擴散，且攻擊者只有**有限的未來知識**（看不到未來互動）。

TACO 沒有 per-node memory 模組，但 DYGRA 透過 (a) reservoir 緩衝、(b) 拓撲感知粗化併成的**持久 super-node** 把資訊帶到後續任務。真正把資訊帶過去的是**持久節點**（在後面快照還會出現的舊節點）。移植需要四項改動：

1. **目標：持久、高影響力節點。** 選「非 new_nodes_mask 的舊節點」中**度數最高**者（最可能被放進 reservoir / 在粗化裡居中，而且一定會在後續任務重現）。「有限未來知識」= 只用任務 t 自己的圖來選目標與下手。
2. **凍結機制（結構化）：** 對每個目標節點 v，**集中**注入許多條邊，連到（代理預測）**類別不同且分散**的節點，使訊息傳遞把 v 的鄰域平均成一個扁平、非鑑別的表示——v 的嵌入不再反映真實類別，即「凍結記憶」的結構類比。
3. **擴散：** 優先把目標連到該任務的**新節點**，把被凍結的訊號注入圖中最新的部分，而這正是會被帶進下一個任務的部分。
4. **預算與集中度：** 總預算 k_t = round(rate·|E_t|)（同前三組可比），分配到前幾個目標、每個目標上限 `--cap`（預設 30，刻意調大）。**集中**是「凍結」的關鍵——與 T-SPEAR 的稀疏散佈、LoReTTA 的度數保持正好相反。這版只加邊、用代理預測挑跨類別鄰居（灰箱），`perturbation_log` 記 `added`。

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
| 第 1–3 節 T-SPEAR + 3b 節 LoReTTA 攻擊設計 | 研究者 + 指導教授 | 完成 |
| 攻擊實作（`attacks/tspear_cgl.py`、`attacks/loretta_cgl.py`，輸出第 6 節格式） | 研究者 | 完成，10-run 主實驗見 progress_notes 第 11–12 節 |
| 攻擊實作（`attacks/tdga_cgl.py` TGA、`attacks/memfreeze_cgl.py` MemFreezing） | 研究者 | 完成，10-run 主實驗見 progress_notes 第 13 節 |
| `train.py` 加 `--data_dir`、`--eval_data_dir`、`--defense` | Claude | 完成，已通過回歸與冒煙測試（見 progress_notes 第 9 節） |
| `scripts/check_stealth.py` | Claude | 完成 |
| `summarize_taco.py` 加成對檢定、Holm 校正、LA、`--matrix` | Claude | 完成 |
| `defense.py`（feat / emb / smooth / emb+smooth） | Claude | 完成，已用隨機對照資料做冒煙測試 |
| `scripts/make_random_perturbation.py`（同預算隨機對照） | Claude | 完成 |
| 完整實驗：隨機對照 × 4 種防禦 + clean × 4 種防禦（防禦代價），10 runs | Claude | 完成，見 progress_notes 第 10 節、`results/random_control/` |
| `--defense emb` 的 τ 掃描 | Claude | 完成，τ = 0.7 |
