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
| TACO 主框架（改用官方程式碼 + 最小修補） | 完成（2026-11-13） |
| 重現原始 TACO（Kindle, GCN, 10 runs） | 完成，見第 6 節 |
| 攻擊實驗設計文件 `docs/attack_design.md` | 部分完成：評估與防禦對照已寫；攻擊設計（第 1–3 節）待研究者撰寫（見第 8 節） |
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

1. ~~完成 TACO 主框架~~（已完成，改用官方程式碼）
2. ~~重現原始 TACO 在 Kindle 上的結果~~（已完成，見第 6 節）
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


## 6. 原始 TACO 重現結果（2026-11-13）

### 6.1 作法
- 第 3.7 節提到的中斷之後，**改用 TACO 官方程式碼**（`taco_official/`），只做讓它能執行的最小修補，不再自行重寫粗化模組。這樣也最忠於原論文。
- repo 的 commit 歷史分成三段，可以清楚對照：
  1. `d887d0a`：官方原始碼，未修改
  2. `c822617`：相容性修補，以及預設關閉的 bug 修正開關
  3. scipy 相容性修補
- 設定：Kindle、GCN、`--method DYGRA`、reduction rate 0.5、buffer 200、50 epochs、lr 0.01、hidden 48、10 runs（mask seed 0–9，`--seed 0`）。這些都是官方預設值，也和論文一致。
- 每個 run 約 2 分鐘（RTX 3050），10 runs 約 21 分鐘。

### 6.2 結果（mean ± std，10 runs，單位 %）

| 設定 | F1-AP ↑ | F1-AF ↓ | BACC-AP ↑ | BACC-AF ↓ |
|---|---|---|---|---|
| 論文 Table 1 / App. D.1 | 82.97 ± 2.05 | 4.91 ± 1.90 | 76.43 ± 2.53 | 6.31 ± 2.50 |
| **官方程式碼原樣**（本研究的 clean baseline） | **81.65 ± 0.23** | **3.14 ± 0.15** | **77.00 ± 0.53** | **2.35 ± 0.64** |
| + 修正 best-model 選擇（`--fix_best 1`） | 81.77 ± 0.35 | 2.88 ± 0.37 | 77.14 ± 0.64 | 2.01 ± 0.62 |
| + 再修正 int32 截斷（`--fix_best 1 --fix_cast 1`） | 82.25 ± 0.42 | 1.99 ± 0.46 | 77.98 ± 0.54 | 1.16 ± 0.45 |

表中的 AF 依照官方程式碼的定義計算：每個任務歷次最佳值減去最後值，再對全部 T 個任務取平均。另一種常見的標準定義只取 i ≥ j 的歷次最佳、對前 T−1 個任務平均，算出來的官方原樣 F1-AF 是 3.92 ± 0.19，詳見 `scripts/summarize_taco.py`。

各任務 F1 矩陣（官方原樣，10 runs 平均；第 i 列 = 訓練完任務 i 後，在各任務測試集上的 F1）：

| 訓練完 | T0 | T1 | T2 | T3 | T4 |
|---|---|---|---|---|---|
| 任務 0 | 90.10 | | | | |
| 任務 1 | 89.18 | 83.51 | | | |
| 任務 2 | 87.15 | 82.19 | 81.80 | | |
| 任務 3 | 85.88 | 79.95 | 80.33 | 84.32 | |
| 任務 4 | 85.59 | 78.08 | 78.45 | 82.04 | 84.07 |

### 6.3 判讀
- **AP 成功重現**：F1-AP 81.65 和論文 82.97 相差 1.3 個百分點，落在論文 1 個標準差以內；BACC-AP 77.00 甚至略高於論文的 76.43。
- **AF 比論文低**：F1-AF 3.14 對論文 4.91，BACC-AF 2.35 對論文 6.31。可能原因如下，目前尚未驗證：
  1. 論文寫的是 **macro F1**，但官方程式碼 `utils.evaluate` 算的是 **weighted F1**（`average='weighted'`），論文的 F1 數字可能來自別的版本的程式碼。
  2. 論文沒有公布 AF 的確切公式，用不同定義算出的數值不同（見 6.2 的說明）。
  3. 套件版本差異：DGL 2.4 / PyTorch 2.4，論文是 DGL 0.9.1 / PyTorch 1.12.1。
- **標準差明顯比論文小**（0.2–0.6 對 2 左右）：本研究固定了 `--seed 0` 和 mask seed；論文的 mask 產生與訓練都沒有設定 seed。
- **兩個 bug 修正都會讓 TACO 表現更好**：修正 int32 截斷後，F1-AF 從 3.14 降到 1.99。但為了忠於原論文，**後續攻擊實驗的 clean baseline 採用「官方程式碼原樣」這一列**，修正版只作為補充對照。

## 7. 本階段新增的困難與解決方案

### 7.1 DGL 安裝
- 困難：DGL 官方的 wheel 站 `data.dgl.ai` 一直 TLS 握手失敗（`SSL_ERROR_SYSCALL`）；PyPI 上的 Linux 版 DGL 只有 CPU 版。
- 解決：從 anaconda.org 的 `dglteam/label/th24_cu121` 頻道下載 `dgl-2.4.0.th24.cu121-py311` conda 套件，解壓後直接放進 venv 的 site-packages，再搭配 PyPI 的 `torch==2.4.0`（本身就是 CUDA 12.1 版）。

### 7.2 PyTorch 安裝
- 困難：從 `download.pytorch.org` 下載 NVIDIA 相依套件時反覆 TLS 斷線；另外安裝 `torchdata` 時被自動升級成不相容的 torch 2.15。
- 解決：改從 PyPI 安裝 `torch==2.4.0`，並移除 `torchdata`（TACO 不需要它）。

### 7.3 官方程式碼的其他問題（都已記錄在 commit 中）
| 檔案 | 問題 | 處理 |
|---|---|---|
| `1-build_graph.py` | 沒有 import `torch` / `dgl` | 補上 import |
| `1-build_graph.py` | 迴圈跑 `range(6)`，第 6 年沒有書，空 tensor 當 index 會崩潰 | 不修。崩潰發生在任務 0–4 都存好之後，不影響結果 |
| `3-generate_random_masks.py` | 產生了 mask 卻沒有存檔，`train.py` 讀不到 | 補上存檔，並固定 seed |
| `train.py` | `else if` 語法錯誤 | 改成 `elif` |
| `train.py` | `best_bac` 從不更新，實際存的是最後一個 epoch | 加開關 `--fix_best`，預設關閉 |
| `utils.py` `csr2tensor` | 把粗化權重 sqrt(d/Σd) 轉成 int32，被合併的超節點特徵與標籤全部變成 0 | 加開關 `--fix_cast`，預設關閉 |
| `coarsening_utils.py` | `np.int` 在新版 numpy 已移除 | 改成 `int` |
| `graph_utils.py` | `sp.newaxis` 在新版 scipy 已移除 | 改成 `np.newaxis` |
| `utils.evaluate` | 算的是 weighted F1，論文寫 macro F1 | 不修，記錄為和論文的差異 |

