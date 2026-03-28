"""
keyboards/faq_kb.py — клавиатуры раздела FAQ.
Навигация исключительно кнопками — пользователь не вводит текст вручную.
"""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import config as cfg


def faq_sections_keyboard() -> InlineKeyboardMarkup:
    """Главное меню FAQ — список разделов."""
    buttons: list[list[InlineKeyboardButton]] = []
    for section_name in cfg.FAQ_SECTIONS:
        buttons.append([
            InlineKeyboardButton(
                text=section_name,
                callback_data=f"faq:{section_name}",
            )
        ])
    buttons.append([
        InlineKeyboardButton(text="🏠 Главное меню", callback_data="menu:main")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def faq_answer_keyboard() -> InlineKeyboardMarkup:
    """Кнопки под ответом FAQ: «Записаться» и «Назад к вопросам»."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💅 Записаться",
                    callback_data="menu:book",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="◀️ Назад к вопросам",
                    callback_data="faq:back",
                ),
            ],
        ]
    )
