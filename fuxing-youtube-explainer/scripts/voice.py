"""Optional student voice-over. The default operation does not read an API key."""
import argparse
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import wave

MODEL = "eleven_multilingual_v2"
RATE = 48000
LIMIT = 800


def require(ok, message):
    if not ok:
        raise ValueError(message)


def local(root, *parts):
    p = root.joinpath(*parts)
    require(p.resolve().is_relative_to(root), "檔案路徑必須在本集內。")
    return p


class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("服務重新導向，已停止傳送。")


def request(path, data=None):
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    require(key, "請在自己的執行環境設定 ELEVENLABS_API_KEY。")
    body = json.dumps(data, ensure_ascii=False).encode() if data else None
    req = urllib.request.Request("https://api.elevenlabs.io" + path, body,
                                 {"xi-api-key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.build_opener(Direct).open(req, timeout=120) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise ValueError(f"ElevenLabs HTTP {error.code}，請在本人帳號確認權限與額度。") from None
    except (OSError, ValueError):
        raise ValueError("連線中斷或回傳無法解析，請先確認服務紀錄。") from None


def voices():
    query = {"voice_type": "personal", "page_size": 10}
    seen = set()
    while True:
        result = request("/v2/voices?" + urllib.parse.urlencode(query))
        for entry in result["voices"]:
            yield entry["voice_id"], entry["name"]
        if not result["has_more"]:
            break
        token = result.get("next_page_token")
        require(token and token not in seen, "無法繼續讀取聲音清單。")
        seen.add(token)
        query["next_page_token"] = token


def batches(lines):
    batch = []
    for line in lines:
        require(len(line) <= LIMIT, "單行過長，請先切成能閱讀的字幕。")
        if batch and len("\n".join(batch + [line])) > LIMIT:
            yield batch
            batch = []
        batch.append(line)
    if batch:
        yield batch


def segment(cache, voice, lines):
    body = {"text": "\n".join(lines), "model_id": MODEL}
    digest = hashlib.sha256(json.dumps([voice, body]).encode()).hexdigest()
    file = cache / (digest + ".json")
    pending = cache / (digest + ".pending")
    if file.exists():
        require(not file.is_symlink(), "快取檔不可使用符號連結。")
        return json.loads(file.read_text("utf8"))
    try:
        with pending.open("x", encoding="utf8") as lock:
            lock.write("已準備送件，尚未確認完成。請在本人帳號核對計費紀錄。")
    except FileExistsError:
        raise ValueError("前次請求結果未確認，避免重複扣點，已停止。請檢查 " + pending.name)
    if file.exists():
        pending.unlink()
        require(not file.is_symlink(), "快取檔不可使用符號連結。")
        return json.loads(file.read_text("utf8"))
    try:
        data = request("/v1/text-to-speech/" + voice +
                       "/with-timestamps?output_format=mp3_44100_128", body)
        saved = {key: data[key] for key in ("audio_base64", "alignment")}
        tmp = cache / (digest + ".part")
        with tmp.open("x", encoding="utf8") as f:
            json.dump(saved, f, ensure_ascii=False)
        tmp.replace(file)
        pending.unlink()
        return saved
    except Exception as error:
        info = str(error) if type(error) is ValueError else "請求或儲存中斷。"
        raise ValueError(info + " 已保留 " + pending.name + "，請先確認是否扣點。") from None


def decode(data):
    packed = base64.b64decode(data["audio_base64"], validate=True)
    env = {k: v for k, v in os.environ.items() if k.upper() != "ELEVENLABS_API_KEY"}
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-f", "mp3", "-i", "pipe:0",
           "-vn", "-ar", str(RATE), "-ac", "1", "-f", "s16le", "pipe:1"]
    proc = subprocess.run(cmd, input=packed, capture_output=True, env=env)
    require(not proc.returncode and len(proc.stdout) > 1, "音訊解碼失敗，已保留回傳快取。")
    return proc.stdout


def sync(lines, align, samples, length):
    require(align and isinstance(align, dict), "缺少逐字對時資料。")
    chars = align["characters"]
    starts, ends = align["character_start_times_seconds"], align["character_end_times_seconds"]
    require(len(chars) == len(starts) == len(ends), "對時資料長度不一致。")
    timeline = []
    for string, start, end in zip(chars, starts, ends):
        require(math.isfinite(start) and math.isfinite(end) and 0 <= start <= end,
                "對時資料異常。")
        timeline.extend((c, start, end) for c in string if not c.isspace())
    clean = [re.sub(r"\s", "", line) for line in lines]
    require("".join(x[0] for x in timeline) == "".join(clean),
            "對時文字和稿件不同。請用保留的音訊人工對時，勿自動重新送件。")
    index = 0
    cues = []
    for line, word in zip(lines, clean):
        start = timeline[index][1]
        index += len(word)
        end = timeline[index - 1][2]
        if index < len(timeline):
            end = min(end, timeline[index][1])
        begin = round((samples / RATE + start) * 1000)
        finish = min(round((samples / RATE + end) * 1000), (samples + length) * 1000 // RATE)
        require(finish > begin and (not cues or begin >= cues[-1][1]), "字幕時間超出音訊，請人工對時。")
        cues.append((begin, finish, line))
    return cues


def stamp(ms):
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def run(args):
    root = args.project.resolve()
    require(root.is_dir(), "找不到本集資料夾。")
    if args.voices:
        print("帳號個人聲音（名稱、ID）")
        for vid, name in voices():
            print(json.dumps([name, vid], ensure_ascii=False))
        return
    require(args.kind, "請指定 long 或 short。")
    script = local(root, "scripts", args.kind + ".txt")
    lines = [s.strip() for s in script.read_text("utf-8-sig").splitlines() if s.strip()]
    require(lines, "旁白稿目前是空白。")
    chunks = list(batches(lines))
    size = sum(len("\n".join(chunk)) for chunk in chunks)
    print(f"{args.kind} 共 {len(lines)} 行，預估送出 {size} 字元，最多 {len(chunks)} 批。"
          "實際費用以帳號方案與服務紀錄為準。")
    if not args.generate:
        print("離線預估，不會送出文章。")
        return
    require(shutil.which("ffmpeg"), "需先安裝 ffmpeg。")
    output = local(root, "audio", args.kind + ".wav")
    subs = local(root, "audio", args.kind + ".srt")
    require(all(not p.exists() and not p.is_symlink() for p in (output, subs)),
            "已有音訊或字幕，請保留原檔並改用新版本目錄。")
    profile = json.loads(local(root, "profile.json").read_text("utf-8-sig"))
    require(profile.get("practice") is False, "練習專案或未標示正式單集時不會送出付費請求，請另建正式專案。")
    vid, name = profile.get("voice_id"), profile.get("voice_name")
    require(vid and name and re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", vid)
            and vid == args.confirm_voice, "請先核對 profile.json 的名稱並以 --confirm-voice 確認相同 ID。")
    require((vid, name) in voices(), "這個帳號的個人聲音清單找不到相符名稱與 ID。已停止。")
    cache = local(root, "audio", ".voice-cache")
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    parts, cues, samples = [], [], 0
    for number, chunk in enumerate(chunks, 1):
        print(f"核對第 {number} 批，已完成的相同段落沿用快取。", flush=True)
        result = segment(cache, vid, chunk)
        pcm = decode(result)
        count = len(pcm) // 2
        cues.extend(sync(chunk, result["alignment"], samples, count))
        samples += count
        parts.append(pcm)
    srt = "\n\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{line}"
                      for i, (a, b, line) in enumerate(cues, 1)) + "\n"
    with output.open("xb") as raw, wave.open(raw, "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        for block in parts:
            f.writeframes(block)
    with subs.open("x", encoding="utf8") as f:
        f.write(srt)
    print(f"完成 {output.name} 與 {subs.name}，聲音共 {samples / RATE:.3f} 秒。請抽聽批次交接位置。")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("project", type=Path)
    p.add_argument("kind", choices=("long", "short"), nargs="?")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--voices", action="store_true")
    group.add_argument("--generate", action="store_true")
    p.add_argument("--confirm-voice")
    args = p.parse_args()
    if args.confirm_voice and not args.generate:
        p.error("--confirm-voice 只能搭配 --generate。")
    try:
        run(args)
    except Exception as e:
        # Do not echo keys, request headers, raw API responses, or transcript excerpts.
        print("未完成。", str(e) if type(e) is ValueError else
              f"請檢查檔案、網路、配音快取與回傳格式（{type(e).__name__}）。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
