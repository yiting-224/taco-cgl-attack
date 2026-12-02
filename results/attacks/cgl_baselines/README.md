# 一般 CGL 對照：TACO vs Fine-tune / ER / SSM / EWC / TWP（遺忘隔離，各論文原始預算，Kindle + ACM）

設定：前面任務乾淨訓練，只毒最後一個任務（Kindle task 4、ACM task 9），乾淨評估，10 runs（seed 0、共用 mask）。所有方法用**同一份**毒化資料
（`results/attacks/paper_forgetting/` 那組，由獨立代理 GCN 產生，攻擊者不知道目標 CGL 方法）。GCN、lr 1e-2、50 epochs、評估方式都和 TACO 相同。
每個方法和自己的 clean 做成對檢定，4 個攻擊聯合 Holm 校正；`*` = 兩種檢定 p 都 < 0.05。ΔAF 單位為百分點（pp），括號內為相對變化（ΔAF ÷ clean AF）。

| 方法 | 類型 | 實作 |
|---|---|---|
| TACO | 粗化合併 | DYGRA（數字取自 `paper_forgetting/`） |
| Fine-tune | 無 | 每個任務只用當期快照訓練 |
| ER | 重放 | reservoir buffer 200（更新規則與時機同 TACO），buffer 節點在原快照上計算（完整 2-hop 感受野） |
| SSM | 子圖重放 | 照官方 QueuQ/SSM（degree-based sampler）：每任務每類 ⌈200/(任務數×類數)⌉ 個中心節點（Kindle 7、ACM 5），每個中心每跳平均 5 個鄰居，重放稀疏化的誘導子圖 |
| EWC | 正則化 | 照 CGLB `ewc_model.py`，λ = 10000（CGLB 預設） |
| TWP | 正則化 | 照 CGLB `twp_model.py`，λ_l = λ_t = 10000、β = 0.01（CGLB 預設）；另跑 λ_l = λ_t = 100 |

**Kindle**

| 方法 | clean AF | clean LA | T-SPEAR | LoReTTA | TGA | MemFreeze |
|---|---|---|---|---|---|---|
| TACO | 3.14 | 84.76 | +0.14（+5%） | +0.02（+1%） | +0.28（+9%） | −0.06（−2%） |
| ER | 3.25 | 84.92 | +0.62\*（+19%） | +0.58\*（+18%） | +3.80\*（+117%） | +0.58\*（+18%） |
| Fine-tune | 3.52 | 84.98 | +0.61\*（+17%） | +0.54\*（+15%） | +4.91\*（+139%） | +0.60\*（+17%） |
| SSM | 3.33 | 84.94 | +0.59\*（+18%） | +0.49\*（+15%） | +3.76\*（+113%） | +0.56\*（+17%） |
| EWC | 2.92 | 84.81 | +0.54\*（+18%） | +0.49\*（+17%） | +2.83\*（+97%） | +0.30\*（+10%） |
| TWP (λ=10000) | 0.70 | 76.38 | −0.01（−2%） | −0.09（−13%） | +0.36（+51%） | +0.06（+8%） |
| TWP (λ=100) | 1.67 | 83.56 | +0.71\*（+42%） | +0.52\*（+31%） | +4.22\*（+252%） | +0.52\*（+31%） |

**ACM**

| 方法 | clean AF | clean LA | T-SPEAR | LoReTTA | TGA | MemFreeze |
|---|---|---|---|---|---|---|
| TACO | 9.41 | 76.77 | −0.39（−4%） | +0.31（+3%） | −0.87\*（−9%） | −0.77\*（−8%） |
| ER | 19.16 | 77.60 | +0.39（+2%） | +0.13（+1%） | +0.15（+1%） | −0.01（−0%） |
| Fine-tune | 22.21 | 78.44 | +1.06（+5%） | +0.39（+2%） | +1.15（+5%） | +0.09（+0%） |
| SSM | 19.68 | 78.25 | +1.06（+5%） | +0.44（+2%） | +1.45（+7%） | +0.21（+1%） |
| EWC | 15.07 | 77.94 | +0.27（+2%） | +0.41\*（+3%） | +0.40（+3%） | +0.04（+0%） |
| TWP (λ=10000) | 6.51 | 65.66 | +0.02（+0%） | +0.01（+0%） | +0.09（+1%） | +0.03（+0%） |
| TWP (λ=100) | 20.50 | 76.71 | +0.03（+0%） | +0.11（+1%） | +0.76（+4%） | −0.15（−1%） |

判讀：
- Kindle：同一份毒化資料，ER、Fine-tune、SSM、EWC、TWP（λ=100）四個攻擊全部讓 AF 顯著上升，TACO 都不顯著。重放（ER）、子圖重放（SSM）、正則化（EWC、TWP）都擋不住，表示 TACO 的抗性主要來自粗化合併；粗化內部是哪個機制，尚未驗證。
- TWP（CGLB 預設 λ=10000）沒被打忘，但 clean LA 只有 76.4（其他約 85），是參數被綁死、新任務學不起來；λ=100 時 LA 83.6，就和其他方法一樣被打忘。TACO 則是 LA 84.8 且不被打忘。
- ACM：一般 CGL 本身遺忘就很嚴重（多數 clean AF 15–22，run 間差異大），唯一顯著上升的是 EWC + LoReTTA（+0.41，相對 +3%）；TACO 的兩個顯著值是負的（遺忘減少）。無法區分 TACO 和一般 CGL。

完整數字（AP / AF / LA、CI、p 值）見 `summary.json`；圖見 `figures/all_cgl_forgetting.png`（全部方法）、`figures/taco_vs_cgl_forgetting.png`、`figures/cgl_forgetting.png`。

注意（Kindle）：TGA 在 run 0 特別大（Fine-tune AF 18.2、ER 13.4）。攻擊資料是用 mask_seed_0 的訓練切分產生，剛好和 run 0 相同。
排除 run 0 後，ΔAF 仍為 +3.78（Fine-tune）、+3.06（ER），p < 1e-8，且每個攻擊 run 的 AF 都高於所有 clean run。

白箱版本（代理模型 = 目標 CGL 方法本身）沒有做，攻擊程式未修改。Fine-tune、ER 的 run 0 在倒數第二個任務之後的 checkpoint 存在 `ckpt/`，留給白箱版本使用。

重現：

```bash
bash scripts/experiments/cgl_baselines_forgetting.sh kindle "finetune er ewc twp ssm twp100"
bash scripts/experiments/cgl_baselines_forgetting.sh ACM "finetune er ewc twp ssm twp100"
.venv-taco/bin/python scripts/plot_cgl_baselines.py
```
