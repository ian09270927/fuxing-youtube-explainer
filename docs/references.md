# 這套課怎麼學來，又改了什麼

## 先認出每一種來源

| 參考 | 我們在這裡學什麼 | 學生實作時的選擇 |
| --- | --- | --- |
| [言究院影片](https://youtu.be/3zz0HiT9afA) | 提問分章，讓觀眾先想一遍 | 換成自己觀眾會問的問題，寫出自己的論證與口白 |
| [福星何大師舊作](https://youtu.be/yWyW6JW0V10) | 用實際畫面帶中文解說，保留來源 | 逐句註明希望觀眾看見的動作，避免整段只剩字卡 |
| [Vaibhav Sisinty 的 Astra 實測](https://youtu.be/hFwmaT80h3k) 與 [Skydive 另一集](https://youtu.be/B0ORCHd6VBM) | 這次對話中的連結文字和實際點擊目標不同。EP03 以 Astra 為主，另一集只作回顧 | 比對影片 ID、片名、作者與主題。無法確定主片時先問 |
| [官方影音示範](https://youtu.be/DGDYHz6j2-8) | 區分官方主張、創作者實測與講師自己的測試 | 講清楚哪些能重現、哪些仍是推估 |
| AI 懶人報的內容工廠課程 | 先畫出自己的流程，做完一集再修一個問題 | 這裡用自製燈號練習、雙版剪輯表和新寫的程式教學。付費 kit、私人播放清單及隨課檔案請從原作者取得 |

講師的第一版曾被要求重剪，因為觀眾需要看見原作者正在操作。這個回饋變成 [EP03 實作課](../cases/ep03.md) 的靜音檢查。連結可供觀摩，不附帶重製或轉載許可。

## 建庫時比對的公開程式

下列連結固定在建庫時查閱的版本。這套技能由本次解說流程整理而成，表中列出的是設計參考，沒有把這些倉庫的原始碼或素材直接收進教材。

| 外部專案 | 參照位置 | 本套課怎麼做 |
| --- | --- | --- |
| [Anthropic Skills](https://github.com/anthropics/skills/blob/c82f95bc9d46711013adb11f692bcd915f559ce0/template/SKILL.md) | 名稱、說明與技能入口 | 把「第一次練習」「已有單集」「只要上架」分開，缺什麼才問什麼 |
| [Google API Python Client](https://github.com/googleapis/google-api-python-client/blob/271f4ccb45a60100f6f07c9a16250c09761e4118/docs/media.md) | 分段傳送大型檔案 | [發布工具](../fuxing-youtube-explainer/scripts/publish.py) 留下上傳狀態，遇到結果不明先到 Studio 查，避免重送 |
| [YouTube API Samples](https://github.com/youtube/api-samples/blob/07263305b59a7c3275bc7e925f9ce6cabf774022/python/upload_video.py) | 單支影片的上傳流程 | 逐支檢查正片與短片的頻道、影片 ID、字幕和可見度，失敗時保留已完成的一支 |

## 在自己電腦另外安裝的工具

- [FFmpeg](https://github.com/FFmpeg/FFmpeg) 做剪輯、轉檔、抽幀、字幕與解碼。
- [Playwright Python](https://github.com/microsoft/playwright-python) 在本機瀏覽器排版封面和縮小預覽。
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) 可選用於公開資訊核對與獲准的素材取得。請遵守使用平台規範。
- [Google API Python Client](https://github.com/googleapis/google-api-python-client)、[Google Auth](https://github.com/googleapis/google-auth-library-python) 與 [OAuthlib 整合](https://github.com/googleapis/google-auth-library-python-oauthlib) 僅供選用 API 發布的人另外安裝。
- [ElevenLabs](https://elevenlabs.io/) 是選用的語音服務。配音程式直接呼叫 API，請使用自己的方案與合法聲音。

工具和服務各自遵循原授權、條款與費用。想延伸學其他影片製作方法，可另看 [福星何大師的動態影片技能庫](https://github.com/ian09270927/fuxing-ho-video-skills)，這兩套教材可分開使用。
