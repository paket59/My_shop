from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, Message

from keyboards.inline import get_settings_kb
from keyboards.reply import get_main_menu

router = Router()

@router.message(F.text=='Настройки ⚙')
async def hsndle_settings_menu(message: Message):
    '''настройки'''
    await message.answer("⚙ Настройки", reply_marku=get_settings_kb())

@router.callback_query(F.data == 'back_to_menu')
async def handle_back_to_main_menu(callback: CallbackQuery):
    await callback.message.delete()
    await callback.message.answer('Главное меню 👇', reply_markup=get_main_menu())