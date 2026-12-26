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

def agora_brasil():
    return datetime.now(FUSO)

def gerar_texto(link):
    tempos = ["15 MIN", "20 MIN", "25 MIN", "30 MIN", "40 MIN", "45 MIN"]
    tempo = random.choice(tempos)
    jogadores = random.randint(190, 380)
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
        f"📈 {jogadores} usuários • {var}",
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

    return (
        f"{random.choice(titulos)}\n\n"
        f"{random.choice(linhas)}\n"
        f"{random.choice(chamadas)}\n\n"
        f"{random.choice(finais)}\n\n"
        f"👉 {link}"
    )

def gerar_horario_aleatorio():
    agora = agora_brasil()
    tentativas = 0
    while tentativas < 20:
        hora = random.randint(1, 4)
        minuto = random.randint(0, 59)
        segundo = random.randint(0, 59)
        horario = agora.replace(hour=hora, minute=minuto, second=segundo, microsecond=0)
        if horario <= agora:
            horario += timedelta(days=1)

        muito_perto = False
        for ag in agendamentos:
            diff = abs((ag["horario"] - horario).total_seconds())
            if diff < 40 * 60:
                muito_perto = True
                break
        if not muito_perto:
            return horario
        tentativas += 1
    return horario

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Manda uma foto ou vídeo com o link na legenda.\n\n"
        "Comandos:\n"
        "/agendados - ver o que tá marcado\n"
        "/cancelar - cancela o último\n"
        "/historico - últimos posts"
    )

async def receber_midia(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg.caption:
        await msg.reply_text("Manda o link na legenda.")
        return

    file_id = None
    tipo = None
    if msg.photo:
        file_id = msg.photo[-1].file_id
        tipo = "photo"
    elif msg.video:
        file_id = msg.video.file_id
        tipo = "video"
    else:
        return

    user_id = update.effective_user.id
    link = msg.caption.strip()
    texto = gerar_texto(link)

    pending[user_id] = {
        "file_id": file_id,
        "tipo": tipo,
        "link": link,
        "texto": texto
    }

    keyboard = [
        [InlineKeyboardButton("🎲 Agendar Aleatório", callback_data="random")],
        [InlineKeyboardButton("🕐 Horário Manual", callback_data="manual")],
        [InlineKeyboardButton("⚡ Postar Agora", callback_data="agora")],
        [InlineKeyboardButton("❌ Cancelar", callback_data="cancel")]
    ]
    await msg.reply_text(
        f"Texto gerado:\n\n{texto}\n\nO que quer fazer?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    if user_id not in pending:
        await query.edit_message_text("Manda a mídia de novo.")
        return

    data = pending.pop(user_id)

    if query.data == "cancel":
        await query.edit_message_text("Cancelado.")
        return

    if query.data == "agora":
        await postar_agora(query, context, data)
        return

    if query.data == "random":
        horario = gerar_horario_aleatorio()
        await criar_agendamento(query, context, data, horario)
        return

    if query.data == "manual":
        pending[user_id] = data
        await query.edit_message_text("Manda o horário no formato HH:MM (ex: 02:47)")
        context.user_data["waiting"] = True

async def receber_horario(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("waiting"):
        return

    user_id = update.effective_user.id
    if user_id not in pending:
        return

    texto = update.message.text.strip()
    try:
        h, m = map(int, texto.split(":"))
        if not (0 <= h <= 23 and 0 <= m <= 59):
            raise ValueError
    except:
        await update.message.reply_text("Formato inválido. Use HH:MM")
        return

    data = pending.pop(user_id)
    agora = agora_brasil()
    horario = agora.replace(hour=h, minute=m, second=random.randint(0,59), microsecond=0)
    if horario <= agora:
        horario += timedelta(days=1)

    await criar_agendamento(update, context, data, horario)
    context.user_data["waiting"] = False

async def criar_agendamento(source, context, data, horario):
    ag = {
        "horario": horario,
        "data": data,
        "task": None
    }
    agendamentos.append(ag)

    segundos = (horario - agora_brasil()).total_seconds()

    async def job():
        await asyncio.sleep(max(0, segundos))
        await executar_post(context, data)
        if ag in agendamentos:
            agendamentos.remove(ag)

    ag["task"] = asyncio.create_task(job())

    msg = f"✅ Agendado para {horario.strftime('%d/%m às %H:%M:%S')}"
    if hasattr(source, "edit_message_text"):
        await source.edit_message_text(msg)
    else:
        await source.message.reply_text(msg)

async def postar_agora(query, context, data):
    await query.edit_message_text("Postando agora...")
    await executar_post(context, data)
    await query.message.reply_text("✅ Postado.")

async def executar_post(context, data):
    texto = data["texto"]
    file_id = data["file_id"]
    tipo = data["tipo"]
    try:
        if tipo == "photo":
            await context.bot.send_photo(chat_id=CANAL, photo=file_id, caption=texto)
        else:
            await context.bot.send_video(chat_id=CANAL, video=file_id, caption=texto)
        historico.append({"hora": agora_brasil(), "texto": texto[:100]})
        if len(historico) > 20:
            historico.pop(0)
    except Exception as e:
        print(f"Erro ao postar: {e}")

async def cmd_agendados(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not agendamentos:
        await update.message.reply_text("Nenhum agendamento.")
        return
    linhas = []
    for i, ag in enumerate(agendamentos, 1):
        h = ag["horario"].strftime("%d/%m %H:%M")
        linhas.append(f"{i}. {h}")
    await update.message.reply_text("Agendados:\n" + "\n".join(linhas))

async def cmd_cancelar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not agendamentos:
        await update.message.reply_text("Nada pra cancelar.")
        return
    ag = agendamentos.pop()
    if ag["task"]:
        ag["task"].cancel()
    await update.message.reply_text("Último agendamento cancelado.")

async def cmd_historico(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not historico:
        await update.message.reply_text("Nenhum post ainda.")
        return
    linhas = []
    for h in historico[-10:]:
        linhas.append(f"{h['hora'].strftime('%d/%m %H:%M')} - {h['texto'][:60]}...")
    await update.message.reply_text("Últimos posts:\n" + "\n".join(linhas))

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("agendados", cmd_agendados))
    app.add_handler(CommandHandler("cancelar", cmd_cancelar))
    app.add_handler(CommandHandler("historico", cmd_historico))
    app.add_handler(MessageHandler(filters.PHOTO | filters.VIDEO, receber_midia))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receber_horario))
    print("Bot online...")
    app.run_polling()

if __name__ == "__main__":
    main()
