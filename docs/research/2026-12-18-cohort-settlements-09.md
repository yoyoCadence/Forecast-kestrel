# 前瞻樣本結算 · 2026-12-18

[首批 20 題](2026-12-11-polymarket-cohort-01.md)新增兩筆可評分收據。沿用原始盲估、自審與市場快照。[累計結算 CSV](2026-12-18-polymarket-cohort-01-settlements-09.csv)

| 12 月合約目標 | 官方決議 | 結果 | 可知時間（UTC） | 公開證據 |
| --- | --- | --- | --- | --- |
| 英格蘭銀行維持利率 | 5 比 4 維持 Bank Rate 4.00% | Yes | 12/17 12:00 | [決議](https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/2026/december-2026?type=content) · [發布時點](https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/2026/december-2026) · [市場最終支付](https://gamma-api.polymarket.com/markets/5727013) |
| 歐洲央行維持存款利率 | 升息 25 基點至 2.75%，12/23 生效 | No | 12/17 13:15 | [決議](https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261217~97b834c192.en.html) · [發布時點](https://www.ecb.europa.eu/press/govcdec/mopo/html/index.et.html) · [市場最終支付](https://gamma-api.polymarket.com/markets/4570946) |

各題以同一結算結果比較三組 Brier。分數越低越好，市場減模型的正差代表模型誤差較低。

| 合約／樣本 | 有效題數 | 盲估 Brier | 自審 Brier | 市場 Brier | 市場 − 盲估 | 市場 − 自審 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 英格蘭銀行維持利率 | 1 | 0.184900 | 0.220900 | 0.690561 | +0.505661 | +0.469661 |
| 歐洲央行維持存款利率 | 1 | 0.006400 | 0.002500 | 0.000020 | −0.006380 | −0.002480 |
| 首批事件樣本 | 19／20 | 0.215411 | 0.225195 | 0.216393 | +0.000982 | −0.008802 |

英格蘭銀行一題貢獻 0.505661 的市場減盲估單題差。首批盲估在 Brier 指標上微幅領先市場，市場的平均 Log Loss 仍較低（0.598365 對盲估 0.616644）。央行題共享總體環境，樣本均值僅供描述。待評分的是日本央行 12 月決策。[價格組結算](2026-12-16-cohort-settlements-07.md)

```sh
python -m kestrel.cohort_scoring docs/research/2026-12-11-polymarket-cohort-01.csv docs/research/2026-12-18-polymarket-cohort-01-settlements-09.csv
```
