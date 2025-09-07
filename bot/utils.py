from config import Config

def calculate_ton_amount(rub_amount: float) -> float:
    return rub_amount / Config.TON_RATE

def calculate_usdt_amount(rub_amount: float) -> float:
    return rub_amount / Config.USDT_RATE

def format_user_profile(user_data: dict, user_id: int, username: str) -> str:
    balance = user_data.get('balance', 0)
    referral_balance = user_data.get('referral_balance', 0)
    successful_deals = user_data.get('successful_deals', 0)
    referral_code = user_data.get('referral_code', '')
    
    return f"👤 Профиль\n\n" \
           f"📛 Ник: @{username}\n" \
           f"🆔 ID: {user_id}\n" \
           f"💰 Баланс: {balance} RUB\n" \
           f"🎯 Реферальный баланс: {referral_balance} RUB\n" \
           f"✅ Успешных сделок: {successful_deals}\n" \
           f"📋 Реферальный код: {referral_code}\n\n" \
           f"💎 В TON: {calculate_ton_amount(balance):.2f} TON"

def format_deal_info(deal: dict, ton_address: str, memo: str) -> str:
    ton_amount = calculate_ton_amount(deal['amount'])
    usdt_amount = calculate_usdt_amount(deal['amount'])
    
    return f"📋 Информация о сделке #{deal['id']}\n\n" \
           f"👤 Вы покупатель в сделке\n" \
           f"📌 Продавец: <a href='tg://user?id={deal['seller_id']}'>{deal['seller_name']}</a>\n" \
           f"✅ Успешные сделки: {deal.get('successful_deals', 0)}\n\n" \
           f"📜 Вы покупаете: {deal['description']}\n\n" \
           f"🏦 Адрес для оплаты: {ton_address}\n\n" \
           f"💰 Сумма сделки: {deal['amount']} RUB\n" \
           f"💎 Сумма к оплате в TON: {ton_amount:.2f} TON\n" \
           f"💵 Сумма к оплате в USDT(TON): {usdt_amount:.2f} USDT\n" \
           f"📝 Комментарий к платежу (мемо): {memo}\n\n" \
           f"⚠️ Пожалуйста, убедитесь в правильности данных перед оплатой. Комментарий(мемо) обязателен!"

def format_referral_info(user_data: dict) -> str:
    referral_code = user_data.get('referral_code', '')
    referral_balance = user_data.get('referral_balance', 0)
    referral_link = f"https://t.me/your_bot_username?start=ref_{referral_code}"
    
    return f"🎯 Реферальная система\n\n" \
           f"📋 Ваш реферальный код: {referral_code}\n" \
           f"🔗 Реферальная ссылка: {referral_link}\n" \
           f"💰 Реферальный баланс: {referral_balance} RUB\n\n" \
           f"💡 Приводи друзей и получай 5% от их сделок!"