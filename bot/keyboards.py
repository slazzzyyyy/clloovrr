from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

# Главное меню (inline) - все кнопки в одном сообщении
def main_menu():
    keyboard = InlineKeyboardMarkup(row_width=1)
    keyboard.add(
        InlineKeyboardButton("🛡 Создать сделку", callback_data="create_deal_start"),
        InlineKeyboardButton("👤 Мой профиль", callback_data="profile"),
        InlineKeyboardButton("💳 Мои реквизиты", callback_data="requisites"),
        InlineKeyboardButton("🎯 Реферальная система", callback_data="referral"),
        InlineKeyboardButton("❓ Тех. поддержка", callback_data="support")
    )
    return keyboard

# Профиль с кнопкой назад
def profile_keyboard():
    keyboard = InlineKeyboardMarkup(row_width=2)
    keyboard.add(
        InlineKeyboardButton("💳 Вывод средств", callback_data="withdraw_funds"),
        InlineKeyboardButton("🎯 Рефералы", callback_data="referral_info"),
        InlineKeyboardButton("↩️ Назад", callback_data="back_to_menu")
    )
    return keyboard

# Реквизиты с кнопкой назад
def requisites_keyboard():
    keyboard = InlineKeyboardMarkup(row_width=2)
    keyboard.add(
        InlineKeyboardButton("💳 Карта", callback_data="req_card"),
        InlineKeyboardButton("💎 TON", callback_data="req_ton"),
        InlineKeyboardButton("📋 Мои реквизиты", callback_data="show_requisites"),
        InlineKeyboardButton("↩️ Назад", callback_data="back_to_menu")
    )
    return keyboard

# Реферальная система с кнопкой назад
def referral_keyboard():
    keyboard = InlineKeyboardMarkup(row_width=2)
    keyboard.add(
        InlineKeyboardButton("📋 Скопировать ссылку", callback_data="copy_ref_link"),
        InlineKeyboardButton("💳 Вывести средства", callback_data="withdraw_referral"),
        InlineKeyboardButton("↩️ Назад", callback_data="back_to_menu")
    )
    return keyboard

# Поддержка с кнопкой назад
def support_keyboard():
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton("↩️ Назад", callback_data="back_to_menu"))
    return keyboard

# Типы сделок с кнопкой назад
def deal_types_keyboard():
    keyboard = InlineKeyboardMarkup(row_width=1)
    keyboard.add(
        InlineKeyboardButton("🎁 Подарок", callback_data="deal_type_gift"),
        InlineKeyboardButton("📢 Канал/Чат", callback_data="deal_type_channel"),
        InlineKeyboardButton("🔖 NFT Username", callback_data="deal_type_nft"),
        InlineKeyboardButton("↩️ Назад в меню", callback_data="back_to_menu"),
        InlineKeyboardButton("❌ Отмена", callback_data="cancel_deal")
    )
    return keyboard

# Подтверждение сделки с кнопкой назад
def confirm_deal_keyboard():
    keyboard = InlineKeyboardMarkup(row_width=2)
    keyboard.add(
        InlineKeyboardButton("✅ Создать", callback_data="create_deal"),
        InlineKeyboardButton("↩️ Назад", callback_data="back_to_deal_types"),
        InlineKeyboardButton("❌ Отменить", callback_data="cancel_deal")
    )
    return keyboard

# Назад к выбору типа сделки
def back_to_deal_types_keyboard():
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton("↩️ Назад к типам сделок", callback_data="back_to_deal_types"))
    return keyboard

# Оплата с кнопкой назад
def payment_keyboard(deal_id, is_admin=False):
    keyboard = InlineKeyboardMarkup(row_width=1)
    if is_admin:
        keyboard.add(InlineKeyboardButton("✅ Подтвердить оплату (Админ)", callback_data=f"confirm_payment_{deal_id}"))
    else:
        keyboard.add(InlineKeyboardButton("✅ Подтвердить оплату", callback_data=f"confirm_payment_{deal_id}"))
    keyboard.add(InlineKeyboardButton("↩️ Назад к сделке", callback_data=f"back_to_deal_{deal_id}"))
    keyboard.add(InlineKeyboardButton("❌ Отменить сделку", callback_data=f"cancel_deal_{deal_id}"))
    return keyboard

# Передача товара с кнопкой назад
def transfer_goods_keyboard(deal_id):
    keyboard = InlineKeyboardMarkup(row_width=1)
    keyboard.add(InlineKeyboardButton("✅ Передал товар", callback_data=f"transfer_goods_{deal_id}"))
    keyboard.add(InlineKeyboardButton("↩️ Назад к сделке", callback_data=f"back_to_deal_{deal_id}"))
    keyboard.add(InlineKeyboardButton("❌ Проблема", callback_data=f"problem_deal_{deal_id}"))
    return keyboard

# Подтверждение получения с кнопкой назад
def confirm_receipt_keyboard(deal_id):
    keyboard = InlineKeyboardMarkup(row_width=1)
    keyboard.add(InlineKeyboardButton("✅ Получил товар", callback_data=f"confirm_receipt_{deal_id}"))
    keyboard.add(InlineKeyboardButton("↩️ Назад к сделке", callback_data=f"back_to_deal_{deal_id}"))
    keyboard.add(InlineKeyboardButton("❌ Не получил", callback_data=f"not_received_{deal_id}"))
    return keyboard