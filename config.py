import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Bot
    BOT_TOKEN = os.getenv('BOT_TOKEN')
    BOT_USERNAME = os.getenv('BOT_USERNAME', 'your_bot_username')  # ← ДОБАВЬ ЭТО
    ADMINS = [int(admin_id) for admin_id in os.getenv('ADMINS', '').split(',') if admin_id]
    
    # Database
    DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite+aiosqlite:///database.db')
    
    # TON
    TON_RATE = float(os.getenv('TON_RATE', 250))
    USDT_RATE = float(os.getenv('USDT_RATE', 90))
    
    # Referral
    REFERRAL_PERCENT = float(os.getenv('REFERRAL_PERCENT', 5))