from models import Note, Task, Idea, MoodNote, Reminder

def format_note_item(index: int, note: Note) -> str:
    icon = "📝"
    prefix = ""
    
    if isinstance(note, Task):
        icon = "✅" if note.is_completed else "⬜"
        prefix = "[ЗАДАЧА] "
    elif isinstance(note, Idea):
        icon = "💡"
        prefix = "[ИДЕЯ] " + (f"#{' #'.join(note.tags)} " if note.tags else "")
    elif isinstance(note, Reminder):
        icon = "🔔"
        prefix = f"[НАПОМИНАНИЕ на {note.remind_at}] "
    elif isinstance(note, MoodNote):
        icon = note.mood_emoji
        prefix = "[НАСТРОЕНИЕ] "

    text = note.text.replace("\n", " | ")
    if len(text) > 60:
        text = text[:60] + "..."
        
    return f"{index + 1}. {icon} {prefix}{text}"

def format_notes_table(notes: list) -> str:
    if not notes:
        return "📭 Список пуст."
    
    lines = [f"📌 Всего записей: {len(notes)}\n"]
    for i, note in enumerate(notes):
        lines.append(format_note_item(i, note))
    return "\n".join(lines)