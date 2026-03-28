"""
handlers/booking.py — четырёхшаговый FSM процесса записи на маникюр.
Каждый шаг — отдельный хэндлер; все данные накапливаются в FSMContext.
"""

from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from loguru import logger

import config as cfg
import services.sheets as sheets_svc
import services.notifications as notif_svc
import services.scheduler as sched_svc
from keyboards.booking_kb import (
    services_keyboard,
    dates_keyboard,
    times_keyboard,
    confirm_keyboard,
    no_slots_keyboard,
)
from keyboards.main_menu import main_menu_keyboard
from states.states import BookingStates
from utils.formatters import (
    format_booking_card,
    format_date_short,
    generate_available_dates,
    generate_time_slots,
    parse_date,
)

router = Router()

# Все слоты рабочего дня — вычисляем один раз при импорте
_ALL_SLOTS: list[str] = generate_time_slots()


# ---------------------------------------------------------------------------
# Шаг 0 — вход в FSM записи
# ---------------------------------------------------------------------------

@router.callback_query(lambda c: c.data == "menu:book")
async def cb_start_booking(call: CallbackQuery, state: FSMContext) -> None:
    """Начинает FSM записи — показывает список услуг."""
    await state.set_state(BookingStates.choosing_service)
    await call.message.edit_text(
        cfg.MSG_BOOKING_CHOOSE_SERVICE,
        reply_markup=services_keyboard(),
        parse_mode="HTML",
    )
    await call.answer()


# ---------------------------------------------------------------------------
# Шаг 1 — выбор услуги
# ---------------------------------------------------------------------------

@router.callback_query(
    BookingStates.choosing_service,
    lambda c: c.data and c.data.startswith("service:"),
)
async def cb_choose_service(call: CallbackQuery, state: FSMContext) -> None:
    """Сохраняет выбранную услугу и переходит к выбору даты."""
    service = call.data.removeprefix("service:")
    if service not in cfg.SERVICES:
        await call.answer("Неизвестная услуга, попробуйте ещё раз.", show_alert=True)
        return

    await state.update_data(service=service)
    await state.set_state(BookingStates.choosing_date)

    available = generate_available_dates()
    await call.message.edit_text(
        cfg.MSG_BOOKING_CHOOSE_DATE,
        reply_markup=dates_keyboard(available),
        parse_mode="HTML",
    )
    await call.answer()


@router.callback_query(
    BookingStates.choosing_date,
    lambda c: c.data == "booking:back_to_service",
)
async def cb_back_to_service(call: CallbackQuery, state: FSMContext) -> None:
    """Возврат к выбору услуги."""
    await state.set_state(BookingStates.choosing_service)
    await call.message.edit_text(
        cfg.MSG_BOOKING_CHOOSE_SERVICE,
        reply_markup=services_keyboard(),
        parse_mode="HTML",
    )
    await call.answer()


# ---------------------------------------------------------------------------
# Шаг 2 — выбор даты
# ---------------------------------------------------------------------------

@router.callback_query(
    BookingStates.choosing_date,
    lambda c: c.data and c.data.startswith("date:"),
)
async def cb_choose_date(call: CallbackQuery, state: FSMContext) -> None:
    """Сохраняет дату, загружает занятые слоты и показывает свободное время."""
    date_str = call.data.removeprefix("date:")
    await state.update_data(date=date_str)
    await state.set_state(BookingStates.choosing_time)

    try:
        occupied = await sheets_svc.get_occupied_slots(date_str)
    except Exception as exc:
        logger.error("Ошибка получения слотов из Sheets: {}", exc)
        await call.answer("Ошибка соединения с базой. Попробуйте позже.", show_alert=True)
        return

    free = [s for s in _ALL_SLOTS if s not in set(occupied)]
    if not free:
        await call.message.edit_text(
            cfg.MSG_NO_SLOTS,
            reply_markup=no_slots_keyboard(),
            parse_mode="HTML",
        )
        await call.answer()
        return

    try:
        d = parse_date(date_str)
        from utils.formatters import format_date
        pretty = format_date(d)
    except ValueError:
        pretty = date_str

    await call.message.edit_text(
        cfg.MSG_BOOKING_CHOOSE_TIME.format(date=pretty),
        reply_markup=times_keyboard(_ALL_SLOTS, occupied),
        parse_mode="HTML",
    )
    await call.answer()


