
import telebot
import os
from dotenv import load_dotenv
from knowledge_base import knowledge_base, find_answer
from gigachat_api import ask_gigachat
from event_log import create_case_id, log_event, get_statistics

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


# Обработка команды /report
@bot.message_handler(commands=['report'])
def report(message):

    # Получение статистики
    statistics = get_statistics()

    # Проверка возможности чтения журнала
    if statistics is None:

        bot.send_message(
            message.chat.id,
            "Не удалось прочитать журнал событий. "
            "Попробуй позже."
        )

        return

    # Получение словарей категорий и результатов
    cat = statistics["categories"]
    res = statistics["results"]

    # Формирование текста отчёта
    text = "📊 Отчёт о работе бота\n\n"

    text += (
        f"Всего обработано обращений: "
        f"{statistics['total']}\n\n"
    )

    text += "Категории обращений:\n"

    text += f"Обычные вопросы: {cat['Обычный вопрос']}\n"
    text += f"Заявки: {cat['Заявка']}\n"
    text += f"Жалобы: {cat['Жалоба']}\n"

    text += (
        f"Непонятные вопросы или вне темы: "
        f"{cat['Непонятный вопрос или вопрос вне темы']}\n"
    )

    if cat["Не определена"] > 0:
        text += (
            f"Категория не определена: "
            f"{cat['Не определена']}\n"
        )

    text += "\nРезультаты обработки:\n"

    text += f"Ответы из базы знаний: {res['answered']}\n"
    text += f"Направления к сотруднику: {res['escalated']}\n"
    text += f"Отказы: {res['refused']}\n"
    text += f"Ошибки обработки: {res['error']}\n"

    text += "\nРабота нейросети:\n"

    text += (
        f"Сбои GigaChat: "
        f"{statistics['gigachat_errors']}\n"
    )

    text += (
        f"Запуски запасного алгоритма: "
        f"{statistics['fallback_count']}\n"
    )

    text += (
        f"\nПропущено повреждённых записей: "
        f"{statistics['damaged_records']}"
    )

    # Если завершённых обращений пока нет
    if statistics["total"] == 0:
        text += "\n\nЗавершённых обращений пока нет."

    # Отправка отчёта
    bot.send_message(message.chat.id, text)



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
        return True

    except FileNotFoundError:
        bot.send_message(
            chat_id,
            "К сожалению, карта корпусов сейчас недоступна."
        )
        return False
    
# Обработка текстовых сообщений
@bot.message_handler(content_types=['text'])
def handle_text(message):

    chat_id = message.chat.id
    question = message.text

    # Создание уникального номера обращения
    case_id = create_case_id()

    category_name = None
    final_result = "error"

    # Получение сообщения
    log_event(case_id, "message_received")

    try:

        # Проверка пустого сообщения
        if not question.strip():

            category_name = categories[4]

            log_event(
                case_id,
                "classification_completed",
                category_name,
                "success"
            )

            bot.send_message(
                chat_id,
                "Пожалуйста, напиши свой вопрос."
            )

            final_result = "refused"

            log_event(
                case_id,
                "answer_refused",
                category_name,
                final_result
            )

            return

        # Начало обработки нейросетью
        log_event(case_id, "gigachat_started")

        try:
            category, number, escalation = ask_gigachat(question)

        # Запасное поведение при ошибке нейросети
        except Exception:

            log_event(
                case_id,
                "gigachat_error",
                result="error"
            )

            log_event(case_id, "fallback_started")

            category, number, escalation = fallback(question)

            log_event(
                case_id,
                "fallback_completed",
                categories[category],
                "success"
            )

            bot.send_message(
                chat_id,
                "Нейросеть временно недоступна. "
                "Использую обычный поиск по базе знаний."
            )

        # Получение названия категории
        category_name = categories[category]

        # Завершение классификации
        log_event(
            case_id,
            "classification_completed",
            category_name,
            "success"
        )

        # Вывод результатов в консоль
        print("Категория:", category_name)
        print("Номер записи:", number)
        print("Требуется сотрудник:", escalation)

        # Если требуется участие сотрудника
        if escalation == 1:

            send_to_employee(chat_id, category)

            final_result = "escalated"

            log_event(
                case_id,
                "escalation_required",
                category_name,
                final_result
            )

        # Если найден ответ в базе знаний
        elif category == 1 and number in knowledge_base:

            answer = knowledge_base[number][1]
            bot.send_message(chat_id, answer)

            final_result = "answered"

            log_event(
                case_id,
                "answer_sent",
                category_name,
                final_result
            )

            # Отправка карты учебных корпусов
            if number == 2:

                if send_map(chat_id):

                    log_event(
                        case_id,
                        "map_sent",
                        category_name,
                        "success"
                    )

                else:

                    log_event(
                        case_id,
                        "map_unavailable",
                        category_name,
                        "error"
                    )

        # Если ответ отсутствует
        else:

            bot.send_message(
                chat_id,
                "К сожалению, я не знаю ответа на этот вопрос "
                "или он не относится к моей теме.\n"
                "Попробуй задать вопрос об учебе "
                "или университетской жизни."
            )

            final_result = "refused"

            log_event(
                case_id,
                "answer_refused",
                category_name,
                final_result
            )

    # Ошибка обработки обращения
    except Exception:

        final_result = "error"

        log_event(
            case_id,
            "processing_error",
            category_name,
            "error"
        )

        print("Ошибка обработки обращения")

        try:
            bot.send_message(
                chat_id,
                "Произошла техническая ошибка. "
                "Попробуй задать вопрос позже."
            )

        except Exception:
            print("Не удалось отправить сообщение об ошибке")

    # Завершение обработки обращения
    finally:

        log_event(
            case_id,
            "case_completed",
            category_name,
            final_result
        )

# Запуск бота
print("Бот запущен")
bot.infinity_polling()
