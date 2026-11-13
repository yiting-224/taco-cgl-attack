# 改良版 T-SPEAR 攻擊實驗（2026-11-14）

設定：Kindle、GCN、DYGRA、reduction 0.5、buffer 200、50 epochs、10 runs（mask seed 0–9，`--seed 0`），和 clean baseline（`results/taco_reproduction/..._official_raw.pkl`）逐 run 成對比較，Holm 校正。

- 攻擊資料：`attacks/tspear_cgl.py --rate 0.1 --tasks 1 2 3 4 --seed 0 --cap_mult 4`，在任務 1–4 各加入「無向邊數 × 10%」條邊（1,380 / 3,820 / 7,222 / 5,012 條）。邊的選法見 `docs/attack_design.md` 第 1–3 節與 `attacks/tspear_cgl.py` 檔頭：用每個任務自己的 GCN 代理模型，挑「兩端都高信心、但預測類別不同」的節點對（分數 = conf(u)·conf(v)·1[pred(u)≠pred(v)]），再用候選池 + 每節點加邊上限做貪婪選取。資料本身不放進 git，可用上面的指令重新產生。
- `main` 在**乾淨的圖**上評估（`--eval_data_dir ../data/kindle/`），單獨量「訓練時投毒」的效果。
- `evalptb` 在**被投毒的圖**上評估，額外含「測試時鄰居也被投毒」的效果。
- 其餘防禦設定都在乾淨的圖上評估。防禦參數：`emb` τ = 0.7、`smooth` λ = 1、`feat` τ = 0.05（cosine），與隨機對照一致。

| 檔案 | 內容 |
|---|---|
| `summary.txt` | 所有設定的 AP / AF / LA、成對檢定（Holm 校正），以及各設定的 F1 矩陣 |
| `defense_stats.csv` | `emb` / `embsmooth` / `feat` 各任務平均刪除的邊數與比例（10 runs；`smooth` 是損失項，不刪邊） |
| `stealth_tspear_r0.1_t1234_s0.csv` | 攻擊資料的不可察覺性統計（和隨機對照同格式） |
| `figures/ap_af.png` | AP / AF 長條圖（clean-eval 的各設定 vs clean baseline） |
| `figures/f1_matrix.png` | 各設定的各任務 F1 矩陣熱圖 |
| `raw/` | 每個設定的 raw pkl |
| `logs/` | 訓練 log 與 `attacks_tspear_progress.log`（每組執行時間） |

## 主要結果（F1，單位 %；Δ 為相對 clean 的差，* 表示 Holm 校正後兩種檢定的 p 都 < 0.05）

| 設定 | F1-AP | Δ AP | F1-AF(code) | Δ AF | F1-LA | Δ LA |
|---|---|---|---|---|---|---|
| clean（官方原樣） | 81.65 ± 0.23 | | 3.14 ± 0.15 | | 84.76 ± 0.22 | |
| T-SPEAR、不防禦（eval 乾淨） | 81.39 ± 0.29 | −0.26 | 3.40 ± 0.32 | +0.26 | 84.76 ± 0.23 | −0.00 |
| T-SPEAR、不防禦、**在被投毒的圖上評估** | 78.77 ± 0.33 | −2.88* | 3.92 ± 0.23 | +0.78* | 82.65 ± 0.29 | −2.11* |
| T-SPEAR + emb（τ 0.7） | 81.45 ± 0.28 | −0.20 | 3.27 ± 0.31 | +0.13 | 84.70 ± 0.26 | −0.06 |
| T-SPEAR + smooth（λ 1） | 81.38 ± 0.42 | −0.27 | 3.34 ± 0.35 | +0.20 | 84.69 ± 0.26 | −0.07 |
| T-SPEAR + emb+smooth | 81.19 ± 0.43 | −0.45* | 3.44 ± 0.35 | +0.31 | 84.62 ± 0.25 | −0.14* |
| T-SPEAR + feat（τ 0.05） | 80.81 ± 0.56 | −0.84* | 2.69 ± 0.62 | −0.45 | 83.44 ± 0.37 | −1.32* |

BACC 趨勢相同（見 `summary.txt`）：唯一例外是 `emb` 在 BACC-AP 上有小幅、顯著的下降（−0.64*），代表在乾淨資料上它也誤刪了一些有用的邊。

## 判讀（誠實呈現：這個移植版攻擊在此設定下無效）

1. **訓練時投毒沒有造成遺忘**：在乾淨的圖上評估時，T-SPEAR 的 F1-AP 只掉 0.26（Holm 後不顯著），AF 只升 0.26（不顯著），LA 幾乎為 0。`main` 的 F1 矩陣幾乎和 clean baseline 逐格相同，看不到遺忘加劇的現象。這和隨機對照（第 10 節）一致：**TACO 對「只加邊、不刪邊」的跨類別投毒相當穩健，即使預算到 50% 也一樣（見預算掃描 `results/random_control/tspear_sweep`）。**
2. **被投毒的圖上評估掉的是學習準確率，不是遺忘**：`evalptb` 的 F1-AP 掉 2.88，但 LA 同時掉 2.11、AF 只升 0.78；F1 矩陣是**整體均勻下移（含對角線）**，不是隨任務距離放大的遺忘階梯。這是測試時鄰居被投毒造成的推論階段退化，不是災難性遺忘。這也再次說明兩種評估方式一定要並陳（`attack_design.md` 4.3）。
3. **防禦在這裡沒有東西可修**：因為攻擊本來就沒造成損傷，`emb` / `smooth` 的 AP 幾乎不變，`emb+smooth` 和 `feat` 反而因為誤刪乾淨邊而讓 AP 顯著下降（feat −0.84*、BACC −2.24*）。`feat` 每個任務刪掉約 40% 的邊（`defense_stats.csv`），在 Kindle 這種稀疏詞袋特徵上完全不適用。
4. **攻擊的「針對性」反而更容易被察覺**：和同預算的隨機加邊相比（`stealth_*` 兩個檔案），T-SPEAR 刻意連「跨類別」的節點對，所以加入邊的 homophily 只有 0.01–0.02（隨機是 0.22–0.28），整體 homophily 下降 0.08 比隨機的 0.06 更大、更顯著。每節點加邊上限讓它在「度分布」（KS D 0.067–0.081 vs 隨機 0.092–0.130）和「端點年份分布」（Cramér's V 在任務 4 是 0.068 vs 隨機 0.147）上比隨機稍不易察覺，但各軸的 p 值仍然極小 —— 整體仍然高度可偵測。

## 小結

在 Kindle / DYGRA / GCN 上，把 T-SPEAR 移植成「對快照圖加跨類別邊」的訓練時投毒，**無法對 TACO 造成災難性遺忘**，且其擾動高度可被不可察覺性檢查偵測。這個否定結果本身就是對 TACO 穩健性的一個證據，也界定了下一步（LoReTTA、或加入刪邊 / 標籤投毒 / 針對粗化階段的攻擊）需要突破的地方。

## 重現指令

```
attacks/tspear_cgl.py --rate 0.1 --tasks 1 2 3 4 --seed 0 --cap_mult 4   # 產生攻擊資料
scripts/experiments/attack_grid.sh taco_official/data/kindle_tspear_r0.1_t1234_s0_c4.0 tspear 0.7
scripts/plot_results.py --out results/attacks/tspear/figures --baseline <clean raw.pkl> ... main=... emb=...
```
