# 用自己的聲音講解

每集分別準備 `scripts/long.txt` 和 `scripts/short.txt`。每行放一句會唸出的字幕，建議橫式一行約 18 個全形字以內、直式約 13 字以內，英文、數字和姓名保持完整。不要把分鏡、出處或剪輯指令貼進口播稿。保留標點方便配音停頓。

## 路徑一　自己錄，無須 ElevenLabs

在安靜處錄製正片與短片各一份。修掉口誤、長空白，保留自然換氣。將最終人聲連同必要的示範原音混為成片音軌，輸出到本集的 `audio/long.wav` 和 `audio/short.wav`。若只需轉檔，可在本集目錄執行下方指令。

```sh
ffmpeg -n -i "recording.m4a" -vn -ar 48000 -ac 1 "audio/long.wav"
```

用剪輯軟體或本機語音辨識替**最後的音軌**打時間碼，對照原稿校正為繁體中文，匯出 UTF-8 的 `audio/long.srt`、`audio/short.srt`。每段起點小於終點，前後不重疊，末句落在音軌內。聽到第幾秒才從那一秒開始，別用字數平均分配。若重剪音訊，重新對時。

## 路徑二　用自己的 ElevenLabs 聲音

以下從技能目錄執行，將 `PROJECT` 換成本集資料夾路徑。系統需有 Python 3.10 以上與 FFmpeg。可先請助理跑兩次離線估量，不會讀金鑰或上傳稿件。

```sh
python scripts/voice.py "PROJECT" long
python scripts/voice.py "PROJECT" short
```

1. 使用自己的 ElevenLabs 帳號及已有權使用的本人聲音。由本人在私人執行環境設定 `ELEVENLABS_API_KEY`，只開啟所需的聲音讀取與文字轉語音權限。不要將金鑰貼到對話、指令、教材或專案。
2. 在本人裝置執行 `python scripts/voice.py "PROJECT" --voices`。它會連線列出本帳號的個人聲音名稱與 ID。若聲音不在清單裡，請先檢查帳號與金鑰，或改採自己錄音。不要選同名的其他聲音。
3. 在本集 `profile.json` 將 `voice_name` 和 `voice_id` 填為選中的名稱、ID，保留其他欄位。請學生確認稿件、聲音、送出範圍與帳號費用。只有明確同意將對應稿件送往 ElevenLabs 並使用額度，才執行對應命令。將 `VOICE_ID` 換成同一個聲音 ID。

```sh
python scripts/voice.py "PROJECT" long --generate --confirm-voice "VOICE_ID"
python scripts/voice.py "PROJECT" short --generate --confirm-voice "VOICE_ID"
```

工具會再次核對帳號內的名稱與 ID。每批最多 800 字元，以回傳的逐字時間產生字幕，依實際解碼取樣數銜接批次。結果是 `audio/long.wav`、`audio/long.srt` 或相應短片檔。抽聽片頭、跨段、數字、專有名詞和結尾，再把實際總秒數交給剪輯步驟。個人清單只能確認此金鑰能讀到指定聲音，無法代替授權判斷。

## 中斷與修稿

- 已有 WAV 或 SRT 會停止。另建版本資料夾保留原檔，可在同一學生的私人工作區中複製原集的 `audio/.voice-cache`，相同聲音、模型與整批文字可重用。改字或批次邊界移動可能產生新費用。
- 快取含聲音與逐字稿，請勿分享、提交至版本庫或上傳成公開教材。若出現 `.pending`，先確認沒有工作仍在進行，向本人帳號的產生紀錄核對。若已產生，取回該段音訊並走真人錄音的手動對時流程。只有本人確認該筆未扣點或同意再產生，才另存對應標記並重試。不要整批自動重送。
- 若服務回傳的對時文字和原稿不一致，工具會停止，保留該批語音。請用已回傳的素材人工對時、校正文句，避免重複送稿。

參考 [ElevenLabs 個人聲音查詢](https://elevenlabs.io/docs/api-reference/voices/search) 與 [逐字對時語音合成](https://elevenlabs.io/docs/api-reference/text-to-speech/convert-with-timestamps)。
