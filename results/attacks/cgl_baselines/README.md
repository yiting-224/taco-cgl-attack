# 一般 CGL 對照：Fine-tune / ER vs TACO（遺忘隔離，各論文原始預算，Kindle + ACM）

設定：前面任務乾淨訓練，只毒最後一個任務（Kindle task 4、ACM task 9），乾淨評估，10 runs（seed 0、共用 mask）。三種方法用**同一份**毒化資料
（`results/attacks/paper_forgetting/` 那組，由獨立代理 GCN 產生，攻擊者不知道目標 CGL 方法）。
每個方法和自己的 clean 做成對檢定，4 個攻擊聯合 Holm 校正；`*` = 兩種檢定 p 都 < 0.05。

- Fine-tune：每個任務只用當期快照訓練，沒有防遺忘機制。
- ER：Fine-tune 加上 reservoir 重放（buffer 200，更新規則與時機同 TACO），buffer 節點在原快照上計算（保留完整 2-hop 感受野）。
- TACO：DYGRA + 粗化合併（數字取自 `paper_forgetting/`）。

**Kindle**

| ΔAF（F1） | TACO | ER | Fine-tune |
|---|---|---|---|
| clean AF | 3.14 | 3.25 | 3.52 |
| T-SPEAR | +0.14 | +0.62\* | +0.61\* |
| LoReTTA | +0.02 | +0.58\* | +0.54\* |
| TGA | +0.28 | **+3.80\*** | **+4.91\*** |
| MemFreeze | −0.06 | +0.58\* | +0.60\* |

**ACM**

| ΔAF（F1） | TACO | ER | Fine-tune |
|---|---|---|---|
| clean AF | 9.41 | 19.16 | 22.21 |
| T-SPEAR | −0.39 | +0.39 | +1.06 |
| LoReTTA | +0.31 | +0.13 | +0.39 |
| TGA | −0.87\* | +0.15 | +1.15 |
| MemFreeze | −0.77\* | −0.01 | +0.09 |

判讀：Kindle 上同一份毒化資料打一般 CGL 會造成顯著遺忘，打 TACO 不會；ER ≈ Fine-tune，表示 TACO 的抗性主要來自粗化合併。
ACM 上一般 CGL 本身遺忘就很嚴重（clean AF 約 20，run 間 10–43），攻擊在 ER、Fine-tune 上都不顯著（效果集中在 run 4、6），無法區分。

完整數字（AP / AF / LA、CI、p 值）見 `summary.json`；圖見 `figures/taco_vs_cgl_forgetting.png`。

注意（Kindle）：TGA 在 run 0 特別大（Fine-tune AF 18.2、ER 13.4）。攻擊資料是用 mask_seed_0 的訓練切分產生，剛好和 run 0 相同。
排除 run 0 後，ΔAF 仍為 +3.78（Fine-tune）、+3.06（ER），p < 1e-8，且每個攻擊 run 的 AF 都高於所有 clean run。

白箱版本（代理模型 = 目標 CGL 方法本身）沒有做，攻擊程式未修改。run 0 在 task 3 之後的 checkpoint 存在 `ckpt/`，留給白箱版本使用。

重現：

```bash
bash scripts/experiments/cgl_baselines_forgetting.sh kindle
bash scripts/experiments/cgl_baselines_forgetting.sh ACM
.venv-taco/bin/python scripts/plot_cgl_baselines.py
```
