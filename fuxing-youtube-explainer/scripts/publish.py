"""Per-episode YouTube publishing. Default plan is offline. No real accounts in this package."""
import argparse,contextlib,hashlib,json,logging,os,re,sys,tempfile
from pathlib import Path
from qa import file,fingerprint,require

KINDS=('long','short')
SCOPE='https://www.googleapis.com/auth/youtube.force-ssl'

def read(p):
    return json.loads(p.read_text('utf-8-sig'))
def write(p,obj):
    fd,name=tempfile.mkstemp(dir=p.parent,prefix='.update-')
    with os.fdopen(fd,'w',encoding='utf8') as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(name,p)
def profile(root):
    p=read(file(root,'profile.json'))
    require(p.get('practice') is False,'練習資料夾不能上傳。請另建自己的正式單集')
    cid=p.get('channel_id','')
    require(re.fullmatch(r'UC[A-Za-z0-9_-]{22}',cid) and p.get('channel_name','').strip(),'請先填入自己的完整頻道 ID 與公開名稱')
    return p
def channel_check(api,p):
    rows=api.channels().list(mine=True,part='snippet,contentDetails').execute()['items']
    require(len(rows)==1,'請只選取一個要發布的 YouTube 頻道')
    row=rows[0]
    print('已選頻道',row['snippet']['title'],row['id'])
    require(row['id']==p['channel_id'] and row['snippet']['title']==p['channel_name'],'頻道 ID 或名稱不一致，請切到本人指定的頻道再連線')
    return row['contentDetails']['relatedPlaylists']['uploads']
def service(root,p,client=None):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    folder=Path.home()/'.config'/'youtube-explainer'/p['channel_id']
    require(not folder.resolve().is_relative_to(root),'請把認證資料保存在單集資料夾以外')
    token=folder/'oauth.json'
    if client:
        client=client.expanduser().resolve()
        require(client.is_file() and not client.is_relative_to(root) and not client.is_relative_to(Path(__file__).resolve().parents[1]),'請將個人 OAuth 桌面用戶端放在專案與技能外')
        cfg=read(client).get('installed',{})
        require(cfg.get('auth_uri')=='https://accounts.google.com/o/oauth2/auth' and cfg.get('token_uri')=='https://oauth2.googleapis.com/token','請使用 Google Cloud 下載的桌面應用程式 OAuth 檔')
        flow=InstalledAppFlow.from_client_config({'installed':cfg},[SCOPE])
        creds=flow.run_local_server(host='127.0.0.1',port=0,authorization_prompt_message='請在本機瀏覽器選擇自己的頻道',success_message='Authorization received. Return to the app.',prompt='select_account consent',timeout_seconds=240)
    else:
        require(token.is_file(),'此頻道尚未連線，請執行 connect 或改用 Studio')
        data=read(token)
        require(data.get('token_uri')=='https://oauth2.googleapis.com/token','請重新連線')
        creds=Credentials.from_authorized_user_info(data,[SCOPE])
        if not creds.valid:creds.refresh(Request())
    api=build('youtube','v3',credentials=creds,cache_discovery=False)
    pl=channel_check(api,p)
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    write(token,json.loads(creds.to_json()))
    return api,pl

def prepare(root,p):
    qa=read(file(root,'notes/checks.json'))
    rows={}
    for k in KINDS:
        record=read(file(root,'release/'+k+'.json'))
        title=record['title'];desc=record['description'];tags=record['tags']
        require(isinstance(title,str) and title==title.strip() and 1<=len(title)<=100 and desc.strip() and len(desc.encode())<=4990 and not set('<>')&set(title+desc),'標題或說明欄不完整、超長或含有角括號')
        require(k=='short' or '{{LONG_URL}}' not in desc,'正片文案不放正片網址替換符')
        require(isinstance(tags,list) and 1<=len(tags)<=20 and all(isinstance(t,str) and t.strip() and ',' not in t for t in tags) and sum(len(t)+3 for t in tags)<=500,'請提供 1 到 20 個精簡標籤')
        require(type(record['made_for_kids']) is bool and type(record['contains_synthetic_media']) is bool,'請判定兒童專屬及 AI 揭露欄位')
        require(re.fullmatch(r'[0-9]+',record['category_id']) and re.fullmatch(r'[a-zA-Z0-9-]+',record['language']),'分類或語言有誤')
        require(fingerprint(root,k)==qa[k]['fingerprint'],'檔案和驗收時不同，請重跑 qa.py')
        require(k!='short' or qa[k]['seconds']<=180,'短片超過 180 秒，請重新剪輯或改走一般影片流程')
        stamp=json.dumps([p['channel_id'],record,qa[k]['fingerprint']],ensure_ascii=False,sort_keys=True)
        rows[k]=(record,hashlib.sha256(stamp.encode()).hexdigest())
        print(k,title,qa[k]['seconds'],'秒')
    require(rows['long'][0]['title']!=rows['short'][0]['title'],'請分別設定長短片標題')
    return rows

