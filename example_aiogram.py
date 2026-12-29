"""01Pay in an aiogram 3 bot.
    pip install aiogram
    BOT_TOKEN=… BOT_USERNAME=my_shop_bot ONEPAY_API_KEY=01p_live_… ONEPAY_URL=https://app.01pay.io python example_aiogram.py
Orders live in a JSON file only to keep the example short — use your bot's database.
"""
import asyncio, json, os
from pathlib import Path
from aiogram import Bot, Dispatcher
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message
from onepay_telegram import OnePayError, OnePayTelegram

PRICE = 9.99
FILE = Path("orders.json")
pay = OnePayTelegram(os.environ["ONEPAY_API_KEY"], os.environ["ONEPAY_URL"], bot_username=os.environ["BOT_USERNAME"])
bot = Bot(os.environ["BOT_TOKEN"])
dp = Dispatcher()

def load(): return json.loads(FILE.read_text()) if FILE.exists() else {}
def save(all_):
    tmp = FILE.with_suffix(".tmp"); tmp.write_text(json.dumps(all_, indent=2)); tmp.replace(FILE)

@dp.message(Command("buy"))
async def buy(m: Message):
    try:
        order = await asyncio.to_thread(pay.create, PRICE, description="Premium, 1 month")
    except OnePayError as e:
        print("01pay:", e)
        return await m.answer("Payments are unavailable right now. Try again in a minute.")
    all_ = load(); all_[order["reference"]] = {"checkout": order["id"], "chat": m.chat.id, "delivered": False}; save(all_)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f"Pay ${PRICE:.2f} in crypto", url=order["url"])]])
    await m.answer(f"Your order: ${PRICE:.2f}\nPay with USDT, BTC, ETH, TON and more.", reply_markup=kb)

@dp.message(CommandStart())
async def start(m: Message, command: CommandObject):
    ref = pay.reference_from_start(command.args)
    row = load().get(ref) if ref else None
    if not row:
        return await m.answer("Welcome! Send /buy to order.")
    if await asyncio.to_thread(pay.is_paid, row["checkout"]):
        await deliver(ref)
    else:
        await m.answer("Your payment is not confirmed yet — I will message you the moment it is.")

async def deliver(ref: str):
    all_ = load(); row = all_.get(ref)
    if not row or row["delivered"]:
        return
    row["delivered"] = True; save(all_)
    await bot.send_message(row["chat"], "Paid — here is your product 🎁")

async def pending():
    return [o["checkout"] for o in load().values() if not o["delivered"]]

async def on_paid(cid: str):
    all_ = load()
    ref = next((r for r, o in all_.items() if o["checkout"] == cid), None)
    if ref:
        await deliver(ref)

async def main():
    asyncio.create_task(pay.awatch(pending, on_paid))
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
