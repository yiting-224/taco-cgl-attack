# TACO-CGL Robustness Study

研究目標：以 TACO（NeurIPS 2024）為持續圖學習（CGL）基底，評估 CTDG 投毒攻擊（T-SPEAR, AAAI 2024；LoReTTA, AAAI 2026）移植到 CGL 後，能否造成災難性遺忘。

> **目前狀態：** 原始 TACO 已在 Kindle（GCN，10 runs）上重現：F1-AP 81.65 ± 0.23（論文 82.97 ± 2.05），BACC-AP 77.00 ± 0.53（論文 76.43 ± 2.53）。
>
> 四個已發表攻擊都已移植到 TACO 的快照圖**節點分類**設定並各自完成 10-run 實驗：**T-SPEAR**（[結果](results/attacks/tspear/)）、**LoReTTA**（[結果](results/attacks/loretta/)）、**TGA 梯度攻擊**（[結果](results/attacks/tdga/)）、**MemFreezing**（[結果](results/attacks/memfreeze/)）。在相同 10% 邊預算下，**沒有任何一個造成災難性遺忘**（乾淨評估 AF 皆不顯著上升），與同預算隨機對照一致。其中只有白箱梯度的 TGA 顯著拉低乾淨評估 AP（−0.83），但完全來自學習準確率（LA）、AF 持平，仍非遺忘。連結預測（link prediction）版本待做（TACO 官方僅支援節點分類）。彙整見 [docs/三組實驗摘要.md](docs/三組實驗摘要.md)，細節見 [docs/progress_notes.md](docs/progress_notes.md) 第 10–13 節。

## 參考論文與官方程式碼

| 角色 | 論文 | 官方程式碼 |
|---|---|---|
| CGL 基底 | A Topology-aware Graph Coarsening Framework for Continual Graph Learning (TACO) | https://github.com/hanxiaoxue114/TACO |
| 攻擊一 | Spear and Shield: Adversarial Attacks and Defense Methods for Model-Based Link Prediction on CTDGs (T-SPEAR) | https://github.com/wooner49/T-spear-shield |
| 攻擊二 | LoReTTA: A Low Resource Framework To Poison Continuous Time Dynamic Graphs | https://github.com/ansh997/LoReTTA |

## 目前內容

```
taco_official/           TACO 官方程式碼 + 最小修補（diff 見 commit 歷史）
scripts/summarize_taco.py 由原始結果矩陣計算 AP / AF
results/taco_reproduction/ 重現實驗的原始結果與 log
data/prepare_kindle.py   TACO Kindle 前處理（三個步驟合併；不依賴 DGL）
taco/models.py           GCN / GAT / GIN，純 PyTorch 重寫（對應 TACO src/models.py）
docs/progress_notes.md   進度、困難與解決方案（報告用）
```

## 環境

- Python 3.12、PyTorch 2.15（CUDA）、numpy、scipy、scikit-learn、nltk、pandas
- 建立環境：

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python torch numpy scipy scikit-learn nltk pandas matplotlib
```

## TACO 官方程式碼環境（.venv-taco）

Python 3.11、`torch==2.4.0`（PyPI，CUDA 12.1）、DGL 2.4.0 cu121（conda 頻道 `dglteam/label/th24_cu121` 的套件，解壓後放進 venv），以及 `numpy<2`、scipy、pygsp、quadprog、sortedcontainers、scikit-learn、nltk。安裝細節見進度筆記第 7.1–7.2 節。

## 資料

Kindle metadata（約 101MB）：

```bash
mkdir -p ../raw-data && curl -L -o ../raw-data/meta_Kindle_Store.json.gz https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/metaFiles2/meta_Kindle_Store.json.gz
```

```bash
.venv/bin/python data/prepare_kindle.py --raw ../raw-data/meta_Kindle_Store.json.gz --out data/kindle
```
