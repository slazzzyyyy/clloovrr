from aiogram.dispatcher.filters.state import State, StatesGroup

class DealStates(StatesGroup):
    waiting_for_type = State()
    waiting_for_link = State()
    waiting_for_description = State()
    waiting_for_amount = State()

class RequisitesStates(StatesGroup):
    waiting_for_card = State()
    waiting_for_ton = State()

class WithdrawStates(StatesGroup):
    waiting_for_amount = State()

class AdminStates(StatesGroup):
    waiting_for_user_id = State()
    waiting_for_amount = State()
    waiting_for_balance_action = State()