# 前瞻樣本結算 · 2026-12-12 · 第一批

本次查核 [Polymarket 20 題](2026-12-11-polymarket-cohort-01.md)及[股票與加密幣 4 題](2026-12-11-equity-crypto-price-cohort.md)的精確合約 ID、原始目標與最終支付。下列時間均為 UTC，另列台灣指定價格時間。[可重算結算 CSV](2026-12-12-polymarket-cohort-01-settlements.csv)

## 已核實的二元結算

| 合約與目標 | 結果 | 最早可核實結果時間（UTC） | Gamma 關閉時間（UTC） | 結果依據 |
| --- | --- | --- | --- | --- |
| [Predict.fun 公開推出並可交易、轉讓的 PREDICT 治理代幣](https://gamma-api.polymarket.com/markets/7121267) | Yes（1／0） | 12/11 09:00:18.823 | 12/11 11:06:14.288845 | 12/11 09:00 的公開發行及領取與實際 Alpha 成交吻合。ALPHA_1274USDT 第一筆可核實成交的價格為 0.77423189 USDT，數量為 409.75000000。依 09:00 UTC 後的已完成交易確認代幣符合可公開交易及轉讓條件。[公開成交](https://www.binance.com/bapi/defi/v1/public/alpha-trade/agg-trades?symbol=ALPHA_1274USDT&startTime=1796979599000&endTime=1796979660000&limit=3) · [公開發行與領取時程](https://en.bloomingbit.io/feed/news/126322) |
| [美國行政部門解密此前未公開的 UAP 檔案](https://gamma-api.polymarket.com/markets/7328602) | Yes（1／0） | 12/11 13:00:00 | 12/11 14:38:14.253691 | PURSUE 第九批新增 1952 年軍方雷達與目視報告，晚於合約建立。13:00 為可核實的《華盛頓郵報》刊出時間，政府入口的確切上架時間未核實。[刊出報告](https://www.washingtonpost.com/politics/2026/12/11/ufo-scare-swept-dc-military-quietly-logged-sightings-too/) · [政府入口](https://www.war.gov/UFO/) · [第九批發布聲明轉載](https://gsmglobalnews.com/article/d20261211-mail-uap9.html) |

兩份新聞／交易證據都晚於三組機率的封存時點。市場關閉時間另列，CSV 的核實時間是本次完成公開證據與支付比對的時間。

## 配對 Brier 分數

各題以同一二元結果計算 `(p − y)²`。平均使用同批合格合約等權計算。市場減 AI 為正代表 AI 的 Brier 較低。

| 合約 | Blind | Reviewed | Market | Market − Blind | Market − Reviewed |
| --- | ---: | ---: | ---: | ---: | ---: |
| UAP 解密 | 0.67240000 | 0.73960000 | 0.00648025 | -0.66591975 | -0.73311975 |
| Predict.fun | 0.10240000 | 0.18490000 | 0.00021025 | -0.10218975 | -0.18468975 |
| 20 題樣本平均（n = 2） | 0.38740000 | 0.46225000 | 0.00334525 | -0.38405475 | -0.45890475 |

自審的平均 Brier 較盲估增加 0.07485000。其餘 18 題的精確 Gamma 合約仍未結算，當中 FURIA 的 [2–1 四強席位](https://www.hltv.org/major/match/2400792/furia-vs-spirit-pgl-major-singapore-2026)只是八強賽結果，冠軍目標仍待判定。這 20 筆中本次未見 50/50。原報告已排除的兩場基輔迪納摩錯配延續排除。

## 指定時點價格組

| 組別 | 已配對／原樣本 | Blind | Reviewed | Market |
| --- | ---: | ---: | ---: | ---: |
| 股票 | 0／2 | — | — | — |
| 幣價 | 0／2 | — | — | — |

- NVDA 嚴格高於 USD 125、TSLA 嚴格高於 USD 350。兩題的指定觀測時點為台灣 12/12 05:00（UTC 12/11 21:00）。Gamma 最終支付分別為 Yes（1／0，UTC 21:51:50.602836）及 No（0／1，UTC 21:51:47.223013）。指定 Pyth 最後一分鐘的精確收盤尚未取得，亦未證實符合啟用備用來源的條件，兩題待核。［[NVDA 市場](https://gamma-api.polymarket.com/markets/7722356) · [NVDA Pyth](https://pythdata.app/explore/Equity.US.NVDA%2FUSD)］［[TSLA 市場](https://gamma-api.polymarket.com/markets/7722350) · [TSLA Pyth](https://pythdata.app/explore/Equity.US.TSLA%2FUSD)］
- ETH/USDT 嚴格高於 1,400，SOL/USDT 嚴格高於 60。兩題的指定 Binance Spot 一分鐘收盤為台灣 12/15 01:00（UTC 12/14 17:00）。觀測時間尚未到，兩份合約均未結算。［[ETH 市場](https://gamma-api.polymarket.com/markets/7660122)］［[SOL 市場](https://gamma-api.polymarket.com/markets/7660170)］
- NVDA／TSLA 共享美股科技風險，ETH／SOL 共享加密幣市場因子。各組後續分別計分，組內合約可能相關。

```sh
python -m kestrel.cohort_scoring docs/research/2026-12-11-polymarket-cohort-01.csv docs/research/2026-12-12-polymarket-cohort-01-settlements.csv
python -m kestrel.cohort_scoring docs/research/2026-12-11-equity-crypto-price-cohort.csv
```
