"""
handlers/start.py — точка входа пользователя в бот.
Обрабатывает /start и callback «menu:main» (возврат в меню из любого раздела).
"""

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from loguru import logger

import config as cfg
from keyboards.main_menu import main_menu_keyboard

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    """
    Обрабатывает команду /start.
    Сбрасывает текущее FSM-состояние и показывает главное меню.
    """
    await state.clear()
    user = message.from_user
    name = user.full_name if user else "Гость"
    logger.info("Пользователь {} ({}) запустил бота", user.id if user else "?", name)
    await message.answer(
        cfg.MSG_WELCOME.format(name=name),
        reply_markup=main_menu_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(lambda c: c.data == "menu:main")
async def cb_main_menu(call: CallbackQuery, state: FSMContext) -> None:
    """
    Возвращает пользователя в главное меню из любого раздела.
    Редактирует текущее сообщение, чтобы не засорять историю.
    """
    await state.clear()
    user = call.from_user
    name = user.full_name if user else "Гость"
    await call.message.edit_text(
        cfg.MSG_WELCOME.format(name=name),
        reply_markup=main_menu_keyboard(),
        parse_mode="HTML",
    )
    await call.answer()
