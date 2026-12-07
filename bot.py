import telebot
import os
from dotenv import load_dotenv

# Загрузка токена из файла .env
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

# Проверка наличия токена
if not TOKEN:
    raise ValueError("Токен бота не найден")

# Создание бота
bot = telebot.TeleBot(TOKEN)

# Обработка команды /start
@bot.message_handler(commands=['start'])
def start(message):
    bot.send_message(
        message.chat.id,
        "Привет! Я бот-помощник первокурсника МГТУ "
        "им. Н. Э. Баумана.\n"
        "Напиши мне свой вопрос!"
    )

# Обработка текстовых сообщений
@bot.message_handler(content_types=['text'])
def handle_text(message):
    bot.send_message(
        message.chat.id,
        "Твоё сообщение получено: " + message.text
    )

# Запуск бота
print("Бот запущен")
bot.infinity_polling()
