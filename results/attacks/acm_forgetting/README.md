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
- **檢定力限制(重要)**:ACM 的 ΔAF 95% CI 半寬為 ±0.45–0.56,約是 Kindle(±0.08–0.13)的 5 倍,檢定力不足以偵測 Kindle 上 +0.17 那種量級的微小效應。因此 Kindle 的 TGA 訊號**在 ACM 未能重現,但也無法排除其存在**,要判定需要更多 runs。可確定的是:ACM 上**沒有偵測到任何大幅(災難性)遺忘**。
- ACM 的 clean AF(9.41)比 Kindle(3.14)高且**波動極大**(run 間 ±5),反映其 10 任務、每任務 LCC 較小;本實驗**未偵測到**攻擊造成的變化。

## 結論

ACM 上沒有偵測到邊層面投毒造成的遺忘(含大幅/災難性遺忘),與 Kindle 的主結論一致。Kindle 上 TGA 的微小訊號(AF +0.17\*)在 ACM 未能重現,但 ACM 檢定力不足,**無法判定該訊號是否跨資料集存在**;需更多 runs(例如 30)才能縮小 CI。

## 檔案

- `raw/`:5 個 10-run raw pkl(clean + 4 攻擊)
- `logs/`:訓練 log
- `figures/forgetting_both.png`:Kindle vs ACM 的 ΔAF 對照(含 95% CI)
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
