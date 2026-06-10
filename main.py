import asyncio
import logging
import os
from pathlib import Path
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from models import Notebook, Note, Task, Idea, Reminder, MoodNote
from utils import format_notes_table

TOKEN = os.getenv("BOT_TOKEN")
BASE_DIR = Path(__file__).parent
NOTES_DIR = BASE_DIR / "notes"
USER_DB_FILE = BASE_DIR / "users.json"

class NoteStates(StatesGroup):
    waiting_new_filename = State()
    waiting_edit_text = State()

import json
def load_users_db() -> dict:
    if not USER_DB_FILE.exists(): return {}
    try:
        with open(USER_DB_FILE, "r", encoding="utf-8") as f: return json.load(f)
    except Exception: return {}

def save_users_db(data: dict) -> None:
    with open(USER_DB_FILE, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)

def get_active_file(user_id: int) -> str | None:
    return load_users_db().get(str(user_id), {}).get("active_file")

def set_active_file(user_id: int, filename: str) -> None:
    db = load_users_db()
    if str(user_id) not in db: db[str(user_id)] = {}
    db[str(user_id)]["active_file"] = filename
    save_users_db(db)

def get_notebook(user_id: int) -> Notebook | None:
    active = get_active_file(user_id)
    if not active: return None
    filename = active.replace(".json", "").replace(".md", "")
    return Notebook(filename, user_id, NOTES_DIR)

dp = Dispatcher()

@dp.message(CommandStart())
async def start_cmd(message: Message) -> None:
    await message.answer(
        "Привет! Я твой ООП-блокнот 🧠\n\n"
        "Команды:\n"
        "/new <имя> — создать/открыть блокнот\n"
        "/note <текст> — добавить обычную заметку\n"
        "/task <текст> — добавить задачу\n"
        "/idea <текст> — добавить идею\n"
        "/mood <эмодзи> <текст> — запись настроения\n"
        "/view — показать все записи\n"
        "/tasks — показать только задачи\n"
        "/done <номер> — отметить задачу выполненной\n"
        "/edit <номер> — изменить запись\n"
        "/delete <номер> — удалить запись\n"
        "/search <текст> — поиск по записям"
    )

@dp.message(Command("new"))
async def new_cmd(message: Message, state: FSMContext) -> None:
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Напиши имя блокнота, например: /new work")
        return
    filename = parts[1].strip().replace(".md", "").replace(".json", "")
    set_active_file(message.from_user.id, filename)
    await message.answer(f"📂 Открыт блокнот: *{filename}*", parse_mode="Markdown")

@dp.message(Command("note"))
async def add_note_cmd(message: Message) -> None:
    nb = get_notebook(message.from_user.id)
    if not nb: return await message.answer("Сначала создай блокнот: /new <имя>")
    
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2: return await message.answer("Введи текст: /note Текст заметки")
    
    nb.add_note(Note(parts[1]))
    await message.answer("📝 Заметка добавлена!")

@dp.message(Command("task"))
async def add_task_cmd(message: Message) -> None:
    nb = get_notebook(message.from_user.id)
    if not nb: return await message.answer("Сначала создай блокнот: /new <имя>")
    
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2: return await message.answer("Введи задачу: /task Сделать домашку")
    
    nb.add_note(Task(parts[1]))
    await message.answer("⬜ Задача добавлена!")

@dp.message(Command("idea"))
async def add_idea_cmd(message: Message) -> None:
    nb = get_notebook(message.from_user.id)
    if not nb: return await message.answer("Сначала создай блокнот: /new <имя>")
    
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2: return await message.answer("Введи идею: /idea Сделать робота #python #ai")
    
    text = parts[1]
    tags = [word for word in text.split() if word.startswith("#")]
    nb.add_note(Idea(text, tags))
    await message.answer("💡 Идея сохранена!")