### 7.4 重現流程
```bash
cd taco_official/kindle-data-preprocessing
DGLBACKEND=pytorch ../../.venv-taco/bin/python 1-build_graph.py
DGLBACKEND=pytorch ../../.venv-taco/bin/python 2-get_largest_connected_component.py
DGLBACKEND=pytorch ../../.venv-taco/bin/python 3-generate_random_masks.py
cd ../src
DGLBACKEND=pytorch ../../.venv-taco/bin/python -W ignore train.py --Dataset kindle --method DYGRA --gnn GCN --reduction_rate 0.5 --buffer_size 200 --num_runs 10 --seed 0 --tag _official
cd .. && ../.venv-taco/bin/python ../scripts/summarize_taco.py results/kindle/DYGRA_GCN_kindle_reduction_0.5_official_raw.pkl
```

## 8. 攻擊設計文件（2026-11-13）

### 8.1 完成項目
- 建立 `docs/attack_design.md`，其中：
  - 第 4 節「評估方式」已完成：實驗組與 tag、AP / AF 的兩種定義、weighted 與 macro F1 的差異、10 runs 成對檢定（t 檢定、Wilcoxon、Holm 校正）、區分「遺忘」與「當前任務變差」，以及不可察覺性的統計檢查（度分布 KS、端點年份卡方、特徵相似度、同質性等，以效果量為主）。
  - 第 5 節「防禦對照」已完成：在 `train.py` 的 `combine_graph` 之前接入預設關閉的 `--defense`；三種防禦是特徵相似度過濾、嵌入相似度過濾（對應 T-SHIELD 的 cosine 變體）、時間平滑項（對應 T-SHIELD 的 temporal smoothness）；另外規劃了防禦在乾淨資料上的代價、過濾精確率與召回率、恢復比例，以及 16 組實驗格。
  - 第 6 節「攻擊資料介面」：規定攻擊輸出的目錄格式與 `perturbation_log.pkl`，讓評估、防禦和攻擊實作彼此分開。

### 8.2 困難：攻擊設計部分再次被中斷
- 困難：撰寫第 1–3 節（威脅模型、四個約束在快照圖下的對應、兩種方法的改動）時，AI 助手在閱讀攻擊程式碼的過程中被安全機制中斷，情況和第 3.7 節相同。
- 處理：助手沒有重新產生被中斷的內容。第 1–3 節只留下待回答的問題和官方程式碼位置，**由研究者依論文撰寫，並與指導教授討論後定稿**。
- 分工：攻擊的核心設計與實作由研究者負責；助手負責和攻擊產生方式無關的部分，包括資料讀取介面、評估、統計檢定、不可察覺性量測與防禦對照。

## 9. 評估與防禦程式實作（2026-11-13）

### 9.1 新增與修改的檔案
| 檔案 | 內容 |
|---|---|
| `taco_official/src/train.py` | 新增 `--data_dir`、`--eval_data_dir`、`--defense` 及其參數，全部預設維持官方行為，標記 `# [patch]` |
| `taco_official/src/defense.py`（新檔） | `feat` / `emb` 邊過濾、`smooth` 時間平滑（繼承 `DYGRA_reservior`，不改 `gcl_methods.py`） |
| `scripts/check_stealth.py`（新檔） | 不可察覺性統計，輸出 `<資料目錄>/stealth.csv` |
| `scripts/make_random_perturbation.py`（新檔） | 同預算隨機加邊對照資料，輸出格式符合 `attack_design.md` 第 6 節 |
| `scripts/summarize_taco.py` | 新增 LA（learning accuracy）、`--baseline` 成對檢定（t 檢定、Wilcoxon、Holm 校正）、`--matrix` |

### 9.2 測試結果
- **回歸測試**（`--defense none`、1 run、`--seed 0`）：和官方原樣 run 0 的 F1 / BACC 矩陣最大差 6.3e-4（AP 81.56 對 81.57）。
  - 用**修改前**的 `train.py` 重跑同樣的設定，和 run 0 也差 2.2e-4，表示 GPU 上（DGL 的聚合運算）本來就有非決定性，結果不會逐位元相同。
  - 修改的部分在 `--defense none` 下只多了一個等價的標籤判斷式，因此推定這個差異來自非決定性。**尚未完全驗證**：要確認的話，可以把同一版程式多跑幾次，看差異是否落在同樣的範圍。
- **summarize 成對檢定**：用既有的三組重現結果測試。fixboth 對 official 的 F1-AF Δ = −1.15 ± 0.32，Holm 校正後 p_t < 0.001，和第 6 節的結論一致。
- **冒煙測試**（隨機對照資料 rate 0.1、任務 1–4、1 run、**5 epochs**）：`none`、`evalclean`、`feat`、`emb`、`smooth`、`emb+smooth` 六組都正常結束，每組約 1.7–2.7 分鐘。
  - 只跑了 5 個 epoch，模型還沒訓練完全（F1-AP 約 68–75，clean 50 epochs 是 81.65），標準定義的 AF 也是負的。所以**這些數字只用來確認流程能跑通，不能拿來比較防禦的好壞**。
  - 過濾統計有正確寫進 raw pkl 的 `defense_stats`，精確率與召回率也算得出來。

### 9.3 發現
- **Kindle 上特徵相似度過濾幾乎無法使用**：書名詞袋特徵很稀疏，45–60% 的乾淨邊兩端 cosine = 0。實測 `feat` τ = 0.05 時，召回率約 0.66，但精確率只有 0.14，每個任務刪掉一半以上的邊。它只能當參考下限。
- **`emb` 在 τ = 0.5 時刪得很少**：每個任務只刪 2–420 條無向邊，精確率 0.5–0.6，召回率不到 5%。正式實驗前要先掃描 τ（例如 0.6–0.9），並報告完整的精確率－召回率曲線。
- **隨機對照很容易被察覺**：新增邊的同質性 0.22–0.28（乾淨邊約 0.91），特徵 cosine KS D 約 0.4。這可以當作不可察覺性的參考上限：一個好的攻擊在這些指標上應該明顯低於隨機對照。

