# 進度筆記：困難與解決方案

日期：2026-11-13

## 1. 研究目標

- CGL 基底：TACO（拓樸感知圖粗化的持續圖學習框架）。
- 攻擊基底：T-SPEAR、LoReTTA，這兩種原本都是針對連續時間動態圖（CTDG）連結預測的投毒攻擊。
- 目的：把兩種攻擊改造成能用在 TACO 上，並測試它們能否造成災難性遺忘。
- 預期呈現三組結果：原始 TACO、TACO 被改良版 T-SPEAR 攻擊、TACO 被改良版 LoReTTA 攻擊。

## 2. 目前完成項目

| 項目 | 狀態 |
|---|---|
| 找到三篇論文的官方程式碼並閱讀 | 完成 |
| 下載 Kindle 資料集（101MB） | 完成 |
| 建立 Python 3.12 + PyTorch（CUDA）環境 | 完成 |
| Kindle 前處理腳本（DGL-free 移植） | 完成，已實際執行（見第 5 節） |
| GCN / GAT / GIN 骨幹模型（DGL-free 移植） | 完成，已通過形狀測試 |
| TACO 粗化（RePro）、合併圖、NFP、訓練流程 | **未完成** |
| 改良版 T-SPEAR / LoReTTA | **未完成** |
| 實驗與結果 | **未完成** |

## 3. 遇到的困難與解決方案

### 3.1 找不到攻擊論文的官方程式碼
- 困難：用 GitHub 搜尋 T-SPEAR、LoReTTA 都找不到。原因是 T-SPEAR 的 repo 名稱是 `T-spear-shield`，而 LoReTTA 和一篇同名的 LLM 微調方法（LoRETTA）撞名。
- 解決：改用網路搜尋，從論文頁面找到作者附上的連結：`wooner49/T-spear-shield`、`ansh997/LoReTTA`。

### 3.2 TACO 官方程式碼無法直接執行，且有 bug
- `src/train.py` 中使用 `else if`，這在 Python 是語法錯誤，所以原檔無法執行。
- `best_bac` 從來沒有被更新，`valid_bac > best_bac` 幾乎每個 epoch 都成立，所以實際上存的是「最後一個 epoch」而不是「驗證集最佳」的模型。
- `coarsening_utils.matching` 使用 `list.pop(0)`，時間複雜度是 O(M²)，邊一多就很慢。
- `coarsen()` 每個任務都做一次 `eigsh` 特徵分解，但結果 `A` 在 `repro()` 中沒有被用到，是多餘的計算。
- GIN 沒有 `return_hidden` 屬性，所以 TACO 用 GIN 時拿不到隱藏表示。
- 解決：移植時修正上述問題，並在程式碼註解中記錄與原版的差異。

### 3.3 套件版本太舊
- 困難：TACO 需要 Python 3.8、PyTorch 1.12.1、DGL 0.9.1、pygsp。DGL 已停止積極維護，和新版 PyTorch / Python 3.12 不相容。另外這台機器的 sudo 需要密碼，無法裝系統套件。
- 解決：
  - 用 `uv` 在專案內建立虛擬環境，不需要 sudo。
  - 把 TACO 會用到的圖操作改寫成純 PyTorch / scipy 實作，用 `edge_index` 加稀疏矩陣取代 DGL graph，自己實作 GraphConv（norm='both'）、GATConv、GINConv(mean)。

### 3.4 資料集取得
- Kindle：README 給的 jmcauley 連結已失效，後來在 `mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/metaFiles2/` 找到 `meta_Kindle_Store.json.gz`（101MB）。
- ACM：`lfs.aminer.org/.../acm.v9.zip` 會導向一個只有 4,993 bytes 的頁面，連結已失效，**尚未解決**。
- DBLP：`dblp.v13.7z` 約 2.5GB，還沒下載。
- 目前先只用 Kindle（也是 TACO 論文的第一個資料集）。

