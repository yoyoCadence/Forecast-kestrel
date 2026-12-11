# 美股與加密幣價格前瞻樣本 · 2026-12-11

本批新增 4 題。前一批已有 BTC/USDT 定時收盤價題；本批新增 NVDA、TSLA、ETH 和 SOL。依最後完整收盤選擇距離最近的可交易門檻，每個標的一個合約。選題與預測封存後才讀取合約市場報價。

| 標的 | 嚴格高於門檻 | 價格觀測（台灣時間） | 盲估 | 反方自審 | 市場中點 |
| --- | ---: | --- | ---: | ---: | ---: |
| NVDA | 125 USD | 12/12 05:00 | 54.66% | 46.28% | 39.00% |
| TSLA | 350 USD | 12/12 05:00 | 44.35% | 35.46% | 21.50% |
| ETH | 1400 USDT | 12/15 01:00 | 61.26% | 53.52% | 65.00% |
| SOL | 60 USDT | 12/15 01:00 | 39.93% | 30.06% | 24.00% |

## 可重算模型

以最近十筆完整收盤的九個日對數報酬計算樣本標準差 `sigma`。給定價格 `S`、門檻 `K` 與天數 `T`，盲估使用 `Phi(log(S/K)/(sigma*sqrt(T)))`。美股歷史樣本對應 11/27、11/30、12/1–4、12/7–10 的正常交易時段。幣價樣本是 12/1–10 的已完成綜合日線。美股採 1 個交易日，加密幣從上一日完整收盤到指定時點按日曆時間計算。

同模型自審使用擷取時可見的較新價格代理值，另把延續弱勢當成敏感度情境。自審機率是零漂移與 `z - 0.25` 情境的等權平均，`z = log(S/K)/(sigma*sqrt(T))`。這個弱勢位移是假設，尚未經已結算樣本校準。美股盤後報價不代表指定 Pyth K 線，幣價綜合報價也可能偏離 Binance 指定交易對。

市場基準是封存後擷取的雙邊中點。Gamma 資料列更新時間可能和報價實際變動時點不同。結算依合約指定來源，嚴格高於門檻才是 Yes。比較每題的盲估、自審與市場 Brier 分數，另外把兩檔科技股和兩個山寨幣各標記為共享風險群組，避免當成四份獨立績效證據。交易成本或實際報酬未由此測試估計。

## NVDA · 125 USD

