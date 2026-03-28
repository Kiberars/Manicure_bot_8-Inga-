"""
services/sheets.py — вся работа с Google Sheets.
Используем gspread с синхронным клиентом, обёрнутым в asyncio.to_thread,
чтобы не блокировать event loop aiogram.
"""

import asyncio
from datetime import datetime
from typing import Any

import gspread
from google.oauth2.service_account import Credentials
from loguru import logger

import config as cfg
from utils.formatters import (
    dump_job_ids,
    format_date_short,
    parse_job_ids,
    row_to_booking,
)

# Скоупы, необходимые для чтения/записи Sheets
_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


def _build_client() -> gspread.Client:
    """Создаёт авторизованный клиент gspread."""
    creds = Credentials.from_service_account_file(
        cfg.GOOGLE_CREDENTIALS_JSON,
        scopes=_SCOPES,
    )
    return gspread.authorize(creds)


def _get_sheets() -> tuple[gspread.Worksheet, gspread.Worksheet]:
    """Возвращает листы «Записи» и «Отзывы»."""
    client = _build_client()
    spreadsheet = client.open_by_key(cfg.SPREADSHEET_ID)
    bookings = spreadsheet.get_worksheet(cfg.SHEET_BOOKINGS_INDEX)
    reviews = spreadsheet.get_worksheet(cfg.SHEET_REVIEWS_INDEX)
    return bookings, reviews


# ---------------------------------------------------------------------------
# Вспомогательные синхронные функции (запускаются в executor)
# ---------------------------------------------------------------------------

def _sync_get_all_bookings() -> list[dict[str, Any]]:
    """Возвращает все строки листа «Записи» как список словарей."""
    sheet, _ = _get_sheets()
    rows = sheet.get_all_values()
    # Первая строка — заголовки, пропускаем
    return [row_to_booking(row) for row in rows[1:] if any(row)]


def _sync_get_occupied_slots(date_str: str) -> list[str]:
    """
    Возвращает список занятых слотов (HH:MM) на указанную дату.
    Учитываются только подтверждённые и перенесённые записи.
    """
    sheet, _ = _get_sheets()
    rows = sheet.get_all_values()[1:]
    occupied: list[str] = []
    active_statuses = {cfg.STATUS_CONFIRMED, cfg.STATUS_RESCHEDULED}
    for row in rows:
        b = row_to_booking(row)
        if b["date"] == date_str and b["status"] in active_statuses:
            occupied.append(b["time"])
    return occupied


def _sync_add_booking(
    tg_id: int,
    username: str,
    name: str,
    service: str,
    date_str: str,
    time_str: str,
) -> int:
    """
    Добавляет новую строку записи в Google Sheets.
    Возвращает номер строки (1-based, включая заголовок).
    """
    sheet, _ = _get_sheets()
    row = [
        str(tg_id),
        username or "",
        name,
        service,
        date_str,
        time_str,
        cfg.STATUS_CONFIRMED,
        datetime.now().strftime("%d.%m.%Y %H:%M"),
        "[]",
    ]
    result = sheet.append_row(row, value_input_option="USER_ENTERED")
    # gspread возвращает dict с updatedRange: 'Записи!A5:I5'
    updated_range = result.get("updates", {}).get("updatedRange", "")
    try:
        row_num = int(updated_range.split("A")[1].split(":")[0])
    except (IndexError, ValueError):
        row_num = len(sheet.get_all_values())
    logger.info(
        "Добавлена запись: tg_id={} service='{}' date={} time={}",
        tg_id, service, date_str, time_str,
    )
    return row_num


def _sync_update_job_ids(row_num: int, job_ids: list[str]) -> None:
    """Сохраняет ID задач APScheduler в колонку I указанной строки."""
    sheet, _ = _get_sheets()
    col = cfg.COL_JOB_IDS + 1  # gspread — 1-based
    sheet.update_cell(row_num, col, dump_job_ids(job_ids))


def _sync_find_booking_row(tg_id: int, date_str: str, time_str: str) -> int | None:
    """
    Ищет строку (1-based) по telegram_id + дата + время.
    Учитывает только активные статусы. Возвращает None, если не найдено.
    """
    sheet, _ = _get_sheets()
    rows = sheet.get_all_values()
    active_statuses = {cfg.STATUS_CONFIRMED, cfg.STATUS_RESCHEDULED}
    for i, row in enumerate(rows[1:], start=2):
        b = row_to_booking(row)
        if (
            b["tg_id"] == str(tg_id)
            and b["date"] == date_str
            and b["time"] == time_str
            and b["status"] in active_statuses
        ):
            return i
    return None


def _sync_update_status(row_num: int, status: str) -> None:
    """Обновляет статус записи в указанной строке."""
    sheet, _ = _get_sheets()
    col = cfg.COL_STATUS + 1
    sheet.update_cell(row_num, col, status)
    logger.info("Статус строки {} изменён на '{}'", row_num, status)


