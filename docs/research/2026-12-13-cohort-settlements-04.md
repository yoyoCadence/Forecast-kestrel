# 前瞻樣本結算 · 2026-12-13 第二次查核

在[原始 20 題樣本](2026-12-11-polymarket-cohort-01.md)新增兩筆已核實結算。[累計結算 CSV](2026-12-13-polymarket-cohort-01-settlements-04.csv)保留[上一批報告](2026-12-13-cohort-settlements-03.md)的五筆收據。三組原始機率沿用封存快照。

| 目標 | 結果 | 已可知時間（UTC） | Gamma 關閉時間（UTC） |
| --- | --- | --- | --- |
| Alex Pereira 正式擊敗 Sergei Pavlovich | Yes，Pereira 1／Pavlovich 0 | 12/13 04:25:54，直播文字紀錄已報終結。UFC 確認第 2 回合 2:28 KO。[UFC](https://www.ufc.com/news/ufc-335-oliveira-vs-lopes-results) · [Uncrowned 直播紀錄](https://sports.yahoo.com/mma/live/ufc-335-live-results-oliveira-vs-lopes-updates-round-by-round-scoring-for-tonights-bmf-fights-191500193.html) | [12/13 04:45:57.831898](https://gamma-api.polymarket.com/markets/7482950) |
| 美國聯邦政府在 12/12 美東時間結束前因撥款中斷而停擺 | No，Yes 0／No 1 | 12/13 05:00:00，完整判定窗結束。白宮證實 12/12 簽署 H.R. 1520，AP 報導停擺已避免。[白宮](https://www.whitehouse.gov/briefings-statements/2026/12/congressional-bill-h-r-1520-signed-into-law/) · [AP](https://apnews.com/article/f13c82f6a5b1f25e14dc8a0cf4792a03) | [12/13 07:00:54.055860](https://gamma-api.polymarket.com/markets/6364436) |

## 配對分數

| 方法 | Brier | Log Loss |
| --- | ---: | ---: |
| Blind | 0.255757 | 0.731736 |
| Reviewed | 0.289600 | 0.823542 |
| Polymarket | 0.142899 | 0.408325 |

七題可評分（六題 Yes、一題 No），十三題仍待核實。自審的平均 Brier 比盲估高 0.033843。分數描述這批先完成的配對樣本。

```sh
python -m kestrel.cohort_scoring docs/research/2026-12-11-polymarket-cohort-01.csv docs/research/2026-12-13-polymarket-cohort-01-settlements-04.csv
```
