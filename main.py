import asyncio
import json
import logging
import os
import re
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

TOKEN = os.getenv("BOT_TOKEN")  # лучше так, чем хранить токен в коде

BASE_DIR = Path(__file__).parent
NOTES_DIR = BASE_DIR / "notes"
USER_DB_FILE = BASE_DIR / "users.json"

class NoteStates(StatesGroup):
    waiting_new_filename = State()
    waiting_edit_text = State()


def load_users_db() -> dict:
    if not USER_DB_FILE.exists():
        return {}
    try:
        with open(USER_DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_users_db(data: dict) -> None:
    with open(USER_DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_user_dir(user_id: int) -> Path:
    p = NOTES_DIR / str(user_id)
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_active_file(user_id: int) -> str | None:
    db = load_users_db()
    return db.get(str(user_id), {}).get("active_file")


def set_active_file(user_id: int, filename: str) -> None:
    db = load_users_db()
    if str(user_id) not in db:
        db[str(user_id)] = {}
    db[str(user_id)]["active_file"] = filename
    save_users_db(db)


def normalize_filename(name: str) -> str | None:
    if not name:
        return None

    name = name.strip()
    if not name:
        return None

    if not name.lower().endswith(".md"):
        name = name + ".md"

    if "/" in name or "\\" in name:
        return None

    if not re.fullmatch(r"[0-9A-Za-zА-Яа-я _\-.]+\.md", name):
        return None

    return name


def read_thoughts(file_path: Path) -> list[str]:
    if not file_path.exists():
        return []
    text = file_path.read_text(encoding="utf-8")

    text = text.replace("\r\n", "\n").strip()
    if not text:
        return []

    parts = re.split(r"\n\s*\n", text)
    out = []
    for p in parts:
        p = p.strip()
        if p:
            out.append(p)
    return out


def write_thoughts(file_path: Path, thoughts: list[str]) -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    text = "\n\n".join([t.strip() for t in thoughts if t.strip()])
    if text:
        text += "\n"
    file_path.write_text(text, encoding="utf-8")


def append_thought(file_path: Path, thought: str) -> None:
    thought = (thought or "").strip()
    if not thought:
        return

    file_path.parent.mkdir(parents=True, exist_ok=True)

    if file_path.exists():
        old = file_path.read_text(encoding="utf-8").rstrip()
        if old:
            new_text = old + "\n\n" + thought + "\n"
        else:
            new_text = thought + "\n"
    else:
        new_text = thought + "\n"

    file_path.write_text(new_text, encoding="utf-8")


HELP_TEXT = (
    "Команды:\n"
    "/new — создать новый файл и сделать его активным\n"
    "/change filename.md — переключить активный файл\n"
    "/view — показать все мысли с нумерацией\n"
    "/note N — показать мысль N\n"
    "/edit N — заменить мысль N\n"
    "/delete N — удалить мысль N\n"
    "/merge file1.md file2.md newfile.md — слить два файла в новый\n"
)

dp = Dispatcher()

@dp.message(CommandStart())
async def start_cmd(message: Message) -> None:
    await message.answer(
        "Привет! Я личный блокнот.\n\n" + HELP_TEXT
    )


@dp.message(Command("help"))
async def help_cmd(message: Message) -> None:
    await message.answer(HELP_TEXT)


@dp.message(Command("new"))
async def new_cmd(message: Message, state: FSMContext) -> None:
    await state.set_state(NoteStates.waiting_new_filename)
    await message.answer("Напиши имя файла (например: ideas.md). Имя не должно быть пустым.")


@dp.message(NoteStates.waiting_new_filename, F.text)
async def new_filename_step(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id
    name = normalize_filename(message.text)

    if name is None:
        await message.answer("Не получилось. Введи нормальное имя файла, например: notes.md")
        return

    user_dir = get_user_dir(user_id)
    file_path = user_dir / name

    if not file_path.exists():
        file_path.write_text("", encoding="utf-8")

    set_active_file(user_id, name)
    await state.clear()

    await message.answer(f"Ок! Активный файл теперь: {name}\nТеперь отправляй мысли обычными сообщениями.")


@dp.message(Command("change"))
async def change_cmd(message: Message) -> None:
    user_id = message.from_user.id
    parts = (message.text or "").split(maxsplit=1)

    if len(parts) < 2:
        await message.answer("Использование: /change filename.md")
        return

    name = normalize_filename(parts[1])
    if name is None:
        await message.answer("Неправильное имя файла. Пример: /change work.md")
        return

    user_dir = get_user_dir(user_id)
    file_path = user_dir / name
    if not file_path.exists():
        file_path.write_text("", encoding="utf-8")

    set_active_file(user_id, name)
    await message.answer(f"Переключил. Активный файл: {name}")


@dp.message(Command("view"))
async def view_cmd(message: Message) -> None:
    user_id = message.from_user.id
    active = get_active_file(user_id)

    if not active:
        await message.answer("У тебя нет активного файла. Сделай /new")
        return

    file_path = get_user_dir(user_id) / active
    thoughts = read_thoughts(file_path)

    if not thoughts:
        await message.answer(f"Файл {active} пустой.")
        return

    lines = []
    for i, t in enumerate(thoughts, start=1):
        one_line = t.replace("\n", " ")
        if len(one_line) > 80:
            one_line = one_line[:80] + "..."
        lines.append(f"{i}) {one_line}")

    await message.answer("Мысли:\n" + "\n".join(lines))


@dp.message(Command("note"))
async def note_cmd(message: Message) -> None:
    user_id = message.from_user.id
    active = get_active_file(user_id)

    if not active:
        await message.answer("Сначала сделай /new")
        return

    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /note 3")
        return

    try:
        n = int(parts[1])
    except Exception:
        await message.answer("Нужен номер, например: /note 3")
        return

    file_path = get_user_dir(user_id) / active
    thoughts = read_thoughts(file_path)

    if n < 1 or n > len(thoughts):
        await message.answer(f"Нет такой мысли. Сейчас мыслей: {len(thoughts)}")
        return

    await message.answer(f"Мысль #{n}:\n\n{thoughts[n - 1]}")


@dp.message(Command("delete"))
async def delete_cmd(message: Message) -> None:
    user_id = message.from_user.id
    active = get_active_file(user_id)

    if not active:
        await message.answer("Сначала сделай /new")
        return

    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /delete 2")
        return

    try:
        n = int(parts[1])
    except Exception:
        await message.answer("Нужен номер, например: /delete 2")
        return

    file_path = get_user_dir(user_id) / active
    thoughts = read_thoughts(file_path)

    if n < 1 or n > len(thoughts):
        await message.answer(f"Нет такой мысли. Сейчас мыслей: {len(thoughts)}")
        return

    deleted = thoughts.pop(n - 1)
    write_thoughts(file_path, thoughts)

    short = deleted.replace("\n", " ")
    if len(short) > 60:
        short = short[:60] + "..."
    await message.answer(f"Удалил мысль #{n}: {short}")


@dp.message(Command("edit"))
async def edit_cmd(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id
    active = get_active_file(user_id)

    if not active:
        await message.answer("Сначала сделай /new")
        return

    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /edit 5")
        return

    try:
        n = int(parts[1])
    except Exception:
        await message.answer("Нужен номер, например: /edit 5")
        return

    file_path = get_user_dir(user_id) / active
    thoughts = read_thoughts(file_path)

    if n < 1 or n > len(thoughts):
        await message.answer(f"Нет такой мысли. Сейчас мыслей: {len(thoughts)}")
        return

    await state.set_state(NoteStates.waiting_edit_text)
    await state.update_data(edit_index=n)

    await message.answer(
        f"Ок, редактируем мысль #{n}.\n"
        "Пришли новый текст одним сообщением."
    )


@dp.message(NoteStates.waiting_edit_text, F.text)
async def edit_text_step(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id
    active = get_active_file(user_id)

    if not active:
        await state.clear()
        await message.answer("Что-то пошло не так: нет активного файла. Сделай /new")
        return

    data = await state.get_data()
    n = data.get("edit_index")

    try:
        n = int(n)
    except Exception:
        await state.clear()
        await message.answer("Что-то пошло не так с номером мысли. Попробуй /edit ещё раз.")
        return

    new_text = (message.text or "").strip()
    if not new_text:
        await message.answer("Пустой текст нельзя. Пришли новый текст ещё раз.")
        return

    file_path = get_user_dir(user_id) / active
    thoughts = read_thoughts(file_path)

    if n < 1 or n > len(thoughts):
        await state.clear()
        await message.answer("Мысль уже не найдена (возможно, файл изменился).")
        return

    thoughts[n - 1] = new_text
    write_thoughts(file_path, thoughts)

    await state.clear()
    await message.answer(f"Готово! Обновил мысль #{n}.")


@dp.message(Command("merge"))
async def merge_cmd(message: Message) -> None:
    user_id = message.from_user.id
    parts = (message.text or "").split()

    if len(parts) != 4:
        await message.answer("Использование: /merge file1.md file2.md newfile.md")
        return

    f1 = normalize_filename(parts[1])
    f2 = normalize_filename(parts[2])
    f3 = normalize_filename(parts[3])

    if f1 is None or f2 is None or f3 is None:
        await message.answer("Плохие имена файлов. Пример: /merge a.md b.md c.md")
        return

    user_dir = get_user_dir(user_id)
    p1 = user_dir / f1
    p2 = user_dir / f2
    p3 = user_dir / f3

    if not p1.exists():
        await message.answer(f"Нет файла {f1}")
        return
    if not p2.exists():
        await message.answer(f"Нет файла {f2}")
        return

    t1 = read_thoughts(p1)
    t2 = read_thoughts(p2)

    merged = t1 + t2
    write_thoughts(p3, merged)

    await message.answer(f"Слил файлы в {f3}. Мыслей получилось: {len(merged)}")



@dp.message(F.text)
async def any_text_as_thought(message: Message) -> None:
    # если это команда, не трогаем (на всякий)
    if message.text and message.text.startswith("/"):
        return

    user_id = message.from_user.id
    active = get_active_file(user_id)

    if not active:
        await message.answer("Сначала создай файл: /new")
        return

    file_path = get_user_dir(user_id) / active
    append_thought(file_path, message.text)

    await message.answer(f"Записал в {active}.")


async def main() -> None:
    logging.basicConfig(level=logging.INFO)

    if not TOKEN:
        raise RuntimeError("Не найден BOT_TOKEN в переменных окружения.")

    NOTES_DIR.mkdir(parents=True, exist_ok=True)

    bot = Bot(token=TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
