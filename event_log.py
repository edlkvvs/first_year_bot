
import json
import os
import uuid
from datetime import datetime, timezone
from threading import Lock

# Путь к файлу журнала
LOG_FILE = os.path.join(
    os.path.dirname(__file__),
    "events.jsonl"
)

# Блокировка для безопасной записи
log_lock = Lock()


# Создание уникального номера обращения
def create_case_id():
    return str(uuid.uuid4())


# Запись события в журнал
def log_event(case_id, activity, category=None, result=None):

    with log_lock:

        event = {
            "case_id": case_id,
            "activity": activity,
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(timespec="milliseconds"),
            "category": category,
            "result": result
        }

        try:
            with open(LOG_FILE, "a", encoding="utf-8") as file:
                file.write(
                    json.dumps(event, ensure_ascii=False) + "\n"
                )

        except OSError:
            print("Ошибка записи в журнал событий")
