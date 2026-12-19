# 首批前瞻樣本完整結算 · 2026-12-19

[原始 20 題配對](2026-12-11-polymarket-cohort-01.md)已全數評分，12 題 Yes、8 題 No。[累計結算 CSV](2026-12-19-polymarket-cohort-01-settlements-10.csv)保留[上一批](2026-12-18-cohort-settlements-09.md)收據與凍結的預測基準。

日本央行於 12/18 以 7 比 2 將無擔保隔夜拆款利率目標從約 1.25% 提高至約 1.50%，相差 25 個基點，符合原合約目標。OANDA Japan 在當地 11:58（02:58 UTC）已公開刊載結果，以分鐘精度記錄。Polymarket 於 04:56:44.336526 UTC 結算，Yes／No 支付 1／0。[日本央行 12 月決議](https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2026/k261218a.pdf) · [前次利率](https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2026/k260918a.pdf) · [公開時間](https://www.oanda.jp/lab-education/market_news/boj-dec-2026-review/) · [市場結算](https://gamma-api.polymarket.com/markets/4713375)

## 配對 Brier 分數

分數越低越好。市場減模型的正差代表模型誤差較低。各組均以同一組有效題目比較三種機率。

| 合約／樣本 | 有效題數 | 盲估 | 自審 | 市場 | 市場 − 盲估 | 市場 − 自審 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 日本央行升息 25 基點 | 1 | 0.004900 | 0.012100 | 0.000020 | −0.004880 | −0.012080 |
| 首批事件樣本 | 20／20 | 0.204885 | 0.214540 | 0.205574 | +0.000689 | −0.008966 |
| 股票組 | 2／2 | 0.201132 | 0.207163 | 0.209163 | +0.008031 | +0.002000 |
| 幣價組 | 2／2 | 0.154760 | 0.153200 | 0.090050 | −0.064710 | −0.063150 |

首批平均 Log Loss 依盲估、自審與市場分別為 0.589440、0.621531、0.568673。盲估的 Brier 微幅領先市場，自審的兩種平均分數均高於盲估。只移除英格蘭銀行一題做敏感度檢查，盲估 Brier 為 0.205937，市場為 0.180049，可見整體排名對單題敏感。這是目的性抽樣，央行題共享總體風險。[價格組結算](2026-12-16-cohort-settlements-07.md)內兩檔股票與兩個幣價也各自共享風險，組內樣本不能視為獨立。

```sh
python -m kestrel.cohort_scoring docs/research/2026-12-11-polymarket-cohort-01.csv docs/research/2026-12-19-polymarket-cohort-01-settlements-10.csv
python -m kestrel.cohort_scoring docs/research/2026-12-11-equity-crypto-price-cohort.csv docs/research/2026-12-16-equity-crypto-price-cohort-settlements.csv
```
