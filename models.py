import json
import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any

class Note:
    def __init__(self, text: str, note_type: str = "note"):
        self.id = int(datetime.now().timestamp() * 1000) # Уникальный ID
        self.text = text
        self.type = note_type
        self.created_at = datetime.now().isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return self.__dict__

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Note':
        note = cls(data['text'], data['type'])
        note.id = data['id']
        note.created_at = data['created_at']
        return note

class Task(Note):
    def __init__(self, text: str):
        super().__init__(text, note_type="task")
        self.is_completed = False

    def toggle_completed(self):
        self.is_completed = not self.is_completed

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Task':
        task = cls(data['text'])
        task.id = data['id']
        task.is_completed = data['is_completed']
        task.created_at = data['created_at']
        return task

class Idea(Note):
    def __init__(self, text: str, tags: List[str] = None):
        super().__init__(text, note_type="idea")
        self.tags = tags or []

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Idea':
        idea = cls(data['text'], data.get('tags', []))
        idea.id = data['id']
        idea.created_at = data['created_at']
        return idea

class Reminder(Note):
    def __init__(self, text: str, remind_at: str):
        super().__init__(text, note_type="reminder")
        self.remind_at = remind_at # Формат: "DD.MM.YYYY HH:MM"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Reminder':
        rem = cls(data['text'], data['remind_at'])
        rem.id = data['id']
        rem.created_at = data['created_at']
        return rem

class MoodNote(Note):
    def __init__(self, text: str, mood_emoji: str):
        super().__init__(text, note_type="mood")
        self.mood_emoji = mood_emoji

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MoodNote':
        mood = cls(data['text'], data['mood_emoji'])
        mood.id = data['id']
        mood.created_at = data['created_at']
        return mood

# Фабрика для восстановления объектов из JSON
NOTE_CLASSES = {
    "note": Note,
    "task": Task,
    "idea": Idea,
    "reminder": Reminder,
    "mood": MoodNote
}

class Notebook:
    def __init__(self, filename: str, user_id: int, base_dir: Path):
        self.filename = filename
        self.user_id = user_id
        self.base_dir = base_dir
        self.filepath = base_dir / str(user_id) / f"{filename}.json"
        self.notes: List[Note] = []
        self.last_edited: str = datetime.now().isoformat()
        self._load()

    def _load(self):
        if self.filepath.exists():
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.last_edited = data.get("last_edited", self.last_edited)
                    for note_data in data.get("notes", []):
                        note_cls = NOTE_CLASSES.get(note_data["type"], Note)
                        self.notes.append(note_cls.from_dict(note_data))
            except Exception:
                self.notes = []

    def _save(self):
        self.filepath.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "filename": self.filename,
            "last_edited": datetime.now().isoformat(),
            "notes": [note.to_dict() for note in self.notes]
        }
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.last_edited = data["last_edited"]

    def add_note(self, note: Note):
        self.notes.append(note)
        self._save()

    def edit_note(self, index: int, new_text: str) -> bool:
        if 0 <= index < len(self.notes):
            self.notes[index].text = new_text
            self._save()
            return True
        return False

    def delete_note(self, index: int) -> Optional[Note]:
        if 0 <= index < len(self.notes):
            return self.notes.pop(index)
        return None

    def get_all_notes(self) -> List[Note]:
        return self.notes

    def get_note(self, index: int) -> Optional[Note]:
        if 0 <= index < len(self.notes):
            return self.notes[index]
        return None

    def get_tasks(self) -> List[Task]:
        return [n for n in self.notes if n.type == "task"]

    def search_notes(self, query: str) -> List[Note]:
        query = query.lower()
        return [n for n in self.notes if query in n.text.lower()]