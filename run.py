import asyncio
from bot.main import TONGarantBot

async def main():
    bot = TONGarantBot()
    await bot.start()

if __name__ == '__main__':
    asyncio.run(main())