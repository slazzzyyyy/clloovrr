from aiogram import types
from aiogram.dispatcher import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from bot.database import Database
from bot.states import AdminStates
from config import Config

async def admin_panel(message: types.Message, db: Database):
    user = await db.get_user(message.from_user.id)
    if not user.is_admin:
        await message.answer("❌ Доступ запрещен")
        return
    
    stats = await db.get_admin_stats()
    
    text = f"🛡 Админ-панель\n\n" \
           f"👥 Пользователей: {stats['total_users']}\n" \
           f"📊 Сделок: {stats['total_deals']}\n" \
           f"🟢 Активных: {stats['active_deals']}\n" \
           f"✅ Завершенных: {stats['completed_deals']}\n" \
           f"💰 Объем: {stats['total_volume']} RUB\n\n" \
           f"Выберите действие:"
    
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton("📊 Статистика", callback_data="admin_stats"))
    keyboard.add(InlineKeyboardButton("👥 Последние пользователи", callback_data="admin_users"))
    keyboard.add(InlineKeyboardButton("📋 Последние сделки", callback_data="admin_deals"))
    keyboard.add(InlineKeyboardButton("💰 Управление балансами", callback_data="admin_balance"))
    keyboard.add(InlineKeyboardButton("⚙️ Рассылка", callback_data="admin_broadcast"))
    
    await message.answer(text, reply_markup=keyboard)

async def admin_stats_callback(callback: types.CallbackQuery, db: Database):
    stats = await db.get_admin_stats()
    
    text = f"📊 Детальная статистика\n\n" \
           f"👥 Всего пользователей: {stats['total_users']}\n" \
           f"📊 Всего сделок: {stats['total_deals']}\n" \
           f"🟢 Активных сделок: {stats['active_deals']}\n" \
           f"✅ Завершенных сделок: {stats['completed_deals']}\n" \
           f"💰 Общий объем: {stats['total_volume']} RUB\n" \
           f"💎 В TON: {stats['total_volume'] / 250:.2f} TON"
    
    await callback.message.edit_text(text)

async def admin_users_callback(callback: types.CallbackQuery, db: Database):
    users = await db.get_recent_users(10)
    
    text = "👥 Последние 10 пользователей:\n\n"
    for user in users:
        text += f"👤 {user.full_name} (@{user.username})\n" \
               f"🆔 ID: {user.user_id}\n" \
               f"📅 Регистрация: {user.created_at.strftime('%d.%m.%Y %H:%M')}\n" \
               f"💰 Баланс: {user.balance} RUB\n" \
               f"🎯 Реферальных: {user.referral_balance} RUB\n\n"
    
    await callback.message.edit_text(text)

async def admin_deals_callback(callback: types.CallbackQuery, db: Database):
    deals = await db.get_recent_deals(10)
    
    text = "📋 Последние 10 сделок:\n\n"
    for deal in deals:
        text += f"🆔 #{deal.deal_id}\n" \
               f"💰 Сумма: {deal.amount} RUB\n" \
               f"📊 Статус: {deal.status}\n" \
               f"📅 Создана: {deal.created_at.strftime('%d.%m.%Y %H:%M')}\n\n"
    
    await callback.message.edit_text(text)

async def admin_balance_callback(callback: types.CallbackQuery, db: Database, state: FSMContext):
    text = "💰 Управление балансами\n\n" \
           "Выберите действие:"
    
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton("➕ Пополнить баланс", callback_data="admin_add_balance"))
    keyboard.add(InlineKeyboardButton("➖ Списать баланс", callback_data="admin_remove_balance"))
    keyboard.add(InlineKeyboardButton("📊 Балансы пользователей", callback_data="admin_balance_list"))
    
    await callback.message.edit_text(text, reply_markup=keyboard)
    await state.update_data(action="balance_management")

async def admin_add_balance_callback(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Введите ID пользователя для пополнения:")
    await AdminStates.waiting_for_user_id.set()
    await state.update_data(action="add_balance")
    await callback.answer()

async def admin_remove_balance_callback(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Введите ID пользователя для списания:")
    await AdminStates.waiting_for_user_id.set()
    await state.update_data(action="remove_balance")
    await callback.answer()

async def process_admin_user_id(message: types.Message, state: FSMContext, db: Database):
    try:
        user_id = int(message.text)
        user_data = await state.get_data()
        action = user_data.get('action')
        
        user = await db.get_user(user_id)
        if not user:
            await message.answer("❌ Пользователь не найден")
            return
        
        await state.update_data(target_user_id=user_id)
        await message.answer(f"👤 Пользователь: {user.full_name} (@{user.username})\n💰 Текущий баланс: {user.balance} RUB\n\nВведите сумму:")
        await AdminStates.waiting_for_amount.set()
        
    except ValueError:
        await message.answer("❌ Введите корректный ID пользователя (число):")

async def process_admin_amount(message: types.Message, state: FSMContext, db: Database):
    try:
        amount = float(message.text)
        if amount <= 0:
            await message.answer("❌ Сумма должна быть больше 0")
            return
        
        user_data = await state.get_data()
        user_id = user_data.get('target_user_id')
        action = user_data.get('action')
        
        user = await db.get_user(user_id)
        
        if action == "add_balance":
            new_balance = user.balance + amount
            await db.update_user(user_id, balance=new_balance)
            await message.answer(f"✅ Баланс пользователя {user.full_name} пополнен на {amount} RUB\n💰 Новый баланс: {new_balance} RUB")
            
        elif action == "remove_balance":
            if amount > user.balance:
                await message.answer("❌ Нельзя списать больше, чем есть на балансе")
                return
            new_balance = user.balance - amount
            await db.update_user(user_id, balance=new_balance)
            await message.answer(f"✅ С пользователя {user.full_name} списано {amount} RUB\n💰 Новый баланс: {new_balance} RUB")
        
    except ValueError:
        await message.answer("❌ Введите корректную сумму:")
        return
    
    await state.finish()

def register_admin_handlers(dp, db):
    dp.register_message_handler(lambda m: admin_panel(m, db), lambda m: m.text == "Админ-панель")
    dp.register_callback_query_handler(lambda c: admin_stats_callback(c, db), lambda c: c.data == "admin_stats")
    dp.register_callback_query_handler(lambda c: admin_users_callback(c, db), lambda c: c.data == "admin_users")
    dp.register_callback_query_handler(lambda c: admin_deals_callback(c, db), lambda c: c.data == "admin_deals")
    dp.register_callback_query_handler(lambda c: admin_balance_callback(c, db, dp.current_state()), lambda c: c.data == "admin_balance")
    dp.register_callback_query_handler(lambda c: admin_add_balance_callback(c, dp.current_state()), lambda c: c.data == "admin_add_balance")
    dp.register_callback_query_handler(lambda c: admin_remove_balance_callback(c, dp.current_state()), lambda c: c.data == "admin_remove_balance")
    dp.register_message_handler(lambda m: process_admin_user_id(m, dp.current_state(), db), state=AdminStates.waiting_for_user_id)
    dp.register_message_handler(lambda m: process_admin_amount(m, dp.current_state(), db), state=AdminStates.waiting_for_amount)