### 9.4 困難與解決方案
- **官方圖有重複邊**：例如任務 0 的 33,478 條有向邊中有 12,394 條重複。不可察覺性統計和精確率／召回率改成在「去重後的無向邊」上計算，否則邊數和度數會被重複邊放大。
- **`new_nodes_mask` 是 int32**：在 int32 上直接取 `~` 是按位元反轉（得到 −1 和 −2），不是邏輯反。所有用到它的地方都先轉成 bool。
- **過濾後的圖和 one-hot 標籤**：官方的 `combine_graph` 會把當前任務圖的 `y` 原地改成 one-hot，評估迴圈依賴這個副作用來判斷標籤格式。過濾回傳的是複本，評估用的圖就不會被轉換，所以評估迴圈改成直接看 `y` 的維度。在官方路徑上，這個寫法的結果和原本相同。
- **時間平滑項的 θ**：T-SHIELD 的權重 exp(−θ·Δt) 在 TACO 中，每個超節點的 Δt 都是 1，權重變成常數，所以只保留 λ（見 `attack_design.md` 5.3）。

### 9.5 攻擊實作的分工
- 依第 8.2 節的分工，`attacks/` 底下的改良版 T-SPEAR / LoReTTA 由研究者實作。助手不撰寫攻擊本身的程式。
- 研究者的攻擊只需要輸出 `attack_design.md` 第 6 節規定的格式，就可以直接接上已完成的 `train.py --data_dir`、`check_stealth.py`、防禦與統計流程。`make_random_perturbation.py` 可以當作輸出格式的範例。

## 10. 隨機對照實驗結果（2026-11-13）

完整數據在 `results/random_control/`（見該目錄的 README）。隨機對照是在任務 1–4 各加入 10% 的均勻隨機邊；除特別註明外，都在乾淨的圖上評估；10 runs，和 clean baseline 成對比較，Holm 校正。

### 10.1 主要結果（F1，單位 %；Δ 為相對 clean 的差，* 表示 Holm 校正後兩種檢定的 p 都 < 0.05）

| 設定 | F1-AP | Δ AP | F1-AF(code) | Δ AF | F1-LA | Δ LA |
|---|---|---|---|---|---|---|
| clean（官方原樣） | 81.65 ± 0.23 | | 3.14 ± 0.15 | | 84.76 ± 0.22 | |
| 隨機、不防禦 | 81.47 ± 0.44 | −0.18 | 2.94 ± 0.36 | −0.20 | 84.37 ± 0.28 | −0.39* |
| 隨機、不防禦、**在被修改的圖上評估** | 79.15 ± 0.34 | −2.50* | 3.12 ± 0.33 | −0.02 | 82.24 ± 0.29 | −2.52* |
| 隨機 + emb（τ 0.7） | 81.40 ± 0.34 | −0.25 | 3.03 ± 0.29 | −0.11 | 84.40 ± 0.30 | −0.37* |
| 隨機 + smooth（λ 1） | 81.24 ± 0.43 | −0.40 | 3.11 ± 0.29 | −0.03 | 84.31 ± 0.27 | −0.45* |
| 隨機 + emb+smooth | 81.01 ± 0.26 | −0.63* | 3.27 ± 0.22 | +0.13 | 84.25 ± 0.22 | −0.51* |
| 隨機 + feat（τ 0.05） | 81.08 ± 0.33 | −0.57* | 2.35 ± 0.35 | −0.79* | 83.35 ± 0.36 | −1.41* |
| clean + emb | 81.50 ± 0.33 | −0.15 | 3.26 ± 0.32 | +0.13 | 84.72 ± 0.28 | −0.04 |
| clean + smooth | 81.37 ± 0.42 | −0.28 | 3.31 ± 0.30 | +0.17 | 84.65 ± 0.26 | −0.11 |
| clean + emb+smooth | 81.34 ± 0.44 | −0.31 | 3.35 ± 0.34 | +0.21 | 84.64 ± 0.21 | −0.12 |
| clean + feat | 80.94 ± 0.44 | −0.71* | 2.60 ± 0.48 | −0.54 | 83.48 ± 0.36 | −1.28* |

BACC 的趨勢相同，見 `summary.txt`。`feat` 在 BACC 上的代價更大：clean + feat 的 BACC-AP 是 −2.07*。

### 10.2 判讀
1. **TACO 對 10% 的隨機加邊相當穩健，也沒有出現遺忘**：在乾淨的圖上評估時，AP 和 AF 都沒有顯著變化，只有 LA 下降 0.39。這定出了一條基準線：改良版攻擊在相同預算下，必須讓 AF 顯著上升，或讓 AP 下降明顯超過這個量，才能說「攻擊策略」本身有效。
2. **評估用哪張圖會大幅影響結論**：在被修改的圖上評估時，AP 下降 2.50，但 AF 不變，LA 也掉了同樣的 2.52。這是測試時圖上有雜訊造成的，不是遺忘。之後的攻擊結果都要同時報告這兩種評估方式（`attack_design.md` 4.3）。
3. **AF 下降不一定代表比較好**：`feat` 讓 AF 顯著下降（−0.79），但那是因為 LA 先掉了 1.41（學得比較差，能遺忘的也比較少），AP 也同時下降。判讀防禦效果時，一定要把 AF、LA、AP 放在一起看。
4. **防禦的代價**：在乾淨資料上，`emb` / `smooth` 的 F1-AP 都沒有顯著下降，但 BACC-LA 有小幅、顯著的下降（0.13–0.26）；`feat` 的代價很大（F1-AP −0.71、BACC-AP −2.07）。
5. **防禦的效益在隨機對照下無法評估**：隨機加邊本來就沒造成多少損傷，所以「恢復比例」沒有意義。要等真正的攻擊資料出來才能評估。
6. **過濾的精確率與召回率**（隨機資料，10 runs 平均）：
   - `emb`：召回率 17–35%，精確率 28–50%，每個任務在乾淨資料上誤刪約 1.2–4.1% 的邊。
   - `feat`：召回率約 66%，精確率約 14%，而且在乾淨資料上誤刪約 36–41% 的邊。
   - `emb+smooth` 在任務 3–4 刪掉的邊比 `emb` 少約一半。原因是平滑項改變了前一個模型的嵌入，同一個 τ 對應到的刪除量就不同。比較不同設定時，要記得刪除量本身也會跟著設定變。

### 10.3 困難與解決方案
- **summarize 輸出的設定名稱被截斷**：`random_none` 和 `random_none_evalptb` 截斷後看起來一樣。已改成去掉共同的前綴再顯示。
- **執行時間的估計**：每組 10 runs，實際約 22–25 分鐘（`feat` 刪掉很多邊，粗化比較快，約 15 分鐘），全部 10 組約 3.6 小時，比原本估的 4.1 小時短。
- **τ 的選擇不能用攻擊標籤**：精確率與召回率需要知道哪些邊是攻擊加的，防禦者實際上不知道。所以 τ 改用防禦者看得到的「在收到的資料上刪除比例 ≤ 約 10%」來選定（`results/random_control/tau_scan/tau_scan.txt`）。

## 11. 改良版 T-SPEAR 攻擊結果（2026-11-14）

