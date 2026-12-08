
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

# Названия категорий
categories = {
    1: "Обычный вопрос",
    2: "Заявка",
    3: "Жалоба",
    4: "Непонятный вопрос или вопрос вне темы"
}


# Обработка команды /start
@bot.message_handler(commands=['start'])
def start(message):
    bot.send_message(
        message.chat.id,
        "Привет! Я бот-помощник первокурсника МГТУ "
        "им. Н. Э. Баумана.\n"
        "Напиши мне свой вопрос!\n"
        "Пожалуйста, не отправляй личные данные."
    )


# Сообщение о необходимости обращения к сотруднику
def send_to_employee(chat_id, category):

    if category == 3:
        text = (
            "Для рассмотрения жалобы необходимо обратиться "
            "к сотруднику университета, например в деканат ИБМ."
        )

    elif category == 2:
        text = (
            "Для решения твоей заявки необходимо обратиться "
            "к соответствующему сотруднику университета."
        )

    else:
        text = (
            "В моей базе знаний нет достаточной информации "
            "для решения этого вопроса или требуется "
            "индивидуальное рассмотрение.\n"
            "Рекомендую обратиться к сотруднику университета."
        )

    text += (
        "\n\nЯ не могу самостоятельно передать "
        "твое обращение сотруднику."
    )

    bot.send_message(chat_id, text)


# Запасной алгоритм при недоступности GigaChat
def fallback(question):

    text = question.lower().replace("ё", "е")

    # Проверка признаков жалобы
    complaint_words = [
        "жалоба",
        "жалобу",
        "пожаловаться",
        "несправедливо",
        "нарушение прав"
    ]

    for word in complaint_words:
        if word in text:
            return 3, 0, 1

    # Проверка признаков заявки
    request_words = [
        "хочу подать заявление",
        "подать заявку",
        "прошу оформить",
        "прошу перевести",
        "хочу восстановить",
        "прошу изменить"
    ]

    for word in request_words:
        if word in text:
            return 2, 0, 1

    # Обычный поиск по базе знаний
    number = find_answer(question)

    if number is not None:
        return 1, number, 0

    # Признаки вопроса об университете
    university_words = [
        "университет",
        "мгту",
        "бауман",
        "деканат",
        "преподавател",
        "общежити",
        "обучени",
        "факультет",
        "экзамен"
    ]

    for word in university_words:
        if word in text:
            return 1, 0, 1

    return 4, 0, 0


# Отправка карты учебных корпусов
def send_map(chat_id):

    map_path = os.path.join(
        os.path.dirname(__file__),
        "images",
        "campus_map.jpg"
    )

    try:
        with open(map_path, "rb") as photo:
            bot.send_photo(
                chat_id,
                photo,
                caption="Карта учебных корпусов МГТУ"
            )

    except FileNotFoundError:
        bot.send_message(
            chat_id,
            "К сожалению, карта корпусов сейчас недоступна."
        )


# Обработка текстовых сообщений
@bot.message_handler(content_types=['text'])
def handle_text(message):

    chat_id = message.chat.id
    question = message.text

    # Проверка пустого сообщения
    if not question.strip():
        bot.send_message(chat_id, "Пожалуйста, напиши свой вопрос.")
        return

    # Классификация и поиск ответа с помощью GigaChat
    try:
        category, number, escalation = ask_gigachat(question)
        
    # Запасное поведение при ошибке нейросети
    except Exception:
        category, number, escalation = fallback(question)

        bot.send_message(
            chat_id,
            "Нейросеть временно недоступна. "
            "Использую обычный поиск по базе знаний."
        )

    # Вывод категории в консоль для проверки
    print("Категория:", categories[category])
    print("Номер записи:", number)
    print("Требуется сотрудник:", escalation)

    # Если требуется участие сотрудника
    if escalation == 1:
        send_to_employee(chat_id, category)

    # Если это обычный вопрос и ответ найден
    elif category == 1 and number in knowledge_base:

        answer = knowledge_base[number][1]
        bot.send_message(chat_id, answer)

        # Отправка карты
        if number == 2:
            send_map(chat_id)

    # Если вопрос непонятен или не относится к теме
    else:
        bot.send_message(
            chat_id,
            "К сожалению, я не знаю ответа на этот вопрос "
            "или он не относится к моей теме.\n"
            "Попробуй задать вопрос об учебе "
            "или университетской жизни."
        )


# Запуск бота
print("Бот запущен")
bot.infinity_polling()
