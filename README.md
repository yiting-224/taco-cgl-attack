# TACO-CGL Robustness Study

研究目標：以 TACO（NeurIPS 2024）為持續圖學習（CGL）基底，評估已發表的圖投毒攻擊移植到 TACO 的快照圖**節點分類**設定後，能否造成**災難性遺忘**。

## 目前狀態（2026-11-20）

**結論：在 Kindle 與 ACM 兩個資料集上，都沒有偵測到邊層面投毒對 TACO 造成災難性遺忘。同一份毒化資料改打沒有粗化合併的一般 CGL（Fine-tune、ER），在 Kindle 上就會造成顯著遺忘，表示 TACO 的抗性主要來自粗化合併。**

指標：AP（最終平均 F1）、AF（學過後下降量，**遺忘的直接指標**）、LA（剛學完時的分數）。AP ≈ LA − AF；只有 AF 顯著上升才算遺忘。統計使用成對 t 檢定 + Wilcoxon，並做 Holm 校正。

| 實驗 | 設定 | 結果 | 位置 |
|---|---|---|---|
| 原始 TACO 重現 | Kindle、GCN、10 runs | F1-AP 81.65、AF 3.14、LA 84.76（論文 AP 82.97） | [results/taco_reproduction/](results/taco_reproduction/) |
| 隨機對照 | 每任務加 10% 隨機邊 | 無遺忘 | [results/random_control/](results/random_control/) |
| 主實驗（4 個攻擊） | 毒任務 1–4，預算 10% 邊 | 4 個攻擊的 ΔAF 都不顯著；TGA 的 AP −0.83\* 幾乎全來自 LA（−0.87\*），屬於「學得差」而不是遺忘 | [tspear](results/attacks/tspear/)、[loretta](results/attacks/loretta/)、[tdga](results/attacks/tdga/)、[memfreeze](results/attacks/memfreeze/) |
| 預算掃描 | TGA、LoReTTA 預算 10% → 100% | AP / LA 單調下降，AF 始終低於 clean（TGA 3.11→2.48、LoReTTA 3.18→1.66） | [results/attacks/budget_sweep/](results/attacks/budget_sweep/) |
| 遺忘隔離（Kindle） | 任務 0–3 乾淨訓練，只毒 task 4 | 只有 TGA 有顯著遺忘：AF +0.17\*（約 5%），非災難性 | [results/attacks/forgetting/](results/attacks/forgetting/) |
| 遺忘隔離（ACM） | 任務 0–8 乾淨訓練，只毒 task 9 | 4 個攻擊都不顯著；但 95% CI 約為 Kindle 的 5 倍，無法判定 Kindle 的微小訊號是否存在 | [results/attacks/acm_forgetting/](results/attacks/acm_forgetting/) |
| 遺忘隔離（各論文原始預算） | 只毒最後一個任務，各攻擊用自己論文的原始預算（T-SPEAR 30% 邊、LoReTTA 30% 擾動率、TGA 每目標 ≤10、MemFreezing 5% 節點） | Kindle、ACM 兩資料集的 4 個攻擊都沒有讓 AF 顯著上升；換成更大的原始預算不改變結論 | [results/attacks/paper_forgetting/](results/attacks/paper_forgetting/) |
| 一般 CGL 對照 | 同一份原始預算毒化資料，防守方換成 Fine-tune、ER、SSM、EWC、TWP（沒有粗化合併） | Kindle：4 個攻擊在 Fine-tune、ER、SSM、EWC、TWP（λ=100）上都讓 AF 顯著上升（TGA +2.83\* 到 +4.91\*），TACO 上都不顯著；TWP 預設 λ 不忘但學不起來（LA 76.4）；ACM：一般 CGL 本身遺忘就很大，攻擊幾乎都不顯著 | [results/attacks/cgl_baselines/](results/attacks/cgl_baselines/) |

攻擊程式在 `attacks/`，每個都有 `--budget_mode {rate,paper}`：`rate`（預設）是主表用的統一比例預算；`paper` 是各論文原始預算與選邊準則（T-SPEAR 改用連結頭挑「最不可能發生」的邊）。除了主表的 4 個攻擊，主實驗還有以下附帶分析：

- 防禦對照：各攻擊目錄內，已不列入報告。
- 隱蔽性統計：度分布 KS 距離與 homophily 變化，各攻擊目錄的 stealth CSV。

## 已知限制（尚未處理）

- **主表 4 個攻擊用統一 10% 預算**：主實驗（毒任務 1–4）統一使用「被毒任務去重無向邊的 10%」。各論文的原始預算已另外在「遺忘隔離（各論文原始預算）」那組實驗中依此重跑（見上表），結論不變。
- **ACM 檢定力不足**：每組只有 10 runs，ΔAF 的 95% CI 為 ±0.45–0.56（Kindle 約 ±0.13）。
- **「TACO 為何抗遺忘」只有部分驗證**：Kindle 上的一般 CGL 對照顯示抗性主要來自粗化合併（重放、子圖重放、正則化都擋不住）；粗化內部是哪個機制在起作用尚未驗證，ACM 上無法區分。
- **一般 CGL 對照是轉移設定**：毒化資料由獨立代理 GCN 產生，攻擊者不知道目標 CGL 方法；以目標方法為代理的白箱版本未做。
- **未涵蓋的範圍**：只做節點分類（連結預測待議）；CGL 方法測了 TACO（DYGRA）、Fine-tune、ER、SSM、EWC、TWP，GNN 只用 GCN；DBLP 未測。

