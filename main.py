import asyncio
import logging
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import ErrorEvent

from config import BOT_TOKEN
from database import backup_database, init_db
from handlers import admin_router, catalog_admin_router, user_router


def configure_logging():
    Path("logs").mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("logs/minibiz.log", encoding="utf-8"),
        ],
    )


async def main():
    configure_logging()
    logger = logging.getLogger(__name__)

    if not BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN topilmadi. .env fayl yarating va BOT_TOKEN qiymatini kiriting."
        )

    # Back up an existing database before applying schema changes.
    try:
        backup_database()
    except Exception:
        logger.exception("Startup backup failed; refusing to continue without a backup.")
        raise

    init_db()

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.include_routers(admin_router, catalog_admin_router, user_router)

    @dp.error()
    async def global_error_handler(event: ErrorEvent):
        logger.error(
            "Unhandled update error: %s",
            event.exception,
            exc_info=(
                type(event.exception),
                event.exception,
                event.exception.__traceback__,
            ),
        )
        return True

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
