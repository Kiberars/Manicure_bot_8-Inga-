"""
keyboards/profile_kb.py — клавиатуры личного кабинета.
callback_data содержит дату и время записи, чтобы хэндлер мог
идентифицировать конкретную запись без хранения состояния в памяти.
"""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from typing import Any


def profile_bookings_keyboard(
    bookings: list[dict[str, Any]],
) -> InlineKeyboardMarkup:
    """
    Клавиатура со списком активных записей пользователя.
    На каждую запись — кнопка «Управление» с датой и временем.

    Args:
        bookings: Список словарей записей из Google Sheets.
    """
    buttons: list[list[InlineKeyboardButton]] = []
    for b in bookings:
        label = f"📅 {b['date']} {b['time']} — {b['service'][:20]}"
        buttons.append([
            InlineKeyboardButton(
                text=label,
                callback_data=f"profile:manage:{b['date']}:{b['time']}",
            )
        ])
    buttons.append([
        InlineKeyboardButton(text="🏠 Главное меню", callback_data="menu:main")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def manage_booking_keyboard(date_str: str, time_str: str) -> InlineKeyboardMarkup:
    """
    Клавиатура управления конкретной записью: отмена и перенос.

    Args:
        date_str: Дата записи ('DD.MM.YYYY').
        time_str: Время записи ('HH:MM').
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="❌ Отменить запись",
                    callback_data=f"profile:cancel:{date_str}:{time_str}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🔄 Перенести запись",
                    callback_data=f"profile:reschedule:{date_str}:{time_str}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="◀️ Назад к записям",
                    callback_data="menu:profile",
                ),
            ],
        ]
    )


def cancel_confirm_keyboard(date_str: str, time_str: str) -> InlineKeyboardMarkup:
    """Подтверждение отмены записи."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Да, отменить",
                    callback_data=f"profile:cancel_confirm:{date_str}:{time_str}",
                ),
                InlineKeyboardButton(
                    text="◀️ Нет, назад",
                    callback_data=f"profile:manage:{date_str}:{time_str}",
                ),
            ]
        ]
    )


def reschedule_confirm_keyboard() -> InlineKeyboardMarkup:
    """Подтверждение переноса записи на новые дату и время."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Подтвердить перенос",
                    callback_data="profile:reschedule_confirm",
                ),
                InlineKeyboardButton(
                    text="◀️ Назад",
                    callback_data="profile:reschedule_back",
                ),
            ]
        ]
    )
