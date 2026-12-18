"""Render two local YouTube covers and 168-pixel previews. Never upload."""
import argparse
import base64
import json
import math
import re
import sys
from pathlib import Path


SIZES = {"long": (1280, 720), "short": (1080, 1920)}
NAMES = ("long.jpg", "short.jpg", "long-168.jpg", "short-168.jpg")
PAGE = """<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy"
      content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<style>
* { box-sizing:border-box }
body { margin:0; overflow:hidden; background:#111318; color:white }
main {
  --gold:#f5c518; --ink:#101319;
  position:relative; overflow:hidden; transform-origin:top left;
  font:900 60px/1.15 "Noto Sans TC","Noto Sans CJK TC","PingFang TC",
     "Microsoft JhengHei","Source Han Sans TC",sans-serif;
  background:radial-gradient(ellipse at 80% 35%, #31465c, #111318 60%);
  border:16px solid var(--gold);
}
.photo,.shade { position:absolute; inset:0 }
img { width:100%; height:100%; object-fit:cover; display:block }
.long .photo { left:43% }
.long .shade { background:linear-gradient(90deg,#0b0e14 4%,#0b0e14 43%,rgba(11,14,20,.86) 49%,transparent 69%) }
.visual .photo { border:2px solid #637084; border-radius:15px; overflow:hidden; background:#10151e }
.visual img { object-fit:contain }
.visual .shade { display:none }
.long.visual .photo { inset:16% 2.5% 12% 55% }
.brand {
  position:absolute; left:0; top:0; height:91px; padding:0 34px 7px 26px;
  display:flex; align-items:center; gap:14px; border-radius:0 0 25px 0;
  background:var(--gold); color:var(--ink);
}
svg { width:33px; height:33px }
.line { white-space:pre; width:max-content; display:block }
.words {
  position:absolute; left:3.5%; right:45%; top:15%; bottom:0;
  display:flex; flex-direction:column; justify-content:center; align-items:start;
  gap:17px; text-shadow:0 8px 22px #02050a;
}
.long.visual .words { right:47% }
.hook { color:var(--gold) }
.tag {
  margin-top:12px; display:inline-flex; background:#dd383a; color:#fff;
  padding:12px 24px 16px; border-radius:12px; box-shadow:0 6px 18px #0008;
  text-shadow:0 2px 5px #78000055;
}
.short { border-width:18px }
.short .photo { bottom:35% }
.short .shade { background:linear-gradient(180deg,transparent 35%,#0b0e1499 48%,#0b0e14 63%) }
.short.visual .photo { inset:9% 4% 52% }
.short .brand { height:112px; padding-left:32px; padding-right:43px }
.short .words { left:6%; right:13%; top:49%; bottom:17%; gap:24px; align-items:center }
.short .tag { order:-1; padding:15px 32px 20px; margin:0 0 5px }
</style></head><body>
<main>
  <div class="photo"><img alt=""></div><div class="shade"></div>
  <div class="brand">
    <svg viewBox="0 0 32 32"><path fill="currentColor" d="M16 0L20 12L32 16L20 20L16 32L12 20L0 16L12 12Z"/></svg>
    <span class="line" id="brand"></span>
  </div>
  <div class="words">
    <span class="line" id="topic"></span>
    <span class="line hook" id="hook"></span>
    <div class="tag"><span class="line" id="tag"></span></div>
  </div>
</main></body></html>"""

# Text is passed as data. Even quotes, markup and emoji never become code.
LAYOUT = """async ({kind, width, height, brand, lines, focus, src, visual}) => {
  const main = document.querySelector('main');
  main.className = kind + (visual ? ' visual' : '');
  main.style.width = width+'px'; main.style.height = height+'px';
  const pic = document.querySelector('img');
  pic.style.objectPosition = focus[0]+'% '+focus[1]+'%';
  pic.src = src;
  try { await pic.decode(); } catch { return '圖片無法解碼，請換成正常的 JPG、PNG 或 WebP。'; }
  await document.fonts.ready;
  if (/[㐀-鿿]/.test(brand+lines.join(''))) {
    const cv = document.createElement('canvas'); cv.width=90; cv.height=90;
    const ctx=cv.getContext('2d');
    ctx.font='900 64px '+getComputedStyle(main).fontFamily;
    function glyph(s) {ctx.clearRect(0,0,90,90); ctx.fillText(s,5,65); return cv.toDataURL()}
    if (glyph('繁')===glyph('體')) return '請安裝支援繁體中文的字型，例如 Noto Sans TC。';
  }
  const short = kind==='short';
  const box = document.querySelector('.words');
  const w = box.clientWidth;
  function fit(id, text, maxWidth, maxSize, minSize) {
    const el=document.getElementById(id);
    el.textContent=text;
    for(let size=maxSize; size>=minSize; --size) {
      el.style.fontSize=size+'px';
      if (el.getBoundingClientRect().width <= maxWidth) return true;
    }
    return false;
  }
  if (!fit('brand',brand,short?640:568,short?62:49,short?39:31)) return 'brand 太長，請縮短頻道簡稱。';
  if (!fit('topic',lines[0],w,short?138:87,short?78:53)) return '第一行太長，請縮短主題。';
  if (!fit('hook',lines[1],w,short?168:114,short?87:60)) return '第二行太長，請縮短問句。';
  if (!fit('tag',lines[2],w-(short?64:48),short?70:43,short?45:32)) return '第三行太長，請縮短亮點。';
  if (box.scrollHeight>box.clientHeight+1) return '文字超出安全區，請縮短標題。';
  return '';
}"""


