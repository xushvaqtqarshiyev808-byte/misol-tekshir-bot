import asyncio
import logging
import os
from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from google import genai
from google.genai import types

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
PORT = int(os.getenv("PORT", "10000"))

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is missing")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY environment variable is missing")

router = Router()
genai_client = genai.Client(api_key=GEMINI_API_KEY)

SYSTEM_INSTRUCTION = """
Siz matematika misollari va yechimlarini tekshiruvchi qat'iy va aniq o'qituvchisiz.
Foydalanuvchi yuborgan misol va yechimni tekshirib, quyidagi shkalada faqat bitta ball bering:
- 1 : yechim va javob to'liq, to'g'ri va tushunarli.
- 0.95 : javob to'g'ri, lekin yechimi qisqa yoki ayrim izohlar tushirib qoldirilgan.
- 0 : javob noto'g'ri, yechimda xato bor yoki misol umuman to'g'ri ishlanmagan.

Javobni o'zbek tilida, qisqa va aniq quyidagi ko'rinishda bering:
Ball: [1 / 0.95 / 0]
Izoh: [qisqa sabab va xato bo'lsa to'g'ri yo'nalish]
"""


async def evaluate_math_text(user_text: str) -> str:
    def _call_gemini() -> str:
        response = genai_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=user_text,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.1,
            ),
        )
        return (response.text or "Natija olinmadi.").strip()

    return await asyncio.to_thread(_call_gemini)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(
        "Assalomu alaykum! Matematika misoli va yechimingizni yuboring.\n"
        "Men uni tekshirib, 1, 0.95 yoki 0 ball bilan baholayman."
    )


@router.message(F.text)
async def handle_math(message: Message) -> None:
    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    try:
        result = await evaluate_math_text(message.text)
        await message.answer(result[:4000])
    except Exception as exc:
        logging.exception("Error while grading math solution: %s", exc)
        await message.answer("Tekshirishda vaqtincha xatolik yuz berdi. Birozdan so'ng qayta urinib ko'ring.")


async def start_health_server() -> web.AppRunner:
    async def health_handler(_request: web.Request) -> web.Response:
        return web.Response(text="OK")

    app = web.Application()
    app.router.add_get("/", health_handler)
    app.router.add_get("/health", health_handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    return runner


async def main() -> None:
    runner = await start_health_server()
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