def snippet(data,main):
    text=data['description'].replace('{{LONG_URL}}','https://youtu.be/'+main)
    require(len(text.encode())<=5000,'說明過長')
    return {'title':data['title'],'description':text,'tags':data['tags'],'categoryId':data['category_id'],
            'defaultLanguage':data['language'],'defaultAudioLanguage':data['language']}
def get_item(api,cid,vid):
    require(re.fullmatch(r'[a-zA-Z0-9_-]{11}',vid),'上傳紀錄中的影片 ID 異常')
    result=api.videos().list(part='snippet,status,contentDetails',id=vid).execute()['items']
    require(len(result)==1 and result[0]['snippet']['channelId']==cid,'影片不存在或不屬於目標頻道。停止寫入')
    return result[0]
def captions(api,vid,lang):
    return [x['snippet']['status'] for x in api.captions().list(videoId=vid,part='snippet').execute()['items']
            if x['snippet'].get('trackKind')=='standard' and x['snippet']['language']==lang and not x['snippet'].get('isDraft')]
def stage(api,playlist,root,rows,state,save,visibility):
    from googleapiclient.http import MediaFileUpload
    cid=state['channel']
    for k in KINDS:
        data,stamp=rows[k]
        row=state.get(k,{})
        require(not row or row.get('stamp')==stamp,'已有上傳紀錄，素材或文案變動請到 Studio 核對，勿重新上傳')
        require(not row.get('pending'),'上次上傳結果不明，請到 Studio 確認，禁止直接重送')
    recent=api.playlistItems().list(playlistId=playlist,part='snippet',maxResults=50).execute()['items']
    for k in KINDS:
        if not state.get(k,{}).get('id'):
            require(not any(x['snippet']['title']==rows[k][0]['title'] for x in recent),'頻道已有同名影片，請核對舊片或手動續作')
    for k in KINDS:
        data,stamp=rows[k]
        sn=snippet(data,state.get('long',{}).get('id',''))
        row=state.setdefault(k,{'stamp':stamp})
        if not row.get('id'):
            body={'snippet':sn,'status':{'privacyStatus':visibility,'selfDeclaredMadeForKids':data['made_for_kids'],
                  'containsSyntheticMedia':data['contains_synthetic_media']}}
            medium=MediaFileUpload(str(file(root,'out/'+k+'.mp4')),mimetype='video/mp4',resumable=True,chunksize=8*1024**2)
            row['pending']=True
            save()
            req=api.videos().insert(part='snippet,status',body=body,media_body=medium)
            res=None
            while res is None:
                progress,res=req.next_chunk(num_retries=0)
                if progress:print(k,round(progress.progress()*100),'%',flush=True)
            row.update(id=res['id'],pending=False)
            save()
        vid=row['id']
        v=get_item(api,cid,vid)
        require(v['snippet']['title']==sn['title'] and v['status']['privacyStatus'] in ('private','unlisted'),'已上傳標題或狀態不同，請改由 Studio 核對')
        print(k,'https://studio.youtube.com/video/'+vid+'/edit',v['status']['privacyStatus'])
        if k=='long' and not row.get('thumbnail'):
            api.thumbnails().set(videoId=vid,media_body=MediaFileUpload(str(file(root,'out/long.jpg')),mimetype='image/jpeg')).execute()
            row['thumbnail']=True
            save()
        if not row.get('cc'):
            if not captions(api,vid,data['language']):
                payload={'snippet':{'videoId':vid,'language':data['language'],'name':data['language'],'isDraft':False}}
                api.captions().insert(part='snippet',body=payload,media_body=MediaFileUpload(str(file(root,'out/'+k+'.srt')),mimetype='application/x-subrip')).execute()
            row['cc']=True
            save()
    print('請在 Studio 上傳 out/short.jpg，核對畫面、著作權檢查與實際瀏覽權限，設定相關影片。')

