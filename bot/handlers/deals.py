from aiogram import types
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters import Text
from sqlalchemy import select
from datetime import datetime

from bot.database import Database, User, Deal
from bot.keyboards import *
from bot.states import DealStates
from bot.utils import format_deal_info, calculate_ton_amount, calculate_usdt_amount
from config import Config
import asyncio

async def safe_edit_or_answer(message, text, keyboard=None, parse_mode=None):
    """Безопасное редактирование или отправка нового сообщения"""
    try:
        if hasattr(message, 'edit_text'):
            await message.edit_text(text, reply_markup=keyboard, parse_mode=parse_mode)
        else:
            await message.answer(text, reply_markup=keyboard, parse_mode=parse_mode)
    except Exception:
        await message.answer(text, reply_markup=keyboard, parse_mode=parse_mode)

async def handle_deal_link(message: types.Message, deal_id: str, db: Database):
    """Обработка ссылки на сделку для покупателя"""
    async with db.async_session() as session:
        result = await session.execute(select(Deal).where(Deal.deal_id == deal_id))
        deal = result.scalar_one_or_none()
        
        if not deal:
            await message.answer("❌ Сделка не найдена или была удалена")
            return
        
        if deal.status != 'active':
            await message.answer("❌ Сделка уже завершена или отменена")
            return
        
        # Явно загружаем продавца
        seller_result = await session.execute(select(User).where(User.id == deal.seller_id))
        seller = seller_result.scalar_one_or_none()
        
        if not seller:
            await message.answer("❌ Ошибка: продавец не найден")
            return
        
        # Устанавливаем покупателя
        deal.buyer_id = message.from_user.id
        await session.commit()
        
        # Получаем актуальные данные
        deal_data = {
            'id': deal.deal_id,
            'seller_id': seller.user_id,
            'seller_name': seller.full_name,
            'description': deal.description,
            'amount': deal.amount,
            'successful_deals': seller.successful_deals
        }
        
        deal_info = format_deal_info(deal_data, deal.ton_address, deal.memo)
        
        # Проверяем, является ли пользователь админом
        is_admin = message.from_user.id in Config.ADMINS
        
        await message.answer(
            f"🔗 Вы перешли по ссылке на сделку #{deal_id}\n\n" + deal_info,
            reply_markup=payment_keyboard(deal_id, is_admin),
            parse_mode='HTML'
        )
        
        # Уведомляем продавца, что кто-то перешел по ссылке
        try:
            await message.bot.send_message(
                seller.user_id,
                f"👤 Пользователь @{message.from_user.username} перешел по ссылке на сделку #{deal_id}",
            )
        except:
            pass

async def create_deal_start(message: types.Message, state: FSMContext, db: Database):
    await message.answer(
        "🛡 Создание сделки\nВыберите тип сделки:",
        reply_markup=deal_types_keyboard()
    )
    await DealStates.waiting_for_type.set()

async def deal_type_callback(callback: types.CallbackQuery, state: FSMContext):
    if callback.data == "cancel_deal":
        await safe_edit_or_answer(callback.message, "❌ Создание сделки отменено")
        await state.finish()
        await callback.answer()
        return
    
    if callback.data == "back_to_menu":
        await safe_edit_or_answer(callback.message, "🛡 Главное меню:\n\nВыберите действие:", main_menu())
        await state.finish()
        await callback.answer()
        return
    
    deal_type = callback.data.split('_')[-1]
    deal_type_names = {
        'gift': '🎁 Подарок',
        'channel': '📢 Канал/Чат', 
        'nft': '🔖 NFT Username'
    }
    
    await state.update_data(deal_type=deal_type, deal_type_name=deal_type_names[deal_type])
    
    await safe_edit_or_answer(callback.message,
        "📎 Пришлите ссылку на ваш товар.\n"
        "• Если это канал - отправьте ссылку на канал\n"
        "• Если это подарок - пришлите ссылку на подарок\n"
        "• Если это NFT/Username - пришлите соответствующие данные",
        back_to_deal_types_keyboard()
    )
    await DealStates.waiting_for_link.set()
    await callback.answer()

async def process_link(message: types.Message, state: FSMContext):
    link = message.text.strip()
    if not link.startswith(('http://', 'https://', 't.me/', '@')):
        await message.answer("❌ Пожалуйста, введите корректную ссылку. Пример: https://t.me/channel или @username")
        return
    
    await state.update_data(link=link)
    await message.answer("📝 Введите описание товара (максимум 500 символов):")
    await DealStates.waiting_for_description.set()

