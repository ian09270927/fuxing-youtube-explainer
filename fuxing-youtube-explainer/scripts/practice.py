"""Self-contained, local-only editing exercise with real motion and two timed tones."""
import argparse
import json
import math
from pathlib import Path
import struct
import subprocess as sp
import sys
import wave
from start import create,save

HERE=Path(__file__).resolve().parent
def call(*args):
    sp.run(list(map(str,args)),check=True)

def make(root):
    root=create(root,practice=True)
    main=root/'sources'/'signal.mp4'
    # Local generated signal: one lamp and two passes of the moving playhead.
    graph=("color=c=0x102434:s=1280x720:r=30:d=8,drawgrid=w=80:h=80:t=1:c=0x355069@0.42,"
           "drawbox=x=138:y=180:w=1004:h=346:t=4:c=0x638299,"
           "drawbox=x=180:y=349:w=920:h=6:t=fill:c=0x517084,"
           "drawbox=x=410:y=249:w=6:h=215:t=fill:c=0x59ded3,"
           "drawbox=x=870:y=249:w=6:h=215:t=fill:c=0x59ded3,"
           "drawbox=x=383:y=323:w=60:h=60:t=fill:c=0x264664,"
           "drawbox=x=843:y=323:w=60:h=60:t=fill:c=0x264664,"
           "drawbox=x=383:y=323:w=60:h=60:t=fill:c=0xff5247:enable='between(mod(t,4),1,1.56)',"
           "drawbox=x=843:y=323:w=60:h=60:t=fill:c=0xff5247:enable='between(mod(t,4),3,3.56)'[scene];"
           "color=c=0xF5C518:s=12x230:r=30:d=8[bar];"
           "[scene][bar]overlay=x='177+230*mod(t,4)':y=238:shortest=1,format=yuv420p")
    call('ffmpeg','-v','error','-nostdin','-n','-f','lavfi','-i',graph,'-an','-c:v','libx264','-preset','veryfast','-threads','2',main)
    call('ffmpeg','-loglevel','error','-nostdin','-n','-ss','1.17','-i',main,'-frames:v','1',root/'assets'/'signal.png')
    save(root/'sources'/'index.json',[{'title':'離線燈號實驗','file':'sources/signal.mp4','owner':'課堂練習','rights':'本機程式生成','url':'','role':'main','evidence':['每輪第 1、3 秒亮燈；只有第 3 秒響鈴']}])
    save(root/'covers.json',{'brand':'課堂練習','visual':'assets/signal.png',
         'long':['兩次亮燈','幾聲提示音？','影音對時實驗'],'short':['燈亮兩次','響了幾聲？','4 秒挑戰']})
    for kind,seconds in [('long',8),('short',4)]:
        plan=root/(kind+'.json')
        data=json.loads(plan.read_text(encoding='utf8'))
        data.update(title='亮燈就有聲音嗎？',shots=[{'file':'sources/signal.mp4','in':4*i,'duration':4,
                     'credit':'課堂練習・自製燈號','label':lab} for i,lab in enumerate(['看燈號，聽聲音','回放核對'][:seconds//4])])
        save(plan,data)
        text=["注意黃色指針","兩次亮燈，響了幾聲？","第一盞燈沒有聲音","只有第二盞燈響了"][:seconds//2]
        (root/'scripts'/f'{kind}.txt').write_text("\n".join(text),encoding="utf8")
        lines=[f"{i+1}\n00:00:0{2*i},000 --> 00:00:0{2*i+1},930\n{s}" for i,s in enumerate(text)]
        (root/'audio'/f'{kind}.srt').write_text("\n\n".join(lines)+"\n",encoding='utf8')
        with wave.open(str(root/'audio'/f'{kind}.wav'),'wb') as w:
            w.setparams((1,2,48000,0,'NONE',''))
            tone=b''.join(struct.pack('<h',round(12200*math.sin(2*math.pi*760*i/48000)*math.exp(-i/4800))) for i in range(24000))
            w.writeframes((bytes(3*96000)+tone+bytes(48000))*(seconds//4))
    print('測試素材建立完成。練習只有提示音與字幕，沒有真人配音，也不會上傳。',flush=True)
    for k in ('long','short'):
        call(sys.executable,HERE/'render.py',root,k)
    call(sys.executable,HERE/'covers.py',root)
    print(root/'out')

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('project',type=Path)
    try:
        make(cli.parse_args().project)
    except (OSError,ValueError,sp.CalledProcessError) as exc:
        cli.error(str(exc))
