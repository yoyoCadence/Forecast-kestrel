# 前瞻樣本結算 · 2026-12-17

[原始 20 題配對](2026-12-11-polymarket-cohort-01.md)新增兩筆 No，原始盲估、自審與市場基準均沿用封存資料。[累計結算 CSV](2026-12-17-polymarket-cohort-01-settlements-08.csv)

- **NVIDIA 另一位董事宣布離任**。美東 12/15 23:59 前未找到符合原合約定義的公告或離任。12/7 的 SEC Item 5.02 涉及高管薪酬與黃仁勳先前離職及復職，本題排除黃仁勳。觀察窗在 12/16 05:00 UTC 結束，Polymarket 於 07:02:00.756903 UTC 確認 No（Yes／No 支付 0／1）。[NVIDIA 申報](https://investor.nvidia.com/financial-info/sec-filings/default.aspx) · [SEC 文件](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000100/nvda-20261207.htm) · [Polymarket 最終支付](https://gamma-api.polymarket.com/markets/7403844)
- **沙烏地王儲實體出席 G20 邁阿密峰會**。沙烏地通訊社記錄王儲開幕以視訊與會，外交大臣代表王儲到場，並出席第二天會議。兩日峰會已舉行並發布成果。合約要求本人在會期到場，Polymarket 最終支付為 No。採 12/16 07:06:43.918283 UTC 的結算記錄作為可核實的結果確認時間。[沙烏地通訊社開幕報導](https://www.spa.gov.sa/en/N2754603) · [第二天報導](https://www.spa.gov.sa/en/N2755658) · [歐盟峰會成果](https://www.consilium.europa.eu/en/meetings/international-summit/2026/12/14-15/) · [Polymarket 最終支付](https://gamma-api.polymarket.com/markets/7549278)

| 合約／樣本 | 有效題數 | 盲估 Brier | 自審 Brier | 市場 Brier | 市場 − 盲估 | 市場 − 自審 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| NVIDIA 另一位董事離任 | 1 | 0.016900 | 0.010000 | 0.003969 | −0.012931 | −0.006031 |
| 王儲實體出席 G20 | 1 | 0.001600 | 0.000900 | 0.000870 | −0.000730 | −0.000030 |
| 20 題事件樣本 | 17／20 | 0.229500 | 0.238547 | 0.201228 | −0.028272 | −0.037319 |

Brier 越低越好。其餘三題為英格蘭銀行、歐洲央行及日本央行的 12 月決策。股票與幣價各兩題的結果和組內相關性說明見[價格組結算](2026-12-16-cohort-settlements-07.md)。

```sh
python -m kestrel.cohort_scoring docs/research/2026-12-11-polymarket-cohort-01.csv docs/research/2026-12-17-polymarket-cohort-01-settlements-08.csv
```
