
import os, sqlite3, time, requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

TOKEN=os.environ["BOT_TOKEN"]
JETTON="EQChj1ys2WLI5Y9MAHx5NM4eEtTF8R6kmTH0w02XKOrIFYG3"
db=sqlite3.connect("bot.db", check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, wallet TEXT, points REAL DEFAULT 0, last REAL, holdings REAL DEFAULT 0)")
db.commit()

def rate(h):
    return min(5000, 500 if h<1000 else 850+int((h-1000)//1000)*80)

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
    kb=[[InlineKeyboardButton("🌐 Open ZELVORA App",web_app=WebAppInfo(url="https://mermaid-bd9c46.netlify.app"))],[InlineKeyboardButton("⛏️ Mining",callback_data="mine")],[InlineKeyboardButton("👛 Wallet",callback_data="wallet")],[InlineKeyboardButton("💰 Claim",callback_data="claim")],[InlineKeyboardButton("🛒 Buy ZLV",url="https://app.ston.fi/swap?chartVisible=false&ft=TON&tt="+JETTON)]]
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

app=Application.builder().token(TOKEN).build()
app.add_handler(CommandHandler("start",start))
app.add_handler(CallbackQueryHandler(buttons))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,wallet_text))
app.run_polling()