@router.callback_query(
    BookingStates.choosing_time,
    lambda c: c.data == "booking:back_to_date",
)
async def cb_back_to_date(call: CallbackQuery, state: FSMContext) -> None:
    """Возврат к выбору даты."""
    await state.set_state(BookingStates.choosing_date)
    available = generate_available_dates()
    await call.message.edit_text(
        cfg.MSG_BOOKING_CHOOSE_DATE,
        reply_markup=dates_keyboard(available),
        parse_mode="HTML",
    )
    await call.answer()


# ---------------------------------------------------------------------------
# Шаг 3 — выбор времени
# ---------------------------------------------------------------------------

@router.callback_query(
    BookingStates.choosing_time,
    lambda c: c.data and c.data.startswith("time:"),
)
async def cb_choose_time(call: CallbackQuery, state: FSMContext) -> None:
    """Сохраняет время и показывает карточку подтверждения."""
    time_str = call.data.removeprefix("time:")
    await state.update_data(time=time_str)
    await state.set_state(BookingStates.confirming)

    data = await state.get_data()
    card = format_booking_card(data["service"], data["date"], time_str)
    text = cfg.MSG_BOOKING_CONFIRM.format(
        service=data["service"],
        date=data["date"],
        time=time_str,
    )
    await call.message.edit_text(
        text,
        reply_markup=confirm_keyboard(),
        parse_mode="HTML",
    )
    await call.answer()


@router.callback_query(
    BookingStates.confirming,
    lambda c: c.data == "booking:back_to_time",
)
async def cb_back_to_time(call: CallbackQuery, state: FSMContext) -> None:
    """Возврат к выбору времени."""
    data = await state.get_data()
    date_str = data.get("date", "")
    await state.set_state(BookingStates.choosing_time)

    try:
        occupied = await sheets_svc.get_occupied_slots(date_str)
    except Exception as exc:
        logger.error("Ошибка получения слотов: {}", exc)
        occupied = []

    try:
        d = parse_date(date_str)
        from utils.formatters import format_date
        pretty = format_date(d)
    except ValueError:
        pretty = date_str

    await call.message.edit_text(
        cfg.MSG_BOOKING_CHOOSE_TIME.format(date=pretty),
        reply_markup=times_keyboard(_ALL_SLOTS, occupied),
        parse_mode="HTML",
    )
    await call.answer()


# ---------------------------------------------------------------------------
# Шаг 4 — подтверждение записи
# ---------------------------------------------------------------------------

@router.callback_query(
    BookingStates.confirming,
    lambda c: c.data == "booking:confirm",
)
async def cb_confirm_booking(call: CallbackQuery, state: FSMContext) -> None:
    """
    Финальный шаг: сохраняет запись в Google Sheets, отправляет уведомления,
    планирует напоминания.
    """
    data = await state.get_data()
    service = data["service"]
    date_str = data["date"]
    time_str = data["time"]

    user = call.from_user
    tg_id = user.id
    username = user.username or ""
    name = user.full_name

    # 1. Сохранить в Google Sheets
    try:
        row_num = await sheets_svc.add_booking(
            tg_id=tg_id,
            username=username,
            name=name,
            service=service,
            date_str=date_str,
            time_str=time_str,
        )
    except Exception as exc:
        logger.error("Ошибка записи в Sheets: {}", exc)
        await call.answer("Ошибка сохранения записи. Попробуйте позже.", show_alert=True)
        return

    await state.clear()

    # 2. Подтверждение клиенту
    success_text = cfg.MSG_BOOKING_SUCCESS.format(
        service=service,
        date=date_str,
        time=time_str,
    )
    await call.message.edit_text(
        success_text,
        reply_markup=main_menu_keyboard(),
        parse_mode="HTML",
    )
    await call.answer("✅ Запись подтверждена!")
    logger.info(
        "Запись создана: tg_id={} service='{}' date={} time={}",
        tg_id, service, date_str, time_str,
    )

    # 3. Уведомить мастера
    try:
        await notif_svc.notify_master_new_booking(
            bot=call.bot,
            username=username,
            name=name,
            service=service,
            date_str=date_str,
            time_str=time_str,
        )
    except Exception as exc:
        logger.error("Ошибка уведомления мастера: {}", exc)

    # 4. Запланировать напоминания
    try:
        await sched_svc.schedule_reminders(
            bot=call.bot,
            tg_id=tg_id,
            service=service,
            date_str=date_str,
            time_str=time_str,
            row_num=row_num,
        )
    except Exception as exc:
        logger.error("Ошибка планирования напоминаний: {}", exc)