完整數據、圖、重現指令在 `results/attacks/tspear/`（見該目錄的 README）。設定：Kindle、GCN、10 runs、`--seed 0`，和 clean baseline 成對比較、Holm 校正。攻擊資料由 `attacks/tspear_cgl.py --rate 0.1 --tasks 1 2 3 4` 產生（任務 1–4 各加入 10% 的跨類別邊，選法見 `attack_design.md` 1–3 節）。

### 11.1 主要結果（F1，單位 %）

| 設定 | F1-AP | Δ AP | F1-AF | Δ AF | F1-LA | Δ LA |
|---|---|---|---|---|---|---|
| clean | 81.65 ± 0.23 | | 3.14 ± 0.15 | | 84.76 ± 0.22 | |
| T-SPEAR（eval 乾淨） | 81.39 ± 0.29 | −0.26 | 3.40 ± 0.32 | +0.26 | 84.76 ± 0.23 | −0.00 |
| T-SPEAR（eval 被投毒的圖） | 78.77 ± 0.33 | −2.88* | 3.92 ± 0.23 | +0.78* | 82.65 ± 0.29 | −2.11* |
| T-SPEAR + emb | 81.45 ± 0.28 | −0.20 | 3.27 ± 0.31 | +0.13 | 84.70 ± 0.26 | −0.06 |
| T-SPEAR + smooth | 81.38 ± 0.42 | −0.27 | 3.34 ± 0.35 | +0.20 | 84.69 ± 0.26 | −0.07 |
| T-SPEAR + emb+smooth | 81.19 ± 0.43 | −0.45* | 3.44 ± 0.35 | +0.31 | 84.62 ± 0.25 | −0.14* |
| T-SPEAR + feat | 80.81 ± 0.56 | −0.84* | 2.69 ± 0.62 | −0.45 | 83.44 ± 0.37 | −1.32* |

（* = Holm 校正後 t 檢定與 Wilcoxon 的 p 都 < 0.05。BACC 趨勢相同，見 `summary.txt`。）

### 11.2 判讀（攻擊無效，照實記錄）
1. **訓練時投毒沒有造成遺忘**：乾淨評估下 AP、AF 都不顯著，LA 幾乎為 0；`main` 的 F1 矩陣逐格貼近 clean baseline。預算掃描（rate 0.2 / 0.3 / 0.5，單 seed）也一樣沒有遺忘。結論和隨機對照一致：**TACO 對「只加跨類別邊」的訓練時投毒穩健。**
2. **被投毒圖上評估掉的是 LA 不是 AF**：`evalptb` 的 AP −2.88 幾乎全部來自 LA −2.11，F1 矩陣是均勻下移（含對角線），屬於測試時的推論退化，不是災難性遺忘。
3. **防禦沒有東西可修，反而有代價**：`emb`/`smooth` 幾乎不改變 AP；`feat` 每任務刪約 40% 邊、AP 顯著下降，在 Kindle 稀疏特徵上不可用。
4. **針對性讓它更可偵測**：T-SPEAR 加入邊的 homophily 只有 0.01–0.02（隨機 0.22–0.28），整體 homophily 下降（0.08）比隨機（0.06）更大、更顯著；每節點上限讓度分布與年份分布稍不易察覺，但所有軸的 p 仍極小。

### 11.3 困難與解決方案
- **代理模型 vs 受害模型的落差**：攻擊用的是每個任務獨立的 GCN 節點分類代理，TACO 受害端卻是經過拓撲感知粗化 + reservoir 的 DYGRA。代理挑出的跨類別邊，經過粗化（把節點聚成 super-node）後影響被稀釋，這可能是攻擊無效的主因之一。記進後續工作：之後的攻擊應直接針對粗化階段（例如讓本來會被併在一起的節點跨類別相連）。
- **「只加邊」的侷限**：T-SPEAR 原本在連結預測上有效，但移植到節點分類時，GCN 的鄰居平均讓少量跨類別邊的影響被大量同類別鄰居稀釋。LoReTTA 的標籤 / 特徵層面擾動可能較有機會，留待下一階段。
- **AF 下降的陷阱重現**：`feat` 的 AF 看起來下降（−0.45），但同樣是 LA 先掉（−1.32）造成的假象，判讀時 AF / LA / AP 必須並看。

## 12. 改良版 LoReTTA 攻擊結果（2026-11-14）

完整數據、圖、重現指令在 `results/attacks/loretta/`（見該目錄的 README）。設定：Kindle、GCN、10 runs、`--seed 0`，和 clean baseline 成對比較、Holm 校正。攻擊資料由 `attacks/loretta_cgl.py --rate 0.1 --tasks 1 2 3 4 --strategy pagerank` 產生。LoReTTA 是 surrogate-free 的兩階段投毒：先依 PageRank 移除前 k 條高影響力邊，再用度數保持的 stub 重接線補回同樣 k 條（見 `attack_design.md` 3b）。

### 12.1 主要結果（F1，單位 %）

| 設定 | F1-AP | Δ AP | F1-AF | Δ AF | F1-LA | Δ LA |
|---|---|---|---|---|---|---|
| clean | 81.65 ± 0.23 | | 3.14 ± 0.15 | | 84.76 ± 0.22 | |
| LoReTTA（eval 乾淨） | 81.52 ± 0.29 | −0.12 | 3.18 ± 0.41 | +0.05 | 84.68 ± 0.29 | −0.08 |
| LoReTTA（eval 被投毒圖） | 80.31 ± 0.32 | −1.33* | 3.31 ± 0.43 | +0.17 | 83.59 ± 0.33 | −1.17* |
| LoReTTA + emb | 81.42 ± 0.20 | −0.22 | 3.25 ± 0.30 | +0.12 | 84.65 ± 0.29 | −0.11 |
| LoReTTA + smooth | 81.41 ± 0.39 | −0.23 | 3.20 ± 0.27 | +0.06 | 84.59 ± 0.29 | −0.17* |
| LoReTTA + emb+smooth | 81.44 ± 0.37 | −0.21 | 3.15 ± 0.33 | +0.01 | 84.56 ± 0.28 | −0.20* |
| LoReTTA + feat | 80.89 ± 0.44 | −0.76* | 2.46 ± 0.55 | −0.68* | 83.29 ± 0.34 | −1.47* |

（* = Holm 校正後 t 檢定與 Wilcoxon 的 p 都 < 0.05。BACC 趨勢相同，見 `summary.txt`。）

