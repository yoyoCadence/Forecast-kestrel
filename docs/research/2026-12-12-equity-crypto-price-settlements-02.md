# 前瞻價格樣本結算 · 2026-12-12 · 股票組

本報告承接[第一批結算報告](2026-12-12-cohort-settlements-01.md)的股票待核項目，使用[原始封存報告](2026-12-11-equity-crypto-price-cohort.md)與[機率及市場基準 CSV](2026-12-11-equity-crypto-price-cohort.csv)。[結算 CSV](2026-12-12-equity-crypto-price-cohort-settlements.csv)

## 指定結算價格

兩檔股票均使用 Pyth Terminal 的 1m Candles。美東 12/11 15:59 開始的 K 線標示為 Regular，於美東 16:00（UTC 21:00、台灣 12/12 05:00）收完，二元結果在此時可知。圖表顯示的 Close 與同一頁匯出 CSV 的 UTC 20:59 列一致。依原合約，嚴格高於門檻才成立。

| 標的 | 門檻（USD） | Open | High | Low | Close | 結果 | Gamma Yes／No 支付 | Gamma 關閉（12/11 UTC） |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| [NVDA](https://app.pyth.com/explore/Equity.US.NVDA%2FUSD) | 125 | 127.7825 | 127.902 | 127.425 | 127.46 | Yes | [1／0](https://gamma-api.polymarket.com/markets/7722356) | 21:51:50.602836 |
| [TSLA](https://app.pyth.com/explore/Equity.US.TSLA%2FUSD) | 350 | 349.45997 | 349.505 | 349.11 | 349.14 | No | [0／1](https://gamma-api.polymarket.com/markets/7722350) | 21:51:47.223013 |

## 配對 Brier 分數

三組機率均先於指定觀測時點封存，各題依同一個 `p − y` 的平方計分。差值為 Market 減去模型的 Brier，正值代表模型誤差較低。

| 樣本 | 有效樣本 | Blind | Reviewed | Market | Market − Blind | Market − Reviewed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| NVDA | 1 | 0.20557156 | 0.28858384 | 0.37210000 | 0.16652844 | 0.08351616 |
| TSLA | 1 | 0.19669225 | 0.12574116 | 0.04622500 | -0.15046725 | -0.07951616 |
| 股票組平均 | 2／2 | 0.201131905 | 0.20716250 | 0.20916250 | 0.008030595 | 0.00200000 |
| 幣價組平均 | 0／2 | — | — | — | — | — |

股票組自審的平均 Brier 比盲估高 0.006030595。NVDA 與 TSLA 共享美股科技因子，兩題的誤差可能相關。ETH 與 SOL 共享幣市風險，指定 Binance Spot 一分鐘收盤為台灣 12/15 01:00（UTC 12/14 17:00），兩題尚未到觀測時間。事件組仍為[第一批的兩筆合格結算](2026-12-12-cohort-settlements-01.md)。

```sh
python -m kestrel.cohort_scoring docs/research/2026-12-11-equity-crypto-price-cohort.csv docs/research/2026-12-12-equity-crypto-price-cohort-settlements.csv
```