async def process_description(message: types.Message, state: FSMContext):
    description = message.text.strip()
    if len(description) > 500:
        await message.answer("❌ Описание слишком длинное. Максимум 500 символов. Введите снова:")
        return
    
    await state.update_data(description=description)
    await message.answer("💰 Введите сумму сделки в RUB:")
    await DealStates.waiting_for_amount.set()

async def process_amount(message: types.Message, state: FSMContext, db: Database):
    try:
        amount = float(message.text.replace(',', '.'))
        if amount <= 0:
            await message.answer("❌ Сумма должна быть больше 0. Введите снова:")
            return
        if amount > 1000000:
            await message.answer("❌ Сумма слишком большая. Максимум 1,000,000 RUB. Введите снова:")
            return
    except ValueError:
        await message.answer("❌ Пожалуйста, введите корректную сумму (только цифры):")
        return

    data = await state.get_data()
    user = await db.get_user(message.from_user.id)
    
    deal_data = {
        'type': data['deal_type'],
        'link': data['link'],
        'description': data['description'],
        'amount': amount,
        'seller_id': user.id,
        'seller_name': message.from_user.full_name,
        'status': 'created'
    }

    deal_id, memo = await db.create_deal(deal_data)
    
    ton_amount = calculate_ton_amount(amount)
    usdt_amount = calculate_usdt_amount(amount)
    
    await message.answer(
        f"✅ Данные сделки:\n\n"
        f"📋 Тип: {data['deal_type_name']}\n"
        f"🔗 Ссылка: {data['link']}\n"
        f"📝 Описание: {data['description']}\n"
        f"💰 Сумма: {amount:,} RUB\n"
        f"💎 В TON: {ton_amount:.2f} TON\n"
        f"💵 В USDT: {usdt_amount:.2f} USDT\n\n"
        f"Создать сделку?",
        reply_markup=confirm_deal_keyboard()
    )
    await state.update_data(deal_id=deal_id, amount=amount)

async def confirm_deal_callback(callback: types.CallbackQuery, state: FSMContext, db: Database, bot):
    if callback.data == "cancel_deal":
        await safe_edit_or_answer(callback.message, "❌ Создание сделки отменено")
        await state.finish()
        await callback.answer()
        return
    
    if callback.data == "back_to_deal_types":
        await safe_edit_or_answer(callback.message, "🛡 Создание сделки\nВыберите тип сделки:", deal_types_keyboard())
        await DealStates.waiting_for_type.set()
        await callback.answer()
        return
    
    data = await state.get_data()
    deal_id = data['deal_id']
    amount = data['amount']
    
    async with db.async_session() as session:
        result = await session.execute(select(Deal).where(Deal.deal_id == deal_id))
        deal = result.scalar_one_or_none()
        
        if not deal:
            await safe_edit_or_answer(callback.message, "❌ Ошибка: сделка не найдена")
            await state.finish()
            return
        
        # Явно загружаем продавца вместо ленивой загрузки
        seller_result = await session.execute(select(User).where(User.id == deal.seller_id))
        seller = seller_result.scalar_one_or_none()
        
        if not seller:
            await safe_edit_or_answer(callback.message, "❌ Ошибка: продавец не найден")
            await state.finish()
            return
        
        # Обновляем статус сделки
        deal.status = 'active'
        await session.commit()
        
        # Получаем актуальные данные
        deal_data = {
            'id': deal.deal_id,
            'seller_id': seller.user_id,
            'seller_name': seller.full_name,
            'description': deal.description,
            'amount': deal.amount,
            'successful_deals': seller.successful_deals
        }
        
        deal_info = format_deal_info(deal_data, deal.ton_address, deal.memo)
        
        # Проверяем, является ли пользователь админом
        is_admin = callback.from_user.id in Config.ADMINS
        
        await safe_edit_or_answer(callback.message, deal_info, payment_keyboard(deal_id, is_admin), 'HTML')
        
        # Уведомление только продавцу с ссылкой для покупателя
        try:
            # Генерируем ссылку для покупателя с использованием BOT_USERNAME из конфига
            deal_link = f"https://t.me/{Config.BOT_USERNAME}?start=deal_{deal_id}"
            
            seller_message = f"🎉 Сделка #{deal_id} создана!\n\n" \
                           f"📋 Тип: {data['deal_type_name']}\n" \
                           f"💰 Сумma: {amount:,} RUB\n" \
                           f"🔗 Ссылка для покупателя:\n`{deal_link}`\n\n" \
                           f"📋 Отправьте эту ссылку покупателю\n" \
                           f"👤 Ожидаем оплаты..."
            
            # Отправляем ТОЛЬКО продавцу!
            await bot.send_message(seller.user_id, seller_message, parse_mode='Markdown')
        except Exception as e:
            print(f"Error sending notification to seller: {e}")
    
    await state.finish()
    await callback.answer("✅ Сделка создана!")