def inspect(api,rows,state,publish=False,confirmed=None):
    cid=state['channel']
    ids=[state.get(k,{}).get('id','') for k in KINDS]
    if publish:
        require(all(ids) and ids[0]!=ids[1] and confirmed==ids,'須按本集順序確認正片、Shorts 的兩個影片 ID')
    checked={}
    for k,vid in zip(KINDS,ids):
        if not vid:
            print(k,'尚無可驗證的影片 ID')
            continue
        data,stamp=rows[k]
        require(stamp==state[k]['stamp'],'本地內容已更換，請到 Studio 比對')
        it=get_item(api,cid,vid)
        s=it['status'];d=it['contentDetails'];sn=it['snippet']
        cc=captions(api,vid,data['language'])
        want=snippet(data,ids[0])
        ok=all(sn.get(field)==want[field] for field in want if field!='tags') and set(sn.get('tags',[]))==set(want['tags'])
        print(k,vid,s['privacyStatus'],s['uploadStatus'],d.get('definition'),cc,'文案一致',ok,'地區限制',d.get('regionRestriction'))
        if publish:
            require(ok and 'serving' in cc and s['uploadStatus']=='processed' and not d.get('regionRestriction') and state['long'].get('thumbnail'),'請等候處理或核對影片、文案、限制、縮圖及字幕')
            require(s.get('selfDeclaredMadeForKids')==data['made_for_kids'],'兒童設定不同，請在 Studio 核對')
            require('containsSyntheticMedia' not in s or s['containsSyntheticMedia']==data['contains_synthetic_media'],'線上與本機的 AI 揭露不同，先核對兩支再發布')
            if s['privacyStatus']=='public':continue
            require(s['privacyStatus'] in ('private','unlisted') and not s.get('publishAt'),'影片已排程或狀態不同')
            required=['license','embeddable','publicStatsViewable','selfDeclaredMadeForKids']
            require(all(field in s for field in required),'平台沒有完整回傳影片設定，請至 Studio 核對兩支')
            new={field:s[field] for field in required}
            new.update(privacyStatus='public',containsSyntheticMedia=data['contains_synthetic_media'])
            checked[k]={'id':vid,'status':new}
    # Preflight all status changes before the first write. Two updates are not atomic.
    for k,body in checked.items():
        result=api.videos().update(part='status',body=body).execute()
        require(result['status']['privacyStatus']=='public','平台未確認公開，停止後續發布。請用原 ID 執行 verify')
        print(k,'發布回應',result['status']['privacyStatus'],'請再次執行 verify 查證')

@contextlib.contextmanager
def lock(root):
    path=root/'release'/'.publishing'
    with path.open('x') as f:f.write('Check Studio before recovering an interrupted session.')
    try:yield
    finally:path.unlink(missing_ok=True)

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('project',type=Path)
    cli.add_argument('action',choices=['plan','connect','stage','verify','publish'],nargs='?',default='plan')
    cli.add_argument('--client',type=Path)
    cli.add_argument('--confirm-channel')
    cli.add_argument('--visibility',choices=['private','unlisted'],default='private')
    cli.add_argument('--confirm-videos',nargs=2,metavar=('LONG_ID','SHORT_ID'))
    args=cli.parse_args()
    root=args.project.resolve()
    p=profile(root)
    action=args.action
    if action=='connect':
        require(args.client,'請指定自己的 OAuth 桌面用戶端檔案')
        service(root,p,args.client)
        print('已核對並儲存在本機使用者專屬資料夾')
        return
    rows=prepare(root,p)
    print('目標',p['channel_name'],p['channel_id'])
    if action=='plan':
        print('本機預檢完成，尚未驗證登入或上傳')
        return
    path=root/'release'/'state.json'
    require(path.parent.resolve().parent==root and not path.is_symlink(),'發布紀錄必須留在本集')
    if action in ('stage','publish'):
        require(args.confirm_channel==p['channel_id'],'需明確提供要操作的頻道 ID')
    with lock(root):
        state=read(path) if path.exists() else {'channel':p['channel_id']}
        require(state['channel']==p['channel_id'],'此集已綁定另一個頻道')
        api,pl=service(root,p)
        if action=='stage':
            stage(api,pl,root,rows,state,lambda:write(path,state),args.visibility)
        else:
            inspect(api,rows,state,action=='publish',args.confirm_videos)

if __name__=='__main__':
    logging.disable(logging.CRITICAL)
    try:main()
    except FileExistsError:sys.exit('已有發布作業標記。請核對執行中的作業及 Studio，勿重複上傳')
    except ModuleNotFoundError:sys.exit('缺少 Google 套件，請看發布指南或使用 Studio')
    except (KeyError,TypeError,json.JSONDecodeError):sys.exit('欄位不完整，請核對本集 JSON 與 Studio。')
    except ValueError as e:sys.exit(str(e)[:180])
    except Exception as e:
        print('已停止。請在 Studio 核對既有影片，保留上傳紀錄。',type(e).__name__,getattr(e,'status_code',''))
        sys.exit(1)