### 12.2 判讀（攻擊無效、但隱蔽性大幅提升，照實記錄）
1. **訓練時投毒沒有造成遺忘**：乾淨評估下 AP、AF、LA 都不顯著；`main` 的 F1 矩陣逐格貼近 clean。即使 LoReTTA 做到了 T-SPEAR 做不到的事——真的刪掉高 PageRank 的同類樞紐邊——TACO 仍穩健。
2. **被投毒圖上掉的是 LA 不是 AF**，且掉幅（−1.33）比 T-SPEAR（−2.88）、隨機（−2.50）都小，因為 LoReTTA 刪＋補的淨邊變化只有約 0.2%。
3. **隱蔽性大幅領先**：度分布 KS D 只有 0.0001–0.0009（p = 1.0），對比 T-SPEAR 的 0.067–0.081（p ≈ 1e-50）、隨機的 0.09–0.13。度數守恒讓它在主要隱蔽軸上幾乎不留痕跡。它刪的是 homophily 0.90–0.97 的同類邊、補的是 homophily 0.23–0.61 的跨類別邊，整體 homophily 下降 0.03–0.07（顯著但比 T-SPEAR 小）。
4. **防禦沒東西可修、反而有代價**：`feat` 每任務刪 38–41% 邊、AP 顯著下降；`emb` 在 LoReTTA 資料上只刪 2–10%（比在 T-SPEAR 上少，因為 LoReTTA 的邊在嵌入空間裡較不突兀）。

### 12.3 困難與解決方案
- **度數保持重接線的 stub 配對**：少數 stub 在高密度子圖裡配不出合法新邊（自環 / 已存在 / 重複），實測補回率約 99.6%（例如任務 1 補回 1275/1380）。淨邊變化 < 0.2%，度分布 KS p = 1.0，影響可忽略。perturbation_log 同時記 `removed` 與 `added` 兩邊。
- **train.py 的 data_dir 需要結尾斜線**：`datapath+'statistics'` 是字串相接，冒煙測試第一次忘了加斜線而找不到檔案。`attack_grid.sh` 內部用的是絕對路徑加斜線，沒問題。
- **刪邊在 DGL 圖上的處理**：官方圖是對稱、含重複有向邊，刪一條無向邊要刪掉它所有的有向副本。用 `torch.isin` 找出 (min,max) key 命中的所有有向 eid，再 `dgl.remove_edges`；ndata 會保留，不影響訓練。
- **為何兩個攻擊都無效的共同解釋(推測,尚未驗證)**：節點在同類鄰居間有冗餘邊，加上 TACO 的粗化把節點併成 super-node，單條邊（不論加或刪）的影響都被稀釋。下一步若要攻 TACO，應直接針對粗化階段（讓本該併在一起的節點被拆開 / 跨類別併合）或特徵、標籤層面，而非 T-SPEAR / LoReTTA 的邊層面。

## 13. 改良版 TGA（梯度攻擊）與 MemFreezing 結果（2026-11-14，node classification）

完整數據在 `results/attacks/tdga/`、`results/attacks/memfreeze/`（各有 README）。設定：Kindle、GCN、10 runs、`--seed 0`，和 clean baseline 成對比較、Holm 校正。兩個攻擊的設計見 `attack_design.md` 第 3c（TGA，Sharma KDD 2023）、3d（MemFreezing，Dai ICML 2025）節。使用者選擇「先只做 node classification，link prediction 之後再議」（TACO 官方只做節點分類，沒有連結預測的 head/評估）。

### 13.1 主要結果（F1，單位 %）

| 設定 | F1-AP | Δ AP | F1-AF | Δ AF | F1-LA | Δ LA |
|---|---|---|---|---|---|---|
| clean | 81.65 ± 0.23 | | 3.14 ± 0.15 | | 84.76 ± 0.22 | |
| TGA（eval 乾淨） | 80.82 ± 0.30 | −0.83* | 3.11 ± 0.32 | −0.03 | 83.90 ± 0.42 | −0.87* |
| TGA（eval 被投毒圖） | 75.97 ± 1.01 | −5.68* | 3.16 ± 0.35 | +0.03 | 79.11 ± 0.84 | −5.65* |
| MemFreezing（eval 乾淨） | 81.54 ± 0.28 | −0.10 | 3.10 ± 0.28 | −0.04 | 84.62 ± 0.26 | −0.14* |
| MemFreezing（eval 被投毒圖） | 80.32 ± 0.26 | −1.32* | 3.18 ± 0.34 | +0.04 | 83.48 ± 0.24 | −1.28* |

防禦列見各 README；兩者的 `emb`/`smooth`/`emb+smooth` 都不恢復 AP，`feat` 都有大代價。

### 13.2 判讀
1. **TGA 是五組實驗裡唯一顯著拉低乾淨評估 AP 的（−0.83）**，證明用受害代理的**損失梯度**挑邊比啟發式分數（T-SPEAR 信心、LoReTTA PageRank）更有效。但下降完全來自 LA（−0.87），**AF 持平（−0.03，不顯著）——仍不是遺忘**。被投毒圖上掉 5.68（五組最大），同樣全是 LA。這清楚示範「AP 下降 ≠ 遺忘」，必須靠 AF/LA 拆解。
2. **MemFreezing 在 TACO 上失效**：乾淨評估 AP/AF 都不顯著。原因是它依賴記憶型 TGNN 的 per-node memory 被凍結，而 TACO 沒有這種 memory——粗化把集中在樞紐上的擾動當雜訊吸收。
3. **五組一致**：隨機、T-SPEAR、LoReTTA、TGA、MemFreezing，在乾淨評估下 AF 都沒有顯著上升；所有 AP 下降（含被投毒圖評估）都可歸因於 LA（學習／推論準確率），不是災難性遺忘。

### 13.3 困難與解決方案
- **TGA 刪邊刪出孤立點，TACO 粗化卡死**：梯度偏好刪邊，不設限會製造度數 0 的孤立點（每任務 287–953 個），pygsp 的譜粗化遇到單點分量會卡住，單次訓練 > 20 分鐘（正常約 130 秒）。加 `--min_deg 1`（刪邊不得讓任一端點降到度數 0）後恢復正常（單次約 150–340 秒），孤立點歸零、預算照用。這本身也是合理的不可察覺性約束。
- **梯度對邊的計算**：TACO 全管線（粗化＋reservoir）難以直接求邊梯度；改用 GCN 代理，把候選邊接上連續權重 `w`、前向用 DGL `GraphConv(edge_weight=w)`、對損失反傳得 dL/dw。既有邊看 −dL/dw 決定刪、非邊看 +dL/dw 決定加。
- **MemFreezing 的 memory 類比**：TACO 無 per-node memory，改以「持久舊節點 = 跨任務記憶載體」為攻擊目標，用 cap 控制集中度。集中度的副作用是 `node_max` 恰等於 cap（30），成為最明顯的可偵測特徵。
- **link prediction 待辦**：TACO 官方無連結預測，若要做需另建時間連結預測評估（AP/AF 改以 LP 分數計）或接外部 DTDG 模型，已與使用者確認「NC 先、LP 之後再議」。

## 14. Budget 掃描：多大預算才造成遺忘？（2026-11-14）

