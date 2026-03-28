"""
handlers/profile.py — личный кабинет клиента.
FSM переноса частично переиспользует клавиатуры booking_kb,
чтобы не дублировать логику выбора даты/времени.
"""

from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from loguru import logger

import config as cfg
import services.sheets as sheets_svc
import services.notifications as notif_svc
import services.scheduler as sched_svc
from keyboards.booking_kb import dates_keyboard, times_keyboard
from keyboards.main_menu import main_menu_keyboard
from keyboards.profile_kb import (
    cancel_confirm_keyboard,
    manage_booking_keyboard,
    profile_bookings_keyboard,
    reschedule_confirm_keyboard,
)
from states.states import ProfileStates
from utils.formatters import (
    format_booking_card,
    format_date,
    generate_available_dates,
    generate_time_slots,
    parse_date,
)

router = Router()

_ALL_SLOTS: list[str] = generate_time_slots()


# ---------------------------------------------------------------------------
# Просмотр активных записей
# ---------------------------------------------------------------------------

@router.callback_query(lambda c: c.data == "menu:profile")
async def cb_profile(call: CallbackQuery, state: FSMContext) -> None:
    """Показывает список активных записей пользователя."""
    await state.set_state(ProfileStates.viewing)
    tg_id = call.from_user.id

    try:
        bookings = await sheets_svc.get_user_bookings(tg_id)
    except Exception as exc:
        logger.error("Ошибка получения записей пользователя {}: {}", tg_id, exc)
        await call.answer("Ошибка соединения. Попробуйте позже.", show_alert=True)
        return

    if not bookings:
        await call.message.edit_text(
            cfg.MSG_NO_BOOKINGS,
            reply_markup=main_menu_keyboard(),
            parse_mode="HTML",
        )
        await call.answer()
        return

    lines = ["📋 <b>Ваши активные записи:</b>\n"]
    for b in bookings:
        lines.append(format_booking_card(b["service"], b["date"], b["time"], b["status"]))
        lines.append("")

    await call.message.edit_text(
        "\n".join(lines),
        reply_markup=profile_bookings_keyboard(bookings),
        parse_mode="HTML",
    )
    await call.answer()


# ---------------------------------------------------------------------------
# Управление конкретной записью
# ---------------------------------------------------------------------------

@router.callback_query(
    ProfileStates.viewing,
    lambda c: c.data and c.data.startswith("profile:manage:"),
)
async def cb_manage_booking(call: CallbackQuery, state: FSMContext) -> None:
    """Показывает меню управления выбранной записью."""
    parts = call.data.split(":")
    date_str, time_str = parts[2], parts[3]
    await state.update_data(managing_date=date_str, managing_time=time_str)

    await call.message.edit_text(
        f"⚙️ <b>Управление записью</b>\n\n"
        f"📅 {date_str} в {time_str}\n\n"
        f"Что хотите сделать?",
        reply_markup=manage_booking_keyboard(date_str, time_str),
        parse_mode="HTML",
    )
    await call.answer()


# ---------------------------------------------------------------------------
# Отмена записи
# ---------------------------------------------------------------------------

@router.callback_query(
    lambda c: c.data and c.data.startswith("profile:cancel:"),
)
async def cb_cancel_prompt(call: CallbackQuery, state: FSMContext) -> None:
    """Запрашивает подтверждение отмены записи."""
    parts = call.data.split(":")
    date_str, time_str = parts[2], parts[3]
    await state.set_state(ProfileStates.cancelling)
    await state.update_data(cancel_date=date_str, cancel_time=time_str)

    await call.message.edit_text(
        f"❓ Вы уверены, что хотите отменить запись?\n\n"
        f"📅 {date_str} в {time_str}",
        reply_markup=cancel_confirm_keyboard(date_str, time_str),
        parse_mode="HTML",
    )
    await call.answer()


