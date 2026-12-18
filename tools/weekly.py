"""Opt-in local publisher. Never executes project code or pushes the working tree."""
import argparse
import base64
import csv
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import subprocess as sp
import sys
import unicodedata

HEADER = """# 每週作品對照

挑一組影片先看 Shorts，再打開正片找同一個動作。寫下短片拿掉了什麼、保留了什麼，以及少哪一格就會看不懂。

每組都經過一次頻道和公開狀態核對。片長取自上架資料，剪輯段數及中位秒數從對應剪輯表計算，包含圖解和重播。中位秒數是把段長排好後的中間值，供比較節奏使用。每筆的練習是建議，沒有代表觀眾表現的意思。

<!-- verified-pairs -->
"""
VIDEO = r'[A-Za-z0-9_-]{11}'
ZONE = dt.timezone(dt.timedelta(hours=8))
TARGET = 'cases/weekly.md'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(p):
    require(p.is_file() and not p.is_symlink() and p.stat().st_size < 1024 * 1024, 'invalid record')
    return json.loads(p.read_text('utf-8-sig'))


def sources(root, channel):
    """Read IDs from known receipts only. No folder names, titles or descriptions leave the computer."""
    require(root.is_dir(), 'missing episodes')
    for ep in sorted(root.iterdir()):
        if not ep.is_dir() or ep.resolve().parent != root or ep.is_symlink():
            continue
        for path in ('release/public-pair.json', 'release/state.json', 'YouTube發布/公開驗證.json'):
            receipt = ep / path
            if not receipt.is_file() or not receipt.resolve().is_relative_to(ep):
                continue
            data = read(receipt)
            if path.startswith('release'):
                if data.get('channel') != channel:
                    continue
                profile = ep / 'profile.json'
                if profile.is_file():
                    if not profile.resolve().is_relative_to(ep) or read(profile).get('practice') is not False:
                        continue
                ids = tuple(data.get(kind, {}).get('id') for kind in ('long', 'short'))
            else:
                if not isinstance(data, list) or len(data) != 2:
                    continue
                if not all(i.get('status', {}).get('privacyStatus') == 'public'
                           and i['status'].get('uploadStatus') == 'processed' for i in data):
                    continue
                ids = tuple(i.get('id') for i in data)
            if all(isinstance(i, str) and re.fullmatch(VIDEO, i) for i in ids) and ids[0] != ids[1]:
                yield ep, ids
                break


def run(*args, payload=None, timeout=65):
    opts = dict(input=payload, stdout=sp.PIPE, stderr=sp.PIPE, timeout=timeout,
                creationflags=getattr(sp, 'CREATE_NO_WINDOW', 0))
    result = sp.run(args, **opts)
    require(result.returncode == 0, 'external check failed')
    return json.loads(result.stdout.decode('utf-8-sig'))


def fetch(binary, vid):
    return run(binary, '--ignore-config', '--no-plugin-dirs', '--no-playlist', '--no-warnings',
               '--skip-download', '--socket-timeout', '12', '--retries', '1', '--dump-single-json',
               '--', 'https://www.youtube.com/watch?v=' + vid)


def verified(m, vid, cid):
    return (m.get('id') == vid and m.get('channel_id') == cid and m.get('availability') == 'public'
            and m.get('live_status') not in ('is_live', 'is_upcoming', 'post_live')
            and isinstance(m.get('title'), str) and m['title'].strip() != ''
            and type(m.get('duration')) in (float, int) and 0 < m['duration'] < 86400
            and bool(re.fullmatch(r'\d{8}', str(m.get('upload_date', '')))))


def seconds(stamp):
    fields = stamp.replace(',', '.').split(':')
    return sum(float(n) * 60**i for i, n in enumerate(reversed(fields)))


def cut_stats(ep, kind, runtime):
    """Only publish counts and median durations when the timeline fits the public video."""
    table = ep / 'out' / (kind + '.csv')
    if not table.is_file():
        folder = ep / '原片解說版'
        choices = [f for f in folder.glob('*剪輯表.csv') if ('short' in f.name.lower()) == (kind == 'short')]
        if len(choices) != 1:
            return None
        table = choices[0]
    if not table.resolve().is_relative_to(ep) or table.stat().st_size > 2_000_000:
        return None
    with table.open(encoding='utf-8-sig', newline='') as f:
        rows = csv.reader(f)
        if next(rows, [])[:2] not in (['成片起秒', '成片迄秒'], ['成片起點', '成片終點']):
            return None
        cuts, end = [], 0
        for row in rows:
            a, b = seconds(row[0]), seconds(row[1])
            if not (abs(a - end) < 0.2 and 0 <= a < b <= runtime + 1.5):
                return None
            cuts.append(b - a)
            end = b
    if cuts and abs(runtime - end) < 1.5:
        return len(cuts), statistics.median(cuts)


def label(title):
    clean = ''.join(c for c in title if not unicodedata.category(c).startswith('C'))
    clean = re.sub(r'\s+', ' ', clean).strip()[:130]
    # Escape links, HTML, mentions and Markdown in untrusted public titles.
    return ''.join(c if c.isalnum() or c in ' ，。！？、｜：' else f'&#{ord(c)};' for c in clean)


