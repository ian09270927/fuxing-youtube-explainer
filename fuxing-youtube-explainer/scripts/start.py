"""Start an episode in a fresh directory. Does not access the network."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
from urllib.parse import parse_qs, urlsplit

def video_id(link):
    u=urlsplit(link.strip())
    name=(u.hostname or "").lower()
    parts=u.path.strip("/").split("/")
    if u.scheme!="https" or u.username or u.password or u.port not in (None,443):
        raise ValueError("請提供完整的 HTTPS YouTube 影片連結")
    if name=="youtu.be" and len(parts)==1:
        v=parts[0]
    elif name in {"www.youtube.com","youtube.com","m.youtube.com","music.youtube.com","www.youtube-nocookie.com"}:
        if parts==["watch"]:
            ids=parse_qs(u.query).get("v",[])
            v=ids[0] if len(set(ids))==1 else ""
        elif len(parts)==2 and parts[0] in {"shorts","live","embed"}:
            v=parts[1]
        else:
            v=""
    else:
        v=""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}",v):
        raise ValueError("無法確認影片 ID，請選單支影片，播放清單需先選集")
    return v

def canonical(value):
    urls=re.findall(r'https://[^\s\[\]()<>]+',value)
    if not urls:
        raise ValueError("請貼原始影片網址")
    ids={video_id(x) for x in urls}
    if len(ids)!=1:
        raise ValueError("偵測到不同影片 ID。請核對顯示文字、實際連結和參考片，先選定一支主片")
    return "https://www.youtube.com/watch?v="+ids.pop()

def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def create(root,src="",practice=False):
    root=root.expanduser().resolve()
    skill=Path(__file__).resolve().parents[1]
    if root==skill or skill in root.parents:
        raise ValueError("請把單集建在技能目錄外，以免分享時帶走個人檔案")
    url=canonical(src) if src else ""
    root.mkdir(parents=True,exist_ok=False)
    for name in ("assets","sources","scripts","audio","out","release","notes"):
        (root/name).mkdir()
    save(root/'profile.json',{"creator":"","channel_name":"","channel_id":"","voice_name":"","voice_id":"","locale":"zh-TW","practice":practice})
    save(root/"sources/index.json",[{"url":url,"title":"","owner":"","rights":"","file":"","evidence":[],"role":"main"}])
    font={"win32":"Microsoft JhengHei","darwin":"PingFang TC"}.get(sys.platform,"Noto Sans CJK TC")
    save(root/"covers.json",{"brand":"","portrait":"","long":["","",""],"short":["","",""]})
    for kind in ("long","short"):
        save(root/(kind+".json"),{"title":"","font":font,"voice":f"audio/{kind}.wav","srt":f"audio/{kind}.srt",
            "shots":[{"file":"sources/main.mp4","in":0,"duration":4,"credit":"","label":""}]})
        (root/"scripts"/(kind+".txt")).touch()
        save(root/"release"/(kind+".json"),{"title":"","description":"","tags":[],"category_id":"27","language":"zh-TW","made_for_kids":None,"contains_synthetic_media":None})
    (root/"notes"/"核對表.md").write_text("# 本集交稿\n\n- 選定主片與使用依據\n- 核心問題、觀眾與結論\n- 原片時間、主張、第二來源、我的評析\n- 口白、原片動作與字幕對點\n- 兩版抽聽、畫面檢查、縮圖與授權範圍\n- 上架頻道、可見度及實際結果\n",encoding="utf8")
    (root/".gitignore").write_text("*\n",encoding="utf8")
    return root

def doctor():
    from importlib.util import find_spec
    print("Python",sys.version.split()[0])
    for x in ["ffmpeg","ffprobe","yt-dlp"]:
        print(x, "可用" if shutil.which(x) else "未找到")
    if shutil.which("ffmpeg"):
        for flag,feature in [("-encoders","libx264"),("-filters"," ass ")]:
            r=sp.run(["ffmpeg","-hide_banner",flag],capture_output=True)
            print(feature.strip(), "可用" if feature.encode() in r.stdout else "未找到")
    for x in ["playwright","googleapiclient","google_auth_oauthlib"]:
        print(x, "可用" if find_spec(x) else "未找到")
    print("只檢查本機工具。未檢查登入、付費餘額或發片權限。")

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("project",nargs="?",type=Path)
    a.add_argument("--source",help="單支主片網址；本機原片可略過")
    a.add_argument("--doctor",action="store_true")
    args=a.parse_args()
    if args.doctor:
        doctor()
    elif args.project:
        try:
            print(create(args.project,args.source))
        except (OSError,ValueError) as e:
            a.error(str(e))
    else:
        a.error("請指定新的單集資料夾，或加 --doctor")
