"""
bot.py — точка входа приложения.
Инициализирует Bot, Dispatcher, подключает роутеры и запускает polling.
APScheduler стартует вместе с ботом через on_startup-хук.
"""

import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from loguru import logger

import config as cfg
from services.scheduler import scheduler

# Импорт роутеров
from handlers import start, booking, profile, portfolio, faq, reviews


async def on_startup(bot: Bot) -> None:
    """Хук запуска: стартует планировщик и логирует информацию о боте."""
    scheduler.start()
    logger.info("APScheduler запущен (timezone={})", scheduler.timezone)

    me = await bot.get_me()
    logger.info("Бот запущен: @{} (id={})", me.username, me.id)


async def on_shutdown(bot: Bot) -> None:
    """Хук остановки: корректно завершает планировщик."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("APScheduler остановлен")
    logger.info("Бот остановлен")


async def main() -> None:
    """Создаёт бота и диспетчер, регистрирует роутеры и запускает polling."""
    bot = Bot(
        token=cfg.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    # Регистрация хуков жизненного цикла
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    # Подключение роутеров в порядке приоритета
    # start — первым, чтобы /start и menu:main обрабатывались раньше всего
    dp.include_router(start.router)
    dp.include_router(booking.router)
    dp.include_router(profile.router)
    dp.include_router(portfolio.router)
    dp.include_router(faq.router)
    dp.include_router(reviews.router)

    logger.info("Роутеры подключены, запускаю polling...")

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()


if __name__ == "__main__":
    logger.add(
        "logs/bot.log",
        rotation="10 MB",
        retention="30 days",
        level="INFO",
        encoding="utf-8",
    )
    asyncio.run(main())