def card(ep, pair, rows):
    first, second = rows
    require(first['duration'] > second['duration'] and second['duration'] <= 180, 'check format')
    timestamp = first.get('timestamp')
    date = (dt.datetime.fromtimestamp(timestamp, ZONE) if timestamp else
            dt.datetime.strptime(first['upload_date'], '%Y%m%d')).date()
    lines = [f'<!-- pair {pair[0]} {pair[1]} -->', f'## {date}　{label(first["title"])}', '']
    stats = []
    for kind, name, m, url in zip(('long', 'short'), ('正片', 'Shorts'), rows,
                                  ('https://youtu.be/', 'https://www.youtube.com/shorts/')):
        duration = round(m['duration'])
        details = f'{duration//60} 分 {duration%60:02d} 秒' if duration >= 60 else f'{duration} 秒'
        item = cut_stats(ep, kind, m['duration'])
        stats.append(item)
        if item:
            details += f'　·　剪輯表 {item[0]} 段，段長中位數 {item[1]:.1f} 秒'
        lines.append(f'- [{name}　{label(m["title"])}]({url}{m["id"]})　{details}')
    ratio = first['duration'] / second['duration']
    task = f'正片約為短片的 {ratio:.1f} 倍長。'
    if all(stats):
        task += ('短片裡典型的一段反而比較長。找出哪個動作值得多等一秒。'
                 if stats[1][1] > stats[0][1] else '找出短片哪一個切點省掉了解釋，又保留了操作結果。')
    else:
        task += '找出短片選了正片中的哪個問題，分別記下兩版第一次看見答案的時間。'
    return '\n'.join(lines + ['', '**跟剪練習**　' + task, ''])


def update(cfg, old, lookup=fetch):
    require(old.startswith(HEADER), 'unrecognized index')
    existing = set(re.findall(r'(?m)^<!-- pair (' + VIDEO + ') (' + VIDEO + ') -->$', old))
    used = {v for pair in existing for v in pair}
    fresh, skipped = [], 0
    for ep, pair in sources(Path(cfg['episodes']).resolve(), cfg['channel']):
        if pair in existing:
            continue
        if used.intersection(pair):
            skipped += 1
            continue
        try:
            rows = [lookup(cfg['yt_dlp'], v) for v in pair]
            if not all(verified(m, v, cfg['channel']) for m, v in zip(rows, pair)):
                skipped += 1
                continue
            fresh.append(card(ep, pair, rows))
            existing.add(pair)
            used.update(pair)
        except (OSError, ValueError, TypeError, IndexError, KeyError, csv.Error, sp.TimeoutExpired):
            skipped += 1
    if not fresh:
        return old, 0, skipped
    rows = sorted(fresh, key=lambda x: x.splitlines()[1], reverse=True)
    return HEADER + '\n' + '\n'.join(rows) + old[len(HEADER):], len(rows), skipped


def sync(cfg, mode, preview=None):
    owner, name, cid = (cfg[k] for k in ('owner', 'repo', 'channel'))
    require(re.fullmatch(r'[A-Za-z0-9-]+', owner) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', name)
            and re.fullmatch(r'UC[\w-]{22}', cid, re.ASCII), 'invalid target')
    for key in ('yt_dlp', 'gh', 'episodes'):
        require(Path(cfg[key]).is_absolute(), 'use absolute paths')
    if mode == 'preview':
        old = HEADER
    else:
        def github(*args, payload=None):
            return run(cfg['gh'], 'api', '--hostname', 'github.com', *args, payload=payload)
        auth = github('user')
        require(auth['login'] == owner and auth['id'] == cfg['owner_id'], 'wrong account')
        base = f'repos/{owner}/{name}'
        repo = github(base)
        require(repo['id'] == cfg['repo_id'] and repo['full_name'] == owner + '/' + name
                and repo['default_branch'] == 'main' and repo['visibility'] == 'public'
                and not repo['archived'] and repo['permissions']['push'], 'wrong repository')
        url = base + '/contents/' + TARGET
        def current():
            f = github(url + '?ref=main')
            require(f['type'] == 'file' and f['path'] == TARGET and f['encoding'] == 'base64', 'invalid index')
            return f['sha'], base64.b64decode(f['content']).decode()
        sha, old = current()
    doc, count, skipped = update(cfg, old)
    require(len(doc.encode()) < 950000, 'rotate index')
    if mode == 'preview':
        with Path(preview).open('x', encoding='utf-8', newline='\n') as f:
            f.write(doc)
    elif mode == 'apply' and count:
        author = {'name': owner, 'email': f'{auth["id"]}+{owner}@users.noreply.github.com'}
        body = {'message': f'新增 {count} 組已公開的正片與 Shorts 對照', 'branch': 'main', 'sha': sha,
                'content': base64.b64encode(doc.encode()).decode(), 'author': author, 'committer': author}
        result = github('--method', 'PUT', url, '--input', '-', payload=json.dumps(body).encode())
        require(result['content']['path'] == TARGET and current()[1] == doc, 'verify on GitHub')
    return {'mode': mode, 'new_pairs': count, 'pending': skipped,
            'changed': mode == 'apply' and count > 0, 'index_sha256': hashlib.sha256(doc.encode()).hexdigest()}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('config', type=Path)
    cli.add_argument('mode', choices=['check', 'apply', 'preview'])
    cli.add_argument('--output', type=Path)
    cli.add_argument('--log', type=Path)
    opts = cli.parse_args()
    require((opts.mode == 'preview') == bool(opts.output), 'preview requires --output')
    try:
        result = sync(read(opts.config), opts.mode, opts.output)
        rc = 2 if result['pending'] else 0
    except Exception as error:
        result = {'mode': opts.mode, 'failure': type(error).__name__}
        rc = 1
    line = dt.datetime.now(ZONE).isoformat(timespec='seconds') + ' ' + json.dumps(result)
    if opts.log:
        with opts.log.open('a', encoding='utf-8') as log:
            log.write(line + '\n')
    if sys.stdout:
        print(line)
    return rc


if __name__ == '__main__':
    sys.exit(main())
