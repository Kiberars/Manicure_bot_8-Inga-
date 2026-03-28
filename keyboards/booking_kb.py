"""
keyboards/booking_kb.py — клавиатуры для FSM-процесса записи.
Клавиатуры генерируются динамически на основе данных из Sheets и конфига.
"""

from datetime import date

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import config as cfg
from utils.formatters import format_date, format_date_short


def services_keyboard() -> InlineKeyboardMarkup:
    """
    Клавиатура выбора услуги.
    Кнопки строятся из словаря SERVICES в config.py — достаточно добавить
    новую позицию в конфиг, и она автоматически появится в боте.
    """
    buttons: list[list[InlineKeyboardButton]] = []
    for service_name, price in cfg.SERVICES.items():
        buttons.append([
            InlineKeyboardButton(
                text=f"{service_name} — {price}",
                callback_data=f"service:{service_name}",
            )
        ])
    buttons.append([
        InlineKeyboardButton(text="🏠 Главное меню", callback_data="menu:main")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def dates_keyboard(available_dates: list[date]) -> InlineKeyboardMarkup:
    """
    Клавиатура выбора даты.
    Показывает только даты, переданные из сервисного слоя (рабочие + со слотами).

    Args:
        available_dates: Список объектов date, доступных для записи.
    """
    buttons: list[list[InlineKeyboardButton]] = []
    for d in available_dates:
        buttons.append([
            InlineKeyboardButton(
                text=format_date(d),
                callback_data=f"date:{format_date_short(d)}",
            )
        ])
    buttons.append([
        InlineKeyboardButton(text="◀️ Назад", callback_data="booking:back_to_service"),
        InlineKeyboardButton(text="🏠 Меню", callback_data="menu:main"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def times_keyboard(
    all_slots: list[str],
    occupied: list[str],
) -> InlineKeyboardMarkup:
    """
    Клавиатура выбора времени.
    Занятые слоты не отображаются — клиент видит только свободные.

    Args:
        all_slots: Все возможные слоты в рабочий день.
        occupied:  Слоты, уже занятые в выбранную дату.
    """
    occupied_set = set(occupied)
    free_slots = [s for s in all_slots if s not in occupied_set]

    buttons: list[list[InlineKeyboardButton]] = []
    # Слоты по 2 в ряд
    for i in range(0, len(free_slots), 2):
        row = [
            InlineKeyboardButton(
                text=free_slots[i],
                callback_data=f"time:{free_slots[i]}",
            )
        ]
        if i + 1 < len(free_slots):
            row.append(
                InlineKeyboardButton(
                    text=free_slots[i + 1],
                    callback_data=f"time:{free_slots[i + 1]}",
                )
            )
        buttons.append(row)

    buttons.append([
        InlineKeyboardButton(text="◀️ Назад", callback_data="booking:back_to_date"),
        InlineKeyboardButton(text="🏠 Меню", callback_data="menu:main"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def confirm_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура подтверждения записи: «Подтвердить» / «Назад»."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Подтвердить",
                    callback_data="booking:confirm",
                ),
                InlineKeyboardButton(
                    text="◀️ Назад",
                    callback_data="booking:back_to_time",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🏠 Главное меню",
                    callback_data="menu:main",
                ),
            ],
        ]
    )


def no_slots_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура когда на дату нет слотов — предлагает выбрать другую дату."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="◀️ Выбрать другую дату",
                    callback_data="booking:back_to_date",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🏠 Главное меню",
                    callback_data="menu:main",
                ),
            ],
        ]
    )
