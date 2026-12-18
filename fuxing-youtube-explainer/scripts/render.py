"""Render a local commentary edit list, with no credentials or network dependencies."""
from __future__ import annotations

import argparse
import csv
import json
import math
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from functools import lru_cache
from pathlib import Path

FPS = 30
FONT = {"Windows": "Microsoft JhengHei", "Darwin": "PingFang TC"}.get(
    platform.system(), "Noto Sans CJK TC")
VIDEO = {".mov", ".mp4", ".webm", ".mkv", ".avi", ".m4v", ".mts", ".ts"}
AUDIO = {".wav", ".m4a", ".flac", ".aac", ".ogg", ".mp3", ".opus"}
LOCAL = ["-protocol_whitelist", "file",
         "-format_whitelist", "mov,matroska,avi,mpegts,wav,mp3,flac,ogg,aac"]
FF = ["ffmpeg", "-nostdin", "-n", "-v", "error", "-xerror"]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def run(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if p.returncode:
        raise ValueError(f"{cmd[0]} 執行失敗\n{p.stderr[-1600:]}")
    return p.stdout


def local(folder, name, exts):
    require(isinstance(name, str) and name.strip() and not Path(name).anchor
            and not re.search(r"[\x00-\x1f:]", name), "請用專案內的相對路徑")
    p = (folder / name).resolve()
    require(p.is_relative_to(folder) and p.is_file() and p.suffix.lower() in exts,
            f"找不到專案內的合法檔案或格式不支援，請檢查 {name}")
    return p


@lru_cache(maxsize=256)
def track(path, kind):
    data = json.loads(run(["ffprobe", "-v", "error", *LOCAL, "-select_streams",
                           kind + ":0", "-show_streams", "-show_format", "-of", "json", path]))
    require(data.get("streams"), f"{path.name} 缺少{'音訊' if kind == 'a' else '影像'}軌")
    stream = data["streams"][0]
    duration = float(stream.get("duration", data["format"].get("duration", 0)))
    require(math.isfinite(duration) and duration > 0, f"{path.name} 缺少有效片長")
    require(not stream.get("disposition", {}).get("attached_pic"), "封面圖不能代替影片")
    return stream, duration


def number(value, field):
    require(type(value) in (float, int) and math.isfinite(value), field + " 請填秒數或倍率")
    return float(value)


def clean(s, required=True):
    require(isinstance(s, str) and (s.strip() or not required) and
            not re.search(r"[\x00-\x1f]", s), "請填寫單行純文字")
    return s.strip().translate(str.maketrans({"{": "｛", "}": "｝", "\\": "＼"}))


def width(s):
    return sum(1 if unicodedata.east_asian_width(c) in "FW" else .59 for c in s)


def ass_time(seconds):
    n = round(seconds * 100)
    return f"{n//360000}:{n//6000%60:02}:{n//100%60:02}.{n%100:02}"


def cues(path, end, vertical):
    timecode = r"(\d+):([0-5]\d):([0-5]\d),(\d{3})"

    def seconds(fields):
        h, m, s, ms = map(int, fields)
        return h*3600 + m*60 + s + ms/1000

    raw = path.read_text(encoding="utf-8-sig").strip()
    require(raw, "字幕檔沒有內容")
    last = 0
    segments = []
    for i, block in enumerate(re.split(r"\n[ \t]*\n+", raw), 1):
        lines = block.strip().splitlines()
        require(len(lines) >= 3 and lines[0].strip().isdigit(), f"第 {i} 段 SRT 格式有誤")
        m = re.fullmatch(timecode + r"\s+-->\s+" + timecode, lines[1].strip())
        require(m, f"第 {i} 段 SRT 時間有誤")
        a, b = seconds(m.groups()[:4]), seconds(m.groups()[4:])
        require(last <= a < b <= end + .02 and b-a >= 1/FPS,
                f"第 {i} 段字幕重疊、過短或超出成片")
        last = b
        rows = [clean(x) for x in lines[2:]]
        require(len(rows) <= (2 if vertical else 1) and max(map(width, rows)) <=
                (22 if vertical else 32), f"第 {i} 段字幕太長，請按語意拆句")
        segments.append((a, b, rows))
    return segments


def inspect(folder, kind):
    vertical = kind == "short"
    dims = (1080, 1920) if vertical else (1920, 1080)
    cfg = json.loads(local(folder, kind + ".json", {".json"}).read_text("utf-8-sig"))
    require(isinstance(cfg, dict), "剪輯單最外層需為 JSON 物件")
    title, cta = clean(cfg.get("title")), clean(cfg.get("cta", ""), False)
    font = clean(cfg.get("font", FONT))
    require("," not in font and "，" not in font, "font 只能填一個字型名稱")
    require(not vertical or (width(title) <= 38 and width(cta) <= 28), "請精簡直式標題或導流文字")
    voice = local(folder, cfg.get("voice"), AUDIO | VIDEO)
    _, seconds = track(voice, "a")
    srt = local(folder, cfg.get("srt"), {".srt"})
    shots = cfg.get("shots")
    require(isinstance(shots, list) and shots, "剪輯單缺少實際來源鏡頭")
    plan, t, frame = [], 0, 0
    for i, row in enumerate(shots, 1):
        require(isinstance(row, dict), f"第 {i} 鏡必須是物件")
        path = local(folder, row.get("file"), VIDEO)
        _, length = track(path, "v")
        a, dur = number(row.get("in"), "in"), number(row.get("duration"), "duration")
        speed = number(row.get("speed", 1), "speed")
        require(0 <= a < length and dur > 0 and .25 <= speed <= 4
                and a + dur*speed <= length + .0001,
                f"第 {i} 鏡來源越界或倍率不合，片長 {length:.3f} 秒")
        t += dur
        until = round(t * FPS)
        require(until > frame, f"第 {i} 鏡不足一格")
        label, credit = clean(row.get("label", ""), False), clean(row.get("credit"))
        require(width(credit) <= 26 and width(label) <= 24, f"第 {i} 鏡來源或標示過長")
        plan.append((frame, until, path, a, dur, speed, credit, label))
        frame = until
    require(abs(seconds-frame/FPS) <= .10001,
            f"旁白長 {seconds:.3f} 秒，畫面長 {frame/FPS:.3f} 秒，請先對齊時間")
    y = number(cfg.get("subtitle_y", 1360 if vertical else 982), "subtitle_y")
    require(100 <= y <= dims[1]-75, "字幕位置超出安全範圍")
    subs = cues(srt, frame/FPS, vertical)
    return dims, voice, srt, plan, overlay(dims, plan, title, cta, font, subs, int(y))


def overlay(dims, plan, title, cta, font, subs, y):
    w, h = dims
    vertical = w < h
    gold = "18C5F5"
    end = plan[-1][1] / FPS
    lines = [f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Main,{font},56,&HFFFFFF,&HFFFFFF,&H33000000,&H33000000,-1,0,0,0,100,100,0,0,3,11,0,5,0,0,0,1
Style: Bare,{font},56,&HFFFFFF,&HFFFFFF,&H000000,&H000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"""]

    def event(a, b, style, value, level):
        lines.append(f"Dialogue: {level},{ass_time(a)},{ass_time(b)},{style},,0,0,0,,{value}")

    def text(a, b, x, yc, s, size, room, color="FFFFFF", align=5, box=True, z=2):
        if not s:
            return
        size = min(size, int(room / max(width(s), 1)))
        tags = r"{\an%d\pos(%d,%d)\fs%d\c&H%s&}" % (align, x, yc, size, color)
        event(a, b, "Main" if box else "Bare", tags+s, z)

    def bar(a, b, x, yc, width_px, height):
        value = (r"{\an7\pos(%d,%d)\p1\c&H%s&}m 0 0 l %d 0 %d %d 0 %d" %
                 (x, yc, gold, width_px, width_px, height, height))
        event(a, b, "Bare", value, 3)

    if vertical:
        text(0, end, 540, 292, title, 96, 932, gold, box=False)
        bar(0, end, 432, 387, 216, 6)
        text(0, end, 515, 1568, cta, 48, 880, gold, box=False)
    for start, stop, _, _, _, _, credit, label in plan:
        a, b = start/FPS, stop/FPS
        if vertical:
            text(a, b, 1010, 615, credit, 37, 960, align=6, box=False)
            if label:
                text(a, b, 535, 493, label, 58, 848, box=False)
                bar(a, b, 65, 456, 8, 76)
        else:
            text(a, b, 1850, 79, credit, 36, 805, align=6)
            if label:
                text(a, b, 91, 82, label, 50, 875, align=4)
                bar(a, b, 66, 44, 9, 76)
    for a, b, rows in subs:
        for n, row in enumerate(rows):
            text(a, b, 500 if vertical else 960, y+82*n-(len(rows)-1)*41, row,
                 70 if vertical else 58, 842 if vertical else 1664, z=5)
    return "\n".join(lines) + "\n"


def encode(tmp, part, group, dims):
    """Keep decoder memory bounded and preserve absolute time for ASS across groups."""
    dest = tmp / f"part{part:05d}.mp4"
    w, h = dims
    fw, fh, offset = (w, h, 0) if w > h else (1080, 608, 656)
    args = FF + ["-filter_complex_threads", "2"]
    graph = []
    for i, (first, stop, path, pos, dur, speed, *_) in enumerate(group):
        args += ["-threads", "2", *LOCAL, "-ss", str(pos), "-t", str(dur*speed),
                 "-i", path]
        graph.append(
            f"[{i}:v:0]setpts=(PTS-STARTPTS)/{speed},fps={FPS}:start_time=0,"
            f"tpad=stop_mode=clone:stop=2,trim=end_frame={stop-first},setpts=N/({FPS}*TB),"
            f"scale={fw}:{fh}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"pad={w}:{h}:(ow-iw)/2:{offset}+({fh}-ih)/2:color=0x111318,"
            f"setsar=1,format=yuv420p[v{i}]")
    start, count = group[0][0], group[-1][1]-group[0][0]
    graph.append("".join(f"[v{i}]" for i in range(len(group))) +
                 f"concat=n={len(group)}:v=1:a=0,settb=1/{FPS},setpts=N+{start},"
                 "ass=overlay.ass,setpts=PTS-STARTPTS[v]")
    run(args + ["-filter_complex", ";".join(graph), "-map", "[v]", "-an", "-r", str(FPS),
                "-c:v", "libx264", "-threads", "4", "-preset", "veryfast", "-crf", "18",
                "-bf", "0", "-g", "60", "-pix_fmt", "yuv420p", "-video_track_timescale",
                "90000", dest], tmp)
    stream, _ = track(dest, "v")
    require(int(stream["nb_frames"]) == count,
            f"第 {part+1} 組畫格數不符，請檢查尾端截斷或低幀率來源")
    return f"file '{dest.name}'\nduration {count/FPS:.9f}\n"


def safe_cell(s):
    return "'" + s if s.lstrip().startswith(("=", "-", "+", "@")) else s


def render(folder, kind, check_only):
    dims, voice, srt, plan, ass = inspect(folder, kind)
    length = plan[-1][1] / FPS
    print(f"{kind}  {dims[0]}×{dims[1]}  {len(plan)} 鏡  {length:.3f} 秒", flush=True)
    if check_only:
        print("剪輯單、來源和字幕預檢完成，尚未輸出影片。")
        return
    out = folder / "out"
    require(out.resolve().parent == folder and not out.is_symlink(), "out 必須是專案內的實體目錄")
    out.mkdir(exist_ok=True)
    names = [kind + ext for ext in (".csv", ".srt", ".mp4")]
    require(not any((out/name).exists() for name in names), "輸出已存在，請另建版本資料夾")
    with tempfile.TemporaryDirectory(dir=out) as td:
        tmp = Path(td)
        (tmp/"overlay.ass").write_text(ass, "utf-8-sig")
        with (tmp/"parts.txt").open("w", encoding="ascii", newline="\n") as f:
            for j in range(0, len(plan), 4):
                print(f"正在輸出第 {j+1} 到 {min(j+4,len(plan))} 鏡", flush=True)
                f.write(encode(tmp, j//4, plan[j:j+4], dims))
        mp4 = tmp / names[2]
        run(FF + ["-f", "concat", "-safe", "1", "-i", "parts.txt", *LOCAL, "-i", voice,
                  "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "-1", "-map_chapters",
                  "-1", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                  "-ac", "2", "-af", f"apad,atrim=duration={length},asetpts=N/SR/TB",
                  "-movflags", "+faststart", mp4], tmp)
        v, vl = track(mp4, "v")
        _, al = track(mp4, "a")
        require((v["width"], v["height"]) == dims and int(v["nb_frames"]) == plan[-1][1]
                and abs(vl-length) <= .04 and abs(al-length) <= .05, "聲畫長度或畫格數不符")
        run(FF + ["-threads", "4", "-i", mp4, "-map", "0:v", "-map", "0:a", "-f", "null", "-"])
        shutil.copyfile(srt, tmp/names[1])
        with (tmp/names[0]).open("w", encoding="utf-8-sig", newline="") as f:
            table = csv.writer(f)
            table.writerow(["成片起秒", "成片迄秒", "相對來源檔", "來源起秒", "來源迄秒", "倍率", "出處", "重點"])
            for first, stop, path, pos, dur, speed, credit, label in plan:
                table.writerow([round(first/FPS, 4), round(stop/FPS, 4),
                                safe_cell(path.relative_to(folder).as_posix()), pos,
                                round(pos+dur*speed, 4), speed, safe_cell(credit), safe_cell(label)])
        for name in names:
            with (tmp/name).open("rb") as src, (out/name).open("xb") as dst:
                shutil.copyfileobj(src, dst, length=2**20)
    print("完成，請抽看字幕、來源、動作和聲音。", out / names[2])


def main():
    p = argparse.ArgumentParser(description="用本地素材、已錄音軌和 SRT 剪輯解說片")
    p.add_argument("project", type=Path)
    p.add_argument("kind", choices=("long", "short"))
    p.add_argument("--check", action="store_true", help="只檢查本機素材和剪輯單")
    args = p.parse_args()
    try:
        for name in ("ffmpeg", "ffprobe"):
            require(shutil.which(name), f"請先安裝 {name} 並加入 PATH")
        render(args.project.resolve(), args.kind, args.check)
    except (ValueError, KeyError, TypeError, OSError, OverflowError) as e:
        p.exit(1, f"剪輯中止，{e}\n")


if __name__ == "__main__":
    main()
