"""Check the allowlist, student entry points and local links. No credentials or network needed."""
from html.parser import HTMLParser
from pathlib import Path
import re
import runpy
import subprocess
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
bundle = runpy.run_path(str(ROOT / 'install.py'))
SKILL = bundle['NAME']
FILES = set('''.gitignore .gitattributes .github/workflows/classroom.yml 00-學生先看.html
AGENTS.md README.md CHANGELOG.md USAGE.md docs/classroom.md docs/weekly.md docs/references.md
cases/ep03.md cases/weekly.md tools/weekly.py tools/check.py install.py
tests/test_skill.py tests/test_weekly.py'''.split())
FILES.update(f'{SKILL}/{file}' for file in bundle['FILES'])
FILES.update(f'練習範例/{name}.{ext}' for name in ('long', 'short') for ext in ('mp4', 'jpg', 'srt'))


def check(ok, label):
    if not ok:
        raise ValueError(label)


def link(file, address):
    if address.startswith(('https://', '#', 'data:')):
        return
    item = (file.parent / unquote(address.split('#')[0])).resolve()
    check(item.relative_to(ROOT).as_posix() in FILES, f'{file.name} missing {address}')


class HTML(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path

    def handle_starttag(self, tag, attrs):
        for k, val in attrs:
            if k in ('href', 'poster', 'src') and val:
                link(self.path, val)


def main():
    if (ROOT / '.git').exists():
        tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
        check(set(tracked[:-1]) == FILES, 'Compare approved files with git ls-files before publishing')
    for rel in sorted(FILES):
        file = ROOT / rel
        check(file.resolve().is_relative_to(ROOT) and not file.is_symlink(), rel)
        data = file.read_bytes()
        check(0 < len(data) <= 2_000_000, rel)
        if file.suffix in ('.jpg', '.mp4'):
            continue
        text = data.decode('utf-8-sig')
        check(not re.search(r'(?i)([A-Z]:[\\/]Users[\\/]|/home/[A-Za-z0-9_.-]+/|-----BEGIN [A-Z ]*PRIVATE KEY-----|'
                            r'ya29\.[\w.-]{18,}|gh[pousr]_[A-Za-z0-9]{24,}|github_pat_[\w]{28,}|'
                            r'AIza[\w-]{32,}|GOCSPX-[\w-]{16,}|sk_[0-9a-f]{32,})', text), 'Review ' + rel)
        if file.suffix == '.py':
            compile(text, rel, 'exec')
        if file.suffix in ('.html', '.md'):
            HTML(file).feed(text)
            for target in re.findall(r'\]\(([^)]+)\)', text):
                link(file, target)
    check((ROOT / SKILL / 'SKILL.md').read_text('utf8').startswith('---\nname: ' + SKILL + '\n'), 'name')
    memo = (ROOT / 'cases/weekly.md').read_text('utf8')
    header = runpy.run_path(str(ROOT / 'tools/weekly.py'))['HEADER']
    check(memo.startswith(header), 'weekly index header')
    ids = re.findall(r'(?m)^<!-- pair ([\w-]{11}) ([\w-]{11}) -->$', memo)
    check(len(set(i for pair in ids for i in pair)) == 2 * len(ids), 'duplicate video')
    print(f'{len(FILES)} files, {len(bundle["FILES"])} skill files, {len(ids)} public pairs. OK.')


if __name__ == '__main__':
    main()