# ---------------------------------------------------------------------------
# Обработчики кнопок из напоминаний (reminder_cancel / reminder_reschedule)
# ---------------------------------------------------------------------------

@router.callback_query(lambda c: c.data and c.data.startswith("reminder_cancel:"))
async def cb_reminder_cancel(call: CallbackQuery, state: FSMContext) -> None:
    """Быстрая отмена из напоминания — делегирует в profile handler."""
    _, tg_id_str, date_str, time_str = call.data.split(":", 3)
    tg_id = int(tg_id_str)

    if call.from_user.id != tg_id:
        await call.answer("Это напоминание не для вас.", show_alert=True)
        return

    try:
        row_num = await sheets_svc.find_booking_row(tg_id, date_str, time_str)
    except Exception as exc:
        logger.error("Ошибка поиска записи для отмены: {}", exc)
        row_num = None

    if not row_num:
        await call.answer("Запись не найдена или уже отменена.", show_alert=True)
        return

    try:
        job_ids = await sheets_svc.get_row_job_ids(row_num)
        sched_svc.cancel_reminders(job_ids)
        await sheets_svc.update_status(row_num, cfg.STATUS_CANCELLED)
        row_data = await sheets_svc.get_row_by_num(row_num)
    except Exception as exc:
        logger.error("Ошибка отмены записи из напоминания: {}", exc)
        await call.answer("Ошибка при отмене. Попробуйте через «Мои записи».", show_alert=True)
        return

    await call.message.edit_text(
        cfg.MSG_CANCEL_SUCCESS.format(
            date=date_str,
            time=time_str,
            service=row_data.get("service", ""),
        ),
        reply_markup=main_menu_keyboard(),
        parse_mode="HTML",
    )
    await call.answer("Запись отменена")

    try:
        await notif_svc.notify_master_cancellation(
            bot=call.bot,
            username=call.from_user.username or "",
            name=call.from_user.full_name,
            service=row_data.get("service", ""),
            date_str=date_str,
            time_str=time_str,
        )
    except Exception as exc:
        logger.error("Ошибка уведомления мастера об отмене: {}", exc)


@router.callback_query(lambda c: c.data and c.data.startswith("reminder_reschedule:"))
async def cb_reminder_reschedule(call: CallbackQuery, state: FSMContext) -> None:
    """Быстрый перенос из напоминания — запускает FSM переноса."""
    _, tg_id_str, date_str, time_str = call.data.split(":", 3)
    tg_id = int(tg_id_str)

    if call.from_user.id != tg_id:
        await call.answer("Это напоминание не для вас.", show_alert=True)
        return

    # Сохраняем текущие данные и запускаем FSM переноса
    await state.update_data(
        old_date=date_str,
        old_time=time_str,
        reschedule_row_num=None,
    )
    from states.states import ProfileStates
    await state.set_state(ProfileStates.rescheduling_date)

    available = generate_available_dates()
    await call.message.edit_text(
        "🔄 <b>Перенос записи</b>\n\nВыберите новую дату:",
        reply_markup=dates_keyboard(available),
        parse_mode="HTML",
    )
    await call.answer()
