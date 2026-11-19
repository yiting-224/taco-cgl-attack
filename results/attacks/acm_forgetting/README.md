# ACM — 遺忘隔離實驗(第二個資料集)

**設定**:ACM(10 任務、4 類),tasks 0–8 乾淨訓練、**只毒最後一個任務 task 9**,eval 乾淨,10 runs。
GCN / DYGRA、reduction 0.5、buffer 200。成對 t + Wilcoxon vs clean;表中 p 為各攻擊單獨對 clean 的未校正值,4 個攻擊聯合 Holm 校正後全為 1.00。這是把 Kindle 的遺忘隔離實驗複製到 TACO 原論文的第二個資料集。

## 結果(F1 %)

| 設定(毒 task9) | AP | Δ AP | AF | Δ AF | LA | 顯著遺忘? |
|---|---|---|---|---|---|---|
| **clean** | 68.52 | — | 9.41 | — | 76.77 | — |
| T-SPEAR | 68.59 | +0.07 n.s. | 9.35 | −0.06 n.s. | 76.76 | 否 |
| LoReTTA | 68.35 | −0.17 n.s. | 9.60 | +0.19 n.s. | 76.76 | 否 |
| **TGA(梯度)** | 68.45 | −0.07 n.s. | 9.47 | +0.06 n.s. | 76.74 | **否** |
| MemFreezing | 68.63 | +0.11 n.s. | 9.30 | −0.11 n.s. | 76.77 | 否 |

## 關鍵發現(誠實)

- **ACM 上沒有任何攻擊造成統計顯著的遺忘**。四個攻擊的 ΔAF 都在 ±0.2 以內,且 **t 檢定與 Wilcoxon 的 p 全部遠大於 0.05**(未校正 p 為 0.39–0.85;聯合 Holm 校正後全為 1.00)。
- **Kindle 上唯一逼出顯著遺忘訊號的梯度攻擊 TGA(AF +0.17\*),在 ACM 上完全不複製**(AF +0.06,p=0.79)。這說明那個微小訊號是資料集特有、脆弱的,不是跨資料集穩定的攻擊效果。
- ACM 的 clean AF(9.41)比 Kindle(3.14)高且**波動極大**(run 間 ±5),反映其 10 任務、每任務 LCC 較小;但攻擊**動不了**它。

## 結論

TACO 對邊層面投毒的抗遺忘能力,**在第二個資料集(ACM)上同樣成立,而且比 Kindle 更乾淨——連 Kindle 上那個唯一的微小訊號都消失了**。這強化了原本的結論:邊層面投毒(含白箱梯度 TGA)無法對 TACO 造成災難性遺忘。

## 檔案

- `raw/`:5 個 10-run raw pkl(clean + 4 攻擊)
- `logs/`:訓練 log
- `figures/acm_vs_kindle_forgetting.png`:Kindle vs ACM 的 ΔAF 對照(含 95% CI)
- `summary.txt`:數值與統計摘要

## 重現

```bash
# 1. 前處理(需先下載 acm.v9.zip 到 taco_official/raw-data/)
cd taco_official/ACM-data-preprocessing
DGLBACKEND=pytorch ../../.venv-taco/bin/python 0-process_dataset.py
DGLBACKEND=pytorch ../../.venv-taco/bin/python 1-build_graph.py
DGLBACKEND=pytorch ../../.venv-taco/bin/python 2fast-get_largest_connected_component.py
DGLBACKEND=pytorch ../../.venv-taco/bin/python 3-generate_random_masks.py
# 2. 生成攻擊資料(只毒 task 9)
cd ../..
for a in tdga memfreeze tspear loretta; do .venv-taco/bin/python attacks/${a}_cgl.py --src taco_official/data/ACM --tasks 9 --seed 0; done
# 3. 訓練 + 評估
bash scripts/experiments/acm_forgetting.sh
```
