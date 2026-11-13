# 隨機對照實驗（2026-11-13）

設定：Kindle、GCN、DYGRA、reduction 0.5、buffer 200、50 epochs、10 runs（mask seed 0–9，`--seed 0`），和 clean baseline（`results/taco_reproduction/..._official_raw.pkl`）逐 run 成對比較。

- 隨機對照資料：`scripts/make_random_perturbation.py --rate 0.1 --tasks 1 2 3 4 --seed 0`，在任務 1–4 各加入「無向邊數 × 10%」條均勻隨機邊（1,380 / 3,820 / 7,222 / 5,012 條）。資料本身不放進 git，可以用這個指令重新產生。
- 除了 `random_none_evalptb`，其他設定都在**乾淨的圖**上評估（`--eval_data_dir ../data/kindle/`）。
- 防禦參數：`emb` τ = 0.7（依 `tau_scan/` 選定）、`smooth` λ = 1、`feat` τ = 0.05（cosine）。

| 檔案 | 內容 |
|---|---|
| `summary.txt` | 所有設定的 AP / AF / LA，成對檢定（Holm 校正，10 個比較），以及 F1 矩陣 |
| `defense_stats.csv` | 各設定、各任務被刪除的邊數，以及精確率與召回率（10 runs 平均） |
| `stealth_random_r0.1_t1234_s0.csv` | 隨機對照資料的不可察覺性統計 |
| `tau_scan/` | `emb` 門檻掃描（1 run）與選擇依據 |
| `raw/` | 每個設定的 raw pkl 與官方格式 csv |
| `logs/` | 訓練 log 與 `grid_progress.log`（每組的執行時間） |

重現指令：`scripts/experiments/tau_scan.sh`，然後 `scripts/experiments/random_control_grid.sh 0.7`，最後 `scripts/experiments/collect_random_control.py`。
