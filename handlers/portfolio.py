"""
handlers/portfolio.py — отправка портфолио в виде медиагруппы.
file_id берутся из конфига — мастер обновляет список без изменения кода.
Если PORTFOLIO_FILE_IDS не задан, показываем заглушку с текстом.
"""

from aiogram import Router
from aiogram.types import CallbackQuery, InputMediaPhoto
from loguru import logger

import config as cfg
from keyboards.main_menu import book_or_menu_keyboard

router = Router()


@router.callback_query(lambda c: c.data == "menu:portfolio")
async def cb_portfolio(call: CallbackQuery) -> None:
    """
    Отправляет портфолио мастера.
    Если file_id настроены — отправляет медиагруппу, иначе текстовое сообщение.
    """
    await call.answer()

    if not cfg.PORTFOLIO_FILE_IDS:
        await call.message.edit_text(
            "🖼 <b>Портфолио</b>\n\n"
            "Фотографии работ пока не добавлены.\n"
            "Загляните позже или запишитесь прямо сейчас!",
            reply_markup=book_or_menu_keyboard(),
            parse_mode="HTML",
        )
        return

    # Telegram принимает медиагруппы по 2–10 фото
    MAX_MEDIA_GROUP = 10
    file_ids = cfg.PORTFOLIO_FILE_IDS[:MAX_MEDIA_GROUP]

    media_group: list[InputMediaPhoto] = [
        InputMediaPhoto(media=fid) for fid in file_ids
    ]
    # Подпись только к первому фото
    media_group[0] = InputMediaPhoto(
        media=file_ids[0],
        caption="🌸 <b>Работы мастера Инги</b>",
        parse_mode="HTML",
    )

    try:
        await call.message.answer_media_group(media=media_group)
        await call.message.answer(
            "Нравится? Записывайтесь! 💅",
            reply_markup=book_or_menu_keyboard(),
        )
        logger.info(
            "Портфолио отправлено пользователю {}: {} фото",
            call.from_user.id, len(file_ids),
        )
    except Exception as exc:
        logger.error("Ошибка отправки портфолио: {}", exc)
        await call.message.answer(
            "😔 Не удалось загрузить фотографии. Попробуйте позже.",
            reply_markup=book_or_menu_keyboard(),
        )