async def payment_callback(callback: types.CallbackQuery, db: Database, bot):
    deal_id = callback.data.split('_')[-1]
    user_id = callback.from_user.id
    
    async with db.async_session() as session:
        result = await session.execute(select(Deal).where(Deal.deal_id == deal_id))
        deal = result.scalar_one_or_none()
        
        if not deal:
            await callback.answer("❌ Сделка не найдена")
            return
        
        # Явно загружаем продавца вместо ленивой загрузки
        seller_result = await session.execute(select(User).where(User.id == deal.seller_id))
        seller = seller_result.scalar_one_or_none()
        
        if not seller:
            await callback.answer("❌ Продавец не найден")
            return
        
        # Проверяем права доступа
        is_admin = user_id in Config.ADMINS
        is_seller = user_id == seller.user_id
        
        # Разрешаем: админам, продавцу И покупателю (который перешел по ссылке)
        if not (is_admin or is_seller):
            # Устанавливаем покупателя если это не продавец и не админ
            deal.buyer_id = user_id
        
        if deal.status != 'active':
            await callback.answer("❌ Сделка уже обработана")
            return
        
        # Обновляем статус сделки
        deal.status = 'paid'
        deal.paid_at = datetime.utcnow()
        await session.commit()
        
        # Уведомление покупателю
        buyer_message = f"✅ Оплата по сделке #{deal_id} подтверждена.\n\n" \
                       f"👤 Продавец: <a href='tg://user?id={seller.user_id}'>{seller.full_name}</a>\n" \
                       f"💰 Сумма сделки: {deal.amount:,} RUB\n" \
                       f"📜 Описание: {deal.description}\n\n" \
                       f"⚙️ Ожидайте, пока продавец передаст товар"
        
        await bot.send_message(user_id, buyer_message, parse_mode='HTML')
        
        # Уведомление продавцу
        seller_message = f"💰 Оплата по сделке #{deal_id} получена!\n\n" \
                        f"👤 Покупатель: <a href='tg://user?id={user_id}'>{callback.from_user.full_name}</a>\n" \
                        f"💰 Сумма: {deal.amount:,} RUB\n\n" \
                        f"📦 Если вы передали товар покупателю - нажмите кнопку ниже"
        
        await bot.send_message(
            seller.user_id, 
            seller_message, 
            parse_mode='HTML',
            reply_markup=transfer_goods_keyboard(deal_id)
        )
        
        await safe_edit_or_answer(callback.message, "✅ Оплата подтверждена! Ожидайте передачи товара.")
        await callback.answer()

async def transfer_goods_callback(callback: types.CallbackQuery, db: Database, bot):
    deal_id = callback.data.split('_')[-1]
    user_id = callback.from_user.id
    
    async with db.async_session() as session:
        result = await session.execute(select(Deal).where(Deal.deal_id == deal_id))
        deal = result.scalar_one_or_none()
        
        if not deal:
            await callback.answer("❌ Ошибка доступа")
            return
        
        # Явно загружаем продавца вместо ленивой загрузки
        seller_result = await session.execute(select(User).where(User.id == deal.seller_id))
        seller = seller_result.scalar_one_or_none()
        
        if not seller or seller.user_id != user_id:
            await callback.answer("❌ Ошибка доступа")
            return
        
        if deal.status != 'paid':
            await callback.answer("❌ Сделка еще не оплачена")
            return
        
        # Проверяем что buyer_id не пустой
        if not deal.buyer_id:
            await callback.answer("❌ Покупатель не указан в сделке")
            return
        
        deal.status = 'goods_sent'
        await session.commit()
        
        # Уведомление покупателю (с проверкой chat_id)
        try:
            buyer_message = f"📦 Продавец передал товар по сделке #{deal_id}\n\n" \
                           f"👤 Продавец: <a href='tg://user?id={seller.user_id}'>{seller.full_name}</a>\n" \
                           f"💰 Сумма: {deal.amount:,} RUB\n\n" \
                           f"✅ Подтвердите получение товара"
            
            await bot.send_message(
                deal.buyer_id, 
                buyer_message, 
                parse_mode='HTML',
                reply_markup=confirm_receipt_keyboard(deal_id)
            )
        except Exception as e:
            print(f"Error sending notification to buyer: {e}")
            await safe_edit_or_answer(callback.message, "❌ Не удалось отправить уведомление покупателю. Возможно, он заблокировал бота.")
            return
        
        await safe_edit_or_answer(callback.message, "✅ Уведомление о передаче товара отправлено покупателю")
        await callback.answer()

