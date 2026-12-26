import random
import asyncio
import os
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

TOKEN = os.getenv("TOKEN")
CANAL = "@melhorfabr"

if not TOKEN:
    raise ValueError("TOKEN não encontrado! Configure a variável TOKEN no Railway.")

textos = [
    "🚨🔥 SÓ POR 20 MINUTOS 🔥🚨\n\nEsse link tá pagando demais agora.\n\nMelhor horário ativo. Entra antes de acabar.\n\n👉 {link}",
    "🚨🔥 SÓ POR 30 MINUTOS 🔥🚨\n\nEsse link tá pagando demais agora.\n\nMelhor horário ativo. Entra antes de acabar.\n\n👉 {link}",
    "🚨🔥 SÓ POR 1 HORA 🔥🚨\n\nEsse link tá pagando demais agora.\n\nMelhor horário ativo. Entra antes de acabar.\n\n👉 {link}",
    "💥💸 SÓ POR 20 MINUTOS 💸💥\n\nTá pagando muito nesse horário.\n\nEntra agora, depois pode mudar.\n\n👉 {link}",
    "⏰🔥 SÓ POR 30 MINUTOS 🔥⏰\n\nMelhor horário do dia ligado.\n\nQuem entrar agora aproveita mais.\n\n👉 {link}",
    "🚀💰 SÓ POR 15 MINUTOS 💰🚀\n\nPAGANDO DEMAIS agora.\n\nNão enrola. Entra e testa.\n\n👉 {link}",
]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Manda uma foto com o link na legenda que eu agendo na madrugada.")

async def receber_foto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.photo or not update.message.caption:
        await update.message.reply_text("Manda a foto com o link na legenda.")
        return

    link = update.message.caption.strip()
    texto = random.choice(textos).format(link=link)
    file_id = update.message.photo[-1].file_id

    agora = datetime.now()
    hora = random.randint(1, 5)
    minuto = random.randint(0, 59)
    segundo = random.randint(0, 59)
    horario = agora.replace(hour=hora, minute=minuto, second=segundo, microsecond=0)
    if horario <= agora:
        horario += timedelta(days=1)

    segundos = (horario - agora).total_seconds()

    async def postar():
        await asyncio.sleep(segundos)
        try:
            await context.bot.send_photo(chat_id=CANAL, photo=file_id, caption=texto)
        except Exception as e:
            print(f"Erro ao postar: {e}")

    asyncio.create_task(postar())
    await update.message.reply_text(
        f"✅ Agendado para {horario.strftime('%d/%m às %H:%M:%S')}"
    )

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.PHOTO, receber_foto))
    print("Bot online...")
    app.run_polling()

if __name__ == "__main__":
    main()
