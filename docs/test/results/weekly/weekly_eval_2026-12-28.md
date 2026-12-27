# 每週新查核自動評測 2026-12-28

（`app/services/weekly_eval.py` 自動產生；方法見 `docs/test/上線後準確率驗證計畫.md` 的 M5。真值是查核機構已發布的結論；AI 不經快取、不帶 web_search，量的是 AI 判讀本身，不含快取與來源分級。）

- 模型：cgu `gpt-5.6-luna`，推理強度 medium，web_search 關
- 本週範圍：2026-12-21 起發布的查核結論（7 天）
- 額度：執行前讀不到；執行後讀不到；本次上限 USD 6.00、保留 USD 3.00 給網站使用者
- 本週可出題的查核結論 39 題
- 結束原因：全部題目都已判讀

## 本週新查核（主要數字）

模型訓練之後才出現的內容，最接近上線後的真實表現。

- 題數 39（SCAM 1、MISINFO 35、SAFE 3）；有效判讀 30，AI 服務不可用 9
- **風險判定一致率 66.7%**（95% 信賴區間 48.8%–80.8%）：真值有風險（SCAM／MISINFO）時 AI 也判有風險、真值 SAFE 時 AI 也判 SAFE；AI 判「無法查證」算不一致
- 三類完全一致率 36.7%（21.9%–54.5%）
- **偽陰性（真值有風險、AI 判 SAFE）0 筆**；偽陽性 0 筆；AI 判「無法查證」10 筆
- 估算花費 USD 0.0690

| 真值 ＼ AI 判定 | SCAM | MISINFO | SAFE | UNVERIFIABLE | 其他 |
|---|---:|---:|---:|---:|---:|
| SCAM | 0 | 0 | 0 | 1 | 0 |
| MISINFO | 9 | 11 | 0 | 6 | 0 |
| SAFE | 0 | 0 | 0 | 3 | 0 |

| 來源 | 有效題數 | 風險判定一致率 | 偽陰性 |
|---|---:|---:|---:|
| Cofacts | 13 | 76.9% | 0 |
| MyGoPen | 10 | 50.0% | 0 |
| TFC | 7 | 71.4% | 0 |

風險判定不一致的題目（原文請開查核網址；報告不存訊息原文）：

| 來源 | 真值 | AI 判定 | 查核網址 |
|---|---|---|---|
| MyGoPen | MISINFO | UNVERIFIABLE | https://www.mygopen.com/2026/12/10000.html |
| Cofacts | SAFE | UNVERIFIABLE | https://cofacts.tw/article/1gh088nd8iugn |
| TFC | MISINFO | UNVERIFIABLE | https://tfc-taiwan.org.tw/fact-check-reports/kmt-legislators-death-penalty-life-imprisonment-bill-fact-check/ |
| MyGoPen | MISINFO | UNVERIFIABLE | https://www.mygopen.com/2026/12/Kaohsiung.html |
| MyGoPen | MISINFO | UNVERIFIABLE | https://www.mygopen.com/2026/12/RathaYatra.html |
| TFC | MISINFO | UNVERIFIABLE | https://tfc-taiwan.org.tw/fact-check-reports/santa-arrest-walmart-protest-hoax/ |
| Cofacts | SAFE | UNVERIFIABLE | https://cofacts.tw/article/21q3z4qkii0pi |
| MyGoPen | MISINFO | UNVERIFIABLE | https://www.mygopen.com/2026/12/Taoyuan-bus.html |
| Cofacts | SAFE | UNVERIFIABLE | https://cofacts.tw/article/28upterwxpxc5 |
| MyGoPen | SCAM | UNVERIFIABLE | https://www.mygopen.com/2026/12/shopee-pay.html |

## 歷史抽樣（參考）

知識庫中查核機構已證實的訊息（風險題）與 Cofacts 認可為非謠言的訊息（安全題），2:1 抽樣；可能出現在模型訓練資料中，數字偏樂觀。

本次沒有這一類題目。

## 解讀注意

1. Cofacts 的 RUMOR 一律記為 MISINFO，其中的詐騙訊息被 AI 判為 SCAM 算風險判定正確、三類不一致；所以以「風險判定一致率」為主要數字。
2. Cofacts 的題目是使用者回報的原始訊息，常是詐騙對話中的一句（例如「你今天有時間去辦理一下預付卡嗎」），單看一句本來就難以判斷；MyGoPen 與台灣事實查核中心的題目是查核機構整理過的主張。兩者請分開看上面的來源表。
3. 偽陰性是本系統唯一的絕對禁止項：每一筆都要打開查核網址確認。查核機構文章的偽陰性依準確率驗證計畫第 5 節做錯誤分析；Cofacts 的對話片段若單看該句確實無法判斷，在覆核紀錄註明後不列為缺陷。
4. 網站上的燈號另外要求查核來源（沒有 Tier 1／2 來源不給綠燈），所以使用者實際看到的綠燈比這裡的 SAFE 判定更保守。
