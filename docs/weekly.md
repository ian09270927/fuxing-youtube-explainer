# 每週怎麼把成片變成教材

[每週作品對照](../cases/weekly.md) 是一份累積索引。講師的製片電腦每週一上午 10 點按台灣時間檢查一次。電腦需要開機、登入、連網，且 GitHub CLI 授權仍有效。錯過時間會在環境可用時嘗試補跑。GitHub 收到新案例後會再跑離線測試。

學生下載教材、建立範本或安裝技能都不會啟用這套排程。想看老師的最新案例，直接看[原站的作品索引](https://github.com/ian09270927/fuxing-youtube-explainer/blob/main/cases/weekly.md)。

## 講師每週會得到什麼

1. 檢查每個單集的上架記錄。每一組有一支正片和一支 Shorts。支援 `release/state.json`、[Studio 配對記錄](../fuxing-youtube-explainer/references/iteration.md) 與舊版的成對公開驗證記錄。
2. 用兩支影片的 ID 重新查公開資料。頻道必須一致、都能確認為公開、順序及時長合理，才允許新增。資料不足、無法查證或只完成其中一支就先略過。不會掃描頻道上的其他主題。
3. 留下日期、公開片名、觀看連結、片長和比較練習。剪輯表時間軸和片長對得上，才計算剪輯段數與段長中位數。原片、音檔、原始剪輯表、字幕、對話、私人筆記和帳號資料不會上傳。
4. 同一組影片 ID 只收錄一次。沒有新案例就不產生提交。已收錄的作品是收錄當時的紀錄，之後不會自動追蹤更名或下架。需要撤下的作品請另行處理。
5. 只更新 `cases/weekly.md`，不直接動技能程式或個人的 YouTube。若案例反覆出現同一問題，依[課堂第 4 段指令](classroom.md) 補上能重現的測試，確認有效再改版。自動計算的指標不代表觀看成效。

## 自己也想建立每週索引

以下是選修。先在自己的 GitHub 帳號建立公開範本副本。編輯自己副本的 `cases/weekly.md`，只保留開頭到 `<!-- verified-pairs -->` 這一行，含行尾換行。這是工具辨識索引的起始格式。教材其他地方的教學連結仍會指向講師的範例。

準備 Python、yt-dlp 與登入你本人帳號的 GitHub CLI。單集放在一個專用父資料夾，每集佔一個子資料夾。請把設定保存在倉庫、課堂共用目錄和單集以外的私人資料夾。下面的值只是範例，所有路徑都換成你自己的絕對路徑。

```json
{
  "owner": "YOUR_LOGIN",
  "owner_id": 0,
  "repo": "YOUR_REPOSITORY",
  "repo_id": 0,
  "channel": "YOUR_PUBLIC_CHANNEL_ID",
  "episodes": "/path/to/episodes",
  "gh": "/path/to/gh",
  "yt_dlp": "/path/to/yt-dlp"
}
```

用 `gh api user --jq .id` 和 `gh api repos/YOUR_LOGIN/YOUR_REPOSITORY --jq .id` 查兩個數字。請勿在設定檔放密碼、token、Cookie 或金鑰。工具只支援個人公開倉庫的 main 分支。

```sh
python tools/weekly.py /path/to/settings.json preview --output /path/to/preview.md
python tools/weekly.py /path/to/settings.json check
```

preview 不寫入 GitHub，會查 YouTube 並在本機新建預覽。check 另會讀取 GitHub 的現有索引以便比對。確認你要把公開資料發布到自己的倉庫，才執行下一行。

```sh
python tools/weekly.py /path/to/settings.json apply --log /path/to/weekly.log
```

程式用 [GitHub 檔案 API](https://docs.github.com/en/rest/repos/contents) 核對帳號、倉庫識別碼與原始檔案版本，只更新上面那一份索引。若有人同時修改，先比對差異再執行。回傳 0 代表處理完成，1 代表執行失敗，2 代表有待核對項目。遇到影片改成私人，切勿為了通過測試而改成公開。

確認首次成果後，才按自己的需要設定作業系統排程。建議在自己的私人位置執行已審閱版本，避免自動執行他人推上 GitHub 的程式。讓電腦以本人一般權限及已登入的環境執行即可。
