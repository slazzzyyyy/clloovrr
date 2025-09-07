from aiogram import types
from aiogram.dispatcher import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from bot.database import Database
from bot.utils import format_user_profile
from bot.states import WithdrawStates
from bot.keyboards import requisites_keyboard

async def show_profile(message: types.Message, db: Database):
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    user_data = {
        'balance': user.balance,
        'referral_balance': user.referral_balance,
        'successful_deals': user.successful_deals,
        'referral_code': user.referral_code
    }
    
    profile_text = format_user_profile(
        user_data, 
        user_id, 
        user.username or user.full_name
    )
    
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton("💳 Вывод средств", callback_data="withdraw_funds"))
    keyboard.add(InlineKeyboardButton("🎯 Реферальная система", callback_data="referral_info"))
    
    await message.answer(profile_text, reply_markup=keyboard)

async def withdraw_funds_callback(callback: types.CallbackQuery, db: Database, state: FSMContext):
    user = await db.get_user(callback.from_user.id)
    
    if not user.card_number and not user.ton_wallet:
        await callback.message.answer(
            "❌ Сначала настройте реквизиты для вывода в разделе 'Реквизиты'",
            reply_markup=requisites_keyboard()
        )
        await callback.answer()
        return
    
    if user.balance <= 0:
        await callback.message.answer("❌ На вашем балансе недостаточно средств")
        await callback.answer()
        return
    
    await callback.message.answer(
        f"💰 Ваш баланс: {user.balance} RUB\n"
        f"💎 В TON: {user.balance / 250:.2f} TON\n\n"
        "Введите сумму для вывода:"
    )
    await WithdrawStates.waiting_for_amount.set()
    await callback.answer()

async def process_withdraw_amount(message: types.Message, state: FSMContext, db: Database):
    try:
        amount = float(message.text)
        user = await db.get_user(message.from_user.id)
        
        if amount <= 0:
            await message.answer("❌ Сумма должна быть больше 0")
            return
            
        if amount > user.balance:
            await message.answer("❌ Недостаточно средств на балансе")
            return
        
        # Определяем способ вывода
        withdraw_method = "карту" if user.card_number else "TON кошелек"
        withdraw_address = user.card_number if user.card_number else user.ton_wallet
        
        # Создаем заявку на вывод
        await db.update_user(user.user_id, balance=user.balance - amount)
        
        await message.answer(
            f"✅ Заявка на вывод создана!\n\n"
            f"💰 Сумма: {amount} RUB\n"
            f"📋 Способ: {withdraw_method}\n"
            f"🔗 Реквизиты: {withdraw_address}\n\n"
            f"⏳ Обработка займет до 24 часов"
        )
        
        # Уведомление админам
        from config import Config
        for admin_id in Config.ADMINS:
            try:
                await message.bot.send_message(
                    admin_id,
                    f"🔄 Новая заявка на вывод!\n\n"
                    f"👤 Пользователь: @{user.username} (ID: {user.user_id})\n"
                    f"💰 Сумма: {amount} RUB\n"
                    f"📋 Способ: {withdraw_method}\n"
                    f"🔗 Реквизиты: {withdraw_address}"
                )
            except:
                pass
        
    except ValueError:
        await message.answer("❌ Пожалуйста, введите корректную сумму:")
        return
    
    await state.finish()

async def referral_info_callback(callback: types.CallbackQuery, db: Database):
    user = await db.get_user(callback.from_user.id)
    
    referral_link = f"https://t.me/your_bot_username?start=ref_{user.referral_code}"
    
    text = f"🎯 Реферальная система\n\n" \
           f"📋 Ваш реферальный код: `{user.referral_code}`\n" \
           f"🔗 Реферальная ссылка: `{referral_link}`\n" \
           f"💰 Реферальный баланс: {user.referral_balance} RUB\n" \
           f"💎 Всего заработано: {user.referral_balance} RUB\n\n" \
           f"💡 Приводи друзей и получай 5% от их сделок!\n" \
           f"🎁 Новые пользователи получают бонус при регистрации!"
    
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton("📋 Скопировать ссылку", callback_data="copy_ref_link"))
    keyboard.add(InlineKeyboardButton("💳 Вывести реферальные", callback_data="withdraw_referral"))
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode='Markdown')
    await callback.answer()

async def withdraw_referral_callback(callback: types.CallbackQuery, db: Database):
    user = await db.get_user(callback.from_user.id)
    
    if user.referral_balance <= 0:
        await callback.answer("❌ На реферальном балансе нет средств")
        return
    
    # Переводим реферальные средства на основной баланс
    await db.update_user(
        user.user_id,
        balance=user.balance + user.referral_balance,
        referral_balance=0
    )
    
    await callback.message.answer(
        f"✅ Реферальные средства переведены на основной баланс!\n"
        f"💰 Сумма: {user.referral_balance} RUB\n"
        f"💎 Новый баланс: {user.balance + user.referral_balance} RUB"
    )
    await callback.answer()

def register_profile_handlers(dp, db):
    dp.register_message_handler(lambda m: show_profile(m, db), lambda m: m.text == "Профиль")
    dp.register_callback_query_handler(lambda c: withdraw_funds_callback(c, db, dp.current_state()), lambda c: c.data == "withdraw_funds")
    dp.register_message_handler(lambda m: process_withdraw_amount(m, dp.current_state(), db), state=WithdrawStates.waiting_for_amount)
    dp.register_callback_query_handler(lambda c: referral_info_callback(c, db), lambda c: c.data == "referral_info")
    dp.register_callback_query_handler(lambda c: withdraw_referral_callback(c, db), lambda c: c.data == "withdraw_referral")