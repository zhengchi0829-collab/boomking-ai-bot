from PIL import Image,ImageOps
import subprocess,io,re

def read(im):
    im=im.convert('RGB')
    w,h=im.size
    s=min(w/1620,h/911)
    im=im.transform((1920,911),Image.Transform.AFFINE,(s,0,w/2-960*s,0,s,h/2-455.5*s),Image.Resampling.BICUBIC)
    boxes=[(420,750,519,802),(723,775,894,803),(898,775,995,803),(723,806,894,835),(898,806,995,835),(577,693,605,721),(704,693,731,721),(851,693,878,721)]
    for y in (297,441,585):
        for x in range(422,1500,119):
            boxes.extend([(x-35,y-14,x+35,y+15),(x-56,y+24,x+56,y+55)])
    sheet=Image.new('L',(800,100*len(boxes)),255)
    for i,b in enumerate(boxes):
        a=im.crop(b).getchannel('R').resize(((b[2]-b[0])*3,(b[3]-b[1])*3),Image.Resampling.LANCZOS)
        a=ImageOps.invert(ImageOps.autocontrast(a))
        a.thumbnail((700,77))
        sheet.paste(a,(40,i*100+10))
    buf=io.BytesIO()
    sheet.save(buf,'PNG')
    out=subprocess.check_output(['tesseract','stdin','stdout','--psm','6','-c','tessedit_char_whitelist=0123456789.,%','tsv'],input=buf.getvalue(),timeout=17,stderr=subprocess.DEVNULL)
    vals=['']*len(boxes)
    for line in out.decode().splitlines()[1:]:
        p=line.split('\t')
        if p[0]=='5':vals[int(p[7])//100]+=p[-1]
    return vals

import os,hmac,hashlib,time,json,urllib.request,datetime
Image.MAX_IMAGE_PIXELS=10000000
def key(uid,slot=None):
    slot=int(time.time()//86400) if slot is None else slot
    raw=f'desktop-{uid}-{slot}'.encode()
    return hmac.new(os.environ['TG_WEBHOOK_SECRET'].encode(),raw,hashlib.sha256).hexdigest()

def allowed_user(auth,allowed):
    for uid in allowed:
        for slot in (int(time.time()//86400),int(time.time()//86400)-1):
            if hmac.compare_digest(auth.encode(),('Bearer '+key(uid,slot)).encode()):
                return uid

def parse(im):
    if im.width<950 or im.height<530: raise ValueError()
    a=read(im)
    def num(x):
        return x if re.fullmatch('[0-9]{1,6}',x) else '?'
    def rate(x):
        return x if re.fullmatch(r'[0-9]{1,6}\.\d\d%',x) else '?'
    def money(x):
        if re.fullmatch(r'(?:\d+|\d{1,3}(?:[,.]\d{3})+)\.\d\d',x):
            return x[:-3].replace('.',',')+x[-3:]
        return '?'
    grid={}
    for k in range(8,len(a),2):
        n,r=num(a[k]),rate(a[k+1])
        if n!='?' and r!='?': grid[n]=r
    if len(grid)<3: raise ValueError()
    return dict(room=num(a[0]),today=rate(a[2]),month=rate(a[4]),amount=money(a[1]),
                total=money(a[3]),turns=list(map(num,a[5:8])),grid=grid)

def table(db):
    db.execute('CREATE TABLE IF NOT EXISTS scans(uid INTEGER, stamp TEXT, game TEXT, info TEXT)')

def report(db,uid,data,game,auto=False):
    table(db)
    game=game.strip()[:25] or '未指定遊戲'
    raw=json.dumps(data,sort_keys=True)
    rows=db.execute('SELECT info FROM scans WHERE uid=? AND game=? ORDER BY rowid DESC LIMIT 100',(uid,game)).fetchall()
    if auto and rows and rows[0][0]==raw: return ''
    now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%m/%d %H:%M')
    d=data
    grid=d['grid']
    lines=[f"📷 {game}｜{now} 台灣收件時間",f"明細機台 {d['room']} 號",f"今日 {d['today']}｜總下注 {d['amount']}",f"近30天 {d['month']}｜總下注 {d['total']}",'免費遊戲轉數（未開／前一／前二） '+' / '.join(d['turns'])]
    if '?' not in (d['today'],d['month']):
        diff=float(d['today'][:-1])-float(d['month'][:-1])
        lines.append(f'今日與近30天相差 {diff:+.2f} 個百分點')
    if d['room']!='?' and game!='未指定遊戲':
        for row in rows:
            old=json.loads(row[0])
            if old['room']==d['room']:
                if old['today']!=d['today'] and '?' not in (old['today'],d['today']):
                    lines.append(f"🔔 今日得分率變動 {old['today']} → {d['today']}")
                break
    lines.append(f"\n可見清單｜讀到 {len(grid)} 台（百分比期間未標明）")
    cells=[f'{k} · {v}' for k,v in grid.items()]
    lines.extend('　'.join(cells[i:i+2]) for i in range(0,len(cells),2))
    lines.append('OCR 可能誤讀，? 代表未辨識。僅記錄畫面，無法預測下一局。')
    with db:
        db.execute('INSERT INTO scans VALUES(?,?,?,?)',(uid,now,game,raw))
        db.execute('DELETE FROM scans WHERE uid=? AND rowid NOT IN (SELECT rowid FROM scans WHERE uid=? ORDER BY rowid DESC LIMIT 100)',(uid,uid))
    return '\n'.join(lines)

def history(db,uid,room):
    table(db)
    lines=[]
    for t,g,r in db.execute('SELECT stamp,game,info FROM scans WHERE uid=? ORDER BY rowid DESC',(uid,)):
        d=json.loads(r)
        if not room or d['room']==room:
            lines.append(f"{t} {g} #{d['room']} 今日 {d['today']}／30天 {d['month']}")
        elif room in d['grid']: lines.append(f"{t} {g} #{room} 清單 {d['grid'][room]}")
        if len(lines)==10: break
    return '近10筆｜台灣收件時間\n'+'\n'.join(lines or ['尚無資料'])+'\n查指定機台請傳 /history 750'

def photo(msg,db,uid,send):
    try:
        f=msg['photo'][-1] if msg.get('photo') else msg['document']
        if f.get('file_size',0)>6000000: raise ValueError()
        path=send('getFile',{'file_id':f['file_id']})['file_path']
        with urllib.request.urlopen('https://api.telegram.org/file/bot'+os.environ['BOT_TOKEN']+'/'+path,timeout=10) as res:
            blob=res.read(6000001)
        if len(blob)>6000000: raise ValueError()
        data=parse(Image.open(io.BytesIO(blob),formats=['PNG','JPEG','WEBP']))
        return report(db,uid,data,msg.get('caption',''))
    except Exception:
        return '讀取失敗。請傳完整橫向選擇機台畫面，保留下方明細，使用 6 MB 以內 PNG、JPG 或 WebP 原檔。'

def trend(db,uid,room):
    table(db)
    games={}
    for t,g,r in db.execute('SELECT stamp,game,info FROM scans WHERE uid=? ORDER BY rowid DESC',(uid,)):
        d=json.loads(r)
        if d['room']==room and g!='未指定遊戲' and d['today']!='?':
            games.setdefault(g,[]).append(float(d['today'][:-1]))
    lines=[]
    for game,series in list(games.items())[:10]:
        values=series[:12][::-1]
        low,high=min(values),max(values)
        chart=''.join('▁▂▃▄▅▆▇█'[round(7*(v-low)/(high-low or 1))] for v in values)
        lines.append(f'{game}｜{chart}  {values[0]:.2f}% → {values[-1]:.2f}%')
    return '明細今日得分率｜依收件先後，最多12筆，跨日可能重置\n'+('\n'.join(lines) or '請附遊戲名稱，上傳包含該機台下方明細的截圖。')
