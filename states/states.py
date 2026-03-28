"""
states/states.py — все FSM-группы состояний бота.
Собраны в одном файле, чтобы избежать циклических импортов
и иметь единую точку просмотра всей логики навигации.
"""

from aiogram.fsm.state import State, StatesGroup


class BookingStates(StatesGroup):
    """Состояния FSM процесса новой записи."""

    choosing_service = State()
    choosing_date = State()
    choosing_time = State()
    confirming = State()


class ProfileStates(StatesGroup):
    """Состояния FSM личного кабинета (просмотр, отмена, перенос)."""

    viewing = State()
    cancelling = State()
    rescheduling_date = State()
    rescheduling_time = State()
    rescheduling_confirm = State()


class ReviewStates(StatesGroup):
    """Состояния FSM оставления отзыва."""

    choosing_rating = State()
    entering_comment = State()