### 3.5 硬體限制
- RTX 3050 Laptop（4GB VRAM）、11GB RAM、WSL2 Ubuntu 24.04。
- 對策：全部用 full-batch 小模型（hidden=48，和 TACO 預設相同）。若之後換成較大的資料集，可能要改用 CPU 粗化或分批處理。

### 3.6 攻擊原本的設定和 CGL 不一致（尚待設計）
- T-SPEAR / LoReTTA 針對的是 **CTDG 上的連結預測**：每條邊有連續時間戳，受害模型是 TGN、TGAT 這類時序 GNN。
- TACO 針對的是 **以時間切分的快照圖序列上的節點分類**：每個任務是一年的圖，受害模型是 GCN / GAT / GIN。
- 兩篇攻擊論文的四個不可察覺約束（預算、時間分布、端點範圍、單一節點擾動上限）都需要重新定義到「任務 / 快照」的層級。
- 兩份官方攻擊程式碼也有移植上的障礙：
  - T-SPEAR 的 `add_perturbations` 中有 `false` / `none`（小寫），是 Python 錯誤；`df.append` 在 pandas 2 已移除。另外它需要預先訓練好的 TGN 代理模型檔。
  - LoReTTA 把資料路徑寫死為 `/raid/t2/TGN_adv/...`，需要改成可設定的路徑。

### 3.7 開發過程中斷（需要說明）
- 寫 TACO 粗化模組（`taco/coarsening.py`）時，AI 助手（Claude Code）的回應被它自己的安全機制中途攔截，整個回應被撤回，檔案也沒有寫進磁碟。
- 之後依照該機制的指示，助手沒有再重新產生被攔截的內容，也決定不繼續實作攻擊部分。
- 對後續的影響：TACO 粗化模組和兩個改良版攻擊需要另外完成，可以自行撰寫，或在新的工作階段中處理。

## 4. 後續工作

1. 完成 TACO 主框架：RePro 粗化、combine_graph、NFP reservoir buffer、訓練與評估（指標：AP、AF；BACC、F1）。
2. 先重現原始 TACO 在 Kindle 上的結果，和論文數字對照，確認移植正確。
3. 定義 CGL 版本的威脅模型與不可察覺約束，再實作兩種改良版攻擊。
4. 跑三組實驗（clean / T-SPEAR / LoReTTA），每組多個 seed，整理成表格和圖。
5. 評估是否補上 ACM / DBLP 資料集。

## 5. Kindle 前處理結果



執行環境：Python 3.12.3、PyTorch 2.15.0+cu132（CUDA 可用）。商品數 491,670，詞彙 473 維，6 個類別：

`Religion & Spirituality`, `Children's eBooks`, `Health, Fitness & Dieting`, `Science Fiction & Fantasy`, `Business & Money`, `Romance`

| 任務（年份） | 節點數（LCC） | 新節點 | 無向邊 | 新節點類別分布 |
|---|---|---|---|---|
| 0（≤2012） | 2,837 | 2,837 | 10,542 | [1728, 74, 92, 320, 108, 515] |
| 1（2013） | 5,549 | 4,639 | 13,795 | [1634, 484, 302, 765, 198, 1256] |
| 2（2014） | 13,100 | 9,968 | 38,205 | [2536, 710, 967, 1577, 959, 3219] |
| 3（2015） | 21,200 | 13,357 | 72,215 | [3020, 1076, 815, 1976, 1192, 5278] |
| 4（2016） | 18,431 | 7,649 | 50,123 | [1752, 397, 388, 1242, 656, 3214] |

每個任務的新節點依 3 : 2 : 5 切成 train / valid / test，共產生 10 組 seed 的 mask。

注意：nltk 的 punkt 分詞模型沒有安裝，腳本自動改用 regex 分詞，詞彙表可能和原論文略有差異；之後重現 TACO 結果時需要一併確認。
