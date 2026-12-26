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
auto_mode = {}  # user_id: list of posts

def agora_brasil():
    return datetime.now(FUSO)

def gerar_texto_agressivo(link):
    jogadores = random.randint(190, 380)
    textos = [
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
    return random.choice(textos)

def gerar_horario_aleatorio():
    agora = agora_brasil()
    for _ in range(30):
        hora = random.randint(1, 4)
        minuto = random.randint(0, 59)
        segundo = random.randint(0, 59)
        horario = agora.replace(hour=hora, minute=minuto, second=segundo, microsecond=0)
        if horario <= agora:
            horario += timedelta(days=1)
        perto = any(abs((ag["horario"] - horario).total_seconds()) < 2400 for ag in agendamentos)
        if not perto:
            return horario
    return horario

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Modos:\n\n"
        "1. Manda foto/vídeo + link → escolhe o que fazer\n"
        "2. /auto → modo automatizado (vários posts)\n\n"
        "Comandos: /agendados /cancelar /historico /pronto"
    )

async def cmd_auto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    auto_mode[user_id] = []
    await update.message.reply_text(
        "Modo Automatizado ativado.\n\n"
        "Manda até 5 fotos/vídeos com o link na legenda.\n"
        "Quando terminar, manda /pronto"
    )

async def receber_midia(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    user_id = update.effective_user.id

    if not msg.caption:
        await msg.reply_text("Coloca o link na legenda.")
        return

    file_id = msg.photo[-1].file_id if msg.photo else msg.video.file_id
    tipo = "photo" if msg.photo else "video"
    link = msg.caption.strip()

    # Modo Automatizado
    if user_id in auto_mode:
        if len(auto_mode[user_id]) >= 5:
            await msg.reply_text("Máximo 5. Manda /pronto")
            return
        auto_mode[user_id].append({
            "file_id": file_id,
            "tipo": tipo,
            "link": link,
            "texto": gerar_texto_agressivo(link)
        })
        await msg.reply_text(f"✅ {len(auto_mode[user_id])}/5 adicionado. Manda mais ou /pronto")
        return

    # Modo normal
    texto = gerar_texto_agressivo(link)
    pending[user_id] = {"file_id": file_id, "tipo": tipo, "link": link, "texto": texto}
    keyboard = [
        [InlineKeyboardButton("🎲 Agendar Aleatório", callback_data="random")],
        [InlineKeyboardButton("🕐 Manual", callback_data="manual")],
        [InlineKeyboardButton("⚡ Agora", callback_data="agora")],
        [InlineKeyboardButton("❌ Cancelar", callback_data="cancel")]
    ]
    await msg.reply_text(f"{texto}\n\nO que quer fazer?", reply_markup=InlineKeyboardMarkup(keyboard))

async def cmd_pronto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id not in auto_mode or not auto_mode[user_id]:
        await update.message.reply_text("Nada pra agendar. Usa /auto primeiro.")
        return

    posts = auto_mode[user_id]
    preview = "📋 PREVIEW:\n\n"
    horarios = []
    for i, p in enumerate(posts, 1):
        h = gerar_horario_aleatorio()
        horarios.append(h)
        preview += f"{i}. {h.strftime('%H:%M')} \n{p['texto'][:80]}...\n\n"

    context.user_data["auto_posts"] = posts
    context.user_data["auto_horarios"] = horarios

    keyboard = [
        [InlineKeyboardButton("✅ Confirmar", callback_data="auto_confirm")],
        [InlineKeyboardButton("❌ Cancelar", callback_data="auto_cancel")]
    ]
    await update.message.reply_text(preview, reply_markup=InlineKeyboardMarkup(keyboard))

async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data

    if data == "auto_cancel":
        auto_mode.pop(user_id, None)
        await query.edit_message_text("Cancelado.")
        return

    if data == "auto_confirm":
        posts = context.user_data.get("auto_posts", [])
        horarios = context.user_data.get("auto_horarios", [])
        for p, h in zip(posts, horarios):
            await criar_agendamento(query, context, p, h)
        auto_mode.pop(user_id, None)
        await query.edit_message_text(f"✅ {len(posts)} posts agendados!")
        return

    if user_id not in pending:
        return

    pdata = pending.pop(user_id)

    if data == "cancel":
        await query.edit_message_text("Cancelado.")
    elif data == "agora":
        await executar_post(context, pdata)
        await query.edit_message_text("✅ Postado.")
    elif data == "random":
        h = gerar_horario_aleatorio()
        await criar_agendamento(query, context, pdata, h)
    elif data == "manual":
        pending[user_id] = pdata
        context.user_data["waiting"] = True
        await query.edit_message_text("Manda o horário HH:MM")

async def receber_horario(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("waiting"):
        return
    user_id = update.effective_user.id
    if user_id not in pending:
        return
    try:
        h, m = map(int, update.message.text.strip().split(":"))
    except:
        await update.message.reply_text("Use HH:MM")
        return
    pdata = pending.pop(user_id)
    agora = agora_brasil()
    horario = agora.replace(hour=h, minute=m, second=random.randint(0,59), microsecond=0)
    if horario <= agora:
        horario += timedelta(days=1)
    await criar_agendamento(update, context, pdata, horario)
    context.user_data["waiting"] = False

async def criar_agendamento(source, context, data, horario):
    ag = {"horario": horario, "data": data, "task": None}
    agendamentos.append(ag)
    segundos = (horario - agora_brasil()).total_seconds()

    async def job():
        await asyncio.sleep(max(0, segundos))
        await executar_post(context, data)
        if ag in agendamentos:
            agendamentos.remove(ag)

    ag["task"] = asyncio.create_task(job())
    msg = f"✅ Agendado {horario.strftime('%d/%m %H:%M')}"
    if hasattr(source, "edit_message_text"):
        await source.message.reply_text(msg)
    else:
        await source.message.reply_text(msg)

async def executar_post(context, data):
    try:
        if data["tipo"] == "photo":
            await context.bot.send_photo(CANAL, data["file_id"], caption=data["texto"])
        else:
            await context.bot.send_video(CANAL, data["file_id"], caption=data["texto"])
        historico.append({"hora": agora_brasil(), "texto": data["texto"][:80]})
    except Exception as e:
        print(e)

async def cmd_agendados(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not agendamentos:
        await update.message.reply_text("Nenhum agendamento.")
        return
    txt = "\n".join(f"{i}. {a['horario'].strftime('%d/%m %H:%M')}" for i, a in enumerate(agendamentos, 1))
    await update.message.reply_text("Agendados:\n" + txt)

async def cmd_cancelar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if agendamentos:
        ag = agendamentos.pop()
        if ag["task"]:
            ag["task"].cancel()
        await update.message.reply_text("Último cancelado.")
    else:
        await update.message.reply_text("Nada pra cancelar.")

async def cmd_historico(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not historico:
        await update.message.reply_text("Vazio.")
        return
    txt = "\n".join(f"{h['hora'].strftime('%H:%M')} - {h['texto'][:50]}" for h in historico[-8:])
    await update.message.reply_text(txt)

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("auto", cmd_auto))
    app.add_handler(CommandHandler("pronto", cmd_pronto))
    app.add_handler(CommandHandler("agendados", cmd_agendados))
    app.add_handler(CommandHandler("cancelar", cmd_cancelar))
    app.add_handler(CommandHandler("historico", cmd_historico))
    app.add_handler(MessageHandler(filters.PHOTO | filters.VIDEO, receber_midia))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receber_horario))
    app.run_polling()

if __name__ == "__main__":
    main()
