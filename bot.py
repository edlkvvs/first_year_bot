
import telebot
import os
from dotenv import load_dotenv
from knowledge_base import knowledge_base, find_answer
from gigachat_api import ask_gigachat

# Загрузка токена Telegram
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

# Проверка токена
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

    # Поиск ответа с помощью GigaChat
    try:
        number = ask_gigachat(message.text)

    # Запасное поведение при ошибке нейросети
    except Exception:
        number = find_answer(message.text)

        bot.send_message(
            message.chat.id,
            "Нейросеть временно недоступна. "
            "Использую обычный поиск по базе знаний."
        )

    # Если ответ не найден
    if number is None:
        bot.send_message(
            message.chat.id,
            "К сожалению, я не знаю ответа на этот вопрос."
        )

    # Если ответ найден
    else:
        answer = knowledge_base[number][1]
        bot.send_message(message.chat.id, answer)

        # Отправка карты учебных корпусов
        if number == 2:
            map_path = os.path.join(
                os.path.dirname(__file__),
                "images",
                "campus_map.jpg"
            )

            try:
                with open(map_path, "rb") as photo:
                    bot.send_photo(
                        message.chat.id,
                        photo,
                        caption="Карта учебных корпусов МГТУ"
                    )

            except FileNotFoundError:
                bot.send_message(
                    message.chat.id,
                    "К сожалению, карта корпусов "
                    "сейчас недоступна."
                )


# Запуск бота
print("Бот запущен")
bot.infinity_polling()

