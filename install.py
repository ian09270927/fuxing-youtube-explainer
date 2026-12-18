"""Install only the bundled, unconfigured skill into a user's local skill directory."""
import argparse,shutil
from pathlib import Path

NAME='fuxing-youtube-explainer'
FILES=['SKILL.md','agents/openai.yaml']
FILES.extend('references/'+x+'.md' for x in ('setup','story','editing','voice','covers','publishing','iteration'))
FILES.extend('scripts/'+x+'.py' for x in ('start','source','practice','voice','render','covers','qa','publish'))

def install(base):
    src=Path(__file__).resolve().parent/NAME
    dest=base.expanduser().resolve()/NAME
    files={x for x in FILES if (src/x).is_file() and (src/x).resolve().is_relative_to(src)}
    if files!=set(FILES):raise ValueError('缺少技能檔案，請完整解壓縮。')
    if dest.exists() or dest.is_symlink():raise ValueError('已存在同名技能，保留舊版。請先備份再決定是否更新。')
    dest.mkdir(parents=True,exist_ok=False)
    for x in FILES:
        (dest/x).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src/x,dest/x)
    print('已安裝',dest)
    print('請開新對話使用。沒有安裝第三方軟體、上傳影片或設定帳號。')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('app',choices=['codex','claude','folder'])
    p.add_argument('--dir',type=Path,help='僅 folder 模式指定父資料夾')
    args=p.parse_args()
    if (args.app=='folder')!=(args.dir is not None):p.error('folder 模式需要 --dir')
    base=args.dir or Path.home()/('.agents' if args.app=='codex' else '.claude')/'skills'
    try:install(base)
    except (ValueError,OSError) as e:p.error(str(e))
