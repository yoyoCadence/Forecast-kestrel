# 前瞻樣本結算 · 2026-12-14

[原始 20 題樣本](2026-12-11-polymarket-cohort-01.md)新增五筆已核實結果。[累計結算 CSV](2026-12-14-polymarket-cohort-01-settlements-05.csv)保留[上一批](2026-12-13-cohort-settlements-04.md)的七筆收據。所有機率沿用原始封存快照。

| 原始合約目標 | 實際結果 | 最早核實的可知時間（UTC） | 結果來源與最終支付 |
| --- | --- | --- | --- |
| FURIA 奪得 PGL Singapore Major | Yes，3–1 擊敗 NAVI | 12/13 14:54:00 | [HLTV 冠軍報導](https://www.hltv.org/news/46243/furia-crowned-pgl-major-singapore-champions-with-3-1-victory-over-navi) · [Gamma](https://gamma-api.polymarket.com/markets/6684984) |
| 布朗擊敗獵鷹 | Yes，27–13 | 12/13 21:02:42 | [布朗隊賽報](https://www.clevelandbrowns.com/news/browns-27-falcons-13-final-score-stats-game-recap) · [ESPN 完場紀錄](https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873110) · [Gamma](https://gamma-api.polymarket.com/markets/7442356) |
| 老鷹擊敗小馬 | No，小馬 27–0 | 12/13 20:50:15 | [NFL 完場比數](https://www.nfl.com/schedules/2026/by-team/philadelphia-eagles) · [ESPN 完場紀錄](https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873114) · [Gamma](https://gamma-api.polymarket.com/markets/7442365) |
| 公羊與 49 人總分至少 47 分 | No，27–12 共 39 分 | 12/14 00:19:53 | [公羊隊賽報](https://www.therams.com/news/game-recap-rams-fall-to-49ers-27-12-at-levi-s-stadium-week-14-2026) · [ESPN 完場紀錄](https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873120) · [Gamma](https://gamma-api.polymarket.com/markets/7508768) |
| 諾丁漢森林正規時間擊敗桑德蘭 | No，2–2 | 12/13 15:55:58 | [英超賽報](https://www.premierleague.com/en/news/4793738/sunderland-fight-back-for-point-against-forest) · [Sky Sports 完場更新](https://www.skysports.com/football/sunderland-vs-n-forest/live/6184774994106549232#13036645) · [Gamma](https://gamma-api.polymarket.com/markets/slug/epl-sun-not-2026-12-13-not) |

Kai Cenat 合約的 Gamma 最終支付列為 Yes。已找到官方 VOD 和直播當天的片段索引，合約要求的最後畫格及可知時間仍待核實，本次分數保留此題待核。[官方 Twitch VOD](https://www.twitch.tv/videos/2956017265) · [Gamma](https://gamma-api.polymarket.com/markets/slug/will-kai-cenat-finish-his-marvel-movie-marathon-by-december-12)

## 配對 Brier 分數

各欄使用同一批合格事件，分數越低越好。市場減模型為正代表模型誤差較小。

| 合約／樣本 | 題數 | Blind | Reviewed | Market | Market − Blind | Market − Reviewed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FURIA 冠軍 | 1 | 0.688900 | 0.739600 | 0.680625 | −0.008275 | −0.058975 |
| 布朗勝 | 1 | 0.072900 | 0.090000 | 0.148225 | +0.075325 | +0.058225 |
| 老鷹勝 | 1 | 0.360000 | 0.336400 | 0.342225 | −0.017775 | +0.005825 |
| 公羊與 49 人總分至少 47 | 1 | 0.270400 | 0.220900 | 0.245025 | −0.025375 | +0.024125 |
| 森林勝 | 1 | 0.144400 | 0.115600 | 0.207025 | +0.062625 | +0.091425 |
| 20 題樣本累計平均 | 12／20 | 0.277242 | 0.294142 | 0.218618 | −0.058624 | −0.075524 |
| 股票組 | 2／2 | 0.201132 | 0.207163 | 0.209163 | +0.008031 | +0.002000 |
| 幣價組 | 0／2 | — | — | — | — | — |

20 題樣本有 12 題可評分，其中 8 題 Yes、4 題 No。其餘 8 題待核實。Reviewed 的累計 Brier 較 Blind 高 0.016900。股票組沿用兩筆 [Pyth 結算紀錄](2026-12-12-equity-crypto-price-settlements-02.md)，兩檔科技股共享風險。ETH 與 SOL 也共享幣市風險，指定 Binance 觀測是台灣時間 12/15 01:00。

```sh
python -m kestrel.cohort_scoring docs/research/2026-12-11-polymarket-cohort-01.csv docs/research/2026-12-14-polymarket-cohort-01-settlements-05.csv
python -m kestrel.cohort_scoring docs/research/2026-12-11-equity-crypto-price-cohort.csv docs/research/2026-12-12-equity-crypto-price-cohort-settlements.csv
```
