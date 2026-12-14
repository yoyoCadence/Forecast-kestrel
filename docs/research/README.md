# 研究與預測紀錄

| 日期 | 報告 | 紀錄 |
| --- | --- | --- |
| 2026-12-14 | [Kai Cenat 結算及 Polymarket 累計](2026-12-14-cohort-settlements-06.md) | 官方 VOD 判定、十三筆可評分結果 |
| 2026-12-14 | [Polymarket 累計結算](2026-12-14-cohort-settlements-05.md) | 十二筆可評分結果及各組 Brier |
| 2026-12-13 | [Polymarket 累計結算](2026-12-13-cohort-settlements-04.md) | 七筆可評分結果及 Brier／Log Loss |
| 2026-12-12 | [前瞻首批結算](2026-12-12-prospective-pilot-settlement-01.md) | GPT‑6.3 Astra 公開推出、判定依據與 Brier／Log Loss |
| 2026-12-11 | [前瞻首批 5 題](2026-12-11-prospective-pilot.md) | 封存的盲估、自審、證據和判定規則 |
| 2026-12-11 | [Polymarket 前瞻樣本 01](2026-12-11-polymarket-cohort-01.md) | 20 個配對、[原始機率與報價 CSV](2026-12-11-polymarket-cohort-01.csv)、錯配更正 |
| 2026-12-11 | [美股與加密幣價格前瞻樣本](2026-12-11-equity-crypto-price-cohort.md) | NVDA、TSLA、ETH、SOL 的機率、來源和[市場基準 CSV](2026-12-11-equity-crypto-price-cohort.csv) |
| 2026-12-10 | [CTCI 9933](ctci-9933-2026-12-10.md) | 研究報告 |

新增結算或機率更新時，以新紀錄連回原報告，保留初次封存的快照。市場比較依相同的合約、可查證的價格時點及實際結果，保留排除原因。

## 重算 Polymarket 配對分數

在 repo 根目錄執行以下指令。第二個 CSV 是逐題查證後另存的結算紀錄。省略它可檢查封存資料及待結算題數。

```sh
python -m kestrel.cohort_scoring docs/research/2026-12-11-polymarket-cohort-01.csv receipts.csv
```

結算 CSV 的欄名如下，每個合約限一列。結果尚待查證時省略該列。

```csv
contract_id,target,outcome,effective_at,verified_at,source_url,settlement_url,rationale
```

- `contract_id` 與 `target` 必須對應原始快照。`yes` 指原先預測的目標結果成立，例如 `Eagles` 勝出。`no` 指相反的有效結果。
- `effective_at` 是依凍結規則最早已可知結果的時間，`verified_at` 是已核實結果及最終市場支付的時間。兩者均使用含時區的 ISO 8601。`source_url` 連至結果來源，`settlement_url` 連至可核對合約最終狀態的來源。`rationale` 記錄如何映射到目標結果和認定時間。
- 使用 `void` 記錄無效或 50/50 結算。使用 `excluded` 記錄合約錯配或其他經查實的排除情形；只有 `excluded` 可留空 `effective_at`。兩者都保留來源及理由。
- 計分器以三個估計都早於結果可知的題目為同一配對樣本。它核對封存報價中點與目標方向，並輸出盲估、自審、市場的 Brier score、Log Loss 及覆蓋數。市場 Brier 減去該方法的 Brier 是其相對市場改善量。

回報時一併附上已配對數及待結算數。程式讀取操作者查證的結果與來源，計分屬於這批目的性樣本的描述統計。

在填寫結算紀錄前，可用以下指令查核 Gamma 的合約 ID、結果標籤及市場支付。加入可重複的 `--contract-id` 可限縮查詢範圍。

```sh
python -m kestrel.cohort_market_check docs/research/2026-12-11-polymarket-cohort-01.csv
```

輸出保留合約原文、目標、查核時間、支付及 Gamma 來源。`binary_payout` 與 `split_payout` 提供市場結果。`provider_pending`、`provider_unavailable` 和 `requires_review` 需留待後續核對。填寫結算紀錄前，仍須比對封存規則及實際結果來源，並獨立確認最早可知時間。`provider_closed_at` 是平台關閉紀錄。[Polymarket Gamma API](https://docs.polymarket.com/api-reference/markets/get-market-by-id) · [Polymarket 結算規則](https://docs.polymarket.com/concepts/resolution)

美股與加密幣價格樣本可直接傳入兩個指令，使用 `docs/research/2026-12-11-equity-crypto-price-cohort.csv`。計分輸出按 `equities` 和 `crypto-spot` 分組，保留股票與幣價各自的覆蓋數及誤差。只有在指定價格觀測時間到達後才接受二元結果。價格落在門檻、指定資料源缺失及其他特殊情況仍依各份合約的原始規則判定；同類資產的誤差可能相關。

為價格樣本加上 `--verify-binance`，可在時間到達後取得 ETH、SOL 指定幣對的 Binance Spot 一分鐘收盤。例行核對保留原始收盤字串、完整查詢網址、合約觀測時點及與市場支付的一致性。精確等於門檻判為 No。若兩邊不同，先回查原始規則與最終支付，再考慮是否納入計分。股票仍依合約指定的 Pyth 來源與備用規則確認。[Binance Spot K 線規格](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints)
