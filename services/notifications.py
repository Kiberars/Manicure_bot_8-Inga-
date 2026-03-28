"""
services/notifications.py — все исходящие сообщения мастеру.
Изолированы в отдельном модуле, чтобы легко менять тексты
без правки хэндлеров.
"""

from aiogram import Bot
from loguru import logger

import config as cfg
from utils.formatters import format_booking_card_master


async def notify_master_new_booking(
    bot: Bot,
    username: str,
    name: str,
    service: str,
    date_str: str,
    time_str: str,
) -> None:
    """
    Отправляет мастеру уведомление о новой записи.

    Args:
        bot:      Экземпляр бота aiogram.
        username: Telegram-юзернейм клиента (может быть пустым).
        name:     Имя клиента.
        service:  Название услуги.
        date_str: Дата в формате 'DD.MM.YYYY'.
        time_str: Время в формате 'HH:MM'.
    """
    text = format_booking_card_master(username, name, service, date_str, time_str)
    try:
        await bot.send_message(cfg.MASTER_CHAT_ID, text, parse_mode="HTML")
        logger.info(
            "Мастер уведомлён о новой записи: {} {} ({})",
            date_str, time_str, name,
        )
    except Exception as exc:
        logger.error("Ошибка при отправке уведомления мастеру: {}", exc)


async def notify_master_cancellation(
    bot: Bot,
    username: str,
    name: str,
    service: str,
    date_str: str,
    time_str: str,
) -> None:
    """Уведомляет мастера об отмене записи клиентом."""
    mention = f"@{username}" if username else name
    text = (
        f"❌ <b>Запись отменена</b>\n\n"
        f"👤 Клиент: {mention} ({name})\n"
        f"💅 Услуга: <b>{service}</b>\n"
        f"📅 Дата: <b>{date_str}</b>\n"
        f"🕐 Время: <b>{time_str}</b>"
    )
    try:
        await bot.send_message(cfg.MASTER_CHAT_ID, text, parse_mode="HTML")
        logger.info("Мастер уведомлён об отмене записи: {} {}", date_str, time_str)
    except Exception as exc:
        logger.error("Ошибка при отправке уведомления об отмене: {}", exc)


async def notify_master_reschedule(
    bot: Bot,
    username: str,
    name: str,
    service: str,
    old_date: str,
    old_time: str,
    new_date: str,
    new_time: str,
) -> None:
    """Уведомляет мастера о переносе записи."""
    mention = f"@{username}" if username else name
    text = (
        f"🔄 <b>Запись перенесена</b>\n\n"
        f"👤 Клиент: {mention} ({name})\n"
        f"💅 Услуга: <b>{service}</b>\n"
        f"📅 Было: <b>{old_date}</b> в <b>{old_time}</b>\n"
        f"📅 Стало: <b>{new_date}</b> в <b>{new_time}</b>"
    )
    try:
        await bot.send_message(cfg.MASTER_CHAT_ID, text, parse_mode="HTML")
        logger.info(
            "Мастер уведомлён о переносе: {} {} → {} {}",
            old_date, old_time, new_date, new_time,
        )
    except Exception as exc:
        logger.error("Ошибка при отправке уведомления о переносе: {}", exc)


async def notify_master_new_review(
    bot: Bot,
    username: str,
    name: str,
    rating: int,
    comment: str,
) -> None:
    """Отправляет мастеру новый отзыв клиента."""
    mention = f"@{username}" if username else name
    stars = "⭐" * rating + "☆" * (5 - rating)
    text = (
        f"💬 <b>Новый отзыв!</b>\n\n"
        f"👤 {mention} ({name})\n"
        f"Оценка: {stars}\n\n"
        f"<i>{comment or 'Без комментария'}</i>"
    )
    try:
        await bot.send_message(cfg.MASTER_CHAT_ID, text, parse_mode="HTML")
        logger.info("Мастер уведомлён о новом отзыве: rating={}", rating)
    except Exception as exc:
        logger.error("Ошибка при отправке уведомления об отзыве: {}", exc)