@dp.message(Command("mood"))
async def add_mood_cmd(message: Message) -> None:
    nb = get_notebook(message.from_user.id)
    if not nb: return await message.answer("Сначала создай блокнот: /new <имя>")
    
    parts = message.text.split(maxsplit=2)
    if len(parts) < 3: return await message.answer("Формат: /mood 😊 Отличный день!")
    
    nb.add_note(MoodNote(parts[2], parts[1]))
    await message.answer(f"{parts[1]} Настроение записано!")

@dp.message(Command("view"))
async def view_cmd(message: Message) -> None:
    nb = get_notebook(message.from_user.id)
    if not nb: return await message.answer("Сначала создай блокнот: /new <имя>")
    
    await message.answer(format_notes_table(nb.get_all_notes()))

@dp.message(Command("tasks"))
async def tasks_cmd(message: Message) -> None:
    nb = get_notebook(message.from_user.id)
    if not nb: return await message.answer("Сначала создай блокнот: /new <имя>")
    
    await message.answer(format_notes_table(nb.get_tasks()))

@dp.message(Command("done"))
async def done_cmd(message: Message) -> None:
    nb = get_notebook(message.from_user.id)
    if not nb: return await message.answer("Сначала создай блокнот: /new <имя>")
    
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2: return await message.answer("Укажи номер: /done 1")
    
    try:
        idx = int(parts[1]) - 1
        note = nb.get_note(idx)
        if isinstance(note, Task):
            note.toggle_completed()
            nb._save()
            status = "✅ Выполнено" if note.is_completed else "⬜ В процессе"
            await message.answer(f"Статус изменен: {status}")
        else:
            await message.answer("Это не задача!")
    except (ValueError, IndexError):
        await message.answer("Неверный номер записи.")

@dp.message(Command("search"))
async def search_cmd(message: Message) -> None:
    nb = get_notebook(message.from_user.id)
    if not nb: return await message.answer("Сначала создай блокнот: /new <имя>")
    
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2: return await message.answer("Что ищем? /search ключевое_слово")
    
    results = nb.search_notes(parts[1])
    if not results:
        await message.answer("🔍 Ничего не найдено.")
    else:
        await message.answer(f"🔍 Найдено {len(results)} записей:\n\n" + format_notes_table(results))

@dp.message(Command("delete"))
async def delete_cmd(message: Message) -> None:
    nb = get_notebook(message.from_user.id)
    if not nb: return await message.answer("Сначала создай блокнот: /new <имя>")
    
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2: return await message.answer("Укажи номер: /delete 1")
    
    try:
        idx = int(parts[1]) - 1
        deleted = nb.delete_note(idx)
        if deleted:
            nb._save()
            await message.answer(f"🗑 Удалено: {deleted.text[:30]}...")
        else:
            await message.answer("Неверный номер.")
    except ValueError:
        await message.answer("Нужен номер записи.")

@dp.message(Command("edit"))
async def edit_cmd(message: Message, state: FSMContext) -> None:
    nb = get_notebook(message.from_user.id)
    if not nb: return await message.answer("Сначала создай блокнот: /new <имя>")
    
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2: return await message.answer("Укажи номер: /edit 1")
    
    try:
        idx = int(parts[1]) - 1
        if nb.get_note(idx):
            await state.update_data(edit_index=idx)
            await state.set_state(NoteStates.waiting_edit_text)
            await message.answer("Пришли новый текст для этой записи:")
        else:
            await message.answer("Неверный номер.")
    except ValueError:
        await message.answer("Нужен номер записи.")

@dp.message(NoteStates.waiting_edit_text, F.text)
async def edit_text_step(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    idx = data.get("edit_index")
    
    nb = get_notebook(message.from_user.id)
    if nb and nb.edit_note(idx, message.text):
        await message.answer("✏️ Запись обновлена!")
    else:
        await message.answer("❌ Ошибка при обновлении.")
    
    await state.clear()

async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    if not TOKEN:
        raise RuntimeError("Не найден BOT_TOKEN в переменных окружения.")
    
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    bot = Bot(token=TOKEN)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())