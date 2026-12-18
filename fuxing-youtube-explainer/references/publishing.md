# 上架自己的 YouTube

## 第一次先選管道

課堂優先使用 [YouTube Studio](https://studio.youtube.com/)，不需自建 API 專案。學生登入並選定正確頻道後，核對公開名稱和完整頻道 ID，可從 [YouTube 進階設定](https://www.youtube.com/account_advanced) 查看。不能拿 @代號當 ID。共用教室電腦請各用獨立使用者環境；不要為了省事共用瀏覽器登入或令牌。不能確定誰的帳號就只交本機成片。

自動化較多的學生可用下方 API 流程。兩種管道擇一上傳，續作時優先使用已存在的影片 ID。API 執行後，直式縮圖、相關影片和平台檢查仍需進 Studio 核對。

## 交稿前

核對學生本人的授權與選擇。首次把公開署名放進 `profile.json` 的 creator，區分 channel_name 與 channel_id，保留其他欄位。不要把密碼、金鑰、瀏覽器資料放入檔案。確定 `out/` 有 long、short 各自的 mp4、jpg、srt，執行 `python scripts/qa.py "PROJECT"` 並抽查畫面聲音。

在單集 `release/long.json`、`release/short.json` 各填自己的內容。以下僅示範欄位，須依作品重新判定兩個布林值。這個例子假設素材是本人實拍、一般成人學習用途。

```json
{
  "title": "剪輯時怎麼留下原檔？看懂另存新檔的差別",
  "description": "不想改壞原始影片？先從另存副本開始。\n\n00:00 覆蓋發生在哪一步？\n00:35 從選單找到另存副本\n02:18 如何核對兩個檔案\n\n畫面來源為本人操作錄影。\n#剪輯教學",
  "tags": ["剪輯教學","另存新檔","影片備份"],
  "category_id": "27",
  "language": "zh-TW",
  "made_for_kids": false,
  "contains_synthetic_media": false
}
```

- 標題先給觀眾的疑問或收穫。描述前兩行交代內容，章節從 00:00 起，至少三章且每章至少十秒，照成片實際時間。附來源作者和可開啟的網址。純文字換行，不貼 Markdown 連結語法或操作備註。
- Shorts 用不同片名、簡短問題和一個導流動作。可在短片描述放 `{{LONG_URL}}`，腳本建立正片後會代入網址。Studio 手動填寫時直接用真網址。仍要設定相關影片，不能只靠留言或文字。
- 內容對象、分類、是否含須揭露的寫實合成畫面依當集事實填寫。不要機械照抄範例。可參考 [觀眾設定](https://support.google.com/youtube/answer/9528076?hl=zh-Hant) 和 [AI 揭露](https://support.google.com/youtube/answer/14328491?hl=zh-Hant)。背景聲、音樂、影像、人像和商用範圍各自核對。
- 確認這次獲准的是本機預覽、私人、不公開或公開。私人只給受邀帳號，不公開可透過連結觀看。若只要求製作，停在本機。若說上傳但未說明可見度，可先私人，明確要求公開才可公開。只有一支獲准時，走 Studio 單支流程。已明確授權就依指示，不要求再次批准同一件事。

## 路線 A　Studio

1. 切到本人選定的頻道，核對名稱和 ID，搜尋同名舊片。先上傳 `out/long.mp4`。設定片名、說明、章節、標籤、語言、分類、目標觀眾、必要的 AI 揭露，以及本人選定的播放清單。上傳 `long.jpg` 與有時間碼的繁中 `long.srt`，儲存並記下影片 ID。
2. 再處理 `out/short.mp4`，確認進入 Shorts 分頁。套用短片專屬文案、字幕和 `short.jpg`。若該帳號未提供自訂封面，依當下可用的選幀功能處理，保留 JPG 並回報實際結果。參考 [自訂縮圖](https://support.google.com/youtube/answer/72431?hl=zh-Hant)。
3. 正片為公開或不公開時，到 Shorts 詳細資料的「相關影片」選中同一頻道本集正片，儲存後回查。若帳號未開啟進階功能或正片仍為私人，註明尚未綁定。不得為了綁定自行擴大可見度。參考 [相關影片說明](https://support.google.com/youtube/answer/14075157?hl=zh-Hant)。
4. 檢查是否有著作權聲明、地區限制、待處理檔案及課程內容誤標。不可自行提出申訴、開啟收益、更改頻道權限或接受新協議。按已授權範圍發布，先正片再短片。記錄真實觀看頁連結及可見度。

## 路線 B　個人 API

安裝選配套件 `python -m pip install google-api-python-client google-auth-oauthlib`。由學生本人在自己的 Google Cloud 專案啟用 YouTube Data API v3，建立桌面應用程式 OAuth 用戶端，將下載的 JSON 放在本機安全位置，不能放入技能、單集或共享資料夾。只走官方瀏覽器同意流程。參考 [桌面授權](https://developers.google.com/youtube/v3/guides/auth/installed-apps)、[上傳影片](https://developers.google.com/youtube/v3/docs/videos/insert)、[字幕](https://developers.google.com/youtube/v3/docs/captions/insert) 和 [更新欄位](https://developers.google.com/youtube/v3/docs/videos/update)。若專案受私人上傳限制，勿承諾可公開或重複傳片。改以 Studio 查明現況，再由學生選擇後續。

下列命令按需逐條執行。從本機預檢開始。只有本人同意連線才做 connect。登入後程式核對 ID 和名稱，一致才在使用者家目錄下 `.config/youtube-explainer/該頻道ID/` 存放授權資訊。不同學生不要共用同一作業系統帳號。無需交出 token 或密碼。

```text
python scripts/publish.py "PROJECT" plan
python scripts/publish.py "PROJECT" connect --client "本人電腦上的桌面OAuth檔案路徑"
```

有上傳授權才執行 stage。以實際 ID 取代 CHANNEL_ID。預設私人，獲准不公開連結時可將 private 改為 unlisted。腳本先建正片，設正片縮圖及雙版字幕，並在 `release/state.json` 保存影片 ID。完成後按 Studio 步驟 2 與 3 核對短片縮圖和相關影片。私人正片須等正式公開後才能綁定。

```text
python scripts/publish.py "PROJECT" stage --confirm-channel CHANNEL_ID --visibility private
python scripts/publish.py "PROJECT" verify
```

只有獲准公開兩支，且已核對兩張縮圖、內容、字幕、AI 使用與平台檢查後才執行下一段。依序傳入本集兩個影片 ID。已公開的片不重複更新。平台更新有延遲，回查前不要宣布成功。

```text
python scripts/publish.py "PROJECT" publish --confirm-channel CHANNEL_ID --confirm-videos LONG_ID SHORT_ID
python scripts/publish.py "PROJECT" verify
```

## 中斷與驗收

- 出現 `.publishing` 先確認是否仍有作業，查 Studio 並保留原紀錄。若 pending 代表影片已送出但回應不明，先按名稱、時間及長度比對，存在就直接在 Studio 完成。絕不自動清紀錄、重送或產生同一支的公開副本。
- 兩次發布無法保證同時完成。第一支公開後若第二支失敗，先如實回報。用 verify 核對兩支原 ID，再只補剩下的工作，禁止重傳整批。
- 各自核對公開狀態、片長、畫質、字幕、縮圖、來源與連結。在 Studio 確認相關影片名稱。公開片可用未登入頁驗證，私人片不要公開測試。把狀態寫入 `notes/核對表.md`，只記必要的公開資料，不記秘密或授權連結。
