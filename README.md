# TACO-CGL Robustness Study

研究目標：以 TACO（NeurIPS 2024）為持續圖學習（CGL）基底，評估 CTDG 投毒攻擊（T-SPEAR, AAAI 2024；LoReTTA, AAAI 2026）移植到 CGL 後，能否造成災難性遺忘。

> **目前狀態：前期建置階段。** 只完成資料前處理與骨幹模型；TACO 主框架、攻擊、實驗與結果都還沒做。詳見 [docs/progress_notes.md](docs/progress_notes.md)。

## 參考論文與官方程式碼

| 角色 | 論文 | 官方程式碼 |
|---|---|---|
| CGL 基底 | A Topology-aware Graph Coarsening Framework for Continual Graph Learning (TACO) | https://github.com/hanxiaoxue114/TACO |
| 攻擊一 | Spear and Shield: Adversarial Attacks and Defense Methods for Model-Based Link Prediction on CTDGs (T-SPEAR) | https://github.com/wooner49/T-spear-shield |
| 攻擊二 | LoReTTA: A Low Resource Framework To Poison Continuous Time Dynamic Graphs | https://github.com/ansh997/LoReTTA |

## 目前內容

```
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

## 資料

Kindle metadata（約 101MB）：

```bash
mkdir -p ../raw-data && curl -L -o ../raw-data/meta_Kindle_Store.json.gz https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/metaFiles2/meta_Kindle_Store.json.gz
```

```bash
.venv/bin/python data/prepare_kindle.py --raw ../raw-data/meta_Kindle_Store.json.gz --out data/kindle
```