async def confirm_receipt_callback(callback: types.CallbackQuery, db: Database, bot):
    deal_id = callback.data.split('_')[-1]
    user_id = callback.from_user.id
    
    async with db.async_session() as session:
        result = await session.execute(select(Deal).where(Deal.deal_id == deal_id))
        deal = result.scalar_one_or_none()
        
        if not deal:
            await callback.answer("❌ Сделка не найдена")
            return
        
        # Проверяем что buyer_id не пустой и совпадает
        if not deal.buyer_id or deal.buyer_id != user_id:
            await callback.answer("❌ Ошибка доступа")
            return
        
        if deal.status != 'goods_sent':
            await callback.answer("❌ Товар еще не передан")
            return
        
        # Завершаем сделку
        await process_deal_completion(deal_id, db, bot)
        
        await safe_edit_or_answer(callback.message, "✅ Получение товара подтверждено! Сделка завершена.")
        await callback.answer()

async def process_deal_completion(deal_id: str, db: Database, bot):
    async with db.async_session() as session:
        result = await session.execute(select(Deal).where(Deal.deal_id == deal_id))
        deal = result.scalar_one_or_none()
        
        if deal and deal.status == 'goods_sent':
            # Зачисляем деньги продавцу
            seller_result = await session.execute(select(User).where(User.id == deal.seller_id))
            seller = seller_result.scalar_one_or_none()
            
            if seller:
                seller.balance += deal.amount
                seller.successful_deals += 1
                
                # Реферальная система (5% от суммы)
                if seller.referred_by:
                    referrer_result = await session.execute(select(User).where(User.id == seller.referred_by))
                    referrer = referrer_result.scalar_one_or_none()
                    
                    if referrer:
                        referral_bonus = deal.amount * (Config.REFERRAL_PERCENT / 100)
                        referrer.referral_balance += referral_bonus
                
                deal.status = 'completed'
                deal.completed_at = datetime.utcnow()
                await session.commit()
                
                # Уведомления участникам сделки (с проверкой chat_id)
                try:
                    seller_message = f"✅ Сделка #{deal_id} завершена!\n\n" \
                                   f"💰 Баланс пополнен на {deal.amount:,} RUB\n" \
                                   f"💎 Новый баланс: {seller.balance:,} RUB\n" \
                                   f"🎯 Успешных сделок: {seller.successful_deals}"
                    
                    await bot.send_message(seller.user_id, seller_message)
                except Exception as e:
                    print(f"Error sending notification to seller: {e}")
                
                try:
                    if deal.buyer_id:  # Проверяем что buyer_id не пустой
                        buyer_message = f"✅ Сделка #{deal_id} завершена!\n\n" \
                                      f"📦 Товар получен\n" \
                                      f"👤 Продавец: <a href='tg://user?id={seller.user_id}'>{seller.full_name}</a>\n" \
                                      f"⭐ Не забудьте оставить отзыв!"
                        
                        await bot.send_message(deal.buyer_id, buyer_message, parse_mode='HTML')
                except Exception as e:
                    print(f"Error sending notification to buyer: {e}")

