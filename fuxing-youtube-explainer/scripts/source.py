"""Resolve one main source. Inspect local video or retrieve permitted public media on explicit request."""
from pathlib import Path
import argparse,json,math,shutil,subprocess as sp
from start import canonical,video_id
from qa import file,require,probe

def fetch(root,media):
    index=json.loads(file(root,'sources/index.json').read_text('utf-8-sig'))
    main=[x for x in index if x.get('role')=='main']
    require(len(main)==1,'請指定單一主片')
    link=canonical(main[0]['url'])
    exe=shutil.which('yt-dlp')
    require(exe,'需要 yt-dlp。也能用播放器核對或直接放入有權使用的本機片')
    base=[exe,'--ignore-config','--no-playlist','--no-progress','--no-warnings','--retries','1','--socket-timeout','20']
    info=sp.run(base+['--skip-download','--dump-single-json','--',link],capture_output=True)
    require(info.returncode==0,'取不到公開資訊。改用正常播放器或向創作者取得原檔，勿繞過限制')
    data=json.loads(info.stdout.decode('utf8'))
    require(data.get('id')==video_id(link) and not data.get('is_live'),'來源不同或正在直播，請先核對')
    summary={k:data.get(k) for k in ('id','title','channel','duration','license')}
    summary.update(url=link,subtitle_languages=sorted(data.get('subtitles',{})),auto_languages=sorted(data.get('automatic_captions',{})))
    f=root/'notes'/'source-info.json'
    require(not f.is_symlink(),'來源摘要不可為連結')
    f.write_text(json.dumps(summary,ensure_ascii=False,indent=2),'utf8')
    print(summary['title'],summary['channel'],summary['duration'],link,flush=True)
    if not media:return
    require(main[0].get('rights','').strip(),'請先在 index.json 寫明允許取得和剪輯的依據')
    require(not any((root/'sources').glob('main.*')),'已有主片或中途檔，先核對舊檔')
    fmt='bv[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080][ext=mp4]'
    cmd=base+['--no-overwrites','--merge-output-format','mp4','-f',fmt,'-o','main.%(ext)s','--',link]
    result=sp.run(cmd,cwd=root/'sources',capture_output=True)
    require(result.returncode==0,'取得失敗。保留部分檔案，改向作者索取原檔或使用本人素材')
    print(file(root,'sources/main.mp4'))

def sheet(root,path,start,span):
    video=file(root,path)
    require(video.suffix.lower() in {'.mp4','.mov','.webm','.mkv','.m4v'},'請指定一般影片')
    meta=probe(video)
    duration=float(meta['format']['duration'])
    require(math.isfinite(duration) and 0<=start<duration and span>0 and math.isfinite(span),'起點或範圍無效')
    span=min(duration-start,span)
    stamp=f'{video.stem}-{round(start*1000)}-{round(span*1000)}'
    out=root/'notes'/f'{stamp}.jpg'
    table=out.with_suffix('.csv')
    require(not out.exists() and not table.exists() and not table.is_symlink(),'抽幀表已存在，請直接檢查或選另一段')
    vf=f'fps=12/{span:.7f},scale=320:180:force_original_aspect_ratio=decrease,pad=320:180:(ow-iw)/2:(oh-ih)/2,tile=4x3'
    sp.run(['ffmpeg','-nostdin','-v','error','-n','-ss',str(start),'-t',str(span),'-i',str(video),'-vf',vf,'-frames:v','1','-q:v','3',str(out)],check=True)
    require(out.is_file(),'未能取樣，請用播放器確認')
    table.write_text('格次,約略來源秒數'+'\n'+''.join(f'{i+1},{start+(i+.5)*span/12:.3f}\n' for i in range(12)),'utf-8-sig')
    print('請依左至右、上至下核對動作。切點仍需回放確認。',out)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('project',type=Path)
    ap.add_argument('action',choices=('info','fetch','sheet'))
    ap.add_argument('--file',default='sources/main.mp4')
    ap.add_argument('--start',type=float,default=0)
    ap.add_argument('--span',type=float,default=60)
    ap.add_argument('--permitted',action='store_true')
    a=ap.parse_args()
    root=a.project.resolve()
    try:
        require(all((root/d).resolve().parent==root and (root/d).is_dir() for d in ['notes','sources']),'請使用本集的 notes 和 sources')
        if a.action=='sheet':sheet(root,a.file,a.start,a.span)
        else:
            require(a.action=='info' or a.permitted,'先核對使用依據及平台允許的取得方式')
            fetch(root,a.action=='fetch')
    except (OSError,ValueError,KeyError,sp.CalledProcessError) as e:
        ap.exit(1,'未完成 '+str(e)[:175]+'\n')
