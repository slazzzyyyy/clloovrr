import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.contrib.fsm_storage.memory import MemoryStorage

# Абсолютные импорты
from bot.database import Database
from bot.handlers.start import register_start_handlers
from bot.handlers.deals import register_deal_handlers
from bot.handlers.profile import register_profile_handlers
from bot.handlers.requisites import register_requisites_handlers
from bot.handlers.admin import register_admin_handlers

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TONGarantBot:
    def __init__(self):
        from config import Config
        self.config = Config()
        self.bot = Bot(token=self.config.BOT_TOKEN)
        self.storage = MemoryStorage()
        self.dp = Dispatcher(self.bot, storage=self.storage)
        self.db = Database(self.config.DATABASE_URL)
    
    async def start(self):
        try:
            # Инициализируем базу данных
            await self.db.init_models()
            
            logger.info("Starting TON Garant Bot...")
            
            # Регистрация handlers
            register_start_handlers(self.dp, self.db)
            register_deal_handlers(self.dp, self.db)
            register_profile_handlers(self.dp, self.db)
            register_requisites_handlers(self.dp, self.db)
            register_admin_handlers(self.dp, self.db)
            
            await self.dp.start_polling()
            
        except Exception as e:
            logger.error(f"Bot error: {e}")
        finally:
            await self.bot.close()

if __name__ == '__main__':
    asyncio.run(TONGarantBot().start())