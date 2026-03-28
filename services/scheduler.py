"""
services/scheduler.py — управление фоновыми задачами напоминаний.
APScheduler с BackgroundScheduler запускается вместе с ботом.
Каждая запись порождает две задачи (DateTrigger): за 24 ч и за 1 ч.
ID задач сохраняются в Google Sheets, чтобы их можно было отменить.
"""

import uuid
from datetime import datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from loguru import logger

import config as cfg
import services.sheets as sheets_svc


# Глобальный экземпляр планировщика — инициализируется в bot.py
scheduler: AsyncIOScheduler = AsyncIOScheduler(timezone="Europe/Moscow")


def _make_reminder_keyboard(tg_id: int, date_str: str, time_str: str) -> InlineKeyboardMarkup:
    """Создаёт клавиатуру с кнопками «Отменить» и «Перенести» для напоминания."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="❌ Отменить",
                callback_data=f"reminder_cancel:{tg_id}:{date_str}:{time_str}",
            ),
            InlineKeyboardButton(
                text="🔄 Перенести",
                callback_data=f"reminder_reschedule:{tg_id}:{date_str}:{time_str}",
            ),
        ]
    ])


async def _send_reminder(
    bot: Bot,
    tg_id: int,
    service: str,
    date_str: str,
    time_str: str,
    hours_before: int,
) -> None:
    """
    Отправляет клиенту напоминание о предстоящей записи.

    Args:
        bot:          Экземпляр бота.
        tg_id:        Telegram ID клиента.
        service:      Название услуги.
        date_str:     Дата записи ('DD.MM.YYYY').
        time_str:     Время записи ('HH:MM').
        hours_before: За сколько часов отправляется напоминание (24 или 1).
    """
    if hours_before == 24:
        text = cfg.MSG_REMINDER_24H.format(time=time_str, service=service)
    else:
        text = cfg.MSG_REMINDER_1H.format(time=time_str, service=service)

    kb = _make_reminder_keyboard(tg_id, date_str, time_str)
    try:
        await bot.send_message(
            tg_id,
            text,
            parse_mode="HTML",
            reply_markup=kb,
        )
        logger.info(
            "Напоминание отправлено: tg_id={} за {}ч до {}",
            tg_id, hours_before, time_str,
        )
    except Exception as exc:
        logger.error("Ошибка отправки напоминания tg_id={}: {}", tg_id, exc)


async def schedule_reminders(
    bot: Bot,
    tg_id: int,
    service: str,
    date_str: str,
    time_str: str,
    row_num: int,
) -> list[str]:
    """
    Создаёт две задачи APScheduler и сохраняет их ID в Google Sheets.

    Args:
        bot:      Экземпляр бота.
        tg_id:    Telegram ID клиента.
        service:  Название услуги.
        date_str: Дата записи ('DD.MM.YYYY').
        time_str: Время записи ('HH:MM').
        row_num:  Номер строки в Google Sheets (1-based).

    Returns:
        Список строковых ID добавленных задач.
    """
    try:
        visit_dt = datetime.strptime(
            f"{date_str} {time_str}", "%d.%m.%Y %H:%M"
        ).replace(tzinfo=scheduler.timezone)
    except ValueError as exc:
        logger.error("Неверный формат даты/времени: {}", exc)
        return []

    job_ids: list[str] = []
    triggers = [
        (visit_dt - timedelta(hours=24), 24),
        (visit_dt - timedelta(hours=1), 1),
    ]

    for trigger_dt, hours_before in triggers:
        if trigger_dt <= datetime.now(tz=scheduler.timezone):
            logger.warning(
                "Пропуск задачи напоминания за {}ч: время уже прошло", hours_before
            )
            continue

        job_id = str(uuid.uuid4())
        scheduler.add_job(
            _send_reminder,
            trigger=DateTrigger(run_date=trigger_dt),
            args=[bot, tg_id, service, date_str, time_str, hours_before],
            id=job_id,
            misfire_grace_time=3600,
        )
        job_ids.append(job_id)
        logger.info(
            "Задача напоминания добавлена: id={} за {}ч, дата={}",
            job_id, hours_before, trigger_dt,
        )

    if job_ids:
        try:
            await sheets_svc.update_job_ids(row_num, job_ids)
        except Exception as exc:
            logger.error("Ошибка сохранения job_ids в Sheets: {}", exc)

    return job_ids


def cancel_reminders(job_ids: list[str]) -> None:
    """
    Отменяет задачи APScheduler по их ID.
    Игнорирует несуществующие задачи (уже выполнены или никогда не были добавлены).

    Args:
        job_ids: Список ID задач для удаления.
    """
    for job_id in job_ids:
        try:
            scheduler.remove_job(job_id)
            logger.info("Задача {} удалена из планировщика", job_id)
        except Exception:
            logger.debug("Задача {} не найдена в планировщике (уже выполнена?)", job_id)