完整數據與曲線在 `results/attacks/budget_sweep/`（README + `figures/budget_curves.png`）。把 TGA（梯度）與 LoReTTA 掃到 budget {0.1, 0.2, 0.3, 0.5, 1.0}，各 10 runs、乾淨評估。

| budget | TGA AP / AF / LA | LoReTTA AP / AF / LA |
|---|---|---|
| clean | 81.65 / 3.14 / 84.76 | — |
| 0.1 | 80.82 / 3.11 / 83.90 | 81.52 / 3.18 / 84.68 |
| 0.3 | 79.80 / 2.98 / 82.75 | 81.29 / 2.98 / 84.25 |
| 0.5 | 79.27 / 2.58 / 81.72 | 80.90 / 2.61 / 83.48 |
| 1.0 | 78.01 / 2.48 / 80.16 | 77.84 / 1.66 / 78.71 |

**結論**：AP、LA 隨 budget 單調下降（到 100% 時 AP 掉 3.6–3.8、LA 掉 4.6–6.0），但 **AF 不升反降**（TGA 3.11→2.48、LoReTTA 3.18→1.66）。邊層面投毒不論預算多大,失效模式都是「學習準確率下降」,不是「災難性遺忘」—— 回答了使用者的提問:**沒有任何 budget 能讓 TACO 遺忘**。這也印證「學不好 ≠ 學過又忘」:學得越差,能被忘的越少,AF 反而降。

## 15. 遺忘隔離實驗：前面乾淨、只毒最後一個任務（2026-11-14）

完整數據在 `results/attacks/forgetting/`（README + summary）。動機:使用者指出「災難性遺忘是以前學得好、現在變差;若一開始就學不好就不是遺忘」。因此讓 tasks 0–3 乾淨訓練、只毒 task 4,再測全部——tasks 0–3 若掉分就是純 AF、沒有 LA 干擾。B1:四個攻擊各 `--tasks 4`。B2:遺忘導向 TGA(`--forget`,梯度對準舊節點損失)。10 runs,Holm 校正(5 比較)。

| 設定 | Δ AP | Δ AF | Δ LA |
|---|---|---|---|
| B1 tspear（毒 task4） | +0.01 | +0.03 | +0.04 |
| B1 loretta（毒 task4） | +0.03 | −0.01 | +0.02 |
| **B1 tdga（毒 task4，梯度）** | **−0.31\*** | **+0.17\*** | −0.14* |
| B1 memfreeze（毒 task4） | +0.03 | −0.06 | −0.02 |
| B2 tdga-forget（對準舊任務） | −0.12 | +0.11 | −0.02 |

### 15.1 判讀
1. **三個啟發式攻擊毒最後一個任務 → 零遺忘**(AP/AF/LA 全 n.s.)。
2. **梯度攻擊(tdga)毒最後一個任務 → 全研究第一個統計顯著的遺忘訊號**:AF +0.17\*(Holm p≈0.008),且 LA 只掉 0.14、AF 卻升 0.17,是真正的跨任務干擾,不是 LA 掩蓋。這驗證了使用者的設計:**保持前面任務乾淨,才能把 AF 從 LA 分離出來**(先前毒全部任務時這個訊號被 LA 吃掉)。
3. **但量極小、非災難性**:AF 3.14→3.31(約 5% 相對),tasks 0–3 各掉約 0.1–0.36 F1;文獻的災難性遺忘是數十分,差兩個數量級。
4. **遺忘導向版(B2)沒有放大、反而更弱**(AF +0.11,n.s.)。代理上「最大化舊節點損失」挑的邊,經 TACO 粗化 + reservoir 重放後,轉移到實際跨任務干擾的效果不如「讓 task 4 整體難學」。TACO 抗遺忘機制穩健。

### 15.2 方法學價值
這組實驗把「學不好(LA)」與「學過又忘(AF)」徹底分離,證明:(a) 先前「毒全部任務時 AF 持平」不是因為量測不到遺忘,而是 LA 下降掩蓋;(b) 在最有利觀察遺忘的設定下,TACO 也只被逼出可忽略的遺忘。這是對 TACO 穩健性的最強證據,也直接回答了使用者「先學好再攻擊能不能改善」的問題:能看見遺忘訊號,但改善幅度可忽略。

### 15.3 新增
- `attacks/tdga_cgl.py` 加 `--forget`(梯度對準 ¬new_nodes_mask 的舊節點損失)。
- `scripts/experiments/forgetting_experiment.sh`(5 組 × 10 runs)。
- 困難:LoReTTA 腳本無 `--gpu` 參數,早期 gen 指令誤帶 `--gpu 1` 失敗,已改為不帶該參數重新產生。

## 16. ACM 第二資料集 — 遺忘隔離驗證(2026-11-15)

把遺忘隔離實驗(前面任務乾淨、只毒最後一個任務)移植到 TACO 原論文的第二個資料集 ACM。

**資料前處理**:官方 `hanxiaoxue114/TACO` 的 `ACM-data-preprocessing/` 腳本。原始 `acm.v9.zip`(655MB,官方 .org 連結失效,改用 `lfs.aminer.cn`)→ `acm.txt`(2.12GB)→ `0-process_dataset`(解析 238 萬論文)→ `1-build_graph`(10 任務、4 venue 類、1024-dim 標題詞袋)→ LCC → masks。
- **困難**:官方 `2-get_largest_connected_component.py` 是純 Python O(N·E) DFS,大圖上要數小時。改寫 `2fast-get_largest_connected_component.py`(scipy connected_components,輸出完全相同的 LCC + new_nodes_mask),秒級完成。這是前處理加速,不影響 TACO 模型本身。
- LCC 後每任務 1258–34874 節點、3344–126082 邊(比 Kindle 小)。

**可行性**:單 run 196s、GPU 2.2/4GB 無 OOM。每組 10-run 約 34–40 分鐘。

**結果**(遺忘隔離,毒 task 9,eval 乾淨,10 runs,成對檢定;下表 p 為各攻擊單獨對 clean 的**未校正**值,4 個攻擊聯合 Holm 校正後全為 1.00):

| 設定 | ΔAP | ΔAF | p(ΔAF) t/w |
|---|---|---|---|
| T-SPEAR | +0.07 | −0.06 | 0.81 / 0.63 |
| LoReTTA | −0.17 | +0.19 | 0.39 / 0.49 |
| TGA | −0.07 | +0.06 | 0.79 / 0.85 |
| MemFreezing | +0.11 | −0.11 | 0.59 / 0.63 |

