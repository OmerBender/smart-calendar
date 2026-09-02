# -*- coding: utf-8 -*-
"""
מיגרציה חד-פעמית: ייבוא האירועים מ-events.json למסד ה-SQL.

בטוח להרצה חוזרת - אירוע שכבר קיים (לפי מזהה, או לפי שילוב של
כותרת+תאריך+שעה עבור רשומות ישנות בלי מזהה) לא מיובא פעם שנייה.

הרצה:
    python backend/migrate_json_to_db.py
    python backend/migrate_json_to_db.py --json path/to/events.json --dry-run
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import repository  # noqa: E402
from database import DB_PATH, init_db  # noqa: E402

DEFAULT_JSON = Path(__file__).parent / "events.json"


def load_json_events(path: Path) -> list:
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} אינו מכיל רשימת אירועים")
    return data


def migrate(json_path: Path = DEFAULT_JSON, dry_run: bool = False) -> dict:
    """מחזיר סיכום: כמה יובאו, כמה דולגו, כמה נכשלו."""
    init_db()
    raw_events = load_json_events(json_path)

    imported, skipped, failed = 0, 0, []

    for raw in raw_events:
        try:
            title = (raw.get("title") or "").strip()
            event_date = raw.get("date")
            if not title or not event_date:
                failed.append(f"רשומה בלי כותרת או תאריך: {raw}")
                continue

            event_time = raw.get("time")
            event_id = raw.get("id")

            # שתי בדיקות כפילות: לפי מזהה (מדויקת) ולפי תוכן (לרשומות ישנות).
            if event_id and repository.get_by_id(event_id) is not None:
                skipped += 1
                continue
            if repository.exists_same_event(title, event_date, event_time):
                skipped += 1
                continue

            if not dry_run:
                repository.create(
                    title=title,
                    event_date=event_date,
                    event_time=event_time,
                    end_date=raw.get("end_date"),
                    description=raw.get("description"),
                    event_id=event_id,
                )
            imported += 1
        except Exception as e:                      # noqa: BLE001
            failed.append(f"{raw}: {e}")

    return {"imported": imported, "skipped": skipped, "failed": failed,
            "total_in_json": len(raw_events)}


def main() -> int:
    parser = argparse.ArgumentParser(description="ייבוא events.json למסד SQL")
    parser.add_argument("--json", type=Path, default=DEFAULT_JSON,
                        help="נתיב לקובץ events.json")
    parser.add_argument("--dry-run", action="store_true",
                        help="הרצה יבשה - מדווח בלי לכתוב למסד")
    args = parser.parse_args()

    result = migrate(args.json, dry_run=args.dry_run)

    print(f"מסד נתונים : {DB_PATH}")
    print(f"קובץ מקור   : {args.json}")
    print(f"סה\"כ ב-JSON : {result['total_in_json']}")
    print(f"יובאו       : {result['imported']}{' (הרצה יבשה)' if args.dry_run else ''}")
    print(f"דולגו (קיימים): {result['skipped']}")
    if result["failed"]:
        print(f"נכשלו       : {len(result['failed'])}")
        for line in result["failed"]:
            print(f"  - {line}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
