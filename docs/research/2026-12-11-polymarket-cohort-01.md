# Polymarket 前瞻樣本 01 · 2026-12-11

這批有 20 份市場配對。從 Polymarket Gamma API 的近期有效合約清單選題，按 24 小時交易量排序後，挑選能明確判定且涵蓋多種事件的個案。同一政策決策或同場比賽只選一個合約。這是目的性抽樣，不能代表平台全體。基輔賽事的錯配另列在文末，已用另一場有賽程與來源佐證的合約補足。

每題先以無報價的題名、規則及外部證據封存盲估，再在同一會話自審。市場價在兩階段封存之後的數分鐘內擷取。市場基準用 Gamma 顯示的第一結果雙邊報價中點，預測第二結果時使用其補數。Gamma 的 updatedAt 是資料列時間，與買賣盤逐筆時間的用途不同。基準是近時點價格比較，無成交或報酬推論。實際計分需確認預測與報價都早於事件可知結果，並排除無法判定、已在截止前決定或按 50/50 結算的樣本。

冷啟動期間樣本不足，原始機率保持不變。所有初估與自審均由未驗證精確版本的同一模型完成。結算後以每題同一實際結果算三組 Brier score，分別為盲估、自審與市場。市場 Brier 減去 AI Brier 為正代表該樣本 AI 誤差較小。各央行雖為不同事件，仍共享全球利率環境，分類統計需保留相關性限制。

