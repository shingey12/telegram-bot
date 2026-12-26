import random
import asyncio
import os
import sqlite3
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

TOKEN = os.getenv("TOKEN")
CANAL = os.getenv("CANAL", "@melhorfabr")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0") or "0")
DB_PATH = os.getenv("DB_PATH", "/data/bot.db")
FUSO = ZoneInfo("America/Sao_Paulo")

if not TOKEN:
    raise ValueError("TOKEN não encontrado!")

user_states = {}
pending = {}
auto_sessions = {}

def agora():
    return datetime.now(FUSO)

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS schedules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        horario TEXT,
        file_id TEXT,
        tipo TEXT,
        texto TEXT,
        status TEXT DEFAULT 'pending',
        created TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        horario TEXT,
        texto TEXT,
        status TEXT
    )''')
    conn.commit()
    conn.close()

def save_schedule(horario, file_id, tipo, texto):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO schedules (horario, file_id, tipo, texto, created) VALUES (?, ?, ?, ?, ?)",
              (horario.isoformat(), file_id, tipo, texto, agora().isoformat()))
    conn.commit()
    sid = c.lastrowid
    conn.close()
    return sid

def load_pending():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, horario, file_id, tipo, texto FROM schedules WHERE status = 'pending'")
    rows = c.fetchall()
    conn.close()
    return rows

def update_status(sid, status):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE schedules SET status = ? WHERE id = ?", (status, sid))
    conn.commit()
    conn.close()

def add_history(horario, texto, status):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO history (horario, texto, status) VALUES (?, ?, ?)",
              (horario.isoformat(), texto[:200], status))
    conn.commit()
    conn.close()

def gerar_texto_normal(link, jogadores=None):
    if jogadores is None:
        jogadores = random.randint(190, 380)
    tempos = ["15 MIN", "20 MIN", "25 MIN", "30 MIN", "40 MIN", "45 MIN"]
    tempo = random.choice(tempos)
    entraram = random.randint(25, 70)
    minutos = random.randint(4, 12)
    var = random.choice(["subindo", "oscilando", "em alta", "subindo rápido"])

    titulo = random.choice([
        f"🚨💀 {tempo} • NÃO DORME 💀🚨",
        f"⚠️💣 {tempo} RESTANTES 💣⚠️",
        f"🔥💀 {tempo} • JANELA CURTA 💀🔥",
        f"⚡🚨 {tempo} • PICO AGORA 🚨⚡",
    ])
    linhas = [
        f"👥 {jogadores} usuários agora ({var})",
        f"🔥 {jogadores} pessoas nesse link agora",
        f"⚡ {entraram} pessoas entraram nos últimos {minutos} min",
        f"📉 Fora desse horário o movimento cai",
    ]
    chamada = random.choice([
        "Quem enrolar pega o pico já passado.",
        "Não é todo dia que abre assim.",
        "Movimento forte nesse horário.",
        "Janela curta pra caralho.",
        "Tá pagando diferente agora.",
    ])
    final = random.choice([
        "Entra enquanto ainda tá aberto.",
        "Entra ou fica de fora.",
        "Não fica olhando. Entra.",
        "Aproveita antes de fechar.",
    ])
    extras = random.sample(linhas, k=random.randint(2, 3))
    return f"{titulo}\n\n" + "\n".join(extras) + f"\n\n{chamada}\n{final}\n\n👉 {link}", jogadores

def gerar_texto_auto(link):
    jogadores = random.randint(190, 380)
    opcoes = [
        f"🚨💀 {jogadores} JOGADORES AGORA 💀🚨\nGANHARAM BASTANTE, CORRE\n\n👉 {link}",
        f"💥 {jogadores} PESSOAS DENTRO 💥\n100% BÔNUS ATIVO\n\n👉 {link}",
        f"🔥 {jogadores} USUÁRIOS JOGANDO 🔥\nTÁ PAGANDO MUITO\n\n👉 {link}",
        f"⚡ {jogadores} JOGADORES ONLINE ⚡\nENTRA ANTES QUE ACABE\n\n👉 {link}",
        f"💰 {jogadores} PESSOAS NESSE LINK 💰\nBÔNUS LIBERADO AGORA\n\n👉 {link}",
        f"📈 {jogadores} JOGADORES ATIVOS 📈\nCORRE QUE TÁ BOM\n\n👉 {link}",
        f"👀 {jogadores} USUÁRIOS AGORA 👀\nMUITA GENTE DENTRO\n\n👉 {link}",
        f"🎯 {jogadores} PESSOAS JOGANDO 🎯\nBÔNUS DE 100% ROLANDO\n\n👉 {link}",
        f"💸 {jogadores} JOGADORES 💸\nTÁ SAINDO DINHEIRO\n\n👉 {link}",
        f"⚠️ {jogadores} USUÁRIOS ONLINE ⚠️\nENTRA E TESTA\n\n👉 {link}",
    ]
    return random.choice(opcoes)

def gerar_horario():
    agora_dt = agora()
    for _ in range(30):
        h = random.randint(1, 4)
        m = random.randint(0, 59)
        s = random.randint(0, 59)
        horario = agora_dt.replace(hour=h, minute=m, second=s, microsecond=0)
        if horario <= agora_dt:
            horario += timedelta(days=1)
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT horario FROM schedules WHERE status = 'pending'")
        existentes = [datetime.fromisoformat(r[0]) for r in c.fetchall()]
        conn.close()
        if not any(abs((e - horario).total_seconds()) < 2400 for e in existentes):
            return horario
    return horario

async def is_admin(update: Update) -> bool:
    if ADMIN_ID == 0:
        return True
    return update.effective_user.id == ADMIN_ID

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update):
        await update.message.reply_text("Acesso restrito.")
        return
    await update.message.reply_text(
        "Bot online.\n\n"
        "Manda foto/vídeo + link na legenda.\n"
        "Comandos: /agendados /cancelar /cancelartudo /historico /id /status"
    )

async def cmd_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Seu ID: {update.effective_user.id}")

async def receber_midia(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update):
        return
    user_id = update.effective_user.id
    if user_states.get(user_id) == "auto":
        return

    msg = update.message
    if not msg.caption:
        await msg.reply_text("Coloca o link na legenda.")
        return

    file_id = msg.photo[-1].file_id if msg.photo else msg.video.file_id
    tipo = "photo" if msg.photo else "video"
    link = msg.caption.strip()
    texto, _ = gerar_texto_normal(link)

    pending[user_id] = {"file_id": file_id, "tipo": tipo, "link": link, "texto": texto}

    keyboard = [
        [InlineKeyboardButton("🎲 Agendar Aleatório", callback_data="random")],
        [InlineKeyboardButton("🕐 Horário Manual", callback_data="manual")],
        [InlineKeyboardButton("⚡ Postar Agora", callback_data="agora")],
        [InlineKeyboardButton("🤖 Automatizado", callback_data="auto")],
        [InlineKeyboardButton("❌ Cancelar", callback_data="cancel")],
    ]
    await msg.reply_text(f"Texto gerado:\n\n{texto}\n\nO que quer fazer?", reply_markup=InlineKeyboardMarkup(keyboard))

async def receber_texto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update):
        return
    user_id = update.effective_user.id
    state = user_states.get(user_id)

    if state == "waiting_time":
        await processar_horario(update, context)
        return

    if state == "auto":
        texto = update.message.text or ""
        links = [l.strip() for l in texto.replace("\n", " ").split() if l.strip().startswith(("http://", "https://"))]
        if not links:
            await update.message.reply_text("Nenhum link válido.")
            return

        sess = auto_sessions.setdefault(user_id, {"links": [], "file_id": None, "tipo": None})
        adicionados = 0
        for link in links:
            if len(sess["links"]) >= 5:
                break
            if link not in sess["links"]:
                sess["links"].append(link)
                adicionados += 1

        keyboard = [[InlineKeyboardButton("✅ Pronto", callback_data="auto_pronto")]]
        await update.message.reply_text(
            f"✅ {adicionados} link(s). Total: {len(sess['links'])}/5",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

async def processar_horario(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    try:
        h, m = map(int, update.message.text.strip().split(":"))
        if not (0 <= h <= 23 and 0 <= m <= 59):
            raise ValueError
    except:
        await update.message.reply_text("Formato inválido. Use HH:MM")
        return

    pdata = pending.pop(user_id, None)
    if not pdata:
        user_states[user_id] = None
        return

    agora_dt = agora()
    horario = agora_dt.replace(hour=h, minute=m, second=random.randint(0, 59), microsecond=0)
    if horario <= agora_dt:
        horario += timedelta(days=1)

    await criar_agendamento(context, pdata, horario)
    user_states[user_id] = None
    await update.message.reply_text(f"✅ Agendado para {horario.strftime('%d/%m %H:%M')}")

async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    if not await is_admin(update):
        return

    data = query.data

    if data == "auto_pronto":
        await mostrar_preview_auto(query, user_id, context)
        return
    if data == "auto_confirm":
        await confirmar_auto(query, user_id, context)
        return
    if data in ("cancel", "auto_cancel"):
        pending.pop(user_id, None)
        auto_sessions.pop(user_id, None)
        user_states[user_id] = None
        await query.edit_message_text("Cancelado.")
        return

    if user_id not in pending:
        await query.edit_message_text("Manda a mídia novamente.")
        return

    pdata = pending[user_id]

    if data == "auto":
        auto_sessions[user_id] = {"file_id": pdata["file_id"], "tipo": pdata["tipo"], "links": []}
        pending.pop(user_id, None)
        user_states[user_id] = "auto"
        await query.edit_message_text("Modo Automatizado.\nManda até 5 links (pode vários juntos).\nDepois clica em Pronto.")
        return

    pending.pop(user_id, None)

    if data == "agora":
        await executar_post(context, pdata)
        await query.edit_message_text("✅ Postado.")
    elif data == "random":
        horario = gerar_horario()
        await criar_agendamento(context, pdata, horario)
        await query.edit_message_text(f"✅ Agendado para {horario.strftime('%d/%m %H:%M')}")
    elif data == "manual":
        pending[user_id] = pdata
        user_states[user_id] = "waiting_time"
        await query.edit_message_text("Manda o horário no formato HH:MM")

async def mostrar_preview_auto(query, user_id, context):
    sess = auto_sessions.get(user_id)
    if not sess or not sess["links"]:
        await query.edit_message_text("Nenhum link.")
        return

    preview = "📋 PREVIEW AUTOMATIZADO:\n\n"
    horarios = []
    for i, link in enumerate(sess["links"], 1):
        h = gerar_horario()
        horarios.append(h)
        txt = gerar_texto_auto(link)
        preview += f"{i}. {h.strftime('%H:%M')}\n{txt[:120]}...\n\n"

    context.user_data["horarios_auto"] = horarios
    keyboard = [
        [InlineKeyboardButton("✅ Confirmar", callback_data="auto_confirm")],
        [InlineKeyboardButton("❌ Cancelar", callback_data="auto_cancel")],
    ]
    await query.edit_message_text(preview, reply_markup=InlineKeyboardMarkup(keyboard))

async def confirmar_auto(query, user_id, context):
    sess = auto_sessions.get(user_id)
    horarios = context.user_data.get("horarios_auto", [])
    if not sess:
        return

    for link, h in zip(sess["links"], horarios):
        data = {
            "file_id": sess["file_id"],
            "tipo": sess["tipo"],
            "texto": gerar_texto_auto(link),
            "link": link
        }
        await criar_agendamento(context, data, h)

    auto_sessions.pop(user_id, None)
    user_states[user_id] = None
    await query.edit_message_text(f"✅ {len(sess['links'])} posts agendados!")

async def criar_agendamento(context, data, horario):
    sid = save_schedule(horario, data["file_id"], data["tipo"], data["texto"])
    segundos = (horario - agora()).total_seconds()

    async def job(sid=sid, data=data, horario=horario):
        await asyncio.sleep(max(5, segundos))
        await executar_post(context, data, sid, horario)

    asyncio.create_task(job())

async def animar_numero(context, chat_id, message_id, link, tipo_texto="normal"):
    """Edita a mensagem algumas vezes mudando o número."""
    await asyncio.sleep(random.randint(18, 28))
    for i in range(random.randint(2, 3)):
        try:
            novo_num = random.randint(180, 410)
            if tipo_texto == "normal":
                novo_texto, _ = gerar_texto_normal(link, jogadores=novo_num)
            else:
                # Para auto, só muda o número na primeira linha de forma simples
                novo_texto = gerar_texto_auto(link).replace(
                    str(random.randint(190, 380)), str(novo_num), 1
                )
            await context.bot.edit_message_caption(
                chat_id=chat_id,
                message_id=message_id,
                caption=novo_texto
            )
            await asyncio.sleep(random.randint(20, 35))
        except Exception as e:
            print(f"Erro ao animar: {e}")
            break

async def executar_post(context, data, sid=None, horario=None):
    try:
        if data["tipo"] == "photo":
            msg = await context.bot.send_photo(CANAL, data["file_id"], caption=data["texto"])
        else:
            msg = await context.bot.send_video(CANAL, data["file_id"], caption=data["texto"])

        # Inicia animação do número (só se tiver link)
        if "link" in data or "👉" in data.get("texto", ""):
            link = data.get("link") or data["texto"].split("👉")[-1].strip()
            asyncio.create_task(animar_numero(context, msg.chat_id, msg.message_id, link))

        if sid:
            update_status(sid, "posted")
        add_history(horario or agora(), data["texto"], "ok")
    except Exception as e:
        if sid:
            update_status(sid, "failed")
        add_history(horario or agora(), data["texto"], f"erro: {e}")
        if ADMIN_ID:
            try:
                await context.bot.send_message(ADMIN_ID, f"Erro ao postar: {e}")
            except:
                pass
        print(f"Erro: {e}")

async def cmd_agendados(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update):
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, horario FROM schedules WHERE status = 'pending' ORDER BY horario")
    rows = c.fetchall()
    conn.close()
    if not rows:
        await update.message.reply_text("Nenhum agendamento.")
        return
    txt = "\n".join(f"{r[0]}. {datetime.fromisoformat(r[1]).strftime('%d/%m %H:%M')}" for r in rows)
    await update.message.reply_text("Agendados:\n" + txt)

async def cmd_cancelar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update):
        return
    args = context.args
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    if not args:
        c.execute("SELECT id FROM schedules WHERE status = 'pending' ORDER BY id DESC LIMIT 1")
        row = c.fetchone()
        if row:
            c.execute("UPDATE schedules SET status = 'cancelled' WHERE id = ?", (row[0],))
            await update.message.reply_text(f"Cancelado ID {row[0]}")
        else:
            await update.message.reply_text("Nada pra cancelar.")
    else:
        try:
            sid = int(args[0])
            c.execute("UPDATE schedules SET status = 'cancelled' WHERE id = ? AND status = 'pending'", (sid,))
            if c.rowcount:
                await update.message.reply_text(f"Cancelado ID {sid}")
            else:
                await update.message.reply_text("ID não encontrado ou já processado.")
        except:
            await update.message.reply_text("Use /cancelar ou /cancelar <id>")
    conn.commit()
    conn.close()

async def cmd_cancelartudo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update):
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE schedules SET status = 'cancelled' WHERE status = 'pending'")
    conn.commit()
    conn.close()
    await update.message.reply_text("Todos os pendentes cancelados.")

async def cmd_historico(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update):
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT horario, texto, status FROM history ORDER BY id DESC LIMIT 10")
    rows = c.fetchall()
    conn.close()
    if not rows:
        await update.message.reply_text("Histórico vazio.")
        return
    txt = "\n".join(f"{datetime.fromisoformat(r[0]).strftime('%d/%m %H:%M')} - {r[2]} - {r[1][:50]}..." for r in rows)
    await update.message.reply_text("Últimos:\n" + txt)

async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update):
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM schedules WHERE status = 'pending'")
    pend = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM history")
    hist = c.fetchone()[0]
    conn.close()
    await update.message.reply_text(f"Pendentes: {pend}\nHistórico: {hist}\nAdmin ID: {ADMIN_ID or 'não configurado'}")

async def restaurar_agendamentos(app: Application):
    rows = load_pending()
    for sid, horario_str, file_id, tipo, texto in rows:
        horario = datetime.fromisoformat(horario_str)
        data = {"file_id": file_id, "tipo": tipo, "texto": texto}
        segundos = (horario - agora()).total_seconds()
        if segundos < -300:
            update_status(sid, "missed")
            continue

        async def job(sid=sid, data=data, horario=horario):
            await asyncio.sleep(max(10, segundos))
            await executar_post(app, data, sid, horario)

        asyncio.create_task(job())
    print(f"Restaurados {len(rows)} agendamentos.")

def main():
    init_db()
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("id", cmd_id))
    app.add_handler(CommandHandler("agendados", cmd_agendados))
    app.add_handler(CommandHandler("cancelar", cmd_cancelar))
    app.add_handler(CommandHandler("cancelartudo", cmd_cancelartudo))
    app.add_handler(CommandHandler("historico", cmd_historico))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(MessageHandler(filters.PHOTO | filters.VIDEO, receber_midia))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receber_texto))

    app.post_init = restaurar_agendamentos
    print("Bot iniciando...")
    app.run_polling()

if __name__ == "__main__":
    main()
