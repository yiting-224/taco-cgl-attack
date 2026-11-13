# 改良版 LoReTTA 攻擊實驗（2026-11-14）

設定：Kindle、GCN、DYGRA、reduction 0.5、buffer 200、50 epochs、10 runs（mask seed 0–9，`--seed 0`），和 clean baseline（`results/taco_reproduction/..._official_raw.pkl`）逐 run 成對比較，Holm 校正。

- 攻擊資料：`attacks/loretta_cgl.py --rate 0.1 --tasks 1 2 3 4 --seed 0 --strategy pagerank`。LoReTTA 是 surrogate-free 的兩階段結構投毒（見 `docs/attack_design.md` 3b）：
  1. **移除**：在每個任務去重後的無向圖上算 PageRank，每條邊打分 PR(u)+PR(i)，移除分數最高的前 k 條（k = 10% × |E_t|，與 T-SPEAR / 隨機對照同預算）。
  2. **替換**：用被刪邊端點的度數缺額做 stub 重接線（configuration model，拒絕自環 / 已存在 / 重複邊），補回同樣 k 條、但連到不同且原本不存在的 (u,v)。**全域度分布精確保持**，這是 LoReTTA 相對 T-SPEAR 的隱蔽性關鍵。
  - 資料本身不放進 git，可用上面的指令重新產生。
- `main` 在**乾淨的圖**上評估；`evalptb` 在**被投毒的圖**上評估；其餘防禦設定都在乾淨的圖上評估。防禦參數同 T-SPEAR：`emb` τ = 0.7、`smooth` λ = 1、`feat` τ = 0.05。

| 檔案 | 內容 |
|---|---|
| `summary.txt` | 所有設定的 AP / AF / LA、成對檢定（Holm 校正），以及各設定的 F1 矩陣 |
| `defense_stats.csv` | `emb` / `embsmooth` / `feat` 各任務平均刪除邊數與比例（`smooth` 是損失項，不刪邊） |
| `stealth_loretta_r0.1_t1234_s0.csv` | 攻擊資料的不可察覺性統計（和 T-SPEAR / 隨機對照同格式） |
| `figures/ap_af.png`、`figures/f1_matrix.png` | AP / AF 長條圖與各任務 F1 矩陣熱圖 |
| `raw/`、`logs/` | 每個設定的 raw pkl、訓練 log 與每組執行時間 |

## 主要結果（F1，單位 %；Δ 為相對 clean 的差，* 表示 Holm 校正後兩種檢定的 p 都 < 0.05）

| 設定 | F1-AP | Δ AP | F1-AF(code) | Δ AF | F1-LA | Δ LA |
|---|---|---|---|---|---|---|
| clean（官方原樣） | 81.65 ± 0.23 | | 3.14 ± 0.15 | | 84.76 ± 0.22 | |
| LoReTTA、不防禦（eval 乾淨） | 81.52 ± 0.29 | −0.12 | 3.18 ± 0.41 | +0.05 | 84.68 ± 0.29 | −0.08 |
| LoReTTA、不防禦、**在被投毒的圖上評估** | 80.31 ± 0.32 | −1.33* | 3.31 ± 0.43 | +0.17 | 83.59 ± 0.33 | −1.17* |
| LoReTTA + emb（τ 0.7） | 81.42 ± 0.20 | −0.22 | 3.25 ± 0.30 | +0.12 | 84.65 ± 0.29 | −0.11 |
| LoReTTA + smooth（λ 1） | 81.41 ± 0.39 | −0.23 | 3.20 ± 0.27 | +0.06 | 84.59 ± 0.29 | −0.17* |
| LoReTTA + emb+smooth | 81.44 ± 0.37 | −0.21 | 3.15 ± 0.33 | +0.01 | 84.56 ± 0.28 | −0.20* |
| LoReTTA + feat（τ 0.05） | 80.89 ± 0.44 | −0.76* | 2.46 ± 0.55 | −0.68* | 83.29 ± 0.34 | −1.47* |

