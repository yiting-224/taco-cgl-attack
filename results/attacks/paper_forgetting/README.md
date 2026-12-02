# 遺忘隔離（各論文原始預算）

把先前「遺忘隔離」實驗的統一 10% 預算，換成每篇攻擊論文自己的原始預算後重跑。
設定不變：任務 0..N−2 乾淨訓練，只毒最後一個任務（Kindle task 4、ACM task 9），
乾淨評估，10 runs 共用 mask seed，clean baseline 沿用不重跑。

各攻擊採用的原始預算：

| 攻擊 | 原始預算 | 選邊準則 |
|---|---|---|
| T-SPEAR | 被毒任務去重無向邊的 30% | 代理模型連結頭預測「最不可能發生」的跨點對優先加入 |
| LoReTTA | 30% 擾動率 | PageRank 刪邊 + 保度數改接 |
| TGA | 每個被鎖定的舊節點最多 10 次連結修改 | 梯度符號翻邊 |
| MemFreezing | 5% 節點為受害者，每個 10 條邊 | 集中到持續存在的 hub 節點 |

實際改動邊數（無向邊、不含自環，由 `perturbation_log.pkl` 計算；百分比相對被毒任務原本邊數，Kindle task 4 = 50,123 條、ACM task 9 = 45,486 條）：

| 攻擊 | Kindle | ACM |
|---|---|---|
| T-SPEAR | 加 15,036（30%） | 加 13,645（30%） |
| LoReTTA | 刪 15,036、加 15,033（共 60%） | 刪 13,645、加 13,643（共 60%） |
| TGA | 加 66,180、刪 16,590（共 165%） | 加 92,774、刪 11,751（共 230%） |
| MemFreezing | 加 9,210（18%） | 加 13,750（30%） |

**結果：兩個資料集、四個攻擊都沒有讓 AF（遺忘的直接指標）顯著上升。** 數字見
[summary.txt](summary.txt)，圖見 [figures/paper_forgetting_both.png](figures/paper_forgetting_both.png)。

Kindle 上 TGA 的 AF 點估計最大（+0.28）但不顯著（p=0.09），且它的 AP 下降（−0.70）
幾乎全來自 LA（−0.44），屬於「在被毒任務上學得差」，不是遺忘舊任務。ACM 上所有顯著的
AF 變化都是負的（遺忘略為下降），沒有任何一個是攻擊成功的方向。

結論：把預算從統一 10% 換成各論文原始（更大）的預算，不改變結論——邊層面投毒最後一個
任務，在 TACO 上（Kindle、ACM）都不造成災難性遺忘。

## 重現

```bash
bash scripts/experiments/paper_forgetting.sh          # 產生資料 + 8 組 × 10 runs 訓練
.venv-taco/bin/python scripts/summarize_taco.py --baseline \
  taco_official/results/kindle/DYGRA_GCN_kindle_reduction_0.5_official_raw.pkl \
  results/attacks/paper_forgetting/raw/DYGRA_GCN_kindle_reduction_0.5_kpaper_{tspear,loretta,tdga,memfreeze}_raw.pkl
```