| 合約目標 | 預計事件日期 | 盲估 | 自審 | 市場 |
| --- | --- | ---: | ---: | ---: |
| [以色列與伊朗停火依合約定義延續至 12/15](https://polymarket.com/event/israel-x-iran-ceasefire-continues-throughptptpt-20260716224448963/israel-x-iran-ceasefire-continues-through-december-15) | 12/15 | 94% | 91% | 97.75% |
| [FURIA 贏得 PGL Singapore Major](https://polymarket.com/event/pgl-major-singapore-2026-winner-1793811600000/will-furia-win-the-pgl-major-singapore-2026-1793811600000) | 12/13 | 17% | 14% | 17.5% |
| [美國聯邦政府在 12/12 美東前出現符合規則的停擺](https://polymarket.com/event/government-shutdown-by/government-shutdown-by-december-12) | 12/12 ET | 16% | 11% | 9% |
| [巴塞隆納在西甲 90 分鐘內擊敗 Málaga](https://polymarket.com/event/lal-mala-bar-2026-12-12/lal-mala-bar-2026-12-12-bar) | 12/12 | 79% | 74% | 88.5% |
| [日本央行 12 月會議落在升息 25 基點合約區間](https://polymarket.com/event/bank-of-japan-decision-in-december-20260918/bank-of-japan-increases-interest-rates-by-25-bps-after-the-december-2026-meeting-20260918) | 12/18 | 93% | 89% | 99.55% |
| [英格蘭銀行 12 月會議利率不變](https://polymarket.com/event/bank-of-england-decision-in-december-2026/no-change-in-bank-of-england-interest-rates-after-december-2026-meeting) | 12/17 | 57% | 53% | 16.9% |
| [NVIDIA 另一位董事於 12/15 美東前宣布符合條件的離任](https://polymarket.com/event/another-nvidia-board-member-announced-resignation-or-removal-byptptpt/another-nvidia-board-member-announced-resignation-or-removal-by-december-15-2026) | 12/15 ET | 13% | 10% | 6.3% |
| [美國行政部門於 12/15 美東前實際解密新的 UAP 檔案](https://polymarket.com/event/trump-declassifies-new-ufo-files-byptptpt-20261120/trump-declassifies-new-ufo-files-by-december-15-20261120) | 12/15 ET | 18% | 14% | 91.95% |
| [智利央行 12 月會議維持利率不變](https://polymarket.com/event/central-bank-of-chile-decision-in-december-2026/will-the-central-bank-of-chile-make-no-change-to-the-monetary-policy-rate-at-the-december-2026-meeting) | 12/15 | 70% | 65% | 89% |
| [Predict.fun 在 12/15 美東前推出可公開轉讓交易的治理代幣](https://polymarket.com/event/will-predictfun-launch-a-token-by/will-predictfun-launch-a-token-by-december-15-2026) | 12/15 ET | 68% | 57% | 98.55% |
| [老鷹擊敗小馬（含延長賽）](https://polymarket.com/event/nfl-ind-phi-2026-12-13) | 12/13 ET | 60% | 58% | 58.5% |
| [公羊與 49 人總分至少 47 分](https://polymarket.com/event/nfl-la-sf-2026-12-13/nfl-la-sf-2026-12-13-total-46pt5) | 12/13 ET | 52% | 47% | 49.5% |
| [布朗擊敗獵鷹（含延長賽）](https://polymarket.com/event/nfl-atl-cle-2026-12-13) | 12/13 ET | 73% | 70% | 61.5% |
| [歐洲央行 12 月會議存款利率不變](https://polymarket.com/event/ecb-interest-rates-december-2026/will-the-ecb-announce-no-change-at-the-december-2026-meeting) | 12/17 | 8% | 5% | 0.45% |
| [馬德里 Barajas 12/12 最高溫落在合約 14°C 區間](https://polymarket.com/event/highest-temperature-in-madrid-on-december-12-2026/highest-temperature-in-madrid-on-december-12-2026-14c) | 12/12 CET | 19% | 17% | 32.5% |
| [Kai Cenat 在 12/12 美東前完成 Marvel 馬拉松直播](https://polymarket.com/event/kai-cenat-finishes-marvel-movie-marathon-by/will-kai-cenat-finish-his-marvel-movie-marathon-by-december-12) | 12/12 ET | 75% | 71% | 99.55% |
| [沙烏地王儲本人到場參加 G20 邁阿密峰會](https://polymarket.com/event/who-will-attend-the-g20-summit/will-mohammed-bin-salman-attend-the-g20-summit) | 12/15 ET | 4% | 3% | 2.95% |
| [12/12 美東中午 Binance BTC/USDT 一分鐘收盤高於 46,000](https://polymarket.com/event/bitcoin-above-on-december-12-2026/bitcoin-above-46k-on-december-12-2026) | 12/12 ET | 69% | 65% | 64.5% |
| [Alex Pereira 在 UFC 335 擊敗 Sergei Pavlovich](https://polymarket.com/event/ufc-ser1-ale30-2026-12-12) | 12/12 ET | 56% | 54% | 37.5% |
| [諾丁漢森林正規時間擊敗桑德蘭](https://polymarket.com/event/epl-sun-not-2026-12-13/epl-sun-not-2026-12-13-not) | 12/13 | 38% | 34% | 45.5% |

## 分析與來源

### 以色列與伊朗停火依合約定義延續至 12/15

- Contract target `Yes`, Gamma ID `6367369`. [Polymarket contract](https://polymarket.com/event/israel-x-iran-ceasefire-continues-throughptptpt-20260716224448963/israel-x-iran-ceasefire-continues-through-december-15)
- Settlement rule. Use contract cutoff midnight Iran Standard Time. Yes if the existing ceasefire condition survives the contract window; actual qualifying direct impact, attribution, three-day conflict review and exclusions follow the linked rules. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/15. Private ledger adjudication deadline `2026-12-15T20:30:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.490497+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 94%. Blind to this contract's quote. Longstanding holding pattern and narrow remaining days dominate the estimate. The leadership change and US vote modestly reinforce restraint. Unannounced escalation still matters.
- Reviewed 91%. Same-session adversarial self-review on frozen sources. Leadership and legislative signals are short-horizon context, neither guarantees the contractual state; exact attribution also reduces false positives. Short time still favors continued ceasefire.
- Market 97.75%. Yes 0.975/0.98; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- Reuters reports the Israeli leadership change and a US House vote to curb the war, while renewed-strike risk still appears in reporting. [Forecast evidence](https://www.reuters.com/world/middle-east/oil-falls-after-us-house-vote-curb-iran-war-netanyahu-ouster-2026-12-11/)

### FURIA 贏得 PGL Singapore Major

- Contract target `Yes`, Gamma ID `6684984`. [Polymarket contract](https://polymarket.com/event/pgl-major-singapore-2026-winner-1793811600000/will-furia-win-the-pgl-major-singapore-2026-1793811600000)
- Settlement rule. Yes if HLTV lists FURIA as champion under the official event rules. Other champion or the contract's Other fallback = No. Planned final Dec 13; apply contract's Jan 12 ET extension. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/13. Private ledger adjudication deadline `2027-01-13T05:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.491825+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 17%. Blind to this contract's quote. An eight-team knockout starts around 12.5% for equally strong teams. FURIA qualified strongly enough to raise the estimate, though a Spirit quarterfinal limits it.
- Reviewed 14%. Same-session adversarial self-review on frozen sources. FURIA needs three match wins, including Spirit right away; bracket strength can offset qualification form. 0.43 × 0.59 × 0.56 gives about 14% as judgmental path factors.
- Market 17.5%. Yes 0.17/0.18; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:15:51.209663Z.

- HLTV lists FURIA against Spirit in a Dec 11 quarterfinal; later rounds are single elimination. [Forecast evidence](https://www.hltv.org/news/46196/pgl-major-singapore-playoff-bracket-set)

### 美國聯邦政府在 12/12 美東前出現符合規則的停擺

- Contract target `Yes`, Gamma ID `6364436`. [Polymarket contract](https://polymarket.com/event/government-shutdown-by/government-shutdown-by-december-12)
- Settlement rule. Yes if a funding lapse by end of Dec 12 ET actually triggers suspension of non-excepted operations under linked OMB/OPM criteria. Partial shutdown counts; purely technical lapse does not. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/12 ET. Private ledger adjudication deadline `2026-12-13T05:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.493245+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 16%. Blind to this contract's quote. A viable House measure and indicators of Senate passage lower risk. Funding expiry is close, and delayed enactment or a failed vote could produce real operational suspension.
- Reviewed 11%. Same-session adversarial self-review on frozen sources. Previous vote was on a different vehicle, so it contributes less than the AP report on the House vehicle. A technical lapse only is insufficient.
- Market 9%. Yes 0.08/0.1; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- AP reports a viable House funding bill and Senate momentum ahead of Friday midnight. Reuters reported a prior separate Senate effort failed. [Forecast evidence](https://apnews.com/article/ca5c089ce4addfb8ec981a7be23ebddd)
- The Senate failed to advance a different funding bill on Thursday. [Cross-check](https://www.reuters.com/world/us/us-senate-fails-advance-its-own-government-funding-bill-avert-shutdown-2026-12-10/)

### 巴塞隆納在西甲 90 分鐘內擊敗 Málaga

- Contract target `Yes`, Gamma ID `7581389`. [Polymarket contract](https://polymarket.com/event/lal-mala-bar-2026-12-12/lal-mala-bar-2026-12-12-bar)
- Settlement rule. Yes if Barcelona wins regular time plus stoppage, per La Liga. Draw, loss and specified unresolved cancellation fallback are No; apply the Dec 14 ET abandonment and the reporting provisions. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/12. Private ledger adjudication deadline `2026-12-17T05:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.494552+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 79%. Blind to this contract's quote. League-leading Barcelona should have a strong quality advantage over Málaga. Venue and regulation-only draw risk prevent a near-certain estimate.
- Reviewed 74%. Same-session adversarial self-review on frozen sources. The first estimate leaned too far on the table position. Away venue plus draws and likely lineup uncertainty justify lowering toward a strong but non-dominant favorite.
- Market 88.5%. Yes 0.88/0.89; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- La Liga puts Barcelona first. Barcelona confirms the Dec 12 game away to Málaga at 18:30 CET. [Forecast evidence](https://www.laliga.com/en-GB/laliga-easports/standing)
- Barcelona confirms the away match and local kickoff. [Cross-check](https://www.fcbarcelona.com/en/football/first-team/news/4621531/when-and-where-to-watch-malaga-cf-v-fc-barcelonax)

### 日本央行 12 月會議落在升息 25 基點合約區間

- Contract target `Yes`, Gamma ID `4713375`. [Polymarket contract](https://polymarket.com/event/bank-of-japan-decision-in-december-20260918/bank-of-japan-increases-interest-rates-by-25-bps-after-the-december-2026-meeting-20260918)
- Settlement rule. Use Bank of Japan's December Policy Board decision on uncollateralized overnight call rate, upper bound when applicable and exact market rounding/rescheduling rules. Scheduled Dec 17–18; normal settlement follows release. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/18. Private ledger adjudication deadline `2027-01-31T00:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.495872+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 93%. Blind to this contract's quote. The widely reported quarter-point consensus and Governor Ueda's tightening comments strongly support the 25 basis-point bracket. A late pause or a larger move is possible.
- Reviewed 89%. Same-session adversarial self-review on frozen sources. Survey respondents share the same guidance and cannot be treated as independent confirmations. A surprising hold or size change survives even with a clear policy direction.
- Market 99.55%. Yes 0.995/0.996; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:07:50.685369Z.

- Reuters survey and separate Ueda reporting favor a quarter-point hike from 1.25% to 1.50%, conditional on the scheduled policy decision. [Forecast evidence](https://www.reuters.com/world/boj-raise-rates-december-twice-more-reach-2-next-year-2026-12-09/)

### 英格蘭銀行 12 月會議利率不變

- Contract target `Yes`, Gamma ID `5727013`. [Polymarket contract](https://polymarket.com/event/bank-of-england-decision-in-december-2026/no-change-in-bank-of-england-interest-rates-after-december-2026-meeting)
- Settlement rule. Yes if December Bank Rate unchanged under the contract including cancellation fallback and rescheduled-meeting rules. Unrelated emergency moves excluded. Scheduled Dec 17. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/17. Private ledger adjudication deadline `2027-02-06T00:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.497062+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 57%. Blind to this contract's quote. A narrow economist majority expects a hold after November's increase. Waiting one meeting is plausible even with rising expected inflation.
- Reviewed 53%. Same-session adversarial self-review on frozen sources. Apply a small haircut for the aggressive November dissent and inflation data scheduled just ahead of the decision. The economist majority is slim.
- Market 16.9%. Yes 0.167/0.171; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- November minutes show an 8–1 increase to 4%; the dissent favored a larger increase. The December Reuters economist poll is narrowly for holding. [Forecast evidence](https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/2026/november-2026/)
- Reuters economists narrowly favor a hold; the upcoming inflation print remains important. [Cross-check](https://www.reuters.com/world/boe-hold-rates-400-december-17-says-narrow-majority-economists-2026-12-10/)

### NVIDIA 另一位董事於 12/15 美東前宣布符合條件的離任

- Contract target `Yes`, Gamma ID `7403844`. [Polymarket contract](https://polymarket.com/event/another-nvidia-board-member-announced-resignation-or-removal-byptptpt/another-nvidia-board-member-announced-resignation-or-removal-by-december-15-2026)
- Settlement rule. Yes according to linked definitions for non-Jensen Huang director resignation or removal since market creation, with formal or definitive effective departure within the contract's terms. Excludes temporary leave and speculation. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/15 ET. Private ledger adjudication deadline `2026-12-16T05:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.4982+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 13%. Blind to this contract's quote. Another director departure is a low-frequency event over several days, though recent exceptional board instability justifies a meaningful premium.
- Reviewed 10%. Same-session adversarial self-review on frozen sources. The documented changes centered on Huang, explicitly excluded. Shifting pay or leadership roles is not evidence that another member will leave the board.
- Market 6.3%. Yes 0.055/0.071; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- The Dec 7 8-K reports compensation actions and context around Jensen Huang. The prior Nov 23 8-K shows Huang returned to the board. [Forecast evidence](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000100/nvda-20261207.htm)
- NVIDIA officially reinstated Jensen Huang on November 23. [Cross-check](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000090/nov23pressrelease.htm)

### 美國行政部門於 12/15 美東前實際解密新的 UAP 檔案

- Contract target `Yes`, Gamma ID `7328602`. [Polymarket contract](https://polymarket.com/event/trump-declassifies-new-ufo-files-byptptpt-20261120/trump-declassifies-new-ufo-files-by-december-15-20261120)
- Settlement rule. Yes when a previously nonpublic qualifying UAP or extraterrestrial-life file is actually declassified in the contract window. A promise alone does not count. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/15 ET. Private ledger adjudication deadline `2026-12-16T05:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.499342+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 18%. Blind to this contract's quote. An ongoing release pipeline makes a new batch plausible. The time window left is limited and there is no dated commitment in the sources checked.
- Reviewed 14%. Same-session adversarial self-review on frozen sources. Past releases establish an active program, with poor evidence of a new batch in this short window. A press commitment or resurfaced file would fail the test.
- Market 91.95%. Yes 0.901/0.938; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- The official UAP release portal documents the federal declassification program and batches; the materials checked contain no confirmed upcoming release date. [Forecast evidence](https://www.war.gov/ufo/?type=.pdf)

### 智利央行 12 月會議維持利率不變

- Contract target `Yes`, Gamma ID `5673503`. [Polymarket contract](https://polymarket.com/event/central-bank-of-chile-decision-in-december-2026/will-the-central-bank-of-chile-make-no-change-to-the-monetary-policy-rate-at-the-december-2026-meeting)
- Settlement rule. Yes if Banco Central de Chile keeps its monetary policy rate unchanged, including market postponement and cancellation provisions. Meeting scheduled Dec 15. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/15. Private ledger adjudication deadline `2027-02-01T00:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.50051+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 70%. Blind to this contract's quote. The calendar and current survey context favor continuity. The lack of an independently verified meeting-specific vote or strong evidence to the contrary makes this modest confidence.
- Reviewed 65%. Same-session adversarial self-review on frozen sources. The current survey gives noisy context without a verified literal hold share, and the rate has discrete downside and upside alternatives. Retain a lean with lower conviction.
- Market 89%. Yes 0.88/0.9; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- The bank published its December survey and confirmed the Dec 15 calendar date; available survey material suggests policy near its current setting, but the exact meeting split is unverified. [Forecast evidence](https://www.bcentral.cl/web/banco-central/contenido/-/detalle/prensa/anuncio/encuesta-de-expectativas-economicas-diciembre-2026)
- Dec 15 is on the central bank calendar. [Cross-check](https://www.bcentral.cl/en/web/banco-central/news-and-publications/press/monetary-and-financial-policy-calendar)

### Predict.fun 在 12/15 美東前推出可公開轉讓交易的治理代幣

- Contract target `Yes`, Gamma ID `7121267`. [Polymarket contract](https://polymarket.com/event/will-predictfun-launch-a-token-by/will-predictfun-launch-a-token-by-december-15-2026)
- Settlement rule. Yes only if the official governance token launches and is both publicly transferable and actively tradable within the deadline. Claim announcement alone does not qualify. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/15 ET. Private ledger adjudication deadline `2026-12-16T05:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.50164+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 68%. Blind to this contract's quote. A stated Dec 11 claim date after a delay increases the chance the token is live by Dec 15. I expect transferability and trading usually accompany or soon follow a public token launch.
- Reviewed 57%. Same-session adversarial self-review on frozen sources. Airdrop claims may open while tokens are locked or liquidity stays inaccessible. The prior delay and the additional active-trading test reduce the launch probability.
- Market 98.55%. Yes 0.982/0.989; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- Binance reports a specific Dec 11 season-one claim date following a postponement. This supports near-term progress and does not establish public transfer or active trading. [Forecast evidence](https://www.binance.com/en/square/post/12-09-2026-predict-fun-to-open-season-1-airdrop-claims-on-december-11-397048586381135)
- The token generation event was previously postponed. [Cross-check](https://oddis.app/platforms/predict-fun)

### 老鷹擊敗小馬（含延長賽）

- Contract target `Eagles`, Gamma ID `7442365`. [Polymarket contract](https://polymarket.com/event/nfl-ind-phi-2026-12-13)
- Settlement rule. Target Eagles. NFL final including overtime controls. Colts win is No; official tie and qualifying canceled, abandoned or unstarted match are void per contract's 50/50 treatment. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/13 ET. Private ledger adjudication deadline `2026-12-18T05:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.502749+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 60%. Blind to this contract's quote. Philadelphia home advantage and modest season-record edge favor the Eagles over the Colts. Both have losing records and unsettled injuries.
- Reviewed 58%. Same-session adversarial self-review on frozen sources. Home advantage is the main positive. Small record differences are noisy, and the club injury report narrows confidence in an uneven matchup.
- Market 58.5%. Colts 0.41/0.42; complement of displayed first-outcome midpoint; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- NFL lists the Eagles 4–8 at home against 3–9 Indianapolis; the club injury report shows meaningful uncertainty in availability. [Forecast evidence](https://www.philadelphiaeagles.com/news/colts-vs-eagles-injury-report-2026-nfl-week-14-jeremiah-trotter-jr-riq-woolen-dallas-goedert)
- NFL week 14 lists records and injury status. [Cross-check](https://www.nfl.com/news/nfl-week-14-injury-report-2026-season)

### 公羊與 49 人總分至少 47 分

- Contract target `Over`, Gamma ID `7508768`. [Polymarket contract](https://polymarket.com/event/nfl-la-sf-2026-12-13/nfl-la-sf-2026-12-13-total-46pt5)
- Settlement rule. Target Over, meaning official combined points at least 47; otherwise No. Market 50/50 abandonment/cancellation is void. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/13 ET. Private ledger adjudication deadline `2026-12-18T05:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.503923+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 52%. Blind to this contract's quote. The two scoring offenses average a combined 54.5, while the points allowed total 38.6, producing a midpoint about 46.6. Close to the threshold and weakly above a neutral prior.
- Reviewed 47%. Same-session adversarial self-review on frozen sources. The raw average misses pace and matchup effects. In the observed head-to-head the total was 34. Uncorrelated single game variance limits the size of the move.
- Market 49.5%. Over 0.49/0.5; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- NFL capsules report offense averages 23.7 and 30.8, defense allowed 18.1 and 20.5. First meeting ended 27–7 per the Rams. [Forecast evidence](https://media.nfl.com/content/dam/communications/football-communications/2026/capsules/Week%2014%20Capsules.pdf#page=13)
- First matchup ended 27–7 in favor of San Francisco. [Cross-check](https://www.therams.com/news/los-angeles-rams-at-san-francisco-49ers-how-to-watch-listen-to-and-live-stream-week-14-2026)

### 布朗擊敗獵鷹（含延長賽）

- Contract target `Browns`, Gamma ID `7442356`. [Polymarket contract](https://polymarket.com/event/nfl-atl-cle-2026-12-13)
- Settlement rule. Target Browns. NFL final including overtime controls. Atlanta win is No; a tie or contract's 50/50 fallback is void. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/13 ET. Private ledger adjudication deadline `2026-12-18T05:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.505024+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 73%. Blind to this contract's quote. The Browns are at home, have the better record, and face Atlanta's backup quarterback. A single game still contains substantial variance.
- Reviewed 70%. Same-session adversarial self-review on frozen sources. Atlanta's experienced backup can make the downgrade smaller than a generic replacement assumption. Cleveland retains stronger overall evidence.
- Market 61.5%. Falcons 0.38/0.39; complement of displayed first-outcome midpoint; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- Atlanta confirms backup Andy Dalton starts after Penix went to IR. NFL capsules list Atlanta 3–9 and Cleveland 7–5. [Forecast evidence](https://www.atlantafalcons.com/news/andy-dalton-grateful-starting-role-falcons-cleveland-browns)
- NFL game capsules list Atlanta 3–9 and Cleveland 7–5. [Cross-check](https://media.nfl.com/content/dam/communications/football-communications/2026/capsules/Week%2014%20Capsules.pdf#page=5)

### 歐洲央行 12 月會議存款利率不變

- Contract target `Yes`, Gamma ID `4570946`. [Polymarket contract](https://polymarket.com/event/ecb-interest-rates-december-2026/will-the-ecb-announce-no-change-at-the-december-2026-meeting)
- Settlement rule. Yes if the ECB December decision leaves the deposit facility rate unchanged, under linked postponement and cancellation provisions. Scheduled Dec 17. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/17. Private ledger adjudication deadline `2027-02-07T00:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.506253+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 8%. Blind to this contract's quote. A unanimous 73-economist survey favors an ECB hike. Hard consensus is strong and still leaves some unexpected hold risk.
- Reviewed 5%. Same-session adversarial self-review on frozen sources. The 73-person consensus reinforces the alternative hike, and no separate evidence points toward a hold. Keep a tail for an abrupt decision change or meeting cancellation.
- Market 0.45%. Yes 0.004/0.005; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:15:51.209663Z.

- All 73 economists in a recent Reuters survey expect an increase to 2.75%; cited November core inflation is 2.4%. [Forecast evidence](https://live.euronext.com/en/financial-news/ecb-hike-rates-december-17-and-again-next-quarter-economists-say-reuters-poll)

### 馬德里 Barajas 12/12 最高溫落在合約 14°C 區間

- Contract target `Yes`, Gamma ID `7717655`. [Polymarket contract](https://polymarket.com/event/highest-temperature-in-madrid-on-december-12-2026/highest-temperature-in-madrid-on-december-12-2026-14c)
- Settlement rule. Yes if the highest routine LEMD METAR temperature on Dec 12 local time is assigned to the listed 14°C bin under contract reporting and precision rules. Use the actual airport routine observation and exclude SPECI as specified. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/12 CET. Private ledger adjudication deadline `2026-12-15T00:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.507403+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 19%. Blind to this contract's quote. AEMET city guidance at 12°C and nearer Barajas guidance at 13°C put 14°C on the warm side. One-degree model and spatial errors make that bin achievable.
- Reviewed 17%. Same-session adversarial self-review on frozen sources. The city-to-airport transfer is uncertain. Precisely one bucket is narrower than forecasting a high near 14; soft neighborhood forecast favors 13.
- Market 32.5%. Yes 0.31/0.34; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- AEMET's city forecast showed 12°C for Saturday; a Barajas neighborhood forecast showed 13°C. Exact whole-degree airport bin remains sensitive to location and rounding. [Forecast evidence](https://www.aemet.es/en/eltiempo/prediccion/municipios/madrid-id28079)
- Barajas neighborhood high forecast 13°C; actual airport observations govern. [Cross-check](https://eltiempo.info/madrid/barajas-de-madrid/sabado/)

### Kai Cenat 在 12/12 美東前完成 Marvel 馬拉松直播

- Contract target `Yes`, Gamma ID `7679430`. [Polymarket contract](https://polymarket.com/event/kai-cenat-finishes-marvel-movie-marathon-by/will-kai-cenat-finish-his-marvel-movie-marathon-by-december-12)
- Settlement rule. Yes if the last qualifying frame of the final movie is played live under the linked rules by end of Dec 12 ET. Clips and trailers do not qualify. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/12 ET. Private ledger adjudication deadline `2026-12-13T05:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.508516+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 75%. Blind to this contract's quote. The announced four-day event begins well before Dec 12 and has a published film plan, making completion by late Dec 12 probable given a flexible last-frame rule.
- Reviewed 71%. Same-session adversarial self-review on frozen sources. The official collaboration increases the likelihood of completion, but source evidence confirms the plan more than actual progress. A long schedule can slip across the cutoff.
- Market 99.55%. Yes 0.992/0.999; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- The promoted marathon started Dec 9 at 18:00 ET with 15 planned films over roughly four days; live progress was not independently reconstructed. [Forecast evidence](https://streamscharts.com/news/kai-cenat-road-doomsday)
- Reports a 15-film Marvel collaboration starting Dec 9 at 18:00 ET. [Cross-check](https://nerdist.com/article/kai-cenat-streaming-15-movie-avengers-doomsday-marvel-marathon/)

### 沙烏地王儲本人到場參加 G20 邁阿密峰會

- Contract target `Yes`, Gamma ID `7549278`. [Polymarket contract](https://polymarket.com/event/who-will-attend-the-g20-summit/will-mohammed-bin-salman-attend-the-g20-summit)
- Settlement rule. Yes if Mohammed bin Salman physically attends the applicable Miami summit, including a rescheduled summit through Dec 31 ET. Remote attendance or a substitute does not qualify. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/15 ET. Private ledger adjudication deadline `2027-01-01T05:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.509612+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 4%. Blind to this contract's quote. Reported cancellation is strong direct evidence. A short-notice reversal or postponement to another date before December 31 remains possible.
- Reviewed 3%. Same-session adversarial self-review on frozen sources. The reported decision to skip is asymmetric evidence, while reversal stays possible before the end of the qualifying scope.
- Market 2.95%. Yes 0.019/0.04; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- AP reports the crown prince plans to skip the Miami summit. The actual summit remains in the future; a reversal is possible. [Forecast evidence](https://apnews.com/article/dc815e9bf1d8f3872d8c4c37b4b868a1)

### 12/12 美東中午 Binance BTC/USDT 一分鐘收盤高於 46,000

- Contract target `Yes`, Gamma ID `7611453`. [Polymarket contract](https://polymarket.com/event/bitcoin-above-on-december-12-2026/bitcoin-above-46k-on-december-12-2026)
- Settlement rule. Yes if the Binance BTC/USDT one-minute candle closing at noon Eastern exceeds 46,000 strictly. Exact tie is No; no other venue or pair. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/12 ET. Private ledger adjudication deadline `2026-12-12T17:01:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.510691+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 69%. Blind to this contract's quote. Starting about 2.9% above threshold with roughly 36 hours to run gives an upper-side edge under a short-horizon volatility model. Recent selloff and typical large moves limit the advantage.
- Reviewed 65%. Same-session adversarial self-review on frozen sources. The initial simple threshold approximation underweights the recent large negative moves and venue/candle uncertainty. Allow more variance over the roughly 36-hour window.
- Market 64.5%. Yes 0.64/0.65; midpoint of displayed first-outcome quote; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- The timestamped composite spot snapshot at Dec 11 04:52 UTC was roughly 47,319; reported prior 24-hour range was 47,163–50,628. It is a forecasting proxy, not the settlement quote. [Forecast evidence](https://www.coinglass.com/currencies/BTC?TYPE=SPOT)

### Alex Pereira 在 UFC 335 擊敗 Sergei Pavlovich

- Contract target `Alex Pereira`, Gamma ID `7482950`. [Polymarket contract](https://polymarket.com/event/ufc-ser1-ale30-2026-12-12)
- Settlement rule. Target Alex Pereira. UFC official win qualifies; opponent win is No. Draw, no contest, cancellation and the specified late postponement are void. The linked Polymarket contract controls precise definitions and any exceptions. Map the targeted outcome to Yes and the contrary valid outcome to No. Official 50/50 or invalid outcomes are void. The ledger horizon allows post-event adjudication; forecast updates cease once actual outcome is knowable.
- Scheduled decision or event window 12/12 ET. Private ledger adjudication deadline `2026-12-28T08:00:00Z`.
- Evidence cutoff `2026-12-11T05:18:01.577Z`. Reviewed record sealed `2026-12-11T05:18:47.511775+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:17:43.883Z`.
- Blind 56%. Blind to this contract's quote. Pereira has the higher-profile striking track record; the clash of similarly dangerous heavyweights keeps this near even, with small edge to Pereira.
- Reviewed 54%. Same-session adversarial self-review on frozen sources. The preview confirms the matchup, but relative form across divisions is poorly identified, and a high-variance finish can go either way.
- Market 37.5%. Sergei Pavlovich 0.62/0.63; complement of displayed first-outcome midpoint; captured 2026-12-11T05:19:06.522Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- UFC preview confirms the heavyweight matchup and highlights the two high-power fighters; superiority inferred from historical styles is uncertain at this weight. [Forecast evidence](https://www.ufc.com/news/fight-fight-preview-ufc-335-oliveira-vs-lopes)

### 諾丁漢森林正規時間擊敗桑德蘭

- Contract target `Yes`, Gamma ID `7607123`. [Polymarket contract](https://polymarket.com/event/epl-sun-not-2026-12-13/epl-sun-not-2026-12-13-not)
- Settlement rule. Yes if Nottingham Forest wins in 90 minutes plus stoppage time on Dec 13 according to the official competition. Draw/loss are No. Apply the linked Dec 15 ET abandonment, replacement and reporting rules. The listed deadline allows post-game adjudication; seal before actual outcome is known.
- Scheduled decision or event window 12/13. Private ledger adjudication deadline `2026-12-18T05:00:00Z`.
- Evidence cutoff `2026-12-11T05:20:22.288Z`. Reviewed record sealed `2026-12-11T05:20:37.455228+00:00`. Source availability below was recorded at retrieval `2026-12-11T05:20:18.645Z`.
- Blind 38%. Blind to this contract's quote. Forest arrives unbeaten in three league games. Sunderland's six non-penalty goals and lower-table standing weigh against the home side, but the away fixture and draw risk keep the Forest win well below half.
- Reviewed 34%. Same-session adversarial self-review on frozen sources. Sunderland's expected points are better than the table position, and finishing can regress. Forest's unbeaten streak alone does not distinguish draws from wins. Lower the away-win estimate.
- Market 45.5%. Yes 0.45/0.46; midpoint of displayed first-outcome quote; captured 2026-12-11T05:20:44.320Z; Gamma row updated 2026-12-11T05:17:50.909864Z.

- Premier League reports Sunderland in the lower table and only six non-penalty goals, but its expected-points rank is 14th, ahead of actual points. [Premier League preview](https://www.premierleague.com/en/news/4790209/ten-key-questions-for-matchweek-15s-fixtures)
- Forest reports being unbeaten in three league games and confirms the trip to Sunderland; results at the venue are sparse. [Forest match preview](https://www.premierleague.com/en/news/4790283/important-updates-from-the-boss)

## 封存後核查

- 基輔迪納摩。原估 76% → 71%，市場快照 1.15%。原研究用了 Dynamo 主場、12/2 中斷後在 12/12 續賽的另一場比賽。合約指向 Livyi Bereh 主場、同日預定而列為延後的例行賽。移出比較樣本，改由桑德蘭對諾丁漢森林補入。原帳本快照與本紀錄保留供稽核。 [原合約](https://polymarket.com/event/ukr1-liv-dyn-2026-12-12/ukr1-liv-dyn-2026-12-12-dyn) · [官方續賽公告](https://fcdynamo.com/en/news/vazliva-informaciya-shhodo-matcu-dinamo-livii-bereg) · [兩場賽程對照](https://fbref.com/en/comps/39/schedule/Ukrainian-Premier-League-Scores-and-Fixtures)
- Predict.fun。封存後找到第三方彙整稱 12/11 09:00 UTC 有發行和領取安排。它仍晚於本批證據截止，且原始市場快照早於 09:00。原估計留存，結算時應確認代幣實際可公眾交易及轉讓。 [發行時點彙整](https://airdrops.io/predict-fun/)
- UAP。封存後核查到 11/20 有一批公布，早於該合約建立時間 11/24。後續應補查合約期間是否已有未收錄的解密批次。 [11/20 政府公告轉載](https://ebs.publicnow.com/view/578031B00D50AF5081CE75202D8FC9263E29547C)
