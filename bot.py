
import telebot
import os
from dotenv import load_dotenv
from knowledge_base import knowledge_base, find_answer
from gigachat_api import ask_gigachat
from event_log import create_case_id, log_event, get_statistics
from telebot import types
from threading import Lock

# Загрузка токена Telegram
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

EMPLOYEE_CHAT_ID = os.getenv("EMPLOYEE_CHAT_ID")

# Проверка токена
if not TOKEN:
    raise ValueError("Токен бота не найден")

# Создание бота
bot = telebot.TeleBot(TOKEN)

# Обращения, ожидающие согласия пользователя
pending_requests = {}

# Защита от одновременного изменения словаря
pending_lock = Lock()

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


# Запрос согласия на передачу обращения
def send_to_employee(message, category, case_id):

    chat_id = message.chat.id
    category_name = categories[category]

    # Создание кнопок
    keyboard = types.InlineKeyboardMarkup()

    yes_button = types.InlineKeyboardButton(
        "Согласен на передачу",
        callback_data="yes:" + case_id
    )

    no_button = types.InlineKeyboardButton(
        "Отказаться",
        callback_data="no:" + case_id
    )

    keyboard.add(yes_button)
    keyboard.add(no_button)

    # Временное сохранение обращения
    with pending_lock:

        pending_requests[case_id] = {
            "chat_id": chat_id,
            "user_id": message.from_user.id,
            "category": category,
            "question": message.text
        }

    try:

        log_event(
            case_id,
            "consent_requested",
            category_name
        )

        bot.send_message(
            chat_id,
            "Для решения твоего обращения требуется "
            "помощь сотрудника университета.\n\n"
            "Согласен ли ты передать номер обращения, "
            "категорию и текст сообщения на тестовый "
            "аккаунт сотрудника?\n\n"
            "Имя, username и Telegram ID не передаются.\n"
            "Не подтверждай отправку, если в тексте "
            "есть личные данные.",
            reply_markup=keyboard
        )

    except Exception:

        # Удаление обращения при ошибке
        with pending_lock:
            pending_requests.pop(case_id, None)

        raise

@bot.callback_query_handler(
    func=lambda call: call.data and (
        call.data.startswith("yes:")
        or call.data.startswith("no:")
    )
)
def handle_consent(call):
    decision, case_id = call.data.split(":", 1)

    with pending_lock:
        request = pending_requests.get(case_id)

        if request is not None:
            if (
                call.from_user.id != request["user_id"]
                or call.message is None
                or call.message.chat.id != request["chat_id"]
            ):
                request = None
            else:
                pending_requests.pop(case_id)

    if request is None:
        bot.answer_callback_query(
            call.id,
            "Обращение уже обработано или недоступно."
        )
        return

    chat_id = request["chat_id"]
    category_name = categories[request["category"]]
    final_result = "error"

    try:
        if decision == "no":
            final_result = "refused"

            log_event(
                case_id, "consent_refused",
                category_name, final_result
            )

            response = (
                "Передача отменена. "
                "Ты можешь обратиться к сотруднику самостоятельно."
            )

        else:
            log_event(
                case_id, "consent_received",
                category_name, "success"
            )

            employee_text = (
                f"Новое обращение\n\n"
                f"Номер: {case_id}\n"
                f"Категория: {category_name}\n\n"
                f"Текст обращения:\n{request['question']}"
            )

            log_event(
                case_id, "transfer_started",
                category_name
            )

            try:
                bot.send_message(
                    int(EMPLOYEE_CHAT_ID),
                    employee_text
                )

            except Exception:
                final_result = "error"

                log_event(
                    case_id, "transfer_failed",
                    category_name, final_result
                )

                response = (
                    "Не удалось передать обращение. "
                    "Пожалуйста, обратись к сотруднику самостоятельно."
                )

            else:
                final_result = "escalated"

                log_event(
                    case_id, "transfer_completed",
                    category_name, final_result
                )

                response = (
                    "Твоё обращение отправлено "
                    "на тестовый аккаунт сотрудника."
                )

        try:
            bot.send_message(chat_id, response)

        except Exception:
            log_event(
                case_id, "notification_error",
                category_name, "error"
            )

    finally:
        log_event(
            case_id, "case_completed",
            category_name, final_result
        )

        try:
            bot.answer_callback_query(call.id)

            bot.edit_message_reply_markup(
                chat_id=chat_id,
                message_id=call.message.message_id,
                reply_markup=None
            )
        except Exception:
            pass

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

    waiting_for_consent = False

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
            log_event(case_id, "escalation_required", category_name)
            waiting_for_consent = True

            try:
                send_to_employee(message, category, case_id)
            except Exception:
                waiting_for_consent = False
                raise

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
        if not waiting_for_consent:
            log_event(case_id, "case_completed", category_name, final_result)
 
# Запуск бота
print("Бот запущен")
bot.infinity_polling()
