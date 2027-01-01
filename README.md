# 每日教育跨界動態早報（LINE + Gemini AI + GitHub Actions）

每天台灣時間早上 **08:00** 自動搜尋「**社群網路、出版社、補習班、電子業**」與「**教育環境**」連結的最新台灣頭條新聞，透過 **Gemini AI** 產生重點摘要後，推播至您的 **LINE**。

全程使用免費雲端服務，無需自備主機或開電腦。

---

## 步驟一：取得 LINE 推播金鑰（免費輕用量方案，每月 200 則）

1. 前往 [LINE Developers](https://developers.line.biz/)，使用您的 LINE 帳號登入。
2. 點擊 **Create a new provider**（名稱可填 `MyNewsBot`）。
3. 點擊 **Create a Messaging API channel**，填寫頻道名稱（例如：`教育動態早報`）與必填欄位後建立。
4. 進入該 Channel 的頁面：
   - 切到 **Basic settings** 分頁，最下方找到 **Your user ID**（`U` 開頭的字串），複製備用。
   - 切到 **Messaging API** 分頁：
     - 掃描頁面上的 **QR Code**，將這個機器人加為您的 LINE 好友。
     - 滑到最下方 **Channel access token (long-lived)**，點擊 **Issue** 產生並複製這串 Token。

> 小提醒：若要避免機器人被別人加好友，可以在 LINE Official Account Manager 關閉「自動加入好友」或設為非公開；只有您的 `User ID` 會收到推播。

---

## 步驟二：取得免費的 Gemini API Key

1. 前往 [Google AI Studio](https://aistudio.google.com/apikey) 並使用 Google 帳號登入。
2. 點擊 **Create API key**，複製產生的 API Key（開頭通常為 `AIza...`）。

---

## 步驟三：上傳到 GitHub 並設定排程

1. 在 GitHub 建立一個新的 Repository（可設為 **Private 私人**），將本資料夾所有檔案（包含 `.github/workflows/daily_news.yml`）上傳或 push 上去。
2. 進入 GitHub Repository 的 **Settings → Secrets and variables → Actions**。
3. 點擊 **New repository secret**，依序新增以下三個 Secrets：
   - `LINE_CHANNEL_ACCESS_TOKEN`：貼上步驟一的 Channel access token
   - `LINE_USER_ID`：貼上步驟一的 Your user ID
   - `GEMINI_API_KEY`：貼上步驟二的 Gemini API Key
4. 點擊上方 **Actions** 分頁 → 選擇左側「**每日教育跨界動態早報**」→ 點擊右側 **Run workflow** 立即測試，幾秒鐘後您的 LINE 就會收到第一封早報！

---

## 自訂關鍵字或推播時間

- **修改搜尋關鍵字**：編輯 `daily_news.py` 中的 `TOPICS` 清單即可。
- **修改推播時間**：編輯 `.github/workflows/daily_news.yml` 中的 `cron: "0 0 * * *"`（UTC 時間，`0 0` 代表台灣時間 `08:00`；若想改為 `07:30` 請設為 `30 23 * * *`）。