def _sync_update_booking_datetime(
    row_num: int,
    new_date: str,
    new_time: str,
) -> None:
    """Обновляет дату, время и статус при переносе записи."""
    sheet, _ = _get_sheets()
    sheet.update_cell(row_num, cfg.COL_DATE + 1, new_date)
    sheet.update_cell(row_num, cfg.COL_TIME + 1, new_time)
    sheet.update_cell(row_num, cfg.COL_STATUS + 1, cfg.STATUS_RESCHEDULED)
    logger.info("Запись строки {} перенесена: {} {}", row_num, new_date, new_time)


def _sync_get_user_bookings(tg_id: int) -> list[dict[str, Any]]:
    """
    Возвращает активные записи пользователя (Подтверждено / Перенесено).
    """
    sheet, _ = _get_sheets()
    rows = sheet.get_all_values()[1:]
    active_statuses = {cfg.STATUS_CONFIRMED, cfg.STATUS_RESCHEDULED}
    result: list[dict[str, Any]] = []
    for row in rows:
        b = row_to_booking(row)
        if b["tg_id"] == str(tg_id) and b["status"] in active_statuses:
            result.append(b)
    return result


def _sync_has_completed_booking(tg_id: int) -> bool:
    """Проверяет, есть ли у пользователя хотя бы одна выполненная запись."""
    sheet, _ = _get_sheets()
    rows = sheet.get_all_values()[1:]
    for row in rows:
        b = row_to_booking(row)
        if b["tg_id"] == str(tg_id) and b["status"] == cfg.STATUS_DONE:
            return True
    return False


def _sync_get_row_job_ids(row_num: int) -> list[str]:
    """Возвращает список ID задач APScheduler для указанной строки."""
    sheet, _ = _get_sheets()
    cell = sheet.cell(row_num, cfg.COL_JOB_IDS + 1).value or "[]"
    return parse_job_ids(cell)


def _sync_get_row_by_num(row_num: int) -> dict[str, Any]:
    """Возвращает данные строки по её номеру (1-based)."""
    sheet, _ = _get_sheets()
    row = sheet.row_values(row_num)
    return row_to_booking(row)


def _sync_add_review(
    tg_id: int,
    username: str,
    rating: int,
    comment: str,
) -> None:
    """Добавляет отзыв в лист «Отзывы»."""
    _, review_sheet = _get_sheets()
    row = [
        str(tg_id),
        username or "",
        datetime.now().strftime("%d.%m.%Y %H:%M"),
        str(rating),
        comment,
    ]
    review_sheet.append_row(row, value_input_option="USER_ENTERED")
    logger.info("Отзыв сохранён: tg_id={} rating={}", tg_id, rating)


# ---------------------------------------------------------------------------
# Публичные async-обёртки
# ---------------------------------------------------------------------------

async def get_occupied_slots(date_str: str) -> list[str]:
    """Async-обёртка: возвращает занятые слоты на дату."""
    return await asyncio.to_thread(_sync_get_occupied_slots, date_str)


async def add_booking(
    tg_id: int,
    username: str,
    name: str,
    service: str,
    date_str: str,
    time_str: str,
) -> int:
    """Async-обёртка: добавляет запись, возвращает номер строки."""
    return await asyncio.to_thread(
        _sync_add_booking, tg_id, username, name, service, date_str, time_str
    )


async def update_job_ids(row_num: int, job_ids: list[str]) -> None:
    """Async-обёртка: сохраняет ID задач в строку."""
    await asyncio.to_thread(_sync_update_job_ids, row_num, job_ids)


async def find_booking_row(
    tg_id: int, date_str: str, time_str: str
) -> int | None:
    """Async-обёртка: ищет строку записи."""
    return await asyncio.to_thread(
        _sync_find_booking_row, tg_id, date_str, time_str
    )


async def update_status(row_num: int, status: str) -> None:
    """Async-обёртка: обновляет статус строки."""
    await asyncio.to_thread(_sync_update_status, row_num, status)


async def update_booking_datetime(
    row_num: int, new_date: str, new_time: str
) -> None:
    """Async-обёртка: переносит запись на новую дату/время."""
    await asyncio.to_thread(
        _sync_update_booking_datetime, row_num, new_date, new_time
    )


async def get_user_bookings(tg_id: int) -> list[dict[str, Any]]:
    """Async-обёртка: активные записи пользователя."""
    return await asyncio.to_thread(_sync_get_user_bookings, tg_id)


async def has_completed_booking(tg_id: int) -> bool:
    """Async-обёртка: проверяет наличие выполненных записей."""
    return await asyncio.to_thread(_sync_has_completed_booking, tg_id)


async def get_row_job_ids(row_num: int) -> list[str]:
    """Async-обёртка: ID задач APScheduler для строки."""
    return await asyncio.to_thread(_sync_get_row_job_ids, row_num)


async def get_row_by_num(row_num: int) -> dict[str, Any]:
    """Async-обёртка: данные строки по номеру."""
    return await asyncio.to_thread(_sync_get_row_by_num, row_num)


async def add_review(
    tg_id: int,
    username: str,
    rating: int,
    comment: str,
) -> None:
    """Async-обёртка: сохраняет отзыв."""
    await asyncio.to_thread(_sync_add_review, tg_id, username, rating, comment)


async def get_all_bookings() -> list[dict[str, Any]]:
    """Async-обёртка: все строки листа «Записи»."""
    return await asyncio.to_thread(_sync_get_all_bookings)
