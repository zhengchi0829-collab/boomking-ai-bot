"""Private Telegram simulation and screenshot statistics."""
import scan
import argparse
import collections
import hmac
import json
import math
import os
import random
import re
import sqlite3
import urllib.request
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

TITLE = "🎰 爆分王｜電子機率研究"
NOTICE = "📌 虛擬點數模擬・非即時預測"
# All profiles are synthetic teaching examples; identical expected return with different variance.
PROFILES = {
    "平穩樣本": ((0, 1, 2), (20, 64, 16)),
    "波動樣本": ((0, 2, 5), (64, 28, 8)),
    "高波動樣本": ((0, 4, 20), (84, 14, 2)),
}
MENU = {"keyboard": [[{"text": "🎮 樣本資料庫"}, {"text": "📊 RTP 解析"}],
                     [{"text": "🔬 模擬100局"}, {"text": "🔬 模擬1000局"}],
                     [{"text": "📈 本次研究統計"}, {"text": "⚙️ 選擇波動樣本"}],
                     [{"text": "🗑 清除紀錄"}, {"text": "ℹ️ 使用說明"}]],
        "resize_keyboard": True, "is_persistent": True}

MENU["keyboard"].insert(0, [{"text":"📷 截圖分析"}, {"text":"📚 辨識紀錄"}])

# Fictional demo parameters, not verified game mechanics.
GAME_DEMOS = [
    ("ATG", "戰神賽特", ("斧","盾","酒","金"), 90, 102),
    ("ATG", "戰神賽特2", ("斧","盾","酒","金"), 91, 103),
    ("ATG", "虎小妹", ("虎","花","星","金"), 89, 101),
    ("ATG", "赤三國", ("旗","劍","鼓","印"), 90, 104),
    ("RSG", "雷神", ("雷","雲","星","錘"), 92, 102),
    ("RSG", "雷神2", ("雷","雲","星","錘"), 91, 104),
    ("RSG", "呂布", ("旗","戟","馬","印"), 89, 103),
]
MENU["keyboard"].insert(0,[{"text":"🎰 遊戲模擬"},{"text":"📋 模擬歷史"}])

GAME_ICONS = ("⚔️","🏺","🐯","🏯","⚡","🌩️","🐎")
SYMBOL_ICONS = dict(zip(("斧","盾","酒","金","虎","花","星","旗","劍","鼓","印","雷","雲","錘","戟","馬"),("🪓","🛡️","🍷","🪙","🐯","🌸","⭐","🚩","⚔️","🥁","🔶","⚡","☁️","🔨","🔱","🐎")))

def game_menu(provider=None):
    if provider is None:
        return "🎰 爆分王｜遊戲模擬中心\n━━━━━━━━━━━━\n🏛 ATG 遊戲館｜4 款\n⚡ RSG 遊戲館｜3 款\n\n請選擇遊戲館", {"inline_keyboard":[[{"text":"🏛 ATG 電子","callback_data":"hall:ATG"},{"text":"⚡ RSG 電子","callback_data":"hall:RSG"}],[{"text":"📚 模擬紀錄","callback_data":"demo_history"}]]}
    buttons=[{"text":GAME_ICONS[i]+" "+name,"callback_data":f"demo:{i}"} for i,(p,name,*_) in enumerate(GAME_DEMOS) if p==provider]
    rows=[buttons[i:i+2] for i in range(0,len(buttons),2)]
    rows.append([{"text":"↩️ 返回遊戲館","callback_data":"demo_menu"}])
    return f"🎮 {provider}｜遊戲模擬\n━━━━━━━━━━━━\n選擇遊戲主題，生成隨機數據。", {"inline_keyboard":rows}

def theory(name):
    outcomes, weights = PROFILES[name]
    mean = sum(x*w for x,w in zip(outcomes,weights))/100
    sd = math.sqrt(sum(w*(x-mean)**2 for x,w in zip(outcomes,weights))/100)
    return mean, sd

