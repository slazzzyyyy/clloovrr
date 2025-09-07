from aiogram import types
from aiogram.dispatcher import FSMContext
from aiogram.types import InputFile
from sqlalchemy import select
from bot.database import Database
from bot.keyboards import main_menu, profile_keyboard, requisites_keyboard, referral_keyboard, support_keyboard
from bot.states import DealStates
from bot.handlers.deals import handle_deal_link
from config import Config
import os

async def cmd_start(message: types.Message, state: FSMContext, db: Database):
    await state.finish()
    
    # Обработка реферальных ссылок и ссылок на сделки
    if len(message.text.split()) > 1:
        param = message.text.split()[1]
        
        # Реферальная ссылка
        if param.startswith('ref_'):
            referral_code = param[4:]
            user = await db.get_user(message.from_user.id)
            
            if referral_code and not user.referred_by:
                async with db.async_session() as session:
                    result = await session.execute(
                        select(user).where(user.referral_code == referral_code)
                    )
                    referrer = result.scalar_one_or_none()
                    if referrer and referrer.user_id != message.from_user.id:
                        await db.update_user(message.from_user.id, referred_by=referrer.id)
                        await message.answer(f"🎉 Вы зарегистрировались по реферальной ссылке пользователя @{referrer.username}!")
        
        # Ссылка на сделку
        elif param.startswith('deal_'):
            deal_id = param[5:]
            await handle_deal_link(message, deal_id, db)
            return
    
    # Обычный старт с фото
    user = await db.get_user(message.from_user.id)
    await db.update_user(message.from_user.id, 
                        username=message.from_user.username,
                        full_name=message.from_user.full_name)
    
    # Отправляем фото главного меню
    try:
        menu_photo = InputFile("bot/photo/menu.png")
        await message.answer_photo(
            photo=menu_photo,
            caption="<b>🍀 Добро пожаловать в Clover Trust — сервис безопасных и удобных сделок!</b>\n\n"
                    "🟢 Автоматические сделки\n"
                    "🟢 Поддержка 24/7\n"
                    "🟢 Удобный интерфейс\n\n"
                    "<b>Выберите нужный раздел ниже 👇</b>",
            reply_markup=main_menu(),
            parse_mode='HTML'
        )
    except Exception as e:
        # Если фото не найдено, отправляем текст
        await message.answer(
            "<b>🍀 Добро пожаловать в Clover Trust — сервис безопасных и удобных сделок!</b>\n\n"
            "🟢 Автоматические сделки\n"
            "🟢 Поддержка 24/7\n"
            "🟢 Удобный интерфейс\n\n"
            "<b>Выберите нужный раздел ниже 👇</b>",
            reply_markup=main_menu(),
            parse_mode='HTML'
        )

async def handle_main_menu(callback: types.CallbackQuery, db: Database, state: FSMContext):
    action = callback.data
    
    if action == "create_deal_start":
        from bot.handlers.deals import create_deal_start
        await create_deal_start(callback.message, state, db)
    
    elif action == "profile":
        await show_profile(callback, db)
    
    elif action == "requisites":
        await show_requisites(callback, db)
    
    elif action == "referral":
        await referral_info(callback, db)
    
    elif action == "support":
        await show_support(callback)
    
    elif action == "back_to_menu":
        try:
            menu_photo = InputFile("bot/photo/menu.png")
            await callback.message.answer_photo(
                photo=menu_photo,
                caption="<b>🍀 Добро пожаловать в Clover Trust — сервис безопасных и удобных сделок!</b>\n\n"
                        "🟢 Автоматические сделки\n"
                        "🟢 Поддержка 24/7\n"
                        "🟢 Удобный интерфейс\n\n"
                        "<b>Выберите нужный раздел ниже 👇</b>",
                reply_markup=main_menu(),
                parse_mode='HTML'
            )
            await callback.message.delete()
        except Exception as e:
            await callback.message.edit_text(
                "<b>🍀 Добро пожаловать в Clover Trust — сервис безопасных и удобных сделок!</b>\n\n"
                "🟢 Автоматические сделки\n"
                "🟢 Поддержка 24/7\n"
                "🟢 Удобный интерфейс\n\n"
                "<b>Выберите нужный раздел ниже 👇</b>",
                reply_markup=main_menu(),
                parse_mode='HTML'
            )
    
    await callback.answer()

