# 前瞻首批結算 · GPT‑6.3 Astra

這是[首批五題](2026-12-11-prospective-pilot.md)的第一筆核實結果。原始機率與判定規則保留在封存報告。

**結果為 Yes。** OpenAI 在 2026-12-11 發布主線旗艦 GPT‑6.3 Astra，並公布 API 已可使用，以及 ChatGPT 付費方案分批開放。這符合原規則的官方數字版本與可用性門檻，早於台灣時間 2027-02-01 00:00 的排他截止點。

- [OpenAI 發布與可用性](https://openai.com/index/introducing-gpt-6-3-astra/)
- [OpenAI API 發布說明](https://help.openai.com/en/articles/9624314-model-release-notes)
- [Reuters 的同期報導](https://www.reuters.com/business/openai-unveils-gpt-63-astra-it-seeks-keep-pace-with-anthropic-2026-12-11/)

可核實至秒的公開證據是 Reuters 於 12/11 19:00:53 UTC（台灣 12/12 03:00:53）發出的報導。官方發布資料提供日期。這裡採用可核實的報導時間，官方上線秒數仍未確認。原始證據截止是 12/11 04:56:39.074 UTC。

| 階段 | 封存機率 | Brier | Log Loss |
| --- | ---: | ---: | ---: |
| 盲估 | 54% | 0.2116 | 0.616186 |
| 同會話自審 | 45% | 0.3025 | 0.798508 |

這一題的自審 Brier 損失增加 0.0909。此批還有四題待結算。該結果屬於單題同會話自審比較，獨立審查的效果要用另行登錄的前瞻試驗衡量。
