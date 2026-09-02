import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import pytest  # noqa: E402


def pytest_addoption(parser):
    parser.addoption(
        "--run-live",
        action="store_true",
        default=False,
        help="הרץ בדיקות מול OpenAI החי (עולה כסף)",
    )


def pytest_configure(config):
    config.addinivalue_line("markers", "live: קריאה אמיתית ל-OpenAI")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--run-live"):
        return
    skip_live = pytest.mark.skip(reason="יש להריץ עם pytest --run-live")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip_live)


@pytest.fixture
def db(tmp_path, monkeypatch):
    """
    מסד SQLite נקי לכל בדיקה, בתיקייה זמנית.

    database._resolve_path קורא את DB_PATH בכל חיבור מחדש (ולא פעם אחת
    בטעינת המודול), ולכן ה-monkeypatch כאן באמת מנתב את כל הכתיבות
    למסד הזמני ולא למסד האמיתי.
    """
    import database
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    database.init_db()
    return tmp_path / "test.db"
