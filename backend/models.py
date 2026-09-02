# -*- coding: utf-8 -*-
"""מודל האירוע וההמרה בין שורת DB לייצוג שה-API מחזיר."""
from dataclasses import dataclass
from typing import Optional


@dataclass
class Event:
    id: str
    title: str
    description: Optional[str]
    event_date: str                 # YYYY-MM-DD
    end_date: Optional[str]         # YYYY-MM-DD
    event_time: Optional[str]       # HH:MM
    created_at: str
    updated_at: str

    @classmethod
    def from_row(cls, row) -> "Event":
        return cls(
            id=row["id"],
            title=row["title"],
            description=row["description"],
            event_date=row["event_date"],
            end_date=row["end_date"],
            event_time=row["event_time"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def to_api_dict(self) -> dict:
        """
        שמות השדות כאן הם החוזה הקיים מול ה-frontend (date / time), ולא
        שמות העמודות ב-DB (event_date / event_time). שינוי כאן שובר את
        Calendar.jsx ו-App.jsx - לכן הם נשמרים כפי שהיו.
        """
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "date": self.event_date,
            "end_date": self.end_date,
            "time": self.event_time,
        }
