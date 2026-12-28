
import os, sqlite3, time, requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

TOKEN=os.environ["BOT_TOKEN"]
JETTON="EQChj1ys2WLI5Y9MAHx5NM4eEtTF8R6kmTH0w02XKOrIFYG3"
db=sqlite3.connect("bot.db", check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, wallet TEXT, points REAL DEFAULT 0, last REAL, holdings REAL DEFAULT 0)")
db.commit()

def rate(h):
    return min(5000,500 if h<1000 else 850+int((h-1000)//1000)*80)

def get_user(uid):
    r=db.execute("SELECT wallet,points,last,holdings FROM users WHERE id=?", (uid,)).fetchone()
    if not r:
        db.execute("INSERT INTO users(id,last) VALUES(?,?)",(uid,time.time())); db.commit()
        return (None,0,time.time(),0)
    return r

def accrue(uid):
    wallet,points,last,holdings=get_user(uid)
    now=time.time(); points += rate(holdings)*(now-last)/86400
    db.execute("UPDATE users SET points=?,last=? WHERE id=?",(points,now,uid)); db.commit()
    return wallet,points,holdings

def fetch_holdings(wallet):
    try:
        r=requests.get(f"https://tonapi.io/v2/accounts/{wallet}/jettons/{JETTON}",timeout=10)
        if r.ok:
            return int(r.json().get("balance",0))/1e9
    except Exception: pass
    return 0

async def start(update,ctx):
    kb=[[InlineKeyboardButton("🌐 Open ZELVORA App",web_app=WebAppInfo(url=os.environ.get("WEBAPP_URL","https://example.com")))],[InlineKeyboardButton("⛏️ Mining",callback_data="mine")],[InlineKeyboardButton("👛 Wallet",callback_data="wallet")],[InlineKeyboardButton("💰 Claim",callback_data="claim")],[InlineKeyboardButton("🛒 Buy ZLV",url="https://app.ston.fi/swap?chartVisible=false&ft=TON&tt="+JETTON)]]
    await update.message.reply_text("⛏️ ZELVORA Mining\n\nBase: 500 ZLV/day\nHold 1,000 ZLV = 850/day\nEvery extra 1,000 ZLV = +80/day\n\nSend your TON wallet address to link it.",reply_markup=InlineKeyboardMarkup(kb))

async def wallet_text(update,ctx):
    addr=update.message.text.strip()
    if len(addr)<40: return
    h=fetch_holdings(addr)
    accrue(update.effective_user.id)
    db.execute("UPDATE users SET wallet=?,holdings=? WHERE id=?",(addr,h,update.effective_user.id)); db.commit()
    await update.message.reply_text(f"✅ Wallet linked\nZLV in wallet: {h:,.2f}\n⛏️ Mining: {rate(h)} ZLV/day")

async def buttons(update,ctx):
    q=update.callback_query; await q.answer()
    wallet,points,holdings=accrue(q.from_user.id)
    if q.data=="mine":
        await q.message.reply_text(f"⛏️ Mining active\nBalance: {points:,.4f} ZLV points\nWallet ZLV: {holdings:,.2f}\nSpeed: {rate(holdings)} ZLV/day")
    elif q.data=="wallet":
        await q.message.reply_text(f"👛 Wallet: {wallet or 'not linked - send your TON address'}")
    elif q.data=="claim":
        if points<100:
            await q.message.reply_text(f"💰 Claim minimum 100. You have {points:,.4f}")
        else:
            db.execute("UPDATE users SET points=0 WHERE id=?",(q.from_user.id,)); db.commit()
            await q.message.reply_text(f"✅ Claim request: {points:,.2f} ZLV\nWallet: {wallet}\nAdmin will send it manually during test phase.")

PAGE_HTML='<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZELVORA Mining</title><script src="https://telegram.org/js/telegram-web-app.js"></script><style>\nbody{margin:0;font-family:Arial;background:radial-gradient(circle at top,#0b3d2e,#04120d 70%);color:#fff;text-align:center;padding:20px}\nh1{color:#f5c542;letter-spacing:3px;margin:10px}.z{font-size:70px;color:#f5c542;text-shadow:0 0 25px #f5c542}\n.card{background:rgba(255,255,255,.07);border:1px solid #f5c54255;border-radius:20px;padding:20px;margin:15px auto;max-width:420px}\n.bal{font-size:38px;color:#2ee6a8;font-weight:bold}button{background:linear-gradient(135deg,#f5c542,#b8860b);border:0;padding:15px 30px;border-radius:30px;font-size:18px;font-weight:bold;width:100%;margin:8px 0}\ninput{width:90%;padding:13px;border-radius:12px;border:1px solid #f5c542;background:#06231a;color:#fff;font-size:16px;text-align:center}\na{color:#2ee6a8;word-break:break-all}.small{font-size:13px;opacity:.85}\n</style></head><body>\n<div class="z">Z</div><h1>ZELVORA</h1><p>ZLV — Luxury, speed, and financial freedom.</p>\n<div class="card"><p>⛏️ Mining Balance</p><div class="bal" id="bal">0.0000</div><p id="speed">Speed: 500 ZLV/day</p>\n<button id="btn" onclick="toggle()">▶ Start Mining</button></div>\n<div class="card"><p>👛 ZLV in your wallet</p><input id="hold" type="number" placeholder="Example: 1000" oninput="calc()">\n<p id="rate">500 ZLV/day</p><p class="small">Base 500/day • Hold 1,000 = 850/day • Every extra 1,000 = +80/day • Max 5,000/day</p></div>\n<div class="card"><button onclick="location.href=\'https://app.ston.fi/swap?chartVisible=false&ft=TON&tt=EQChj1ys2WLI5Y9MAHx5NM4eEtTF8R6kmTH0w02XKOrIFYG3\'">🛒 Buy ZLV on STON.fi</button>\n<button onclick="location.href=\'https://t.me/ZELVORALuxuryVictory\'">✈️ Join Telegram</button>\n<p class="small">Contract:<br><a>EQChj1ys2WLI5Y9MAHx5NM4eEtTF8R6kmTH0w02XKOrIFYG3</a></p>\n<p class="small">Mining points are pending rewards during test phase.</p></div>\n<script>\nlet bal=parseFloat(localStorage.zlv||0),mining=false,last=Date.now(),rate=500;\nfunction calc(){let h=parseFloat(document.getElementById(\'hold\').value||0);rate=Math.min(5000,h<1000?500:850+Math.floor((h-1000)/1000)*80);document.getElementById(\'rate\').innerText=rate+\' ZLV/day\';document.getElementById(\'speed\').innerText=\'Speed: \'+rate+\' ZLV/day\'}\nfunction toggle(){mining=!mining;last=Date.now();document.getElementById(\'btn\').innerText=mining?\'⏸ Stop Mining\':\'▶ Start Mining\'}\nsetInterval(()=>{if(mining){let n=Date.now();bal+=rate*(n-last)/86400000;last=n;localStorage.zlv=bal}document.getElementById(\'bal\').innerText=bal.toFixed(4)},200);\nif(window.Telegram&&Telegram.WebApp)Telegram.WebApp.expand();\n</script></body></html>'

# --- Mini App page server (same Railway service) ---
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
PAGE = PAGE_HTML
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8"); self.end_headers()
        self.wfile.write(PAGE.encode())
    def log_message(self,*a): pass
threading.Thread(target=lambda: HTTPServer(("0.0.0.0",int(os.environ.get("PORT",8080))),H).serve_forever(),daemon=True).start()

PAGE_HTML='<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZELVORA Mining</title><script src="https://telegram.org/js/telegram-web-app.js"></script><style>\nbody{margin:0;font-family:Arial;background:radial-gradient(circle at top,#0b3d2e,#04120d 70%);color:#fff;text-align:center;padding:20px}\nh1{color:#f5c542;letter-spacing:3px;margin:10px}.z{font-size:70px;color:#f5c542;text-shadow:0 0 25px #f5c542}\n.card{background:rgba(255,255,255,.07);border:1px solid #f5c54255;border-radius:20px;padding:20px;margin:15px auto;max-width:420px}\n.bal{font-size:38px;color:#2ee6a8;font-weight:bold}button{background:linear-gradient(135deg,#f5c542,#b8860b);border:0;padding:15px 30px;border-radius:30px;font-size:18px;font-weight:bold;width:100%;margin:8px 0}\ninput{width:90%;padding:13px;border-radius:12px;border:1px solid #f5c542;background:#06231a;color:#fff;font-size:16px;text-align:center}\na{color:#2ee6a8;word-break:break-all}.small{font-size:13px;opacity:.85}\n</style></head><body>\n<div class="z">Z</div><h1>ZELVORA</h1><p>ZLV — Luxury, speed, and financial freedom.</p>\n<div class="card"><p>⛏️ Mining Balance</p><div class="bal" id="bal">0.0000</div><p id="speed">Speed: 500 ZLV/day</p>\n<button id="btn" onclick="toggle()">▶ Start Mining</button></div>\n<div class="card"><p>👛 ZLV in your wallet</p><input id="hold" type="number" placeholder="Example: 1000" oninput="calc()">\n<p id="rate">500 ZLV/day</p><p class="small">Base 500/day • Hold 1,000 = 850/day • Every extra 1,000 = +80/day • Max 5,000/day</p></div>\n<div class="card"><button onclick="location.href=\'https://app.ston.fi/swap?chartVisible=false&ft=TON&tt=EQChj1ys2WLI5Y9MAHx5NM4eEtTF8R6kmTH0w02XKOrIFYG3\'">🛒 Buy ZLV on STON.fi</button>\n<button onclick="location.href=\'https://t.me/ZELVORALuxuryVictory\'">✈️ Join Telegram</button>\n<p class="small">Contract:<br><a>EQChj1ys2WLI5Y9MAHx5NM4eEtTF8R6kmTH0w02XKOrIFYG3</a></p>\n<p class="small">Mining points are pending rewards during test phase.</p></div>\n<script>\nlet bal=parseFloat(localStorage.zlv||0),mining=false,last=Date.now(),rate=500;\nfunction calc(){let h=parseFloat(document.getElementById(\'hold\').value||0);rate=Math.min(5000,h<1000?500:850+Math.floor((h-1000)/1000)*80);document.getElementById(\'rate\').innerText=rate+\' ZLV/day\';document.getElementById(\'speed\').innerText=\'Speed: \'+rate+\' ZLV/day\'}\nfunction toggle(){mining=!mining;last=Date.now();document.getElementById(\'btn\').innerText=mining?\'⏸ Stop Mining\':\'▶ Start Mining\'}\nsetInterval(()=>{if(mining){let n=Date.now();bal+=rate*(n-last)/86400000;last=n;localStorage.zlv=bal}document.getElementById(\'bal\').innerText=bal.toFixed(4)},200);\nif(window.Telegram&&Telegram.WebApp)Telegram.WebApp.expand();\n</script></body></html>'
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.end_headers();self.wfile.write(PAGE_HTML.encode())
 def log_message(self,*a): pass
threading.Thread(target=lambda: HTTPServer(("0.0.0.0",int(os.environ.get("PORT",8080))),H).serve_forever(),daemon=True).start()
app=Application.builder().token(TOKEN).build()
app.add_handler(CommandHandler("start",start))
app.add_handler(CallbackQueryHandler(buttons))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,wallet_text))
app.run_polling()
