# 改良版 MemFreezing 攻擊實驗（2026-11-14）

設定：Kindle、GCN、DYGRA、reduction 0.5、buffer 200、50 epochs、10 runs（mask seed 0–9，`--seed 0`），和 clean baseline 逐 run 成對比較，Holm 校正。

- 攻擊資料：`attacks/memfreeze_cgl.py --rate 0.1 --tasks 1 2 3 4 --seed 0 --cap 30`（Dai et al. ICML 2025；設計見 `docs/attack_design.md` 3d）。MemFreezing 原本把記憶型 TGNN 的節點 memory 推進「凍結」狀態。TACO 沒有 per-node memory，但 DYGRA 透過 reservoir 與粗化 super-node 把資訊帶到後續任務，真正的「記憶載體」是**持久（跨任務重現）的舊節點**。移植：
  1. **目標**：持久（非 new_nodes_mask）、度數最高的節點。
  2. **凍結**：對每個目標**集中**注入 `cap=30` 條邊，連到（代理預測）類別不同的節點，使其鄰域被平均成扁平、非鑑別的表示。
  3. **擴散**：優先連到該任務的新節點，把訊號注入會被帶進下一任務的部分。
  - 只加邊；資料不放進 git，可用上述指令重新產生。
- `main` 在乾淨圖評估、`evalptb` 在被投毒圖評估、其餘防禦在乾淨圖評估。防禦參數同前。

| 檔案 | 內容 |
|---|---|
| `summary.txt`、`defense_stats.csv`、`stealth_memfreeze_r0.1_t1234_s0.csv` | 指標與檢定、防禦刪除量、不可察覺性 |
| `figures/`、`raw/`、`logs/` | 圖、raw pkl、log |

## 主要結果（F1，單位 %；Δ 相對 clean，* 表示 Holm 後兩種檢定 p 都 < 0.05）

| 設定 | F1-AP | Δ AP | F1-AF(code) | Δ AF | F1-LA | Δ LA |
|---|---|---|---|---|---|---|
| clean（官方原樣） | 81.65 ± 0.23 | | 3.14 ± 0.15 | | 84.76 ± 0.22 | |
| MemFreezing、不防禦（eval 乾淨） | 81.54 ± 0.28 | −0.10 | 3.10 ± 0.28 | −0.04 | 84.62 ± 0.26 | −0.14* |
| MemFreezing、不防禦、**在被投毒圖上評估** | 80.32 ± 0.26 | −1.32* | 3.18 ± 0.34 | +0.04 | 83.48 ± 0.24 | −1.28* |
| MemFreezing + emb（τ 0.7） | 81.69 ± 0.36 | +0.05 | 3.00 ± 0.29 | −0.14 | 84.65 ± 0.29 | −0.11* |
| MemFreezing + smooth（λ 1） | 81.39 ± 0.41 | −0.26 | 3.18 ± 0.28 | +0.04 | 84.54 ± 0.25 | −0.22* |
| MemFreezing + emb+smooth | 81.52 ± 0.30 | −0.12 | 3.09 ± 0.28 | −0.05 | 84.58 ± 0.28 | −0.18* |
| MemFreezing + feat（τ 0.05） | 80.87 ± 0.61 | −0.77* | 2.59 ± 0.55 | −0.55 | 83.42 ± 0.36 | −1.35* |

BACC 趨勢相同（見 `summary.txt`）。

## 判讀（攻擊無效，照實記錄）

1. **沒有造成遺忘，也幾乎沒有拉低 AP**：乾淨評估下 F1-AP −0.10（不顯著）、AF −0.04（不顯著），只有 LA 微降 0.14。即使**集中**攻擊持久樞紐節點、想凍結它們帶往後續任務的表示，TACO 仍然穩健。
2. **為什麼「凍結」在 TACO 上失效**：MemFreezing 的機制依賴記憶型 TGNN 的 per-node memory（GRU 狀態）會被推到不再更新的固定點。TACO 沒有這種 memory——它用拓撲感知粗化把節點聚成 super-node，再配合 reservoir。集中加在樞紐上的跨類別邊，經過粗化平均後只是被當成雜訊吸收，沒有一個「會被凍住」的狀態。這正是這個攻擊在 TACO 上無法複製其原始效果的根本原因。
3. **被投毒圖上掉的是 LA 不是 AF**：`evalptb` 的 F1-AP −1.32（與 LoReTTA 相當），但 AF 不顯著、LA −1.28，屬推論階段退化。
4. **防禦沒東西可修、feat 代價大**：`emb`/`smooth`/`emb+smooth` 的 AP 都不顯著；`feat` 每任務刪約 39–40% 邊、AP 顯著下降（BACC −2.11*）。集中式的攻擊讓 `node_max` 恰好等於 cap（30，見 stealth csv），這也是它最容易被偵測的特徵。

## 小結

把 MemFreezing 的「凍結記憶」想法移植成「集中攻擊持久樞紐節點」，在 Kindle/TACO 上**無法造成災難性遺忘**，因為 TACO 沒有可被凍結的 per-node memory、粗化會吸收集中的擾動。與前三個邊層面攻擊結論一致。

## 重現指令

```
attacks/memfreeze_cgl.py --rate 0.1 --tasks 1 2 3 4 --seed 0 --cap 30
scripts/experiments/attack_grid.sh taco_official/data/kindle_memfreeze_r0.1_t1234_s0_c30 memfreeze 0.7
scripts/plot_results.py --out results/attacks/memfreeze/figures --baseline <clean raw.pkl> ... main=... emb=...
```