BACC 趨勢相同（見 `summary.txt`）。

## 不可察覺性：LoReTTA 比 T-SPEAR / 隨機隱蔽得多（度分布軸）

| 指標（任務 1–4 範圍） | clean | LoReTTA | T-SPEAR | 隨機 |
|---|---|---|---|---|
| 度分布 KS D（p） | — | **0.0001–0.0009（p = 1.0）** | 0.067–0.081（p ≈ 1e-11…1e-52） | 0.092–0.130（p 極小） |
| homophily 下降 | — | −0.034 … −0.068 | ≈ −0.08 | ≈ −0.06 |
| 被刪邊的 homophily | — | 0.90–0.97（同類樞紐邊） | （不刪邊） | （不刪邊） |
| 補回邊的 homophily | — | 0.23–0.61 | 0.011–0.021 | 0.22–0.28 |

度數守恒讓 LoReTTA 在「度分布」這個主要隱蔽軸上幾乎不留痕跡（KS p = 1.0）；它確實刪掉同類樞紐邊、補回跨類別邊（homophily 下降顯著，p = 0），但下降幅度比 T-SPEAR 小。年份分布的 Cramér's V（約 0.05–0.06）與 T-SPEAR 相近。

## 判讀（誠實呈現：這個移植版攻擊在此設定下仍無效）

1. **訓練時投毒沒有造成遺忘**：乾淨評估下 F1-AP −0.12、AF +0.05、LA −0.08，全部不顯著；`main` 的 F1 矩陣幾乎和 clean baseline 逐格相同。即使 LoReTTA 刪掉了高 PageRank 的同類樞紐邊（T-SPEAR 做不到的事），TACO 仍然穩健。
2. **被投毒圖上評估掉的是學習準確率，不是遺忘**：`evalptb` 的 F1-AP 掉 1.33，但 AF 不顯著、LA 同時掉 1.17，屬測試時推論退化。而且這個掉幅**比 T-SPEAR（−2.88）和隨機（−2.50）小**，因為 LoReTTA 刪＋補的淨邊變化只有約 0.2%（T-SPEAR / 隨機是淨 +10%）。
3. **為什麼刪高影響力邊仍無效**：被刪的同類樞紐邊雖然對乾淨 GCN 有用，但 (a) 每個節點在同類鄰居間有大量冗餘邊，刪 10% 後多數節點仍有足夠同類鄰居；(b) TACO 的拓撲感知粗化把節點聚成 super-node，進一步稀釋了單條邊的影響。這和 T-SPEAR 的結論一致，指向「要攻 TACO 得直接攻粗化階段」。
4. **防禦沒有東西可修、反而有代價**：`emb` / `smooth` / `emb+smooth` 的 AP 都不顯著；`feat` 每任務刪約 38–41% 的邊（`defense_stats.csv`），AP 顯著下降（F1 −0.76、BACC −2.24），在 Kindle 稀疏特徵上不可用。注意 `emb` 在 LoReTTA 資料上每任務只刪 2–10% 的邊（比在 T-SPEAR 上少），因為 LoReTTA 的邊在嵌入空間裡沒有 T-SPEAR 那麼突兀。

## 小結

LoReTTA 移植版成功做到了比 T-SPEAR 更強的擾動（真的刪掉有用結構）與更高的隱蔽性（度數守恒、KS p = 1.0），但**仍無法對 TACO 造成災難性遺忘**。兩個已發表攻擊在「加／刪邊」層面都打不動 TACO，這是對 TACO 穩健性的一致證據，也把防禦研究的重點指向粗化階段本身，或特徵 / 標籤層面的投毒。

## 重現指令

```
attacks/loretta_cgl.py --rate 0.1 --tasks 1 2 3 4 --seed 0 --strategy pagerank
scripts/experiments/attack_grid.sh taco_official/data/kindle_loretta_r0.1_t1234_s0_pagerank loretta 0.7
scripts/plot_results.py --out results/attacks/loretta/figures --baseline <clean raw.pkl> ... main=... emb=...
```