- 合約目標為 Yes，合約 ID `7722356`。[Polymarket 合約](https://polymarket.com/event/nvda-close-above-on-december-11-2026/nvda-close-above-125-on-december-11-2026)
- 判定。Yes is strictly above the 125 threshold; equality or less are No. Use the published unrounded Pyth close for the final minute of regular trading on December 11 US Eastern. If absent, use the last valid Pyth regular-session price; for a Pyth outage or equivalent, apply the contract's primary-exchange fallback. Apply split-adjustment rules. A non-session or no-trade day is void. Official 50/50 or a genuinely invalid contract is void. The observation boundary is 2026-12-11T21:00:00Z; the ledger deadline includes a one-minute adjudication buffer. [指定結算資料源](https://pythdata.app/explore/Equity.US.NVDA%2FUSD)
- 原始資料。最近一筆完整收盤為 `125.57`，12/10 美東 19:59 盤後價為 `125.15`。歷史樣本由舊到新為 `150.25, 152.31, 156.42, 151.72, 150.57, 138.81, 130.87, 129.86, 132.82, 125.57`。歷史波動使用調整後收盤，合約門檻與當期價格按未四捨五入的合約口徑。 [歷史行情](https://stockanalysis.com/stocks/nvda/history/?period=daily)
- 盲估 54.66%。樣本日波動 3.89%，預測期間 1.000000 個交易日。
- 自審 46.28%。沿用波動、以更新的現貨或盤後代理值重估。預測期間 1.000000，零漂移 51.23%，延續弱勢 41.33%。
- 來源擷取 `2026-12-11T08:21:35.195Z`。共同證據截止 `2026-12-11T08:21:39.474Z`。自審封存 `2026-12-11T08:22:11.109365+00:00`。
- 市場基準 39.00%。Yes 買／賣報價 `0.37 / 0.41`，擷取 `2026-12-11T08:22:19.299Z`，Gamma 資料列更新 `2026-12-11T08:19:50.377264Z`。

## TSLA · 350 USD

- 合約目標為 Yes，合約 ID `7722350`。[Polymarket 合約](https://polymarket.com/event/tsla-close-above-on-december-11-2026/tsla-close-above-350-on-december-11-2026)
- 判定。Yes is strictly above the 350 threshold; equality or less are No. Use the published unrounded Pyth close for the final minute of regular trading on December 11 US Eastern. If absent, use the last valid Pyth regular-session price; for a Pyth outage or equivalent, apply the contract's primary-exchange fallback. Apply split-adjustment rules. A non-session or no-trade day is void. Official 50/50 or a genuinely invalid contract is void. The observation boundary is 2026-12-11T21:00:00Z; the ledger deadline includes a one-minute adjudication buffer. [指定結算資料源](https://pythdata.app/explore/Equity.US.TSLA%2FUSD)
- 原始資料。最近一筆完整收盤為 `347.87`，12/10 美東 19:59 盤後價為 `346.25`。歷史樣本由舊到新為 `400, 413.73, 424.46, 424.59, 424.76, 410.65, 368.12, 364.7, 349.02, 347.87`。 [歷史行情](https://stockanalysis.com/stocks/tsla/history/)
- 盲估 44.35%。樣本日波動 4.29%，預測期間 1.000000 個交易日。
- 自審 35.46%。沿用波動、以更新的現貨或盤後代理值重估。預測期間 1.000000，零漂移 40.10%，延續弱勢 30.82%。
- 來源擷取 `2026-12-11T08:21:35.195Z`。共同證據截止 `2026-12-11T08:21:39.474Z`。自審封存 `2026-12-11T08:22:11.111186+00:00`。
- 市場基準 21.50%。Yes 買／賣報價 `0.19 / 0.24`，擷取 `2026-12-11T08:22:19.488Z`，Gamma 資料列更新 `2026-12-11T08:19:50.377264Z`。

## ETH · 1400 USDT

- 合約目標為 Yes，合約 ID `7660122`。[Polymarket 合約](https://polymarket.com/event/ethereum-above-on-december-14-2026/ethereum-above-1400-on-december-14-2026)
- 判定。Yes is strictly above the 1400 threshold; equality or less are No. Use the final close of the specified Binance ETH/USDT one-minute candle closing at 12:00 ET December 14. Ignore every other trading pair or exchange. Official 50/50 or a genuinely invalid contract is void. The observation boundary is 2026-12-14T17:00:00Z; the ledger deadline includes a one-minute adjudication buffer. [指定結算資料源](https://www.binance.com/en/trade/ETH_USDT)
- 原始資料。最近一筆完整收盤為 `1448.1`，擷取時報表中的當日未完成綜合價為 `1434.1`。歷史樣本由舊到新為 `1661.7, 1645, 1611, 1412.4, 1327.9, 1431.3, 1442.1, 1428.8, 1509.6, 1448.1`。 [歷史行情](https://www.coinglass.com/currencies/ETH/historical-data/2026)
- 盲估 61.26%。樣本日波動 6.13%，預測期間 3.708333 個日曆日。
- 自審 53.52%。沿用波動、以更新的現貨或盤後代理值重估。預測期間 3.359960，零漂移 58.48%，延續弱勢 48.57%。
- 來源擷取 `2026-12-11T08:21:35.195Z`。共同證據截止 `2026-12-11T08:21:39.474Z`。自審封存 `2026-12-11T08:22:11.11255+00:00`。
- 市場基準 65.00%。Yes 買／賣報價 `0.64 / 0.66`，擷取 `2026-12-11T08:22:19.731Z`，Gamma 資料列更新 `2026-12-11T08:21:50.524515Z`。

## SOL · 60 USDT

- 合約目標為 Yes，合約 ID `7660170`。[Polymarket 合約](https://polymarket.com/event/solana-above-on-december-14-2026/solana-above-60-on-december-14-2026)
- 判定。Yes is strictly above the 60 threshold; equality or less are No. Use the final close of the specified Binance SOL/USDT one-minute candle closing at 12:00 ET December 14. Ignore every other trading pair or exchange. Official 50/50 or a genuinely invalid contract is void. The observation boundary is 2026-12-14T17:00:00Z; the ledger deadline includes a one-minute adjudication buffer. [指定結算資料源](https://www.binance.com/en/trade/SOL_USDT)
- 原始資料。最近一筆完整收盤為 `57.879`，擷取時報表中的當日未完成綜合價為 `56.85`。歷史樣本由舊到新為 `72.412, 70.443, 68.795, 57.583, 56.543, 61.249, 59.248, 59.65, 62.384, 57.879`。 [歷史行情](https://www.coinglass.com/currencies/SOL/historical-data/2026)
- 盲估 39.93%。樣本日波動 7.32%，預測期間 3.708333 個日曆日。
- 自審 30.06%。沿用波動、以更新的現貨或盤後代理值重估。預測期間 3.359960，零漂移 34.39%，延續弱勢 25.73%。
- 來源擷取 `2026-12-11T08:21:35.195Z`。共同證據截止 `2026-12-11T08:21:39.474Z`。自審封存 `2026-12-11T08:22:11.113904+00:00`。
- 市場基準 24.00%。Yes 買／賣報價 `0.22 / 0.26`，擷取 `2026-12-11T08:22:19.913Z`，Gamma 資料列更新 `2026-12-11T08:17:50.760583Z`。
