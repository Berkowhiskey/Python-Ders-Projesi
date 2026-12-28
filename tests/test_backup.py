import sqlite3
from datetime import datetime

import pytest

from app.core.backup import backup_database, backup_path
from app.core.database import DatabaseManager


def test_backup_path_never_overwrites(tmp_path):
    now = datetime(2026, 12, 28, 12, 0, 5)
    first = backup_path(tmp_path / "mağaza.db", now)
    assert first == tmp_path / "mağaza_yedek_20261228_120005.db"
    first.touch()
    assert backup_path(tmp_path / "mağaza.db", now).name == "mağaza_yedek_20261228_120005_2.db"


@pytest.mark.parametrize("journal_mode", ["DELETE", "WAL"])
def test_backup_has_the_written_state_only(people_db, journal_mode):
    people_db.execute(f"PRAGMA journal_mode = {journal_mode}")
    people_db.execute("UPDATE people SET age = 31 WHERE id = 1")
    people_db.commit()
    people_db.execute("DELETE FROM people")  # not written yet
    path = backup_database(people_db)
    copy = sqlite3.connect(path)
    assert copy.execute("SELECT COUNT(*), MIN(age) FROM people").fetchone() == (4, 22)
    assert copy.execute("SELECT age FROM people WHERE id = 1").fetchone() == (31,)
    assert copy.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    copy.close()
    assert people_db.in_transaction  # the pending change is still there
    with pytest.raises(FileExistsError):
        backup_database(people_db, path)


def test_backup_needs_a_file_and_cleans_up(people_db, tmp_path):
    memory = DatabaseManager()
    memory.open(":memory:", create=True)
    with pytest.raises(ValueError):
        backup_database(memory)
    memory.close()
    with pytest.raises(sqlite3.Error):
        backup_database(people_db, tmp_path / "missing folder" / "x.db")
