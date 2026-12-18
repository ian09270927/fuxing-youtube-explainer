# 福星何大師｜YouTube 雙版解說工作室

**給正在學 AI 剪輯的你，一次做完一支橫式解說和一支有答案的 Shorts。**

旁白說「按這裡」的時候，觀眾找得到「這裡」嗎？這堂課從這一秒開始。學會把操作、判斷和聲音剪在一起，再換上你的聲音、形象照、觀點與 YouTube 頻道。

[下載最新完整教材 ZIP](https://github.com/ian09270927/fuxing-youtube-explainer/archive/refs/heads/main.zip)　·　[複製成自己的 GitHub 專案](https://github.com/ian09270927/fuxing-youtube-explainer/generate)　·　[四段可貼指令](docs/classroom.md)　·　[每週作品](cases/weekly.md)

## 先試一題

<table>
<tr><td width="68%" align="center"><a href="練習範例/long.mp4"><img src="練習範例/long.jpg" width="560" alt="橫式燈號實驗練習封面"></a></td><td align="center"><a href="練習範例/short.mp4"><img src="練習範例/short.jpg" width="166" alt="直式燈號實驗練習封面"></a></td></tr>
<tr><td align="center">橫式 8 秒　看清楚第二輪</td><td align="center">直式 4 秒　試著只聽一次</td></tr>
</table>

這是自製的練習片，只有字幕與提示音。想看正式作品，請先看 [47 秒 Shorts](https://www.youtube.com/shorts/GlWBBP137sA)，再到 [9 分 11 秒的正片 02:34](https://www.youtube.com/watch?v=laNSd5OlTl8&t=154s) 找同一段實驗。翻開 [EP03 實作課](cases/ep03.md) 對答案，看看重新剪接改變了什麼。

## 第一次使用

1. 解壓縮 ZIP，雙擊 **00-學生先看.html**。兩支練習片和複製指令都在裡面。只想看片，用瀏覽器就可以。
2. 用能操作本機檔案的 Codex 或 Claude Code 開啟解壓縮後含 `install.py` 的資料夾，貼上下面這句。第一次可以直接讀技能，不用安裝。
3. 想在其他專案繼續用，再依下表安裝。已經裝過的人請先備份自己的修改，安裝工具會保留同名舊版。

```text
請讀 fuxing-youtube-explainer/SKILL.md，先檢查我的電腦，再到技能外的新資料夾做一次燈號練習。交給我兩支影片、兩張封面與繁中字幕。做完讓我猜哪一次亮燈有聲音。不要登入、扣點或上傳。
```

| 工具 | 在解壓縮的目錄執行 | 新對話叫出技能 |
| --- | --- | --- |
| Codex | `python install.py codex` | `$fuxing-youtube-explainer` |
| Claude Code | `python install.py claude` | `/fuxing-youtube-explainer` |

Windows 可把 `python` 換成 `py -3.12`，macOS 可用 `python3`。出片需要 Python 3.10 以上、FFmpeg、ffprobe、繁中字型、Playwright 與瀏覽器。語音可自己錄。ElevenLabs、影片資料查詢和 YouTube API 都是選配，依個人帳號及服務方案使用。[安裝和工具健檢](fuxing-youtube-explainer/references/setup.md)

## 你的第一集

```text
用 $fuxing-youtube-explainer 把〔主片連結〕做成給〔觀眾〕看的繁中解說。
我能用的素材和授權範圍是〔說明〕。我的觀點是〔想教會大家的事〕。
一邊播操作、一邊用我的中文旁白解說。做 8–15 分鐘橫式正片及 45–60 秒直式 Shorts。
兩支各交繁中字幕、縮圖、標題與簡介。先讓我看成片，尚未授權上架。
```

| 製作階段 | 學生要練的判斷 | 一起操作 |
| --- | --- | --- |
| 取材 | 哪支是主片？作者在哪一秒示範？哪些話還要查證？ | [來源與講稿](fuxing-youtube-explainer/references/story.md) |
| 配音 | 我能不能不用術語把這個動作講清楚？ | [本人錄音或本人授權的 ElevenLabs 聲音](fuxing-youtube-explainer/references/voice.md) |
| 雙版剪輯 | 靜音看得懂操作嗎？直式有沒有裁掉角落線索？ | [剪輯表與實際合成](fuxing-youtube-explainer/references/editing.md) |
| 封面 | 手機縮到 168 像素，還猜得到這集要解決什麼嗎？ | [雙縮圖](fuxing-youtube-explainer/references/covers.md) |
| 發布 | 哪個頻道、哪兩個檔案、誰可以看？ | [Studio 與選配 API](fuxing-youtube-explainer/references/publishing.md) |
| 回顧 | 這次重剪的原因，下次怎麼提早抓到？ | [從一集留下下一集的檢查](fuxing-youtube-explainer/references/iteration.md) |

**每位學生只用自己的帳號。** 網址用來確認來源。正式剪接前，先確認可以取得和使用該段內容。不要把密碼、聲音檔、金鑰或 OAuth 授權檔放上 GitHub。用你自己的影片或有權使用的素材練習。上架前確認頻道名稱和完整 ID，Shorts 選幀與相關影片請到 Studio 核對。

## 跟著下一集進步

[每週作品對照](cases/weekly.md) 會收錄講師新完成並已核對公開的正片與 Shorts。新的對照會更新在這個專案的主分支，沒有新作品就保留原狀。課堂上的錯誤會依性質整理成可重跑的測試，或留給同學回答的試看問題。[每週更新方式](docs/weekly.md)

用範本建立自己的倉庫，可以自行改課程和品牌。範本複製不會綁定講師的更新排程、帳號或自動跟進新版，想看最新作品可回到上方的每週作品連結。只想收藏或追蹤版本，請直接使用原倉庫。

[參考作品與開源工具](docs/references.md)　·　[版本紀錄](CHANGELOG.md)　·　[教材使用說明](USAGE.md)　·　[技能入口](fuxing-youtube-explainer/SKILL.md)

福星何大師　｜　從個人成功，走向成就千人。
