"""Shared pytest fixtures: temporary databases under tmp_path."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.database import DatabaseManager  # noqa: E402


def pytest_configure(config) -> None:
    """Silence a deprecation warning raised inside matplotlib's Qt toolbar (not our code)."""
    config.addinivalue_line(
        "filterwarnings",
        "ignore:Enum value .Qt..ApplicationAttribute.AA_UseHighDpiPixmaps:DeprecationWarning",
    )


@pytest.fixture
def db(tmp_path: Path):
    """An open, empty DatabaseManager on a temporary file."""
    manager = DatabaseManager()
    manager.open(tmp_path / "test.db", create=True)
    yield manager
    manager.close()


@pytest.fixture
def people_db(db: DatabaseManager) -> DatabaseManager:
    """A database with a committed 'people' table and a few rows."""
    db.execute(
        "CREATE TABLE people (id INTEGER PRIMARY KEY, name TEXT NOT NULL, age INTEGER, "
        "city TEXT DEFAULT 'İzmir')"
    )
    db.executemany(
        "INSERT INTO people (name, age, city) VALUES (?, ?, ?)",
        [("Ayşe", 30, "İstanbul"), ("Mehmet", 45, "Ankara"), ("Çağla", 22, None),
         ("Gökhan", 38, "İzmir")],
    )
    db.commit()
    return db


@pytest.fixture
def sample_db(tmp_path: Path):
    """The generated demo database, opened."""
    sys.path.insert(0, str(ROOT / "sample_data"))
    from create_sample_db import create_sample_db

    path = create_sample_db(tmp_path / "demo.db")
    manager = DatabaseManager()
    manager.open(path)
    yield manager
    manager.close()
