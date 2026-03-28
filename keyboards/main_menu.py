"""
keyboards/main_menu.py — InlineKeyboard главного меню.
Все callback_data — строковые константы, чтобы легко искать по проекту.
"""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def main_menu_keyboard() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру главного меню бота."""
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
                    text="📋 Мои записи",
                    callback_data="menu:profile",
                ),
                InlineKeyboardButton(
                    text="⭐ Оставить отзыв",
                    callback_data="menu:review",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🖼 Портфолио",
                    callback_data="menu:portfolio",
                ),
                InlineKeyboardButton(
                    text="❓ FAQ",
                    callback_data="menu:faq",
                ),
            ],
        ]
    )


def back_to_menu_keyboard() -> InlineKeyboardMarkup:
    """Кнопка возврата в главное меню — используется в конце большинства разделов."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🏠 Главное меню",
                    callback_data="menu:main",
                ),
            ]
        ]
    )


def book_or_menu_keyboard() -> InlineKeyboardMarkup:
    """Кнопки «Записаться» и «Главное меню» — используется после портфолио и FAQ."""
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
                    text="🏠 Главное меню",
                    callback_data="menu:main",
                ),
            ],
        ]
    )
