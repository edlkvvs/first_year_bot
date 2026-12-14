
import json
import os
import uuid
import hashlib
from datetime import datetime, timezone
from threading import Lock

# Путь к файлу журнала
LOG_FILE = os.path.join(
    os.path.dirname(__file__),
    "events.jsonl"
)

# Блокировка для безопасной записи
log_lock = Lock()

# Начальное значение хэша
INITIAL_HASH = "0" * 64


# Создание уникального номера обращения
def create_case_id():
    return str(uuid.uuid4())

# Вычисление хэша записи
def calculate_hash(event):
    text = json.dumps(event, ensure_ascii=False, sort_keys=True)
    hash_value = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return hash_value

# Получение хэша последней записи
def get_last_hash():
    last_hash = INITIAL_HASH

    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r", encoding="utf-8") as file:
            for line in file:
                if line.strip():
                    event = json.loads(line)
                    last_hash = event["hash"]

    return last_hash

# Запись события в журнал
def log_event(case_id, activity, category=None, result=None):

    with log_lock:

        try:
            event = {
                "case_id": case_id,
                "activity": activity,
                "timestamp": datetime.now(
                    timezone.utc
                ).isoformat(timespec="milliseconds"),
                "category": category,
                "result": result,
                "prev_hash": get_last_hash()
            }

            event["hash"] = calculate_hash(event)

            with open(LOG_FILE, "a", encoding="utf-8") as file:
                file.write(
                    json.dumps(event, ensure_ascii=False) + "\n"
                )

        except (OSError, ValueError, KeyError, TypeError):
            print("Ошибка записи в журнал событий")


# Получение статистики из журнала событий
def get_statistics():

    statistics = {
        "total": 0,

        "categories": {
            "Обычный вопрос": 0,
            "Заявка": 0,
            "Жалоба": 0,
            "Непонятный вопрос или вопрос вне темы": 0,
            "Не определена": 0
        },

        "results": {
            "answered": 0,
            "escalated": 0,
            "refused": 0,
            "error": 0
        },

        "gigachat_errors": 0,
        "fallback_count": 0,
        "damaged_records": 0
    }

    # Множество уже учтённых обращений
    completed_cases = set()

    try:

        # Защита от одновременной записи в журнал
        with log_lock:

            with open(LOG_FILE, "r", encoding="utf-8") as file:

                for line in file:

                    # Пропуск пустых строк
                    if not line.strip():
                        continue

                    # Преобразование строки JSON в словарь
                    try:
                        event = json.loads(line)

                    except json.JSONDecodeError:
                        statistics["damaged_records"] += 1
                        continue

                    # Проверка структуры записи
                    if not isinstance(event, dict):
                        statistics["damaged_records"] += 1
                        continue

                    required_fields = [
                        "case_id",
                        "activity",
                        "timestamp",
                        "category",
                        "result"
                    ]

                    if not all(
                        field in event for field in required_fields
                    ):
                        statistics["damaged_records"] += 1
                        continue

                    case_id = event["case_id"]
                    activity = event["activity"]
                    category = event["category"]
                    result = event["result"]

                    # Проверка типов основных полей
                    if (
                        not isinstance(case_id, str)
                        or not case_id.strip()
                        or not isinstance(activity, str)
                        or not isinstance(event["timestamp"], str)
                    ):
                        statistics["damaged_records"] += 1
                        continue

                    # Подсчёт завершённых обращений
                    if activity == "case_completed":

                        # Проверка результата
                        if (
                            not isinstance(result, str)
                            or result not in statistics["results"]
                        ):
                            statistics["damaged_records"] += 1
                            continue

                        # Проверка категории
                        if category is None:
                            category = "Не определена"

                        if (
                            not isinstance(category, str)
                            or category not in statistics["categories"]
                        ):
                            statistics["damaged_records"] += 1
                            continue

                        # Не учитываем обращение повторно
                        if case_id in completed_cases:
                            continue

                        completed_cases.add(case_id)

                        statistics["total"] += 1
                        statistics["categories"][category] += 1
                        statistics["results"][result] += 1

                    # Подсчёт сбоев нейросети
                    elif activity == "gigachat_error":
                        statistics["gigachat_errors"] += 1

                    # Подсчёт запусков запасного алгоритма
                    elif activity == "fallback_started":
                        statistics["fallback_count"] += 1

    # Если файл журнала ещё не создан
    except FileNotFoundError:
        pass

    # Если журнал невозможно прочитать
    except (OSError, UnicodeError):
        return None

    return statistics

