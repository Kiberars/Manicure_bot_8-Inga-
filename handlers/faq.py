"""
handlers/faq.py — раздел FAQ с навигацией исключительно кнопками.
Тексты разделов хранятся в config.FAQ_SECTIONS — редактируются без правки кода.
"""

from aiogram import Router
from aiogram.types import CallbackQuery
from loguru import logger

import config as cfg
from keyboards.faq_kb import faq_answer_keyboard, faq_sections_keyboard

router = Router()


@router.callback_query(lambda c: c.data == "menu:faq")
async def cb_faq_menu(call: CallbackQuery) -> None:
    """Показывает главное меню FAQ со списком разделов."""
    await call.message.edit_text(
        "❓ <b>Часто задаваемые вопросы</b>\n\nВыберите раздел:",
        reply_markup=faq_sections_keyboard(),
        parse_mode="HTML",
    )
    await call.answer()


@router.callback_query(lambda c: c.data == "faq:back")
async def cb_faq_back(call: CallbackQuery) -> None:
    """Возврат к списку разделов FAQ."""
    await call.message.edit_text(
        "❓ <b>Часто задаваемые вопросы</b>\n\nВыберите раздел:",
        reply_markup=faq_sections_keyboard(),
        parse_mode="HTML",
    )
    await call.answer()


@router.callback_query(lambda c: c.data and c.data.startswith("faq:"))
async def cb_faq_section(call: CallbackQuery) -> None:
    """
    Показывает ответ на выбранный раздел FAQ.
    section_name берётся из callback_data после префикса 'faq:'.
    """
    section_name = call.data.removeprefix("faq:")

    # Специальные callback — уже обработаны выше, но на всякий случай защита
    if section_name in ("back",):
        await call.answer()
        return

    text = cfg.FAQ_SECTIONS.get(section_name)
    if not text:
        await call.answer("Раздел не найден.", show_alert=True)
        logger.warning("Неизвестный раздел FAQ: '{}'", section_name)
        return

    await call.message.edit_text(
        text,
        reply_markup=faq_answer_keyboard(),
        parse_mode="HTML",
    )
    await call.answer()
    logger.debug("FAQ: пользователь {} открыл раздел '{}'", call.from_user.id, section_name)
