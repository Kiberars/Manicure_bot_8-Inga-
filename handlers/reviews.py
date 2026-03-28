"""
handlers/reviews.py — двухшаговый FSM сбора отзывов.
Доступно только клиентам со статусом «Выполнено» хотя бы в одной записи.
"""

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from loguru import logger

import config as cfg
import services.sheets as sheets_svc
import services.notifications as notif_svc
from keyboards.main_menu import main_menu_keyboard, back_to_menu_keyboard
from states.states import ReviewStates

router = Router()


def _rating_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора оценки от 1 до 5 звёзд."""
    stars = ["⭐", "⭐⭐", "⭐⭐⭐", "⭐⭐⭐⭐", "⭐⭐⭐⭐⭐"]
    buttons = [
        [InlineKeyboardButton(text=s, callback_data=f"review:rating:{i + 1}")]
        for i, s in enumerate(stars)
    ]
    buttons.append([
        InlineKeyboardButton(text="🏠 Главное меню", callback_data="menu:main")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def _comment_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура с кнопкой «Пропустить» для шага комментария."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="➡️ Пропустить",
                    callback_data="review:skip_comment",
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


# ---------------------------------------------------------------------------
# Вход в раздел отзывов
# ---------------------------------------------------------------------------

@router.callback_query(lambda c: c.data == "menu:review")
async def cb_review_start(call: CallbackQuery, state: FSMContext) -> None:
    """
    Проверяет право на отзыв и запускает FSM оценки.
    Клиент может оставить отзыв только если у него есть запись со статусом «Выполнено».
    """
    tg_id = call.from_user.id

    try:
        eligible = await sheets_svc.has_completed_booking(tg_id)
    except Exception as exc:
        logger.error("Ошибка проверки права на отзыв tg_id={}: {}", tg_id, exc)
        await call.answer("Ошибка соединения. Попробуйте позже.", show_alert=True)
        return

    if not eligible:
        await call.message.edit_text(
            cfg.MSG_REVIEW_NO_VISITS,
            reply_markup=main_menu_keyboard(),
            parse_mode="HTML",
        )
        await call.answer()
        return

    await state.set_state(ReviewStates.choosing_rating)
    await call.message.edit_text(
        cfg.MSG_REVIEW_CHOOSE_RATING,
        reply_markup=_rating_keyboard(),
        parse_mode="HTML",
    )
    await call.answer()


# ---------------------------------------------------------------------------
# Шаг 1 — выбор оценки
# ---------------------------------------------------------------------------

@router.callback_query(
    ReviewStates.choosing_rating,
    lambda c: c.data and c.data.startswith("review:rating:"),
)
async def cb_choose_rating(call: CallbackQuery, state: FSMContext) -> None:
    """Сохраняет оценку и просит ввести комментарий."""
    rating = int(call.data.removeprefix("review:rating:"))
    if rating not in range(1, 6):
        await call.answer("Некорректная оценка.", show_alert=True)
        return

    await state.update_data(rating=rating)
    await state.set_state(ReviewStates.entering_comment)

    stars_display = "⭐" * rating + "☆" * (5 - rating)
    await call.message.edit_text(
        f"Вы поставили: {stars_display}\n\n{cfg.MSG_REVIEW_ENTER_COMMENT}",
        reply_markup=_comment_keyboard(),
        parse_mode="HTML",
    )
    await call.answer()


# ---------------------------------------------------------------------------
# Шаг 2 — ввод комментария (текст или «Пропустить»)
# ---------------------------------------------------------------------------

@router.message(ReviewStates.entering_comment, F.text)
async def msg_enter_comment(message: Message, state: FSMContext) -> None:
    """Принимает текстовый комментарий и сохраняет отзыв."""
    comment = message.text.strip()
    await _save_review(message=message, state=state, comment=comment)


@router.callback_query(
    ReviewStates.entering_comment,
    lambda c: c.data == "review:skip_comment",
)
async def cb_skip_comment(call: CallbackQuery, state: FSMContext) -> None:
    """Сохраняет отзыв без текстового комментария."""
    await _save_review(call=call, state=state, comment="")
    await call.answer()


async def _save_review(
    state: FSMContext,
    comment: str,
    message: Message | None = None,
    call: CallbackQuery | None = None,
) -> None:
    """
    Общая логика сохранения отзыва.
    Определяет отправителя в зависимости от того, что передано — Message или CallbackQuery.

    Args:
        state:   FSM-контекст.
        comment: Текст комментария (может быть пустым).
        message: Объект Message, если ввод через текст.
        call:    Объект CallbackQuery, если нажата кнопка «Пропустить».
    """
    data = await state.get_data()
    rating: int = data.get("rating", 5)

    if message:
        user = message.from_user
        reply = message.answer
    else:
        user = call.from_user
        reply = call.message.answer

    tg_id = user.id
    username = user.username or ""
    name = user.full_name

    try:
        await sheets_svc.add_review(
            tg_id=tg_id,
            username=username,
            rating=rating,
            comment=comment,
        )
    except Exception as exc:
        logger.error("Ошибка сохранения отзыва tg_id={}: {}", tg_id, exc)
        await reply(
            "😔 Ошибка сохранения отзыва. Попробуйте позже.",
            reply_markup=main_menu_keyboard(),
        )
        await state.clear()
        return

    await state.clear()
    logger.info("Отзыв сохранён: tg_id={} rating={}", tg_id, rating)

    await reply(
        cfg.MSG_REVIEW_SUCCESS,
        reply_markup=main_menu_keyboard(),
        parse_mode="HTML",
    )

    # Уведомить мастера
    try:
        bot = message.bot if message else call.bot
        await notif_svc.notify_master_new_review(
            bot=bot,
            username=username,
            name=name,
            rating=rating,
            comment=comment,
        )
    except Exception as exc:
        logger.error("Ошибка уведомления мастера об отзыве: {}", exc)
