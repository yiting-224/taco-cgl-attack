# CLAUDE.md

## 專案背景

學術研究專案，目的是評估持續圖學習（Continual Graph Learning, CGL）方法面對訓練資料投毒時的穩健性，並以此推動防禦研究。

- CGL 基底：TACO（NeurIPS 2024，A Topology-aware Graph Coarsening Framework for Continual Graph Learning）
- 要移植到 CGL 的兩種已發表投毒攻擊：
  - T-SPEAR（AAAI 2024，Spear and Shield），官方程式碼 https://github.com/wooner49/T-spear-shield ，論文中有對應的防禦方法 T-SHIELD
  - LoReTTA（AAAI 2026），官方程式碼 https://github.com/ansh997/LoReTTA
- 研究問題：這兩種攻擊原本針對 CTDG 上的連結預測，移植到 TACO 依時間切分的快照圖節點分類設定後，能否造成災難性遺忘（AP 下降、AF 上升）？
- 最終要呈現：原始 TACO、TACO 被改良版 T-SPEAR 攻擊、TACO 被改良版 LoReTTA 攻擊，三組結果。

## 目前進度（2026-11-13）

- 原始 TACO 已在 Kindle 上重現（GCN，10 runs，`--seed 0`）。clean baseline 用「官方程式碼原樣」：
  - F1-AP 81.65 ± 0.23、F1-AF 3.14 ± 0.15、BACC-AP 77.00 ± 0.53、BACC-AF 2.35 ± 0.64
  - 原始結果在 `results/taco_reproduction/`
- 隨機對照實驗已完成（10 runs，`results/random_control/`）：10% 隨機加邊沒有造成遺忘，詳見 progress_notes 第 10 節。
- 四個攻擊的節點分類版都已實作並完成 10-run 主實驗：T-SPEAR、LoReTTA、TGA（`attacks/tdga_cgl.py`，梯度）、MemFreezing（`attacks/memfreeze_cgl.py`），結果在 `results/attacks/{tspear,loretta,tdga,memfreeze}/`。10% 邊預算下**都沒有造成遺忘**（乾淨評估 AF 皆不顯著）；只有 TGA 顯著拉低 AP（−0.83）但是 LA 非遺忘。彙整見 `docs/三組實驗摘要.md`，細節見 progress_notes 第 11–13 節。link prediction 版待做（與使用者確認 NC 先、LP 之後）。
- `docs/attack_design.md`：評估（第 4 節）、防禦對照（第 5 節）、攻擊資料介面（第 6 節）已備；T-SPEAR（第 3 節）與 LoReTTA（第 3b 節）的攻擊設計都已完成。
- 完整的進度、困難與解決方案在 `docs/progress_notes.md`。使用者會拿它向指導教授報告，有新進度或新困難時要同步更新。

## 程式碼結構

- `taco_official/`：TACO 官方程式碼加最小修補。官方原樣在 commit `d887d0a`，之後的修補分開 commit，標記為 `# [patch]`。
  - `src/train.py` 新增的參數：`--fix_best`、`--fix_cast`（預設 0，即官方行為）、`--seed`、`--tag`。執行後會把 a[i][j][run] 矩陣存成 `results/kindle/*_raw.pkl`。
  - 另有 `--data_dir`、`--eval_data_dir`（讀被修改的資料 / 指定評估用的圖）與 `--defense {none,feat,emb,smooth,emb+smooth}`（實作在 `src/defense.py`），全部預設為官方行為。
  - 資料在 `taco_official/data/kindle/`，是 DGL graph 的 pickle：`sub_graph_{t}_by_edges`、`mask_seed_{run}`、`statistics`。
- `scripts/summarize_taco.py`：從 raw pkl 計算 AP / AF / LA。AF 有兩種定義：官方程式碼版和標準版。`--baseline` 做成對檢定，`--matrix` 印出各任務矩陣。
- `scripts/check_stealth.py`：不可察覺性統計。`scripts/make_random_perturbation.py`：同預算隨機對照資料，也是攻擊輸出格式的範例（見 `docs/attack_design.md` 第 6 節）。
- `attacks/`：改良版攻擊，由研究者實作（見 `docs/progress_notes.md` 第 8.2、9.5 節）。
- `data/prepare_kindle.py`、`taco/models.py`：早期的 DGL-free 移植。目前實驗不使用，以官方程式碼為準。
- `../ref/`（不在 repo 內）：三篇論文的官方程式碼 clone。

## 環境與指令

- 跑 TACO 一律用 `.venv-taco`（Python 3.11、torch 2.4.0+cu121、DGL 2.4.0 cu121），並設定 `DGLBACKEND=pytorch`。
- `.venv`（Python 3.12、torch 2.15）只給 DGL-free 的早期程式碼使用。
- 硬體：RTX 3050 4GB、11GB RAM、WSL2。TACO 一個 run 約 2 分鐘。
- 重現 clean baseline：

```bash
cd taco_official/src && DGLBACKEND=pytorch ../../.venv-taco/bin/python -W ignore train.py --Dataset kindle --method DYGRA --gnn GCN --reduction_rate 0.5 --buffer_size 200 --num_runs 10 --seed 0 --tag _official
```

```bash
cd taco_official && ../.venv-taco/bin/python ../scripts/summarize_taco.py results/kindle/DYGRA_GCN_kindle_reduction_0.5_official_raw.pkl
```

- 長時間的實驗用背景執行。Python 寫入 log 檔會緩衝，看不到即時輸出不代表卡住。

## 慣例

- 用繁體中文回覆。
- GitHub repo `yiting-224/taco-cgl-attack` 維持 private。
- 修改官方程式碼時保持最小修補、預設維持官方行為，並在 `docs/progress_notes.md` 記錄原因。
- 回報結果時要誠實：沒驗證過的推測要標明「尚未驗證」。