@router.callback_query(
    ProfileStates.cancelling,
    lambda c: c.data and c.data.startswith("profile:cancel_confirm:"),
)
async def cb_cancel_confirm(call: CallbackQuery, state: FSMContext) -> None:
    """Выполняет отмену: обновляет статус, уведомляет мастера, отменяет задачи."""
    parts = call.data.split(":")
    date_str, time_str = parts[2], parts[3]
    tg_id = call.from_user.id

    try:
        row_num = await sheets_svc.find_booking_row(tg_id, date_str, time_str)
    except Exception as exc:
        logger.error("Ошибка поиска записи: {}", exc)
        row_num = None

    if not row_num:
        await call.answer("Запись не найдена.", show_alert=True)
        await state.clear()
        return

    try:
        job_ids = await sheets_svc.get_row_job_ids(row_num)
        sched_svc.cancel_reminders(job_ids)
        row_data = await sheets_svc.get_row_by_num(row_num)
        await sheets_svc.update_status(row_num, cfg.STATUS_CANCELLED)
    except Exception as exc:
        logger.error("Ошибка при отмене записи: {}", exc)
        await call.answer("Ошибка при отмене. Попробуйте позже.", show_alert=True)
        return

    await state.clear()
    service = row_data.get("service", "")

    await call.message.edit_text(
        cfg.MSG_CANCEL_SUCCESS.format(
            date=date_str,
            time=time_str,
            service=service,
        ),
        reply_markup=main_menu_keyboard(),
        parse_mode="HTML",
    )
    await call.answer("Запись отменена")
    logger.info("Запись отменена: tg_id={} date={} time={}", tg_id, date_str, time_str)

    try:
        await notif_svc.notify_master_cancellation(
            bot=call.bot,
            username=call.from_user.username or "",
            name=call.from_user.full_name,
            service=service,
            date_str=date_str,
            time_str=time_str,
        )
    except Exception as exc:
        logger.error("Ошибка уведомления мастера об отмене: {}", exc)


# ---------------------------------------------------------------------------
# Перенос записи
# ---------------------------------------------------------------------------

@router.callback_query(
    lambda c: c.data and c.data.startswith("profile:reschedule:"),
)
async def cb_reschedule_start(call: CallbackQuery, state: FSMContext) -> None:
    """Начинает FSM переноса — показывает доступные даты."""
    parts = call.data.split(":")
    old_date, old_time = parts[2], parts[3]
    tg_id = call.from_user.id

    try:
        row_num = await sheets_svc.find_booking_row(tg_id, old_date, old_time)
    except Exception as exc:
        logger.error("Ошибка поиска записи для переноса: {}", exc)
        row_num = None

    if not row_num:
        await call.answer("Запись не найдена.", show_alert=True)
        return

    await state.set_state(ProfileStates.rescheduling_date)
    await state.update_data(
        old_date=old_date,
        old_time=old_time,
        reschedule_row_num=row_num,
    )

    available = generate_available_dates()
    await call.message.edit_text(
        "🔄 <b>Перенос записи</b>\n\nВыберите новую дату:",
        reply_markup=dates_keyboard(available),
        parse_mode="HTML",
    )
    await call.answer()


@router.callback_query(
    ProfileStates.rescheduling_date,
    lambda c: c.data and c.data.startswith("date:"),
)
async def cb_reschedule_date(call: CallbackQuery, state: FSMContext) -> None:
    """Сохраняет новую дату, показывает свободные слоты."""
    new_date = call.data.removeprefix("date:")
    await state.update_data(new_date=new_date)
    await state.set_state(ProfileStates.rescheduling_time)

    try:
        occupied = await sheets_svc.get_occupied_slots(new_date)
    except Exception as exc:
        logger.error("Ошибка получения слотов: {}", exc)
        occupied = []

    try:
        d = parse_date(new_date)
        pretty = format_date(d)
    except ValueError:
        pretty = new_date

    await call.message.edit_text(
        f"🕐 <b>Выберите новое время</b>\n\nДата: {pretty}",
        reply_markup=times_keyboard(_ALL_SLOTS, occupied),
        parse_mode="HTML",
    )
    await call.answer()


