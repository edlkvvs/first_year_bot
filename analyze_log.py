import json
import csv
import os
from datetime import datetime

# Пути к файлам
LOG_FILE = os.path.join(
    os.path.dirname(__file__), "events.jsonl"
)

CSV_FILE = os.path.join(
    os.path.dirname(__file__), "events.csv"
)

# Поля журнала событий
FIELDS = [
    "case_id",
    "activity",
    "timestamp",
    "category",
    "result",
    "prev_hash",
    "hash"
]


# 1. Чтение журнала событий
def read_events():

    events = []
    damaged_records = 0

    try:
        with open(LOG_FILE, "rb") as file:

            for line in file:

                # Пропуск пустых строк
                if not line.strip():
                    continue

                try:
                    event = json.loads(line.decode("utf-8"))

                    # Проверка структуры записи
                    if not isinstance(event, dict):
                        raise ValueError

                    for field in FIELDS:
                        if field not in event:
                            raise ValueError

                    # Проверка идентификатора обращения
                    if not isinstance(event["case_id"], str):
                        raise ValueError

                    if not event["case_id"].strip():
                        raise ValueError

                    # Проверка названия этапа
                    if not isinstance(event["activity"], str):
                        raise ValueError

                    if not event["activity"].strip():
                        raise ValueError

                    # Преобразование времени
                    event_time = datetime.fromisoformat(
                        event["timestamp"]
                    )

                    # Проверка наличия часового пояса
                    if event_time.tzinfo is None:
                        raise ValueError

                    # Добавление времени для анализа
                    event["event_time"] = event_time

                    events.append(event)

                except (ValueError, TypeError):
                    damaged_records += 1

    except FileNotFoundError:
        print("Файл журнала событий не найден.")
        return None

    except OSError:
        print("Не удалось прочитать журнал событий.")
        return None

    print("Прочитано событий:", len(events))
    print("Поврежденных записей:", damaged_records)

    return events


# 2. Экспорт событий в CSV
def export_to_csv(events):

    try:
        with open(
            CSV_FILE,
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=FIELDS,
                delimiter=";",
                extrasaction="ignore"
            )

            # Запись заголовков столбцов
            writer.writeheader()

            # Запись всех событий
            writer.writerows(events)

        print("События экспортированы в events.csv")

    except OSError:
        print("Не удалось создать файл events.csv.")


# 3. Группировка событий по обращениям
def group_events(events):

    cases = {}

    for event in events:

        case_id = event["case_id"]

        if case_id not in cases:
            cases[case_id] = []

        cases[case_id].append(event)

    # Сортировка событий каждого обращения
    for case_id in cases:

        cases[case_id].sort(
            key=lambda event: event["event_time"]
        )

    return cases


# 4. Анализ времени обработки
def analyze_events(cases):

    transitions = {}
    total_times = []

    print("\nВремя обработки завершенных обращений:")

    for case_id in cases:

        case_events = cases[case_id]

        start_time = None
        end_time = None

        # Поиск начала и завершения обращения
        for event in case_events:

            if event["activity"] == "message_received":
                if start_time is None:
                    start_time = event["event_time"]

            elif event["activity"] == "case_completed":
                if start_time is not None:
                    end_time = event["event_time"]
                    break

        # Расчет общего времени обращения
        if start_time is not None and end_time is not None:

            total_time = (
                end_time - start_time
            ).total_seconds()

            total_times.append(total_time)

            print(
                f"{case_id}: {total_time:.3f} с"
            )

        # Анализ соседних событий обращения
        for i in range(len(case_events) - 1):

            first_event = case_events[i]
            second_event = case_events[i + 1]

            # Название перехода
            transition = (
                first_event["activity"]
                + " -> "
                + second_event["activity"]
            )

            # Продолжительность перехода
            duration = (
                second_event["event_time"]
                - first_event["event_time"]
            ).total_seconds()

            # Добавление перехода в словарь
            if transition not in transitions:
                transitions[transition] = []

            transitions[transition].append(duration)

    # Расчет среднего времени переходов
    print("\nСреднее время переходов:")

    max_transition = None
    max_average = -1

    for transition in transitions:

        durations = transitions[transition]

        average = sum(durations) / len(durations)

        print(
            f"{transition}: {average:.3f} с "
            f"(количество: {len(durations)})"
        )

        # Поиск самого длительного перехода
        if average > max_average:

            max_average = average
            max_transition = transition

    # Вывод самого длительного перехода
    print("\nСамый длительный переход:")

    if max_transition is not None:

        print(max_transition)
        print(f"Среднее время: {max_average:.3f} с")

    else:
        print("Недостаточно данных для анализа.")

    # Общая статистика времени обработки
    print("\nОбщая статистика:")

    print("Всего обращений:", len(cases))
    print("Завершенных обращений:", len(total_times))

    print(
        "Незавершенных обращений или без начала:",
        len(cases) - len(total_times)
    )

    if total_times:

        print(
            f"Суммарное время обработки: "
            f"{sum(total_times):.3f} с"
        )

        print(
            f"Среднее время обработки: "
            f"{sum(total_times) / len(total_times):.3f} с"
        )

        print(
            f"Минимальное время обработки: "
            f"{min(total_times):.3f} с"
        )

        print(
            f"Максимальное время обработки: "
            f"{max(total_times):.3f} с"
        )

    else:
        print("Нет данных о завершенных обращениях.")


# 5. Основная функция программы
def main():

    events = read_events()

    if events is None:
        return

    # Экспорт журнала
    export_to_csv(events)

    if not events:
        print("В журнале нет корректных событий.")
        return

    # Группировка событий
    cases = group_events(events)

    # Анализ времени обработки
    analyze_events(cases)


# Запуск программы
if __name__ == "__main__":
    main()
