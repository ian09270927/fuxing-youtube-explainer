"""Offline full-stream decode, caption timing, contact sheets and release fingerprints."""
import argparse,hashlib,json,math,re,subprocess as sp
from pathlib import Path

def require(x,msg):
    if not x:raise ValueError(msg)
def file(root,name):
    path=(root/name).resolve()
    require(root in path.parents and path.is_file() and path.stat().st_size>0,"缺檔或路徑超出本集 "+name)
    return path
def fingerprint(root,k):
    h=hashlib.sha256()
    for ext in ('mp4','srt','jpg'):
        p=file(root,'out/'+k+'.'+ext)
        h.update(ext.encode()+str(p.stat().st_size).encode())
        with p.open('rb') as stream:
            for part in iter(lambda:stream.read(1024*1024),b''):h.update(part)
    return h.hexdigest()
def probe(f):
    return json.loads(sp.check_output(['ffprobe','-v','error','-of','json','-show_streams','-show_format',str(f)]))
def stamp(v):
    h,m,s=v.replace(',','.').split(':')
    return int(h)*3600+int(m)*60+float(s)
def run(root,k,practice=False):
    target=file(root,'out/'+k+'.mp4')
    v=probe(target)['streams']
    vis=next(x for x in v if x['codec_type']=='video')
    aud=next(x for x in v if x['codec_type']=='audio')
    dims=(vis['width'],vis['height'])
    long=k=='long'
    require(dims==((1920,1080) if long else (1080,1920)),k+' 檔案尺寸與方向錯誤')
    sec=float(vis['duration'])
    diff=abs(float(aud['duration'])-sec)
    require(math.isfinite(sec) and sec>0 and diff<0.16,'影音軌長度不符')
    require(vis['codec_name']=='h264' and aud['codec_name']=='aac','請輸出 H.264 與 AAC')
    srt=file(root,'out/'+k+'.srt').read_text('utf-8-sig').strip()
    last=0
    cues=re.split(r'\n\s*\n',srt)
    for n,c in enumerate(cues,1):
        m=re.fullmatch(r'\d+\s+(\d+:\d\d:\d\d,\d{3})\s*-->\s*(\d+:\d\d:\d\d,\d{3})\s+(.+)',c,re.S)
        require(m is not None and m[3].strip(),f'請檢查字幕 {n}')
        a,b=map(stamp,m.groups()[:2])
        require(last<=a<b<=sec+0.06,f'字幕時間錯誤 {n}')
        last=b
    cover=file(root,'out/'+k+'.jpg')
    thumb=probe(cover)['streams'][0]
    require(thumb['codec_name']=='mjpeg' and abs(thumb['width']/thumb['height']-dims[0]/dims[1])<.03,'縮圖需為方向正確的 JPG')
    require(cover.stat().st_size<2*1024*1024,'請把 JPEG 壓到 2 MiB 以下再用這份發布工具')
    dest=root/'notes'/(k+'-frames.jpg')
    size='384:216' if long else '216:384'
    rows=(4 if long else 2) if practice else 3
    vf=f'fps={4*rows}/{sec:.6f},scale={size},tile=4x{rows}'
    cmd=['ffmpeg','-hide_banner','-nostdin','-loglevel','info','-xerror','-y','-threads','4','-i',str(target),
         '-map','0:v:0','-vf',vf,'-frames:v','1','-q:v','3',str(dest),'-map','0:v:0','-map','0:a:0','-af','volumedetect','-f','null','-']
    proc=sp.run(cmd,capture_output=True,encoding='utf8',errors='replace')
    require(proc.returncode==0 and dest.exists(),'完整解碼或抽幀失敗 '+proc.stderr[-180:])
    peak=re.findall(r'max_volume:\s*(-?\d+(?:\.\d+)?) dB',proc.stderr)
    require(peak and float(peak[-1])>-75,'音軌可能是空白，請試聽')
    return {'seconds':round(sec,3),'size':dims,'track_delta_s':round(diff,4),'captions':len(cues),
            'peak_db':float(peak[-1]),'warning':'' if ((480<=sec<=900) if long else (45<=sec<=60)) else '長度偏離本課預設，請核對製作目的',
            'fingerprint':fingerprint(root,k)}
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('project',type=Path)
    root=cli.parse_args().project.resolve()
    try:
        require((root/'notes').resolve().parent==root,'檢查目錄必須在本集內')
        (root/'notes').mkdir(exist_ok=True)
        practice=json.loads(file(root,'profile.json').read_text('utf-8-sig')).get('practice',False)
        report={}
        for k in ('long','short'):
            report[k]=run(root,k,practice)
            if practice:report[k]['warning']='離線短樣片，沒有真人旁白'
            print(k,report[k]['seconds'],'秒',report[k]['captions'],'段字幕',report[k]['warning'],flush=True)
        (root/'notes'/'checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
        print('練習已解碼。請檢視 notes 的亮燈抽幀，核對每輪第 3 秒的提示音。' if practice else '兩版已解碼。請檢視 notes 下的抽幀圖，另抽聽兩版旁白。')
    except (StopIteration,KeyError,ValueError,sp.CalledProcessError,OSError) as e:
        cli.exit(1,'驗收停止 '+str(e)+'\n')
