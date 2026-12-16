# 前瞻樣本結算 · 2026-12-16

本次新增四份可評分收據，並保留先前的封存機率、報價和結算收據。[事件組累計 CSV](2026-12-16-polymarket-cohort-01-settlements-07.csv) · [價格組累計 CSV](2026-12-16-equity-crypto-price-cohort-settlements.csv)

| 合約目標 | 結果 | 可知時間（UTC） | 公開來源 |
| --- | --- | --- | --- |
| 以色列與伊朗停火依合約定義延續至 12/15 | Yes | 12/15 22:50:51.055444（可核實的市場結算） | [Polymarket 最終支付](https://gamma-api.polymarket.com/markets/6367369) · [AP 當日報導](https://apnews.com/article/eb82c77adf0e1bda46ce251a1779ed60) · [直接攻擊追蹤](https://naw.observer/strike-tracker) |
| 智利央行 12 月維持利率不變 | No，升息 25 基點至 4.75% | 12/15 21:00:00（發布紀錄） | [智利央行](https://www.bcentral.cl/contenido/-/detalle/prensa/comunicados-rpm/comunicado-rpm-diciembre-2026) · [發布時間](https://www.investing.com/economic-calendar/interest-rate-decision-492) · [Polymarket 最終支付](https://gamma-api.polymarket.com/markets/5673503) |
| ETH/USDT 嚴格高於 1400 | Yes，1448.62 USDT | 12/14 17:00:00 | [Binance 1m K 線](https://data-api.binance.vision/api/v3/klines?symbol=ETHUSDT&interval=1m&startTime=1797267540000&endTime=1797267599999&limit=1) · [Polymarket 最終支付](https://gamma-api.polymarket.com/markets/7660122) |
| SOL/USDT 嚴格高於 60 | No，57.17 USDT | 12/14 17:00:00 | [Binance 1m K 線](https://data-api.binance.vision/api/v3/klines?symbol=SOLUSDT&interval=1m&startTime=1797267540000&endTime=1797267599999&limit=1) · [Polymarket 最終支付](https://gamma-api.polymarket.com/markets/7660170) |

停火合約涵蓋伊朗當地 12/15 23:59。規則限定符合類型且直接命中任一方領土的雙方攻擊，並涵蓋歸因及有爭議時的補查。公開計分時間採已驗證的最終結算時刻。幣價使用美東 12/14 11:59:00 開始、11:59:59.999 結束的一分鐘現貨 K 線，收盤在美東中午、台灣 12/15 01:00 固定。

## 配對 Brier 分數

三組用相同已結算樣本，分數越低越好。差值是市場減模型，正值代表模型誤差較低。

| 合約／樣本 | 有效題數 | 盲估 | 自審 | 市場 | 市場 − 盲估 | 市場 − 自審 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 以色列與伊朗停火 | 1 | 0.003600 | 0.008100 | 0.000506 | −0.003094 | −0.007594 |
| 智利央行維持利率 | 1 | 0.490000 | 0.422500 | 0.792100 | +0.302100 | +0.369600 |
| 20 題事件樣本 | 15／20 | 0.258867 | 0.269627 | 0.227736 | −0.031131 | −0.041891 |
| NVDA | 1 | 0.205572 | 0.288584 | 0.372100 | +0.166528 | +0.083516 |
| TSLA | 1 | 0.196692 | 0.125741 | 0.046225 | −0.150467 | −0.079516 |
| 股票組 | 2／2 | 0.201132 | 0.207163 | 0.209163 | +0.008031 | +0.002000 |
| ETH | 1 | 0.150079 | 0.216039 | 0.122500 | −0.027579 | −0.093539 |
| SOL | 1 | 0.159440 | 0.090360 | 0.057600 | −0.101840 | −0.032760 |
| 幣價組 | 2／2 | 0.154760 | 0.153200 | 0.090050 | −0.064710 | −0.063150 |
| 價格組合計 | 4／4 | 0.177946 | 0.180181 | 0.149606 | −0.028340 | −0.030575 |

NVDA 與 TSLA 共享美股科技因子，ETH 與 SOL 共享幣市因子。表中的組別均值是描述性統計，相關題目不能視為獨立重複實驗。央行決策同樣共享全球貨幣環境。

```sh
python -m kestrel.cohort_scoring docs/research/2026-12-11-polymarket-cohort-01.csv docs/research/2026-12-16-polymarket-cohort-01-settlements-07.csv
python -m kestrel.cohort_scoring docs/research/2026-12-11-equity-crypto-price-cohort.csv docs/research/2026-12-16-equity-crypto-price-cohort-settlements.csv
```
