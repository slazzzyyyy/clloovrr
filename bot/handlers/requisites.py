from aiogram import types
from aiogram.dispatcher import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from bot.database import Database
from bot.states import RequisitesStates
from bot.keyboards import requisites_keyboard

async def show_requisites(message: types.Message, db: Database):
    user = await db.get_user(message.from_user.id)
    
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
    
    await message.answer(text, reply_markup=requisites_keyboard())

async def requisites_callback(callback: types.CallbackQuery, state: FSMContext):
    req_type = callback.data.split('_')[-1]
    
    if req_type == 'card':
        await callback.message.answer(
            "💳 Введите номер банковской карты:\n\n"
            "Пример: 1234 5678 9012 3456"
        )
        await RequisitesStates.waiting_for_card.set()
    elif req_type == 'ton':
        await callback.message.answer(
            "💎 Введите адрес TON кошелька:\n\n"
            "Пример: UQC6xSiO2wZ3GTGFnrdxoLY5iNqzwzZftbduHxznEHe6wC5M"
        )
        await RequisitesStates.waiting_for_ton.set()
    
    await callback.answer()

async def process_card(message: types.Message, state: FSMContext, db: Database):
    card_number = message.text.strip().replace(' ', '')
    
    # Простая валидация номера карты
    if not card_number.isdigit() or len(card_number) not in [16, 18, 19]:
        await message.answer("❌ Неверный формат номера карты. Попробуйте еще раз:")
        return
    
    user = await db.get_user(message.from_user.id)
    await db.update_user(user.user_id, card_number=card_number)
    
    await message.answer(
        f"✅ Номер карты сохранен:\n"
        f"💳 {card_number[:4]} **** **** {card_number[-4:]}"
    )
    await state.finish()

async def process_ton(message: types.Message, state: FSMContext, db: Database):
    ton_wallet = message.text.strip()
    
    # Простая валидация TON адреса
    if not ton_wallet.startswith('UQ') or len(ton_wallet) < 40:
        await message.answer("❌ Неверный формат TON адреса. Попробуйте еще раз:")
        return
    
    user = await db.get_user(message.from_user.id)
    await db.update_user(user.user_id, ton_wallet=ton_wallet)
    
    await message.answer(
        f"✅ TON кошелек сохранен:\n"
        f"💎 {ton_wallet[:8]}...{ton_wallet[-4:]}"
    )
    await state.finish()

async def show_current_requisites(callback: types.CallbackQuery, db: Database):
    user = await db.get_user(callback.from_user.id)
    
    text = "💳 Текущие реквизиты:\n\n"
    
    if user.card_number:
        text += f"💳 Карта: {user.card_number[:4]} **** **** {user.card_number[-4:]}\n"
    else:
        text += "💳 Карта: не указана\n"
    
    if user.ton_wallet:
        text += f"💎 TON: {user.ton_wallet[:8]}...{user.ton_wallet[-4:]}\n"
    else:
        text += "💎 TON: не указан\n"
    
    await callback.message.answer(text)
    await callback.answer()

def register_requisites_handlers(dp, db):
    dp.register_message_handler(lambda m: show_requisites(m, db), lambda m: m.text == "Реквизиты")
    dp.register_callback_query_handler(requisites_callback, lambda c: c.data.startswith('req_'))
    dp.register_message_handler(lambda m: process_card(m, dp.current_state(), db), state=RequisitesStates.waiting_for_card)
    dp.register_message_handler(lambda m: process_ton(m, dp.current_state(), db), state=RequisitesStates.waiting_for_ton)
    dp.register_callback_query_handler(lambda c: show_current_requisites(c, db), lambda c: c.data == 'show_requisites')