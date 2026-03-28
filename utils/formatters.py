"""
utils/formatters.py — чистые функции форматирования.
Отделены от хэндлеров, чтобы тестировать без поднятия бота.
"""

import json
from datetime import date, datetime, timedelta
from typing import Any

import config as cfg


# ---------------------------------------------------------------------------
# Форматирование дат и времени
# ---------------------------------------------------------------------------

MONTHS_RU = {
    1: "января", 2: "февраля", 3: "марта", 4: "апреля",
    5: "мая", 6: "июня", 7: "июля", 8: "августа",
    9: "сентября", 10: "октября", 11: "ноября", 12: "декабря",
}

WEEKDAYS_RU = {
    0: "пн", 1: "вт", 2: "ср", 3: "чт",
    4: "пт", 5: "сб", 6: "вс",
}


def format_date(d: date) -> str:
    """
    Преобразует объект date в читаемую строку.

    Пример: date(2024, 6, 15) → '15 июня (сб)'
    """
    return f"{d.day} {MONTHS_RU[d.month]} ({WEEKDAYS_RU[d.weekday()]})"


def format_date_short(d: date) -> str:
    """
    Краткий формат даты для хранения в Google Sheets.

    Пример: date(2024, 6, 15) → '15.06.2024'
    """
    return d.strftime("%d.%m.%Y")


def parse_date(s: str) -> date:
    """
    Разбирает строку формата 'DD.MM.YYYY' в объект date.
    """
    return datetime.strptime(s, "%d.%m.%Y").date()


def format_time(hour: int, minute: int) -> str:
    """
    Форматирует час и минуту в строку времени.

    Пример: (14, 30) → '14:30'
    """
    return f"{hour:02d}:{minute:02d}"


def generate_available_dates() -> list[date]:
    """
    Возвращает список рабочих дат на ближайшие BOOKING_DAYS_AHEAD дней,
    начиная с завтра.
    """
    today = date.today()
    result: list[date] = []
    for offset in range(1, cfg.BOOKING_DAYS_AHEAD + 1):
        candidate = today + timedelta(days=offset)
        if candidate.weekday() in cfg.WORK_DAYS:
            result.append(candidate)
    return result


def generate_time_slots() -> list[str]:
    """
    Возвращает список всех возможных слотов в течение рабочего дня
    с шагом SLOT_DURATION_MINUTES.
    """
    slots: list[str] = []
    current = cfg.WORK_START_HOUR * 60
    end = cfg.WORK_END_HOUR * 60
    while current + cfg.SLOT_DURATION_MINUTES <= end:
        h, m = divmod(current, 60)
        slots.append(format_time(h, m))
        current += cfg.SLOT_DURATION_MINUTES
    return slots


# ---------------------------------------------------------------------------
# Форматирование карточек
# ---------------------------------------------------------------------------

def format_booking_card(
    service: str,
    date_str: str,
    time_str: str,
    status: str | None = None,
) -> str:
    """
    Возвращает HTML-карточку записи для отображения клиенту.

    Args:
        service:  Название услуги.
        date_str: Дата в формате 'DD.MM.YYYY'.
        time_str: Время в формате 'HH:MM'.
        status:   Статус записи (необязательно).
    """
    try:
        d = parse_date(date_str)
        pretty_date = format_date(d)
    except ValueError:
        pretty_date = date_str

    card = (
        f"💅 <b>{service}</b>\n"
        f"📅 {pretty_date}\n"
        f"🕐 {time_str}"
    )
    if status:
        card += f"\n📌 Статус: <i>{status}</i>"
    return card


def format_booking_card_master(
    username: str,
    name: str,
    service: str,
    date_str: str,
    time_str: str,
) -> str:
    """
    Карточка записи для уведомления мастера.
    Содержит контактную информацию клиента.
    """
    try:
        d = parse_date(date_str)
        pretty_date = format_date(d)
    except ValueError:
        pretty_date = date_str

    mention = f"@{username}" if username else name
    return (
        f"🔔 <b>Новая запись!</b>\n\n"
        f"👤 Клиент: {mention} ({name})\n"
        f"💅 Услуга: <b>{service}</b>\n"
        f"📅 Дата: <b>{pretty_date}</b>\n"
        f"🕐 Время: <b>{time_str}</b>"
    )


def parse_job_ids(raw: str) -> list[str]:
    """
    Разбирает JSON-строку с ID задач APScheduler из колонки I Google Sheets.
    При ошибке возвращает пустой список.
    """
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [str(j) for j in data]
    except (json.JSONDecodeError, TypeError):
        pass
    return []


def dump_job_ids(job_ids: list[str]) -> str:
    """Сериализует список ID задач в JSON-строку для хранения в Sheets."""
    return json.dumps(job_ids, ensure_ascii=False)


def row_to_booking(row: list[Any]) -> dict[str, Any]:
    """
    Конвертирует строку из Google Sheets в словарь записи.
    Дополняет отсутствующие колонки пустыми строками.
    """
    padded = row + [""] * (9 - len(row))
    return {
        "tg_id": padded[cfg.COL_TG_ID],
        "username": padded[cfg.COL_USERNAME],
        "name": padded[cfg.COL_NAME],
        "service": padded[cfg.COL_SERVICE],
        "date": padded[cfg.COL_DATE],
        "time": padded[cfg.COL_TIME],
        "status": padded[cfg.COL_STATUS],
        "created_at": padded[cfg.COL_CREATED_AT],
        "job_ids": padded[cfg.COL_JOB_IDS],
    }