async def cancel_deal_callback(callback: types.CallbackQuery, db: Database, bot):
    deal_id = callback.data.split('_')[-1]
    user_id = callback.from_user.id
    
    async with db.async_session() as session:
        result = await session.execute(select(Deal).where(Deal.deal_id == deal_id))
        deal = result.scalar_one_or_none()
        
        if not deal:
            await callback.answer("❌ Сделка не найдена")
            return
        
        # Явно загружаем продавца вместо ленивой загрузки
        seller_result = await session.execute(select(User).where(User.id == deal.seller_id))
        seller = seller_result.scalar_one_or_none()
        
        # Проверяем права доступа
        is_admin = user_id in Config.ADMINS
        is_seller = seller and user_id == seller.user_id
        is_buyer = user_id == deal.buyer_id
        
        if not (is_admin or is_seller or (is_buyer and deal.status == 'active')):
            await callback.answer("❌ У вас нет прав для отмены этой сделки")
            return
        
        deal.status = 'cancelled'
        await session.commit()
        
        # Уведомления участникам
        cancellation_message = f"❌ Сделка #{deal_id} отменена\n\n" \
                             f"📋 Причина: отмена пользователем"
        
        participants = []
        if seller:
            participants.append(seller.user_id)
        if deal.buyer_id:
            participants.append(deal.buyer_id)
        
        for participant in participants:
            try:
                await bot.send_message(participant, cancellation_message)
            except Exception as e:
                print(f"Error sending cancellation message to {participant}: {e}")
        
        await safe_edit_or_answer(callback.message, "✅ Сделка отменена")
        await callback.answer()

async def back_to_deal_types_callback(callback: types.CallbackQuery, state: FSMContext):
    await safe_edit_or_answer(callback.message, "🛡 Создание сделки\nВыберите тип сделки:", deal_types_keyboard())
    await DealStates.waiting_for_type.set()
    await callback.answer()

async def back_to_deal_callback(callback: types.CallbackQuery, db: Database):
    deal_id = callback.data.split('_')[-1]
    
    async with db.async_session() as session:
        result = await session.execute(select(Deal).where(Deal.deal_id == deal_id))
        deal = result.scalar_one_or_none()
        
        if not deal:
            await callback.answer("❌ Сделка не найдена")
            return
        
        seller_result = await session.execute(select(User).where(User.id == deal.seller_id))
        seller = seller_result.scalar_one_or_none()
        
        if not seller:
            await callback.answer("❌ Продавец не найден")
            return
        
        deal_data = {
            'id': deal.deal_id,
            'seller_id': seller.user_id,
            'seller_name': seller.full_name,
            'description': deal.description,
            'amount': deal.amount,
            'successful_deals': seller.successful_deals
        }
        
        deal_info = format_deal_info(deal_data, deal.ton_address, deal.memo)
        is_admin = callback.from_user.id in Config.ADMINS
        
        await safe_edit_or_answer(callback.message, f"📋 Сделка #{deal_id}\n\n" + deal_info, payment_keyboard(deal_id, is_admin), 'HTML')
        await callback.answer()

def register_deal_handlers(dp, db):
    # Регистрация обработчиков сделок
    dp.register_callback_query_handler(lambda c: create_deal_start(c.message, dp.current_state(), db), lambda c: c.data == "create_deal_start")
    dp.register_callback_query_handler(deal_type_callback, lambda c: c.data.startswith('deal_type_') or c.data in ['back_to_menu'], state=DealStates.waiting_for_type)
    dp.register_message_handler(process_link, state=DealStates.waiting_for_link)
    dp.register_message_handler(process_description, state=DealStates.waiting_for_description)
    dp.register_message_handler(lambda m: process_amount(m, dp.current_state(), db), state=DealStates.waiting_for_amount)
    dp.register_callback_query_handler(lambda c: confirm_deal_callback(c, dp.current_state(), db, dp.bot), 
                                     lambda c: c.data in ['create_deal', 'cancel_deal', 'back_to_deal_types'], 
                                     state='*')
    
    # Обработчики оплаты и подтверждений
    dp.register_callback_query_handler(lambda c: payment_callback(c, db, dp.bot), 
                                     lambda c: c.data.startswith('confirm_payment_'))
    dp.register_callback_query_handler(lambda c: transfer_goods_callback(c, db, dp.bot), 
                                     lambda c: c.data.startswith('transfer_goods_'))
    dp.register_callback_query_handler(lambda c: confirm_receipt_callback(c, db, dp.bot), 
                                     lambda c: c.data.startswith('confirm_receipt_'))
    dp.register_callback_query_handler(lambda c: cancel_deal_callback(c, db, dp.bot), 
                                     lambda c: c.data.startswith('cancel_deal_'))
    
    # Обработчики кнопок "Назад"
    dp.register_callback_query_handler(back_to_deal_types_callback, lambda c: c.data == "back_to_deal_types", state='*')
    dp.register_callback_query_handler(lambda c: back_to_deal_callback(c, db), lambda c: c.data.startswith('back_to_deal_'))