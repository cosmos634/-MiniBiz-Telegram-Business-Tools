import asyncio
import logging
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import ADMIN_IDS, BOT_TOKEN
from database import backup_database, init_db
from handlers import admin_router, catalog_admin_router, user_router


async def main():
    if not BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN topilmadi. .env fayl yarating va BOT_TOKEN qiymatini kiriting."
        )
    if not ADMIN_IDS:
        raise RuntimeError(
            "ADMIN_IDS bo'sh. .env faylida kamida bitta administrator Telegram ID kiriting."
        )

    Path("logs").mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("logs/minibiz.log", encoding="utf-8"),
        ],
    )
    logger = logging.getLogger(__name__)

    try:
        backup_path = backup_database()
        if backup_path:
            logger.info("Database backup created: %s", backup_path)
    except Exception:
        logger.exception("Database backup failed; startup aborted to protect business data.")
        raise

    init_db()

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.include_routers(admin_router, catalog_admin_router, user_router)

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