async def show_profile(callback: types.CallbackQuery, db: Database):
    user = await db.get_user(callback.from_user.id)
    
    text = (
        "<b>👤 Ваш профиль</b>\n"
        "➖➖➖➖➖➖➖➖➖➖➖➖\n"
        "<b>Основная информация:</b>\n"
        f"┣📱 Ник: @{user.username or 'не указан'}\n"
        f"╰🆔 ID: {callback.from_user.id}\n"
        "➖➖➖➖➖➖➖➖➖➖➖➖\n"
        f"💰 Баланс: {user.balance} RUB\n"
        f"🎯 Реферальный баланс: {user.referral_balance} RUB\n"
        "➖➖➖➖➖➖➖➖➖➖➖➖\n"
        "<b>🚀 Ваша статистика:</b>\n"
        f"┣ ✅ Успешных сделок: {user.successful_deals}\n"
        f"╰ 📋 Реферальный код: {user.referral_code}"
    )
    
    try:
        profile_photo = InputFile("bot/photo/profile.png")
        await callback.message.answer_photo(
            photo=profile_photo,
            caption=text,
            reply_markup=profile_keyboard(),
            parse_mode='HTML'
        )
        await callback.message.delete()
    except Exception as e:
        await callback.message.edit_text(text, reply_markup=profile_keyboard(), parse_mode='HTML')
    
    await callback.answer()

async def show_requisites(callback: types.CallbackQuery, db: Database):
    user = await db.get_user(callback.from_user.id)
    
    text = "💳 Ваши реквизиты\n\n"
    
    if user.card_number:
        text += f"💳 Карта: {user.card_number}\n"
    else:
        text += "💳 Карта: не указана\n"
    
    if user.ton_wallet:
        text += f"💎 TON кошелек: {user.ton_wallet}\n"
    else:
        text += "💎 TON кошелек: не указан\n"
    
    text += "\nВыберите способ для настройки:"
    
    try:
        rekvizit_photo = InputFile("bot/photo/rekvizit.png")
        await callback.message.answer_photo(
            photo=rekvizit_photo,
            caption=text,
            reply_markup=requisites_keyboard()
        )
        await callback.message.delete()
    except Exception as e:
        await callback.message.edit_text(text, reply_markup=requisites_keyboard())
    
    await callback.answer()

async def referral_info(callback: types.CallbackQuery, db: Database):
    user = await db.get_user(callback.from_user.id)
    
    text = f"🎯 Реферальная система\n\n" \
           f"📋 Ваш реферальный код: `{user.referral_code}`\n" \
           f"💰 Реферальный баланс: {user.referral_balance} RUB\n" \
           f"💎 Всего заработано: {user.referral_balance} RUB\n\n" \
           f"💡 Приводи друзей и получай 5% от их сделок!\n" \
           f"🎁 Новые пользователи получают бонус при регистрации!"
    
    try:
        refka_photo = InputFile("bot/photo/refka.png")
        await callback.message.answer_photo(
            photo=refka_photo,
            caption=text,
            reply_markup=referral_keyboard(),
            parse_mode='Markdown'
        )
        await callback.message.delete()
    except Exception as e:
        await callback.message.edit_text(text, reply_markup=referral_keyboard(), parse_mode='Markdown')
    
    await callback.answer()

async def show_support(callback: types.CallbackQuery):
    text = "❓ Техническая поддержка\n\n" \
           "По всем вопросам обращайтесь к @admin\n" \
           "Время ответа: 24/7"
    
    await callback.message.edit_text(text, reply_markup=support_keyboard())
    await callback.answer()

async def copy_ref_link_callback(callback: types.CallbackQuery, db: Database):
    user = await db.get_user(callback.from_user.id)
    referral_link = f"https://t.me/{Config.BOT_USERNAME}?start=ref_{user.referral_code}"
    
    await callback.message.answer(f"🔗 Ваша реферальная ссылка:\n`{referral_link}`", parse_mode='Markdown')
    await callback.answer("Ссылка скопирована в чат")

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
    
    await callback.message.edit_text(
        f"✅ Реферальные средства переведены на основной баланс!\n"
        f"💰 Сумма: {user.referral_balance} RUB\n"
        f"💎 Новый баланс: {user.balance + user.referral_balance} RUB",
        reply_markup=profile_keyboard()
    )
    await callback.answer()

def register_start_handlers(dp, db):
    dp.register_message_handler(lambda m: cmd_start(m, dp.current_state(), db), commands=['start'], state='*')
    dp.register_callback_query_handler(lambda c: handle_main_menu(c, db, dp.current_state()), lambda c: c.data in [
        'create_deal_start', 'profile', 'requisites', 'referral', 'support', 'back_to_menu'
    ])
    dp.register_callback_query_handler(lambda c: copy_ref_link_callback(c, db), lambda c: c.data == "copy_ref_link")
    dp.register_callback_query_handler(lambda c: withdraw_referral_callback(c, db), lambda c: c.data == "withdraw_referral")