## 文件與簡報

| 文件 | 內容 |
|---|---|
| [docs/最終完整報告.md](docs/最終完整報告.md) | 完整報告 |
| [docs/實驗紀錄.md](docs/實驗紀錄.md) | 實驗 1–5 的目的、設定、結果（含 pp 與相對變化） |
| [docs/progress_notes.md](docs/progress_notes.md) | 各實驗的進度、困難與解決方案（第 10–18 節為實驗結果） |
| [docs/attack_design.md](docs/attack_design.md) | 威脅模型、各攻擊的移植設計、評估方式 |
| [results/attacks/presentation/](results/attacks/presentation/) | 簡報與講稿：`Individual Meeting 1202.pptx`（一般 CGL 對照，依 `Graph_Mining_Checkpoint2v2.pptx` 的模板）與先前的 `TACO_投毒穩健性_報告.pptx` |

簡報的圖表與數字由下列兩支腳本從 raw 結果檔產生：

```bash
.venv-taco/bin/python scripts/make_presentation_figures.py && .venv-taco/bin/python scripts/plot_cgl_baselines.py
.venv-taco/bin/python scripts/build_meeting_1202.py     # Individual Meeting 1202.pptx
.venv-taco/bin/python scripts/build_presentation.py     # TACO_投毒穩健性_報告.pptx
```

## 為了讓實驗能跑而做的工程修正

| 問題 | 不修會怎樣 | 修正 |
|---|---|---|
| TGA 刪邊產生孤立節點（每任務 287–953 個） | TACO 的 pygsp 粗化每個 run 卡住 20 分鐘以上，整組實驗跑不完 | 刪邊時不讓任何節點度數降到 0（`--min_deg 1`），每 run 回到約 150–340 秒 |
| ACM 官方最大連通元件腳本是純 Python O(N·E) | 前處理要數小時 | `taco_official/ACM-data-preprocessing/2fast-get_largest_connected_component.py` 改用 scipy，輸出相同、秒級完成 |
| ACM 官方下載連結（aminer.org）失效 | 拿不到原始資料 | 改用 `https://lfs.aminer.cn/lab-datasets/citation/acm.v9.zip` |

以上修正都不改動 TACO 模型本身。官方程式碼的修補都標記為 `# [patch]`，預設行為與官方相同。

## 參考論文與官方程式碼

| 角色 | 論文 | 官方程式碼 |
|---|---|---|
| CGL 基底 | TACO: A Topology-aware Graph Coarsening Framework for Continual Graph Learning（NeurIPS 2024） | https://github.com/hanxiaoxue114/TACO |
| 攻擊 | T-SPEAR: Spear and Shield（AAAI 2024） | https://github.com/wooner49/T-spear-shield |
| 攻擊 | LoReTTA（AAAI 2026） | https://github.com/ansh997/LoReTTA |
| 攻擊 | TGA / Temporal Dynamics-Aware Adversarial Attacks（Sharma et al., KDD 2023） | — |
| 攻擊 | MemFreezing（ICML 2025） | — |

## 目錄

```
taco_official/                     TACO 官方程式碼 + 最小修補；含 Kindle / ACM 前處理腳本
attacks/                           四個攻擊的節點分類移植（tspear / loretta / tdga / memfreeze）
cgl_baselines/                     一般 CGL 對照（Fine-tune、ER、SSM、EWC、TWP），沿用 TACO 的資料、模型與評估協定
scripts/summarize_taco.py          由 raw 結果計算 AP / AF / LA 與成對檢定
scripts/experiments/               各組實驗的執行腳本
scripts/make_presentation_figures.py, build_presentation.py   簡報圖表與 PPT
results/                           各實驗的 raw 結果、log、圖、README
docs/                              報告、進度筆記、設計文件
```

## 環境

跑 TACO 一律用 `.venv-taco`：

- Python 3.11、`torch==2.4.0`（CUDA 12.1）、DGL 2.4.0 cu121。
- 另需 `numpy<2`、scipy、pygsp、quadprog、sortedcontainers、scikit-learn、nltk、python-pptx。
- 執行前設定 `DGLBACKEND=pytorch`。
- 安裝細節見進度筆記第 7.1–7.2 節。

硬體：RTX 3050 4GB。Kindle 每 run 約 2–3 分鐘，ACM 約 3–4 分鐘。

重現 clean baseline：

```bash
cd taco_official/src && DGLBACKEND=pytorch ../../.venv-taco/bin/python -W ignore train.py --Dataset kindle --method DYGRA --gnn GCN --reduction_rate 0.5 --buffer_size 200 --num_runs 10 --seed 0 --tag _official
```

## 資料

- **Kindle**：Amazon Kindle metadata：

  ```bash
  curl -L -o taco_official/raw-data/meta_Kindle_Store.json.gz https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/metaFiles2/meta_Kindle_Store.json.gz
  ```

  之後執行 `taco_official/kindle-data-preprocessing/` 的步驟 1–3。
- **ACM**：下載 `acm.v9.zip`（網址見上方工程修正表）到 `taco_official/raw-data/` 並解壓，再依序執行 `taco_official/ACM-data-preprocessing/` 的 `0`、`1`、`2fast`、`3` 四個步驟。

各實驗目錄的 README 末尾都有重現指令。
