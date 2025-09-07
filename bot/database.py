from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text, ForeignKey, select
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from datetime import datetime
import random
import string
import uuid

Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, unique=True, nullable=False)
    username = Column(String(100))
    full_name = Column(String(200))
    balance = Column(Float, default=0.0)
    card_number = Column(String(20))
    ton_wallet = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)
    successful_deals = Column(Integer, default=0)
    is_admin = Column(Boolean, default=False)
    referral_code = Column(String(10), unique=True)
    referred_by = Column(Integer, ForeignKey('users.id'), nullable=True)
    referral_balance = Column(Float, default=0.0)
    
    deals = relationship("Deal", back_populates="seller")

class Deal(Base):
    __tablename__ = 'deals'
    
    id = Column(Integer, primary_key=True)
    deal_id = Column(String(10), unique=True, nullable=False)
    deal_type = Column(String(20))
    link = Column(Text)
    description = Column(Text)
    amount = Column(Float)
    status = Column(String(20), default='created')
    
    seller_id = Column(Integer, ForeignKey('users.id'))
    buyer_id = Column(Integer, nullable=True)
    
    ton_address = Column(String(100))
    memo = Column(String(8))
    
    created_at = Column(DateTime, default=datetime.utcnow)
    paid_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    seller = relationship("User", back_populates="deals")

class ReferralPayment(Base):
    __tablename__ = 'referral_payments'
    
    id = Column(Integer, primary_key=True)
    referrer_id = Column(Integer, ForeignKey('users.id'))
    referral_id = Column(Integer, ForeignKey('users.id'))
    deal_id = Column(Integer, ForeignKey('deals.id'))
    amount = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)

class Database:
    def __init__(self, database_url):
        self.engine = create_async_engine(database_url, echo=True)
        self.async_session = sessionmaker(
            self.engine, class_=AsyncSession, expire_on_commit=False
        )
    
    async def init_models(self):
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    
    async def get_session(self):
        return self.async_session()
    
    def generate_referral_code(self):
        chars = string.ascii_uppercase + string.digits
        return ''.join(random.choices(chars, k=8))
    
    def generate_memo(self):
        chars = string.ascii_uppercase + string.digits
        return ''.join(random.choices(chars, k=8))
    
    async def get_user(self, user_id: int):
        async with self.async_session() as session:
            result = await session.execute(
                select(User).where(User.user_id == user_id)
            )
            user = result.scalar_one_or_none()
            
            if not user:
                referral_code = self.generate_referral_code()
                user = User(
                    user_id=user_id,
                    username="",
                    full_name="",
                    balance=0.0,
                    referral_code=referral_code
                )
                session.add(user)
                await session.commit()
                await session.refresh(user)
            
            return user
    
    async def update_user(self, user_id: int, **kwargs):
        async with self.async_session() as session:
            result = await session.execute(
                select(User).where(User.user_id == user_id)
            )
            user = result.scalar_one_or_none()
            
            if user:
                for key, value in kwargs.items():
                    setattr(user, key, value)
                await session.commit()
    
    async def create_deal(self, deal_data: dict):
        async with self.async_session() as session:
            deal_id = str(uuid.uuid4())[:8].upper()
            memo = self.generate_memo()
            
            # Получаем пользователя
            result = await session.execute(
                select(User).where(User.id == deal_data['seller_id'])
            )
            seller = result.scalar_one_or_none()
            
            if not seller:
                raise ValueError("Seller not found")
            
            deal = Deal(
                deal_id=deal_id,
                deal_type=deal_data['type'],
                link=deal_data['link'],
                description=deal_data['description'],
                amount=deal_data['amount'],
                seller_id=deal_data['seller_id'],
                ton_address=self.generate_ton_address(),
                memo=memo
            )
            session.add(deal)
            await session.commit()
            await session.refresh(deal)
            return deal_id, memo
    
    def generate_ton_address(self):
        chars = string.ascii_uppercase + string.digits
        return 'UQ' + ''.join(random.choices(chars, k=46))
    
    async def get_admin_stats(self):
        async with self.async_session() as session:
            stats = {}
            
            # Total users
            result = await session.execute(select(User))
            stats['total_users'] = len(result.scalars().all())
            
            # Total deals
            result = await session.execute(select(Deal))
            stats['total_deals'] = len(result.scalars().all())
            
            # Active deals
            result = await session.execute(select(Deal).where(Deal.status == 'active'))
            stats['active_deals'] = len(result.scalars().all())
            
            # Completed deals
            result = await session.execute(select(Deal).where(Deal.status == 'completed'))
            stats['completed_deals'] = len(result.scalars().all())
            
            # Total volume
            result = await session.execute(select(Deal.amount).where(Deal.status == 'completed'))
            total_volume = sum([amount for amount, in result.all() if amount])
            stats['total_volume'] = total_volume
            
            return stats
    
    async def get_recent_deals(self, limit=10):
        async with self.async_session() as session:
            result = await session.execute(
                select(Deal).order_by(Deal.created_at.desc()).limit(limit)
            )
            return result.scalars().all()
    
    async def get_recent_users(self, limit=10):
        async with self.async_session() as session:
            result = await session.execute(
                select(User).order_by(User.created_at.desc()).limit(limit)
            )
            return result.scalars().all()
    
    async def add_referral_payment(self, referrer_id, referral_id, deal_id, amount):
        async with self.async_session() as session:
            payment = ReferralPayment(
                referrer_id=referrer_id,
                referral_id=referral_id,
                deal_id=deal_id,
                amount=amount
            )
            session.add(payment)
            await session.commit()