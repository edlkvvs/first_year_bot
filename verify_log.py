import json
from event_log import LOG_FILE, INITIAL_HASH, calculate_hash

# Проверка целостности журнала
def verify_log():
    prev_hash = INITIAL_HASH
    number = 0
    try:
        with open(LOG_FILE, "r", encoding="utf-8") as file:
            for line in file:
                if not line.strip():
                    continue
                number += 1
                event = json.loads(line)

                # Проверка связи с предыдущей записью
                if event["prev_hash"] != prev_hash:
                    print("Нарушена связь в записи №", number)
                    return False

                # Получение сохранённого хэша
                saved_hash = event.pop("hash")

                # Повторное вычисление хэша
                new_hash = calculate_hash(event)

                # Сравнение хэшей
                if saved_hash != new_hash:
                    print("Изменена запись №", number)
                    return False

                prev_hash = saved_hash

    except FileNotFoundError:
        print("Файл журнала не найден")
        return False
    except (ValueError, KeyError, TypeError, OSError):
        print("Ошибка чтения журнала или повреждена запись")
        return False
    print("Целостность журнала не нарушена")
    print("Проверено записей:", number)
    return True


verify_log()
