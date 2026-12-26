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

def gerar_texto(link):
    tempos = ["15 MIN", "20 MIN", "25 MIN", "30 MIN", "40 MIN", "45 MIN", "1H"]
    tempo = random.choice(tempos)

    jogadores = random.randint(180, 420)
    variacao = random.choice(["subindo", "oscilando", "aumentando", "em alta"])

    titulos = [
        f"🔥 {tempo} • AO VIVO",
        f"🚨 {tempo} RESTANTES",
        f"💥 JANELA ABERTA • {tempo}",
        f"⚡ {tempo} • MELHOR MOMENTO",
        f"🎯 {tempo} • PICO AGORA",
    ]

    linhas = [
        f"Usuários jogando: {jogadores} ({variacao})",
        f"{jogadores} pessoas nesse link agora",
        f"Pico de {jogadores} usuários ativos",
        f"Movimento forte • {jogadores} online",
    ]

    chamadas = [
        "Esse horário tá pagando diferente.",
        "Não é todo dia que abre assim.",
        "Quem entrou agora tá saindo na frente.",
        "O movimento tá forte nesse momento.",
        "Janela curta e movimento alto.",
        "Tá rolando agora. Depois muda.",
        "Melhor entrada do horário.",
    ]

    finais = [
        "Entra enquanto a janela tá aberta.",
        "Testa agora antes de fechar.",
        "Aproveita o pico.",
        "Entra e confere.",
        "Não deixa passar.",
    ]

    texto = (
        f"{random.choice(titulos)}\n\n"
        f"{random.choice(linhas)}\n"
        f"{random.choice(chamadas)}\n\n"
        f"{random.choice(finais)}\n\n"
        f"👉 {link}"
    )
    return texto

pending = {}

def agora_brasil():
    return datetime.now(FUSO)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Manda uma foto ou vídeo com o link na legenda.")

async def receber_midia(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg.caption:
        await msg.reply_text("Manda o link na legenda da foto/vídeo.")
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
        await msg.reply_text("Manda foto ou vídeo.")
        return

    user_id = update.effective_user.id
    pending[user_id] = {
        "file_id": file_id,
        "tipo": tipo,
        "link": msg.caption.strip()
    }

    keyboard = [
        [InlineKeyboardButton("🎲 Horário Aleatório (Madrugada)", callback_data="random")],
        [InlineKeyboardButton("🕐 Horário Manual", callback_data="manual")]
    ]
    await msg.reply_text("Como quer agendar?", reply_markup=InlineKeyboardMarkup(keyboard))

async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    if user_id not in pending:
        await query.edit_message_text("Manda a mídia de novo.")
        return

    data = pending[user_id]

    if query.data == "random":
        await agendar_random(query, context, data)
        del pending[user_id]
    elif query.data == "manual":
        await query.edit_message_text("Manda o horário no formato HH:MM (ex: 02:30)")
        context.user_data["waiting_time"] = data

async def receber_horario(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if "waiting_time" not in context.user_data:
        return

    texto = update.message.text.strip()
    try:
        hora, minuto = map(int, texto.split(":"))
        if not (0 <= hora <= 23 and 0 <= minuto <= 59):
            raise ValueError
    except:
        await update.message.reply_text("Formato inválido. Use HH:MM (ex: 02:47)")
        return

    data = context.user_data["waiting_time"]
    agora = agora_brasil()
    horario = agora.replace(hour=hora, minute=minuto, second=random.randint(0,59), microsecond=0)
    if horario <= agora:
        horario += timedelta(days=1)

    await agendar(update, context, data, horario)
    del context.user_data["waiting_time"]

async def agendar_random(query, context, data):
    agora = agora_brasil()
    hora = random.randint(1, 5)
    minuto = random.randint(0, 59)
    segundo = random.randint(0, 59)
    horario = agora.replace(hour=hora, minute=minuto, second=segundo, microsecond=0)
    if horario <= agora:
        horario += timedelta(days=1)
    await agendar(query, context, data, horario)

async def agendar(source, context, data, horario):
    link = data["link"]
    texto = gerar_texto(link)
    file_id = data["file_id"]
    tipo = data["tipo"]

    segundos = (horario - agora_brasil()).total_seconds()

    async def postar():
        await asyncio.sleep(max(0, segundos))
        try:
            if tipo == "photo":
                await context.bot.send_photo(chat_id=CANAL, photo=file_id, caption=texto)
            else:
                await context.bot.send_video(chat_id=CANAL, video=file_id, caption=texto)
        except Exception as e:
            print(f"Erro: {e}")

    asyncio.create_task(postar())

    msg = f"✅ Agendado para {horario.strftime('%d/%m às %H:%M:%S')} (horário de Brasília)"
    if hasattr(source, "edit_message_text"):
        await source.edit_message_text(msg)
    else:
        await source.message.reply_text(msg)

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.PHOTO | filters.VIDEO, receber_midia))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receber_horario))
    print("Bot online...")
    app.run_polling()

if __name__ == "__main__":
    main()
