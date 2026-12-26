import random
import asyncio
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

TOKEN = os.getenv("TOKEN")
CANAL = "@melhorfabr"
FUSO = ZoneInfo("America/Sao_Paulo")

if not TOKEN:
    raise ValueError("TOKEN não encontrado!")

agendamentos = []
historico = []
pending = {}
auto_sessions = {}

def agora_brasil():
    return datetime.now(FUSO)

def gerar_texto_normal(link):
    tempos = ["15 MIN", "20 MIN", "25 MIN", "30 MIN", "40 MIN", "45 MIN"]
    tempo = random.choice(tempos)
    jogadores = random.randint(190, 380)
    entraram = random.randint(25, 70)
    minutos = random.randint(4, 12)
    variacoes = ["subindo", "oscilando", "em alta", "subindo rápido"]
    var = random.choice(variacoes)

    titulos = [
        f"🚨💀 {tempo} • NÃO DORME 💀🚨",
        f"⚠️💣 {tempo} RESTANTES 💣⚠️",
        f"🔥💀 {tempo} • JANELA CURTA 💀🔥",
        f"⚡🚨 {tempo} • PICO AGORA 🚨⚡",
    ]

    linhas = [
        f"👥 {jogadores} usuários agora ({var})",
        f"🔥 {jogadores} pessoas nesse link agora",
        f"⚡ {entraram} pessoas entraram nos últimos {minutos} min",
        f"📉 Fora desse horário o movimento cai",
    ]

    chamadas = [
        "Quem enrolar pega o pico já passado.",
        "Não é todo dia que abre assim.",
        "Movimento forte nesse horário.",
        "Janela curta pra caralho.",
        "Tá pagando diferente agora.",
    ]

    finais = [
        "Entra enquanto ainda tá aberto.",
        "Entra ou fica de fora.",
        "Não fica olhando. Entra.",
        "Aproveita antes de fechar.",
    ]

    extras = random.sample(linhas, k=random.randint(2, 3))

    return (
        f"{random.choice(titulos)}\n\n"
        + "\n".join(extras) + "\n\n"
        f"{random.choice(chamadas)}\n"
        f"{random.choice(finais)}\n\n"
        f"👉 {link}"
    )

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
    agora = agora_brasil()
    for _ in range(25):
        h = random.randint(1, 4)
        m = random.randint(0, 59)
        s = random.randint(0, 59)
        horario = agora.replace(hour=h, minute=m, second=s, microsecond=0)
        if horario <= agora:
            horario += timedelta(days=1)
        if not any(abs((a["horario"] - horario).total_seconds()) < 2400 for a in agendamentos):
            return horario
    return horario

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Manda uma foto ou vídeo com o link na legenda.")

