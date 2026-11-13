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