@router.callback_query(
    ProfileStates.rescheduling_time,
    lambda c: c.data and c.data.startswith("time:"),
)
async def cb_reschedule_time(call: CallbackQuery, state: FSMContext) -> None:
    """Сохраняет новое время и показывает подтверждение переноса."""
    new_time = call.data.removeprefix("time:")
    await state.update_data(new_time=new_time)
    await state.set_state(ProfileStates.rescheduling_confirm)

    data = await state.get_data()
    await call.message.edit_text(
        f"🔄 <b>Подтвердите перенос</b>\n\n"
        f"📅 Было: <b>{data['old_date']}</b> в <b>{data['old_time']}</b>\n"
        f"📅 Стало: <b>{data['new_date']}</b> в <b>{new_time}</b>",
        reply_markup=reschedule_confirm_keyboard(),
        parse_mode="HTML",
    )
    await call.answer()


@router.callback_query(
    ProfileStates.rescheduling_confirm,
    lambda c: c.data == "profile:reschedule_confirm",
)
async def cb_reschedule_confirm(call: CallbackQuery, state: FSMContext) -> None:
    """Применяет перенос: обновляет Sheets, пересоздаёт напоминания."""
    data = await state.get_data()
    old_date = data["old_date"]
    old_time = data["old_time"]
    new_date = data["new_date"]
    new_time = data["new_time"]
    row_num = data.get("reschedule_row_num")
    tg_id = call.from_user.id

    if not row_num:
        try:
            row_num = await sheets_svc.find_booking_row(tg_id, old_date, old_time)
        except Exception as exc:
            logger.error("Ошибка поиска записи для переноса: {}", exc)
            row_num = None

    if not row_num:
        await call.answer("Запись не найдена.", show_alert=True)
        await state.clear()
        return

    try:
        old_job_ids = await sheets_svc.get_row_job_ids(row_num)
        sched_svc.cancel_reminders(old_job_ids)

        row_data = await sheets_svc.get_row_by_num(row_num)
        await sheets_svc.update_booking_datetime(row_num, new_date, new_time)
    except Exception as exc:
        logger.error("Ошибка при переносе записи: {}", exc)
        await call.answer("Ошибка при переносе. Попробуйте позже.", show_alert=True)
        return

    service = row_data.get("service", "")
    await state.clear()

    await call.message.edit_text(
        cfg.MSG_RESCHEDULE_SUCCESS.format(
            service=service,
            new_date=new_date,
            new_time=new_time,
        ),
        reply_markup=main_menu_keyboard(),
        parse_mode="HTML",
    )
    await call.answer("Запись перенесена!")
    logger.info(
        "Запись перенесена: tg_id={} {} {} → {} {}",
        tg_id, old_date, old_time, new_date, new_time,
    )

    # Пересоздать напоминания на новое время
    try:
        await sched_svc.schedule_reminders(
            bot=call.bot,
            tg_id=tg_id,
            service=service,
            date_str=new_date,
            time_str=new_time,
            row_num=row_num,
        )
    except Exception as exc:
        logger.error("Ошибка планирования напоминаний после переноса: {}", exc)

    # Уведомить мастера
    try:
        await notif_svc.notify_master_reschedule(
            bot=call.bot,
            username=call.from_user.username or "",
            name=call.from_user.full_name,
            service=service,
            old_date=old_date,
            old_time=old_time,
            new_date=new_date,
            new_time=new_time,
        )
    except Exception as exc:
        logger.error("Ошибка уведомления мастера о переносе: {}", exc)


@router.callback_query(
    ProfileStates.rescheduling_confirm,
    lambda c: c.data == "profile:reschedule_back",
)
async def cb_reschedule_back(call: CallbackQuery, state: FSMContext) -> None:
    """Возврат к выбору нового времени при переносе."""
    data = await state.get_data()
    new_date = data.get("new_date", "")
    await state.set_state(ProfileStates.rescheduling_time)

    try:
        occupied = await sheets_svc.get_occupied_slots(new_date)
    except Exception as exc:
        logger.error("Ошибка получения слотов: {}", exc)
        occupied = []

    await call.message.edit_text(
        f"🕐 <b>Выберите новое время</b>\n\nДата: {new_date}",
        reply_markup=times_keyboard(_ALL_SLOTS, occupied),
        parse_mode="HTML",
    )
    await call.answer()