def local_file(project, filename):
    p = Path(filename)
    if p.is_absolute() or p.drive or p.root or ".." in p.parts:
        raise ValueError("請使用本集專案內的相對路徑。")
    p = (project / p).resolve(strict=True)
    if not p.is_relative_to(project) or not p.is_file():
        raise ValueError("圖片與設定檔都必須在本集專案裡。")
    return p


def read_config(project):
    cfg = json.loads(local_file(project, "covers.json").read_text("utf-8-sig"))
    if not isinstance(cfg, dict):
        raise ValueError("covers.json 必須是 JSON 物件。")
    for key in ("brand", "long", "short"):
        parts = [cfg.get(key)] if key == "brand" else cfg.get(key)
        if not isinstance(parts, list) or len(parts) != (1 if key == "brand" else 3):
            raise ValueError(f"{key} 需要三行文字，依序放主題、問句、亮點。")
        for text in parts:
            if not isinstance(text, str) or not text.strip() or len(text) > 80 or re.search(r"[\x00-\x1f\u2028\u2029]", text):
                raise ValueError(f"{key} 請填寫簡短、非空的單行文字。")
    choices = [key for key in ("portrait", "visual") if cfg.get(key)]
    if len(choices) != 1 or not isinstance(cfg[choices[0]], str):
        raise ValueError("請指定本人的 portrait 或有權使用的示範主視覺 visual，二選一。")
    path = local_file(project, cfg[choices[0]])
    if path.stat().st_size > 30 * 1024**2:
        raise ValueError("請提供 30 MB 以內的主圖。")
    data = path.read_bytes()
    if data.startswith(b"\xff\xd8\xff"):
        mime = "jpeg"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "png"
    elif data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        mime = "webp"
    else:
        raise ValueError("主圖須為 JPG、PNG 或 WebP。")
    for kind in SIZES:
        pos = cfg.get(kind+"_focus", cfg.get("focus", [50, 35]))
        if not isinstance(pos, list) or len(pos) != 2 or any(type(v) not in (float, int) or not 0 <= v <= 100 for v in pos):
            raise ValueError("focus 需為兩個 0 到 100 的數字。")
        cfg[kind+"_focus"] = pos
    image = f"data:image/{mime};base64," + base64.b64encode(data).decode("ascii")
    return cfg, image, choices[0] == "visual"


def render(browser, cfg, image, visual):
    page = browser.new_page(device_scale_factor=1, offline=True)
    result = {}
    for kind, (width, height) in SIZES.items():
        page.set_viewport_size({"width": width, "height": height})
        page.set_content(PAGE)
        problem = page.evaluate(LAYOUT, dict(kind=kind, width=width, height=height, src=image,
                                brand=cfg["brand"], lines=cfg[kind], focus=cfg[kind+"_focus"], visual=visual))
        if problem:
            raise ValueError(f"{kind} 版：{problem}")
        for quality in (94, 89, 82, 73):
            photo = page.screenshot(type="jpeg", quality=quality)
            if len(photo) < 2 * 1024**2:
                break
        else:
            raise ValueError(f"{kind} 版超過 2 MiB，請選用細節較簡單的主圖。")
        result[kind+".jpg"] = photo
        h = math.ceil(168*height/width)
        page.set_viewport_size({"width": 168, "height": h})
        page.evaluate("""([x,y])=>document.querySelector('main').style.transform='scale('+x+','+y+')'""",
                      [168/width, h/height])
        result[kind+"-168.jpg"] = page.screenshot(type="jpeg", quality=94)
    return result


def main(project):
    project = project.resolve(strict=True)
    dest = project / "out"
    if not dest.resolve().is_relative_to(project):
        raise ValueError("輸出目錄不可指向專案外。")
    for name in NAMES:
        if (dest/name).exists() or (dest/name).is_symlink():
            raise FileExistsError(f"已存在 out/{name}，請保留舊檔並改在新版專案輸出。")
    cfg, image, visual = read_config(project)
    try:
        from playwright.sync_api import sync_playwright, Error
    except ImportError:
        raise ValueError("請先安裝 Python 套件 playwright。") from None
    with sync_playwright() as pw:
        for opts in ({}, {"channel": "msedge"}, {"channel": "chrome"}):
            try:
                browser = pw.chromium.launch(headless=True, **opts)
                break
            except Error:
                continue
        else:
            raise ValueError("無法啟動瀏覽器，請執行 python -m playwright install chromium。")
        try:
            result = render(browser, cfg, image, visual)
        finally:
            browser.close()
    dest.mkdir(exist_ok=True)
    for name in NAMES:
        with (dest/name).open("xb") as stream:
            stream.write(result[name])
        print(f"out/{name}   {len(result[name])} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    try:
        main(parser.parse_args().project)
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