async def receber_midia(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    user_id = update.effective_user.id

    if user_id in auto_sessions:
        return

    if not msg.caption:
        await msg.reply_text("Coloca o link na legenda.")
        return

    file_id = msg.photo[-1].file_id if msg.photo else msg.video.file_id
    tipo = "photo" if msg.photo else "video"
    link = msg.caption.strip()
    texto = gerar_texto_normal(link)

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
    user_id = update.effective_user.id
    if user_id not in auto_sessions:
        return

    texto = update.message.text or ""
    links = [l.strip() for l in texto.replace("\n", " ").split() if l.strip().startswith(("http://", "https://"))]

    if not links:
        await update.message.reply_text("Nenhum link válido.")
        return

    sess = auto_sessions[user_id]
    adicionados = 0
    for link in links:
        if len(sess["links"]) >= 5:
            break
        if link not in sess["links"]:
            sess["links"].append(link)
            adicionados += 1

    keyboard = [[InlineKeyboardButton("✅ Pronto", callback_data="auto_pronto")]]
    await update.message.reply_text(
        f"✅ {adicionados} link(s) adicionado(s). Total: {len(sess['links'])}/5\nManda mais ou clica em Pronto.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data

    if data == "auto_pronto":
        await mostrar_preview(query, user_id, context)
        return
    if data == "auto_confirm":
        await confirmar_auto(query, user_id, context)
        return
    if data in ("auto_cancel", "cancel"):
        pending.pop(user_id, None)
        auto_sessions.pop(user_id, None)
        await query.edit_message_text("Cancelado.")
        return

    if user_id not in pending:
        await query.edit_message_text("Manda a mídia novamente.")
        return

    pdata = pending[user_id]

    if data == "auto":
        auto_sessions[user_id] = {"file_id": pdata["file_id"], "tipo": pdata["tipo"], "links": []}
        pending.pop(user_id, None)
        await query.edit_message_text("Modo Automatizado ativado.\n\nManda até 5 links (pode mandar vários juntos).\nQuando terminar, clica em Pronto.")
        return

    pending.pop(user_id, None)

    if data == "agora":
        await executar_post(context, pdata)
        await query.edit_message_text("✅ Postado.")
    elif data == "random":
        await criar_agendamento(query, context, pdata, gerar_horario())
    elif data == "manual":
        pending[user_id] = pdata
        context.user_data["waiting"] = user_id
        await query.edit_message_text("Manda o horário no formato HH:MM")

async def mostrar_preview(query, user_id, context):
    sess = auto_sessions.get(user_id)
    if not sess or not sess["links"]:
        await query.edit_message_text("Nenhum link.")
        return

    preview = "📋 PREVIEW:\n\n"
    horarios = []
    for i, link in enumerate(sess["links"], 1):
        h = gerar_horario()
        horarios.append(h)
        txt = gerar_texto_auto(link)
        preview += f"{i}. {h.strftime('%H:%M')}\n{txt[:100]}...\n\n"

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
            "texto": gerar_texto_auto(link)
        }
        await criar_agendamento(query, context, data, h, silencioso=True)

    auto_sessions.pop(user_id, None)
    await query.edit_message_text(f"✅ {len(sess['links'])} posts agendados!")

async def receber_horario(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = context.user_data.get("waiting")
    if not user_id or user_id not in pending:
        return
    try:
        h, m = map(int, update.message.text.strip().split(":"))
    except:
        await update.message.reply_text("Use HH:MM")
        return

    pdata = pending.pop(user_id)
    agora = agora_brasil()
    horario = agora.replace(hour=h, minute=m, second=random.randint(0, 59), microsecond=0)
    if horario <= agora:
        horario += timedelta(days=1)
    await criar_agendamento(update, context, pdata, horario)
    context.user_data["waiting"] = None

async def criar_agendamento(source, context, data, horario, silencioso=False):
    ag = {"horario": horario, "data": data, "task": None}
    agendamentos.append(ag)
    segundos = (horario - agora_brasil()).total_seconds()

    async def job():
        await asyncio.sleep(max(0, segundos))
        await executar_post(context, data)
        if ag in agendamentos:
            agendamentos.remove(ag)

    ag["task"] = asyncio.create_task(job())
    if not silencioso:
        msg = f"✅ Agendado para {horario.strftime('%d/%m %H:%M')}"
        if hasattr(source, "message"):
            await source.message.reply_text(msg)

async def executar_post(context, data):
    try:
        if data["tipo"] == "photo":
            await context.bot.send_photo(CANAL, data["file_id"], caption=data["texto"])
        else:
            await context.bot.send_video(CANAL, data["file_id"], caption=data["texto"])
    except Exception as e:
        print(e)

async def cmd_agendados(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not agendamentos:
        await update.message.reply_text("Nenhum.")
        return
    txt = "\n".join(f"{i}. {a['horario'].strftime('%d/%m %H:%M')}" for i, a in enumerate(agendamentos, 1))
    await update.message.reply_text(txt)

async def cmd_cancelar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if agendamentos:
        ag = agendamentos.pop()
        if ag.get("task"):
            ag["task"].cancel()
        await update.message.reply_text("Cancelado.")
    else:
        await update.message.reply_text("Nada.")

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("agendados", cmd_agendados))
    app.add_handler(CommandHandler("cancelar", cmd_cancelar))
    app.add_handler(MessageHandler(filters.PHOTO | filters.VIDEO, receber_midia))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receber_texto))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receber_horario))
    app.run_polling()

if __name__ == "__main__":
    main()