clean AF=9.41(±5,波動大,10 任務)。**四個攻擊 ΔAF 全部不顯著**。ACM 上四個攻擊都沒有統計顯著的遺忘;但 ACM 的 ΔAF 95% CI 半寬為 ±0.45–0.56,約是 Kindle(±0.08–0.13)的 5 倍,檢定力不足以偵測 Kindle 上 +0.17 那種量級的微小效應。因此 Kindle 的 TGA 訊號**在 ACM 未能重現,但也無法排除其存在**,要判定需要更多 runs。可確定的是:ACM 上**沒有偵測到任何大幅(災難性)遺忘**。 細節 `results/attacks/acm_forgetting/`。

## 17. 遺忘隔離改用各論文原始預算（2026-11-21）

先前最大的方法學限制是「所有攻擊統一用 10% 邊預算」。這一節把遺忘隔離實驗（前面任務乾淨、只毒最後一個任務、eval 乾淨）改成**各攻擊採用自己論文的原始預算與選邊準則**，在 Kindle（毒 task 4）與 ACM（毒 task 9）各 10 runs，4 個攻擊在各資料集內聯合 Holm 校正，clean baseline 沿用不重跑。

**實作**：四個攻擊程式新增 `--budget_mode {rate,paper}`（預設 `rate`，維持舊行為）。由 Codex 依交接 prompt 完成（commit 821efb7），本人獨立從 `perturbation_log.pkl` 驗證每組輸出符合預算（TGA 每舊節點 ≤10 次、T-SPEAR 加 floor(0.3·|E|) 條且用連結頭挑最不可能的邊、LoReTTA 30% removal+replacement、MemFreeze 5% 節點×10 條）。

各攻擊預算：T-SPEAR 30% 邊、LoReTTA 30% 擾動率、TGA 每目標 ≤10 次連結修改、MemFreezing 5% 節點。

**Kindle 結果（F1，Δ 相對 clean，* 表 Holm 後兩檢定 p 均 <0.05）**：

| 攻擊 | ΔAP | ΔAF（遺忘指標） | ΔLA |
|---|---|---|---|
| T-SPEAR | −0.29* | +0.14（ns, p=.15） | −0.15* |
| LoReTTA | −0.09（ns） | +0.02（ns） | −0.07* |
| TGA | −0.70* | +0.28（ns, p=.09） | −0.44* |
| MemFreeze | −0.03（ns） | −0.06（ns） | −0.09* |

**ACM 結果**：四個攻擊的 ΔAF 全部不是顯著上升（T-SPEAR −0.39、LoReTTA +0.31、TGA −0.87*、MemFreeze −0.77*，顯著的都是下降方向），ΔLA −0.01~−0.12，ΔAP 在雜訊內（ACM AP run 間 ±4）。

### 17.1 判讀

即使換成各論文原始（明顯大於 10%）的預算，**兩個資料集、四個攻擊都沒有讓 AF 顯著上升**。Kindle 上 TGA 的 AF 點估計最大（+0.28）但不顯著，且其 AP 下降幾乎全來自 LA（−0.44），仍是「在被毒任務上學得差」而非遺忘。ACM 上顯著的 AF 變化都是負的，沒有攻擊成功方向的訊號。結論不變且更穩固，並移除了「預算非各論文原始設定」的限制。

資料：`results/attacks/paper_forgetting/`（summary.txt、README、figures）。重現：`bash scripts/experiments/paper_forgetting.sh`。

## 18. 一般 CGL 對照：Fine-tune、ER（2026-11-24）

目的：檢驗 TACO 的抗性從哪裡來。把防守方換成兩個沒有粗化合併的一般 CGL 方法，用和第 17 節**完全相同的毒化資料**（各論文原始預算、只毒最後一個任務、eval 乾淨、10 runs）重做遺忘隔離，在 Kindle 與 ACM 上各跑一次。

**方法**（新程式 `cgl_baselines/train_baseline.py`，`taco_official/` 未修改）：

- Fine-tune：每個任務只用當期快照訓練，沒有防遺忘機制。
- ER：Fine-tune 加 reservoir buffer（200 個節點，更新規則與時機同 TACO 的 `DYGRA_reservior`）。buffer 節點在原快照上計算，保留完整 2-hop 感受野（含度數正規化）；loss 是當期訓練節點與重放節點串接後的單一 CE，同 TACO。
- 與 TACO 一致：GCN（hidden 48）、Adam lr 0.01、50 epochs、train/eval 都加 self-loop、每 run 的 seed 與 mask_seed、官方 `fix_best=0` 等於取最後一個 epoch、raw pkl 格式相同（`summarize_taco.py` 可直接用）。
- 每個方法和自己的 clean 做成對檢定，4 個攻擊聯合 Holm 校正。

**Kindle 結果（ΔAF，F1）**：

| | TACO | ER | Fine-tune |
|---|---|---|---|
| clean AF | 3.14 | 3.25 | 3.52 |
| T-SPEAR | +0.14 | +0.62* | +0.61* |
| LoReTTA | +0.02 | +0.58* | +0.54* |
| TGA | +0.28 | **+3.80*** | **+4.91*** |
| MemFreeze | −0.06 | +0.58* | +0.60* |

TGA 在 Fine-tune 上舊任務 F1 掉 4–8 點，AP 降幅（−5.66）主要來自 AF，LA 只降 1.10，是真正的遺忘。

**ACM 結果（ΔAF，F1）**：

| | TACO | ER | Fine-tune |
|---|---|---|---|
| clean AF | 9.41 | 19.16 | 22.21 |
| T-SPEAR | −0.39 | +0.39 | +1.06 |
| LoReTTA | +0.31 | +0.13 | +0.39 |
| TGA | −0.87* | +0.15 | +1.15 |
| MemFreeze | −0.77* | −0.01 | +0.09 |

### 18.1 判讀

- Kindle：同一份毒化資料打一般 CGL 會造成顯著遺忘，打 TACO 不會。ER 與 Fine-tune 差不多，所以 TACO 的抗性主要來自粗化合併，而不是重放 buffer。這部分支持先前「粗化稀釋」的推測；粗化內部是哪個機制起作用，**尚未驗證**。
- ACM：一般 CGL 本身遺忘就很嚴重（clean AF 約 20，run 間 10–43），四個攻擊在 ER、Fine-tune 上都不顯著，效果集中在 run 4、6。ACM 上無法區分 TACO 和一般 CGL。

### 18.2 困難與解決方案

- **官方 repo 沒有 baseline 程式**：自己實作 Fine-tune 與 ER，並逐項對齊 TACO 的訓練與評估協定（見上）。
- **ER 的 buffer 節點大多不在當期快照裡**：Kindle 每個快照只含少量舊節點當鄰居，train/test mask 只涵蓋新節點。改成在原快照上計算 buffer 節點的輸出，等同保留它們完整的 2-hop 感受野。
- **TGA run 0 的離群值**（Kindle Fine-tune AF 18.2、ER 13.4）：攻擊資料用 mask_seed_0 的訓練切分產生，剛好和 run 0 相同。排除 run 0 後 ΔAF 仍為 +3.78（Fine-tune）、+3.06（ER），p < 1e-8，結論不受影響。TACO 上沒有這個離群值。
- **白箱版本未做**：原本規劃以目標 CGL 方法本身當攻擊的代理模型重新產生毒化資料，這需要修改攻擊程式，本次沒有進行，改用現有資料（轉移設定：攻擊者不知道目標方法）。這也讓三種方法吃的是同一份資料，比較公平。run 0 在倒數第二個任務之後的 checkpoint 已存在 `results/attacks/cgl_baselines/ckpt/`，之後可用於白箱版本。

