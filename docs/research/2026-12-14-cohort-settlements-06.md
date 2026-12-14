# Kai Cenat Marvel 馬拉松結算 · 2026-12-14

[原始 20 題樣本](2026-12-11-polymarket-cohort-01.md)的 Kai Cenat 題新增一筆 Yes。[累計結算 CSV](2026-12-14-polymarket-cohort-01-settlements-06.csv)保留[上一批](2026-12-14-cohort-settlements-05.md)的十二筆收據和各組分數。

合約以最後一部電影實際播出的最後畫格判定完成，條件是直播結束、永久轉往其他活動，或 24 小時內未續播。官方 VOD 起點為 2026-12-11 22:07:21 UTC。《The Fantastic Four: First Steps》的片尾字幕在 VOD 1:50:19 仍可見，1:50:20 已切回房間全景，將最後播放時間定位在 12/11 23:57:40–41 UTC。1:53:00 已切換到長時間回歸倒數，後續取樣至存檔即將結束仍是倒數畫面。公開計分以這個已可核實的轉換時間 **12/12 00:00:21 UTC** 為準。兩個時間均早於合約截止。精確 Gamma 合約 ID 7679430 的最終支付為 Yes 1／No 0。[片尾畫格](https://www.twitch.tv/videos/2956017265?t=1h50m19s) · [倒數轉換](https://www.twitch.tv/videos/2956017265?t=1h53m00s) · [Gamma](https://gamma-api.polymarket.com/markets/slug/will-kai-cenat-finish-his-marvel-movie-marathon-by-december-12)

| 樣本 | 題數 | Blind Brier | Reviewed Brier | Market Brier | Market − Blind | Market − Reviewed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kai Cenat Marvel 馬拉松 | 1 | 0.062500 | 0.084100 | 0.000020 | −0.062480 | −0.084080 |
| 20 題樣本累計平均 | 13／20 | 0.260723 | 0.277985 | 0.201803 | −0.058920 | −0.076182 |

13 題可評分，其中 9 題 Yes、4 題 No，另有 7 題待核實。Reviewed 平均 Brier 較 Blind 高 0.017262。

```sh
python -m kestrel.cohort_scoring docs/research/2026-12-11-polymarket-cohort-01.csv docs/research/2026-12-14-polymarket-cohort-01-settlements-06.csv
```