class Lab:
    def __init__(self, path=":memory:", rng=None):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, profile TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS trials(id INTEGER, profile TEXT, n INTEGER, returned INTEGER, zeros INTEGER)")
        self.db.execute("CREATE TABLE IF NOT EXISTS delivered(id INTEGER PRIMARY KEY)")
        self.db.execute("CREATE TABLE IF NOT EXISTS game_demos(uid INTEGER, report TEXT)")
        self.db.commit()
        self.rng = rng or random.SystemRandom()
        self.capital_pending = {}
    def profile(self, uid):
        row = self.db.execute("SELECT profile FROM users WHERE id=?", (uid,)).fetchone()
        return row[0] if row else "平穩樣本"
    def select(self, uid, name):
        self.db.execute("INSERT OR REPLACE INTO users VALUES(?,?)",(uid,name)); self.db.commit()
    def simulate(self, uid, n):
        name = self.profile(uid)
        outcomes, weights = PROFILES[name]
        result = collections.Counter(self.rng.choices(outcomes, weights=weights, k=n))
        ret = sum(x*c for x,c in result.items())
        self.db.execute("INSERT INTO trials VALUES(?,?,?,?,?)",(uid,name,n,ret,result[0]))
        self.db.commit()
        return (f"🔬 {name}｜{n:,} 局\n━━━━━━━━━━━━\n"
                f"模擬投入：{n:,} 點\n模擬返還：{ret:,} 點\n"
                f"樣本 RTP：{ret/n:.2%}\n理論 RTP：{theory(name)[0]:.2%}\n"
                f"零返還局：{result[0]:,} 局\n\n{NOTICE}")
    def stats(self,uid):
        rows = self.db.execute("SELECT profile,SUM(n),SUM(returned),SUM(zeros) FROM trials WHERE id=? GROUP BY profile",(uid,)).fetchall()
        return "📈 本次研究統計\n━━━━━━━━━━━━\n" + ("\n\n".join(
            f"{p}\n累計 {n:,} 局｜樣本 RTP {r/n:.2%}\n零返還 {z/n:.2%}" for p,n,r,z in rows) if rows else "尚無模擬紀錄。") + "\n\n" + NOTICE
    def dispatch(self,uid,text):
        text=text.strip()
        if text in ("🎰 遊戲模擬","/demo"):
            return game_menu()
        if text.startswith("hall:") and text[5:] in ("ATG","RSG"): return game_menu(text[5:])
        if text in ("📋 模擬歷史","/demohistory","demo_history"):
            rows=self.db.execute("SELECT report FROM game_demos WHERE uid=? ORDER BY rowid DESC LIMIT 5",(uid,)).fetchall()
            return ("📋 最近五筆虛構模擬\n"+("\n\n".join(r[0] for r in rows) if rows else "尚無紀錄。")),MENU
        if text.startswith("demo:"):
            idx=text[5:]
            if idx not in tuple(str(i) for i in range(len(GAME_DEMOS))): return game_menu()
            i=int(idx)
            self.capital_pending.pop(uid,None)
            rows=[[{"text":f"💰 {n:,} 點","callback_data":f"capital:{i}:{n}"} for n in pair] for pair in ((1000,3000),(5000,10000),(20000,))]
            rows[-1].append({"text":"✏️ 自訂本金","callback_data":f"custom:{i}"})
            rows.append([{"text":"↩️ 返回遊戲","callback_data":f"hall:{GAME_DEMOS[i][0]}"}])
            return f"🎰 {GAME_DEMOS[i][1]}\n━━━━━━━━━━━━\n💰 請選擇模擬本金（虛擬點數）",{"inline_keyboard":rows}
        if text.startswith("custom:") and text[7:] in tuple(str(i) for i in range(len(GAME_DEMOS))):
            self.capital_pending[uid]=int(text[7:])
            return "✏️ 請輸入 1 至 1,000,000 虛擬點數（整數），或輸入 /cancel 取消。",MENU
        if uid in self.capital_pending:
            if text=="/cancel":
                self.capital_pending.pop(uid,None)
                return game_menu()
            if re.fullmatch(r"[0-9]{1,7}",text.replace(",","")):
                n=int(text.replace(",",""))
                if not 1<=n<=1000000: return "請輸入 1 至 1,000,000 點。",MENU
                text=f"capital:{self.capital_pending.pop(uid)}:{n}"
            elif not text.startswith("capital:"):
                return "請輸入整數虛擬點數，或 /cancel 取消。",MENU
        if text.startswith("capital:"):
            parts=text.split(":")
            if len(parts)!=3 or parts[1] not in tuple(str(i) for i in range(len(GAME_DEMOS))) or not re.fullmatch(r"[0-9]{1,7}",parts[2]): return game_menu()
            i,capital=int(parts[1]),int(parts[2])
            if not 1<=capital<=1000000: return game_menu()
            self.capital_pending.pop(uid,None)
            provider,name,symbols,lo,hi=GAME_DEMOS[i]
            rng=self.rng
            levels=(1,2,3,4,5,6,7,8,9,10,12,14,16,18,20,24,28,30,32,36,40,42,48,54,56,60,64,72,80,96,100)
            # Synthetic retrospective accounting, independent of symbol outcomes.
            remaining=capital
            segments=[]
            for _ in range(3):
                if remaining<=0: break
                rate=rng.choice([v for v in levels if v<=remaining])
                count=rng.randint(1,min(20,remaining//rate))
                segments.append((rate,count))
                remaining-=rate*count
            spent=capital-remaining
            turns=sum(n for _,n in segments)
            average=spent/turns
            segment_text="\n".join(f"第{k}段｜{rate} 點 × {count} 轉＝{rate*count:,} 點" for k,(rate,count) in enumerate(segments,1))
            report=(f"🎰 爆分王｜{name}\n"
                    f"🏛 {provider}・隨機模擬報告\n━━━━━━━━━━━━\n"
                    f"💰 初始虛擬本金：{capital:,} 點\n"
                    f"🏠 模擬房號：DEMO-{rng.randint(1000,9999)}\n"
                    f"📊 模擬 RTP：{rng.uniform(lo,hi):.2f}%\n"
                    f"📈 模擬波動：{rng.choice(('低','中','高'))}\n"
                    f"🔄 模擬轉數：{turns} 轉\n"
                    "\n🧩 示意符號組合\n━━━━━━━━━━━━\n"
                    +"　".join(f"{SYMBOL_ICONS.get(z,'🔹')} {rng.randint(1,5)}{z}" for z in symbols)+"\n"
                    f"\n⚙️ 階梯式模擬設定\n━━━━━━━━━━━━\n"
                    f"💵 平均每轉模擬消耗：{average:,.2f} 點\n"
                    "📶 隨機分段模擬紀錄（非操作順序）\n"
                    f"{segment_text}\n"

                    f"🛑 消耗上限：{capital:,} 虛擬點數\n"
                    f"\n🎁 免遊情境：{rng.choice((100,200,500,1000)):,} 虛擬點數\n"
                    f"📉 隨機點數消耗：{spent:,} 點\n💳 模擬剩餘：{capital-spent:,} 點\n"
                    "━━━━━━━━━━━━\n📌 虛構數據・非官方符號規格")
            with self.db:
                self.db.execute("INSERT INTO game_demos(uid,report) VALUES(?,?)",(uid,report))
                self.db.execute("DELETE FROM game_demos WHERE uid=? AND rowid NOT IN (SELECT rowid FROM game_demos WHERE uid=? ORDER BY rowid DESC LIMIT 50)",(uid,uid))
            return report,{"inline_keyboard":[[{"text":"🔄 重新模擬","callback_data":f"demo:{i}"},{"text":"🎮 其他遊戲","callback_data":f"hall:{provider}"}],[{"text":"🏠 返回遊戲館","callback_data":"demo_menu"},{"text":"📚 模擬紀錄","callback_data":"demo_history"}]]}
        if text=="demo_menu": return game_menu()

        if text in ('📷 截圖分析','/scan'):
            return '直接傳完整橫向選房圖，圖片說明填遊戲名稱。電腦配對請傳 /pair。清除辨識紀錄請傳 /forget。',MENU
        if text.startswith("/trend "): return scan.trend(self.db,uid,text[7:].strip()),MENU
        if text=='/pair':
            return scan.key(uid),MENU
        if text=='/forget':
            scan.table(self.db)
            with self.db: self.db.execute('DELETE FROM scans WHERE uid=?',(uid,))
            return '已清除你的辨識紀錄。',MENU
        if text=='📚 辨識紀錄' or text.split()[:1]==['/history']:
            return scan.history(self.db,uid,text.partition(' ')[2].strip()),MENU
        command=text.split("@",1)[0] if text.startswith("/") else text
        if command in ("/start","/help","ℹ️ 使用說明"):
            return f"{TITLE}\n━━━━━━━━━━━━\nV3.4｜遊戲模擬 /demo\n直接傳 ATG 選房截圖即可分析。\n查紀錄 /history　電腦配對 /pair\n\n模擬區目前樣本：{self.profile(uid)}\n\n{NOTICE}\n免費測試環境重啟後紀錄可能清空。", MENU
        if command in ("🎮 樣本資料庫","⚙️ 選擇波動樣本","/games"):
            rows=[[{"text":f"{name}｜理論 {theory(name)[0]:.0%}","callback_data":f"profile:{i}"}] for i,name in enumerate(PROFILES)]
            return "🎮 教學樣本資料庫\n三種虛構模型，非市售遊戲。\n選擇模型以比較波動程度。", {"inline_keyboard":rows}
        if command.startswith("profile:"):
            index=command[8:]
            if index in ("0","1","2"):
                name=list(PROFILES)[int(index)]; self.select(uid,name)
                return f"已選擇：{name}\n理論 RTP：{theory(name)[0]:.2%}\n單局返還標準差：{theory(name)[1]:.2f}\n\n{NOTICE}",MENU
        if command in ("📊 RTP 解析","/rtp"):
            return ("📊 RTP 與波動率\n━━━━━━━━━━━━\nRTP = 長期返還點數 ÷ 投入點數。\n"
                    + "\n".join(f"{name}：{theory(name)[0]:.2%}｜標準差 {theory(name)[1]:.2f}" for name in PROFILES)
                    + "\n相同理論 RTP 不代表相同短期結果，也不能預測下一局。\n"+NOTICE),MENU
        if command in ("🔬 模擬100局","/sim100"): return self.simulate(uid,100),MENU
        if command in ("🔬 模擬1000局","/sim1000"): return self.simulate(uid,1000),MENU
        if command in ("📈 本次研究統計","/stats"): return self.stats(uid),MENU
        if command=="🗑 清除紀錄":
            return "確定清除你自己的所有模擬紀錄？",{"inline_keyboard":[[{"text":"確認清除","callback_data":"reset:yes"},{"text":"取消","callback_data":"reset:no"}]]}
        if command=="reset:yes":
            self.db.execute("DELETE FROM trials WHERE id=?",(uid,)); self.db.execute("DELETE FROM game_demos WHERE uid=?",(uid,)); self.db.commit()
            return "已清除你的模擬紀錄。",MENU
        if command=="reset:no": return "已取消。",MENU
        return "請使用下方選單。",MENU

def api(method,payload):
    token=os.environ["BOT_TOKEN"]
    req=urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            result=json.load(r)
        if not result.get("ok"): raise RuntimeError("Telegram rejected request")
        return result.get("result")
    except Exception:
        raise RuntimeError("Telegram API request failed") from None

def process(update,lab,allowed,send=api,pending=None):
    uid_update=update.get("update_id")
    if not isinstance(uid_update,int): return
    if lab.db.execute("SELECT 1 FROM delivered WHERE id=?",(uid_update,)).fetchone(): return
    cb=update.get("callback_query")
    msg=cb.get("message",{}) if isinstance(cb,dict) else update.get("message",{})
    actor=cb.get("from",{}) if isinstance(cb,dict) else msg.get("from",{})
    chat=msg.get("chat",{})
    uid=actor.get("id")
    if chat.get("type")!="private" or uid not in allowed or chat.get("id")!=uid: return
    value=cb.get("data","") if isinstance(cb,dict) else msg.get("text","")
    if not isinstance(value,str): return
    if pending is None: pending={}
    # Reuse computed reply if Telegram transiently fails to deliver.
    if uid_update not in pending:
        if not cb and (msg.get('photo') or msg.get('document')):
            pending[uid_update]=(scan.photo(msg,lab.db,uid,send),MENU)
        else:
            pending[uid_update]=lab.dispatch(uid,value)
    if isinstance(cb,dict):
        try: send("answerCallbackQuery",{"callback_query_id":cb["id"]})
        except RuntimeError: pass
    reply,markup=pending[uid_update]
    send("sendMessage",{"chat_id":uid,"text":reply,"reply_markup":markup})
    lab.db.execute("INSERT OR IGNORE INTO delivered VALUES(?)",(uid_update,)); lab.db.commit()
    pending.pop(uid_update,None)

def serve():
    token=os.environ.get("BOT_TOKEN","")
    secret=os.environ.get("TG_WEBHOOK_SECRET","")
    url=os.environ.get("RENDER_EXTERNAL_URL","").rstrip("/")
    ids=os.environ.get("TG_ALLOWED_IDS","")
    if not re.fullmatch(r"\d+:[A-Za-z0-9_-]+",token): raise SystemExit("Set BOT_TOKEN")
    if not re.fullmatch(r"[A-Za-z0-9_-]{24,256}",secret): raise SystemExit("Set TG_WEBHOOK_SECRET (24+ random characters)")
    if not url.startswith("https://"): raise SystemExit("Set RENDER_EXTERNAL_URL")
    if not re.fullmatch(r"[1-9]\d*(,[1-9]\d*)*",ids): raise SystemExit("Set TG_ALLOWED_IDS (comma-separated numeric user IDs)")
    allowed={int(x) for x in ids.split(",")}
    lab=Lab(os.environ.get("DATA_PATH","/tmp/electronic-research.sqlite3"))
    pending={}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def reply(self,status,body):
            self.send_response(status); self.send_header("Content-Type","text/plain"); self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            self.reply(200,b"ok") if self.path=="/healthz" else self.reply(404,b"not found")
        def do_POST(self):
            if self.path=="/capture":
                uid=scan.allowed_user(self.headers.get("Authorization",""),allowed)
                if not uid: return self.reply(403,b"pair")
                try:
                    n=int(self.headers.get("Content-Length","0"))
                    if not 0<n<=3000000: return self.reply(413,b"size")
                    game=urllib.parse.unquote(self.headers.get('X-Game',''))
                    data=scan.parse(scan.Image.open(scan.io.BytesIO(self.rfile.read(n)),formats=['PNG','JPEG']))
                    text=scan.report(lab.db,uid,data,game,True)
                    if text: api("sendMessage",dict(chat_id=uid,text=text))
                    return self.reply(200,b"sent" if text else b"same")
                except RuntimeError: return self.reply(502,b"telegram")
                except Exception: return self.reply(422,b"image")
            if self.path!="/telegram": return self.reply(404,b"not found")
            if not hmac.compare_digest(self.headers.get("X-Telegram-Bot-Api-Secret-Token",""),secret): return self.reply(403,b"forbidden")
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=256000: return self.reply(400,b"invalid length")
                update=json.loads(self.rfile.read(n))
                if not isinstance(update,dict): return self.reply(400,b"invalid json")
                if len(pending)>500: pending.clear()
                process(update,lab,allowed,pending=pending)
            except (ValueError,TypeError,KeyError): return self.reply(400,b"bad update")
            except Exception: return self.reply(503,b"retry")
            self.reply(200,b"ok")
    server=HTTPServer(("0.0.0.0",int(os.environ.get("PORT","10000"))),Handler)
    api("setWebhook",{"url":url+"/telegram","secret_token":secret,"allowed_updates":["message","callback_query"],"max_connections":1})
    print("Private probability lab ready",flush=True)
    server.serve_forever()

if __name__=="__main__":
    parser=argparse.ArgumentParser(); parser.add_argument("--demo",action="store_true"); parser.add_argument("--whoami",action="store_true"); args=parser.parse_args()
    if args.demo:
        lab=Lab(rng=random.Random(42))
        for cmd in ("/start","/rtp","/sim100","profile:2","/sim1000","/stats"):
            print(lab.dispatch(1,cmd)[0],"\n")
    elif args.whoami:
        # Use only for a newly created bot before webhook setup.
        import getpass
        os.environ.setdefault("BOT_TOKEN", "")
        if not os.environ["BOT_TOKEN"]: os.environ["BOT_TOKEN"]=getpass.getpass("New Bot Token (hidden): ")
        try:
            info=api("getWebhookInfo",{})
            if info.get("url"): raise SystemExit("Webhook already set; do not use this helper.")
            print("Send /start to your new bot, then press Enter.")
            input()
            updates=api("getUpdates",{"timeout":10,"allowed_updates":["message"]})
            ids=sorted({u["message"]["from"]["id"] for u in updates if u.get("message",{}).get("chat",{}).get("type")=="private"})
            print("Private Telegram IDs:",", ".join(map(str,ids)) or "None; send /start and retry.")
        except RuntimeError: raise SystemExit("Telegram API error. Check the new bot token.")
    else:
        serve()

