# 前瞻樣本結算 · 2026-12-13

本次在 [20 題原始封存](2026-12-11-polymarket-cohort-01.md)新增三筆獨立查證的結算。 [累計結算 CSV](2026-12-13-polymarket-cohort-01-settlements.csv)包含[前次報告](2026-12-12-cohort-settlements-01.md)的兩筆收據和本次新增三筆。原始盲估、自審及市場基準皆沿用封存 CSV。

## 新增結果

下列時間為 2026-12-12 UTC。可知時間依合約和公開結果證據，Gamma 關閉時間另列。

| 封存合約目標 | 結果 | 最早可核實的可知時間 | Gamma 關閉時間 | 判定依據 |
| --- | --- | --- | --- | --- |
| BTC／USDT 美東中午收盤嚴格高於 46,000 | Yes（1／0） | 17:00:00 | [17:54:45.727989](https://gamma-api.polymarket.com/markets/7611453) | 16:59:00 開始的一分鐘 K 線在 16:59:59.999 結束，收盤 47,987.65 USDT。[Binance Spot](https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1m&startTime=1797094740000&endTime=1797094799999&limit=1) |
| 巴塞隆納正規時間勝 Málaga | Yes（1／0） | 19:24:54 | [22:07:50.776067](https://gamma-api.polymarket.com/markets/7581389) | 常規時間含補時結束，Málaga 0–6 巴塞隆納。BBC 19:24:54 公布下半場完場比分，19:25:05 全場紀錄確認。[LaLiga](https://www.laliga.com/es-GB/partido/temporada-2026-2027-laliga-ea-sports-malaga-cf-fc-barcelona-16) · [BBC 即時紀錄](https://www.bbc.com/sport/football/live/cwy7r1zl11l6t) |
| Madrid-Barajas 最高溫落在 14°C | Yes（1／0） | 23:00:00 | [23:26:07.230463](https://gamma-api.polymarket.com/markets/7717655) | 馬德里當地 12/12 的 48 筆合格例行觀測中，15:30 UTC 的 14/04 為最高。當地翌日首筆例行觀測出現在 23:00 UTC，依規則此時確定當日最高值。[Aviation Weather Center](https://aviationweather.gov/api/data/metar?ids=LEMD&format=raw&date=2026-12-13T02:00:00Z&hours=30) |

三題的最早可知時間均晚於原始三組機率封存，均可評分。原始 20 題中其餘 15 題仍待結算或核實。原報告已排除的兩場基輔迪納摩錯配維持排除。

美國政府停擺合約在查核時仍開放。白宮證實 12/12 簽署 H.R. 1520，AP 於 17:59:34 UTC 報導避免停擺，仍待完整事件窗和最終支付。Kai Cenat 官方 VOD 標題列出最後一部電影，仍待核實合格畫格與支付。FURIA 以 2–0 擊敗 1win 晉級決賽，冠軍結果待定。[白宮](https://www.whitehouse.gov/briefings-statements/2026/12/congressional-bill-h-r-1520-signed-into-law/) · [AP](https://apnews.com/article/f13c82f6a5b1f25e14dc8a0cf4792a03) · [Twitch](https://www.twitch.tv/videos/2956017265) · [HLTV](https://www.hltv.org/news/46238/furia-reach-second-consecutive-major-final-with-2-0-victory-over-1win)

## 20 題樣本的配對 Brier 分數

每題以同一個二元結果計算 `(p − y)²`，合格題目等權平均。市場減模型為正代表模型誤差較小。

| 合約 | Blind | Reviewed | Market | Market − Blind | Market − Reviewed |
| --- | ---: | ---: | ---: | ---: | ---: |
| 巴塞隆納勝 Málaga | 0.04410000 | 0.06760000 | 0.01322500 | -0.03087500 | -0.05437500 |
| UAP 解密 | 0.67240000 | 0.73960000 | 0.00648025 | -0.66591975 | -0.73311975 |
| Predict.fun | 0.10240000 | 0.18490000 | 0.00021025 | -0.10218975 | -0.18468975 |
| Barajas 最高溫 14°C | 0.65610000 | 0.68890000 | 0.45562500 | -0.20047500 | -0.23327500 |
| BTC／USDT 高於 46,000 | 0.09610000 | 0.12250000 | 0.12602500 | +0.02992500 | +0.00352500 |
| 20 題樣本平均（n = 5） | 0.31422000 | 0.36070000 | 0.12031310 | -0.19390690 | -0.24038690 |

Reviewed 平均 Brier 較 Blind 增加 0.04648000。目前五題皆為 Yes，平均分數反映這批已可評分題目的表現。

## 指定時點價格組

[原始價格批次](2026-12-11-equity-crypto-price-cohort.md)中的 NVDA 和 TSLA 沿用[既有 Pyth 結算](2026-12-12-equity-crypto-price-settlements-02.md)。台灣 12/12 05:00，NVDA 收盤 127.46，高於 125，結果 Yes；TSLA 收盤 349.14，未高於 350，結果 No。ETH 與 SOL 的 Binance 指定觀測為台灣 12/15 01:00，查核時尚未到達。

| 組別 | 有效樣本 | Blind | Reviewed | Market |
| --- | ---: | ---: | ---: | ---: |
| 股票 | 2／2 | 0.20113190 | 0.20716250 | 0.20916250 |
| 幣價 | 0／2 | — | — | — |

NVDA 與 TSLA 共享科技股風險，ETH 與 SOL 共享幣市風險。各組內的結果與誤差可能相關。

```sh
python -m kestrel.cohort_scoring docs/research/2026-12-11-polymarket-cohort-01.csv docs/research/2026-12-13-polymarket-cohort-01-settlements.csv
python -m kestrel.cohort_scoring docs/research/2026-12-11-equity-crypto-price-cohort.csv docs/research/2026-12-12-equity-crypto-price-cohort-settlements.csv
```
