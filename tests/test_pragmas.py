import pytest

from app.core import pragmas


def test_get_pragmas(people_db):
    values = pragmas.get_pragmas(people_db)
    assert values["foreign_keys"] is False
    assert values["journal_mode"] == "DELETE"
    assert values["synchronous"] in ("OFF", "NORMAL", "FULL", "EXTRA")
    assert values["encoding"] == "UTF-8"
    assert values["page_size"] > 0
    assert values["auto_vacuum"] == "NONE"
    with pytest.raises(ValueError):
        pragmas.get_pragma(people_db, "evil; DROP TABLE x")


def test_set_pragma(people_db):
    pragmas.set_pragma(people_db, "foreign_keys", True)
    assert pragmas.get_pragma(people_db, "foreign_keys") is True
    pragmas.set_pragma(people_db, "user_version", 7)
    assert pragmas.get_pragma(people_db, "user_version") == 7
    pragmas.set_pragma(people_db, "synchronous", "normal")
    assert pragmas.get_pragma(people_db, "synchronous") == "NORMAL"
    pragmas.set_pragma(people_db, "journal_mode", "WAL")
    assert pragmas.get_pragma(people_db, "journal_mode") == "WAL"
    pragmas.set_pragma(people_db, "journal_mode", "DELETE")


def test_set_pragma_validation(people_db):
    with pytest.raises(ValueError):
        pragmas.set_pragma(people_db, "encoding", "UTF-16")
    with pytest.raises(ValueError):
        pragmas.set_pragma(people_db, "journal_mode", "BOGUS")
    with pytest.raises(ValueError):
        pragmas.format_pragma_value("user_version", "1; DROP TABLE people")
    assert pragmas.format_pragma_value("foreign_keys", "ON") == "1"


def test_set_pragma_refuses_inside_transaction(people_db):
    people_db.execute("DELETE FROM people")
    with pytest.raises(RuntimeError):
        pragmas.set_pragma(people_db, "foreign_keys", True)
