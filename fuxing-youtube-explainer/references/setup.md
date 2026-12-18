# 安裝後第一次帶學生操作

把這份技能當成助教的工作手冊和隨附工具。學生只要提出目標和授權，工具檢查、執行與回報由 AI 負責。完成練習毋須付費語音或個人上傳帳號。

## 選一種安裝方式

整個 `fuxing-youtube-explainer` 資料夾須保留，進入該層直接看得到 SKILL.md。裝在一個位置即可。若遇到同名舊版，先另存備份。

- Codex 可放在使用者家目錄下的 `.agents/skills/`，或本次課堂專案的 `.agents/skills/`。重新開啟工作階段，輸入 `$fuxing-youtube-explainer`。也可在未安裝時直接指定解壓縮後的 SKILL.md。參考 [Codex Skills](https://developers.openai.com/codex/skills/)。
- Claude Code 可放在家目錄下的 `.claude/skills/` 或課堂專案的 `.claude/skills/`，重新開啟工作階段，輸入 `/fuxing-youtube-explainer`。參考 [Claude Code Skills](https://code.claude.com/docs/en/skills)。這份套件以 Codex 搭配本機 Python 驗證，其他環境請先試做。
- 若教室禁止安裝，全程在可執行程式的專案環境指定技能檔路徑即可。只有網頁聊天、無本機檔案及命令權限時，可先整理腳本和剪輯表，不能聲稱已在學生電腦出片。

## 工具健檢

先到技能目錄執行 `python scripts/start.py --doctor`。所有文件以 python 示範，Windows 可以用 `py -3.12`，macOS 或 Linux 可用 `python3`。使用同一個解譯器安裝套件與執行腳本。建議在技能以外建立自己的虛擬環境，避免把學生套件和本機依賴混在一起。

| 要做什麼 | 需要什麼 |
| --- | --- |
| 寫稿、分鏡、填文案 | 可讀寫本機檔案的 AI 與本機 Python 3.10 以上 |
| 剪輯、字幕及驗收 | PATH 找得到 ffmpeg、ffprobe。FFmpeg 支援 libx264、AAC、ass、drawbox、drawgrid。安裝可顯示繁中的字型 |
| 輸出縮圖與課堂練習 | Python 的 playwright 套件與可用的 Chromium、Chrome 或 Edge |
| 線上讀取公開資訊 | 已安裝 yt-dlp 或可用的正常瀏覽器。已提供本機素材則可略過 |
| 本人配音 | 自錄及有時間的字幕，或本人同意後使用自己的 ElevenLabs |
| 上傳 | 學生本人的 Studio，或另選 Google API 套件 |

需要時請使用 [Python](https://www.python.org/downloads/) 與 [FFmpeg](https://ffmpeg.org/download.html) 的安裝來源。安裝 Python 套件時先說明用途，工具齊全就不重裝。下方第二行在沒有可用瀏覽器時才需要，第三行只供可合法取得的公開來源用。

```sh
python -m pip install playwright
python -m playwright install chromium
python -m pip install -U yt-dlp
```

FFmpeg 在 Windows 通常要把含 ffmpeg.exe、ffprobe.exe 的 bin 資料夾加入 PATH，重新開啟程式再測。若 PowerShell 終端顯示亂碼，可在該視窗設定 `$env:PYTHONIOENCODING="utf-8"` 再執行。字幕出現方塊，請先查本機可用字型，在單集 long.json 與 short.json 的 font 指定繁中字型，如 Microsoft JhengHei 或 Noto Sans CJK TC。

## 先跑一次離線練習

把 PROJECT 換成一個還不存在的新資料夾絕對路徑。工具安裝好後，不需網路。

```text
python scripts/practice.py "PROJECT"
python scripts/qa.py "PROJECT"
```

在 `PROJECT/out/` 看 8 秒橫式練習、4 秒直式練習和雙縮圖。每輪 4 秒有兩次亮燈，只有第二次有聲音。示範音是合成提示音，用來檢查動作、字幕和音畫對時，沒有真人旁白。練習片長刻意縮短。抽看 1.25 秒和 3.2 秒，再查兩張 168 像素預覽。練習不能用腳本付費配音或上架。正式單集要另開資料夾。

若中斷，先看已交付檔案和錯誤。例如已產生 MP4 但缺封面，只補裝 Playwright 再執行 `python scripts/covers.py "PROJECT"`。除非只是核對檔案，修改請另開版本。每位學生只分享乾淨的安裝包，不得把單集工作目錄、聲音快取、OAuth 檔與私人素材一起打包。