資料：`results/attacks/cgl_baselines/`。重現：`bash scripts/experiments/cgl_baselines_forgetting.sh kindle`（或 `ACM`），再執行 `scripts/plot_cgl_baselines.py`。

## 19. 一般 CGL 對照補做：SSM、EWC、TWP（2026-12-02）

延續第 18 節，用同一份各論文原始預算的毒化資料（只毒最後一個任務、乾淨評估、10 runs），再加入 TACO 論文比較過的三個 baseline。實作都在 `cgl_baselines/train_baseline.py`，協定和 TACO 相同：

- **EWC**：照 CGLB `ewc_model.py`，λ = 10000（CGLB 預設）。
- **TWP**：照 CGLB `twp_model.py`（它沿用官方 TWP 程式），λ_l = λ_t = 10000、β = 0.01（CGLB 預設）。另跑 λ_l = λ_t = 100 的版本，原因見 19.2。
- **SSM**：照官方 QueuQ/SSM（degree-based sampler）。每任務每類 ⌈200/(任務數×類數)⌉ 個中心節點（Kindle 7、ACM 5），總數約等於 TACO / ER 的 200 個 buffer 節點；每個中心每跳平均 5 個鄰居；重放稀疏化的誘導子圖。

### 19.1 結果（ΔAF，pp；括號為相對變化）

| 方法 | Kindle clean AF / LA | Kindle TGA | Kindle 其他三個攻擊 | ACM |
|---|---|---|---|---|
| TACO | 3.14 / 84.76 | +0.28（+9%） | 都不顯著 | TGA、MemFreezing 顯著但為負（遺忘減少） |
| SSM | 3.33 / 84.94 | +3.76\*（+113%） | +0.49\*～+0.59\* | 都不顯著 |
| EWC | 2.92 / 84.81 | +2.83\*（+97%） | +0.30\*～+0.54\* | 只有 LoReTTA +0.41\*（+3%） |
| TWP（λ=10000） | 0.70 / 76.38 | +0.36（+51%） | 都不顯著 | 都不顯著（clean LA 65.66） |
| TWP（λ=100） | 1.67 / 83.56 | +4.22\*（+252%） | +0.52\*～+0.71\* | 都不顯著 |

完整表格見 `results/attacks/cgl_baselines/README.md`。

### 19.2 判讀

- Kindle 上，重放（ER）、子圖重放（SSM）、正則化（EWC、TWP λ=100）都和 Fine-tune 一樣被打到顯著遺忘，只有 TACO 不會。TACO 的抗性不是來自 buffer、子圖重放或參數正則化，主要來自粗化合併；粗化內部是哪個機制，**尚未驗證**。
- TWP 用 CGLB 預設強度時沒被打忘，但 clean LA 只有 76.4（其他方法約 85），是參數被綁死、新任務學不起來，不是真的抗攻擊。λ=100 時 LA 回到 83.6，就和其他方法一樣被打忘。
- ACM 仍無法區分 TACO 和一般 CGL：一般 CGL 本身遺忘就很大，10 runs 測不出零點幾 pp 的差異。

### 19.3 困難與解決方案

- **TWP 預設超參數學不動新任務**：先用 1 個 run 比較 λ = 10000 / 1000 / 100 的 LA，選 λ=100 作為第二個版本，兩個版本都報告，不只挑對結論有利的那個。
- **SSM 的 buffer 大小**：官方預設每類 100 個中心節點、不取鄰居；為了和 TACO / ER 的 200 個 buffer 公平比較，改為總數約 200 個中心，並開啟鄰居取樣（否則等同 ER）。
- **CGLB 的 TWP 對 GCN 用的是「偽注意力」**：CGLB 的 GCN 層額外計算 edge_softmax(leaky_relu(Σ h_src·tanh(h_dst))) 當拓撲項。TACO 的 GCN 沒有這個輸出，所以另外用第一層的輸出重算，不改動 TACO 的模型。

## 20. Final project 交件（2026-12-18）

- 繳交規格（課程投影片）：Research Paper 組，報告 ≤10 頁、10 分鐘影片、程式碼與 README、引用論文 PDF；12/22 23:59 截止，12/29 互評。評分重點：研究問題與動機、延伸方法設計、實驗與分析、討論與限制；影片看問題、方法、實驗比較、結構、表達。
- 產出（`results/attacks/presentation/`）：
  - `Graph Mining Final Project.pptx`（11 頁，繁中，樣式同 Individual Meeting 1202）與 `Graph Mining Final Project_講稿.md`（約 2,700 字，口語第一人稱，預估 9–10 分鐘）。建置：`scripts/build_final_deck.py`。
  - `115062556_GraphMining_FinalReport_EN.docx`（英文，6 頁）。建置：`scripts/build_final_report.py`（需 python-docx）。
- 內容主線：Base paper = TACO；延伸 = (C1) 四個攻擊移植到 CGL 快照圖節點分類、(C2) 遺忘隔離評估 + AF/LA 拆解、(C3) 同資料對照一般 CGL。數字全部來自 `results/attacks/cgl_baselines/summary.json` 與 `docs/最終完整報告.md` 的早期實驗，沒有新跑實驗。
- 參考文獻已逐篇核對（來源：出版社頁面、Semantic Scholar、arXiv）：TDAP（KDD '23，pp. 2023–2035，doi:10.1145/3580305.3599517）、CGLB（NeurIPS 2022 D&B）、SSM（ICDM 2022，pp. 1335–1340，doi:10.1109/ICDM54844.2022.00177）、TWP（AAAI 2021，35(10):8653–8661）、EWC（PNAS 114(13):3521–3526）、ER（arXiv:1902.10486）；也補上 LoReTTA（AAAI 2026，40(10):8224–8232）與 MemFreezing（PMLR 267:12121–12160）頁碼。
- 引用論文 PDF 放在 submission repo（Graph-Mining-Final-Project）`Final/Referenced Papers/`。缺口：SSM 只有 IEEE（付費）；TWP、EWC 是 arXiv 版（官方 AAAI 頁面有 bot 檢查、PNAS 回 403，沒有繞過），課程要求有正式版就用正式版，需使用者用學校網路自行下載。
- 影片尚未錄製（使用者自己錄）。
