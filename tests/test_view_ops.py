import sqlite3

import pytest

from app.core import schema, view_ops
from app.core.view_ops import TriggerDef


def test_build_view_and_validate():
    assert view_ops.build_create_view_sql('a"b', "SELECT 1 ; ") == 'CREATE VIEW "a""b" AS\nSELECT 1'
    assert view_ops.validate_view("", "SELECT 1") == "empty_name"
    assert view_ops.validate_view("v", " -- not yet\n") == "empty_select"
    assert view_ops.validate_view("v", "SELECT 1; SELECT 2") == "one_select"
    assert view_ops.validate_view("v", "DELETE FROM t") == "one_select"
    assert view_ops.validate_view("v", "WITH a AS (SELECT 1) SELECT * FROM a;") is None


def test_create_view_rejects_unknown_columns(people_db):
    view_ops.create_view(people_db, "genç kişiler", "SELECT name FROM people WHERE age < 31;")
    assert people_db.fetchall('SELECT * FROM "genç kişiler"') == [("Ayşe",), ("Çağla",)]
    for select in ("SELECT nope FROM people", "SELECT * FROM missing", "SELECT FROM"):
        with pytest.raises(sqlite3.Error):
            view_ops.create_view(people_db, "bad", select)
    assert schema.list_views(people_db) == ["genç kişiler"]


def test_build_and_validate_trigger():
    trigger = TriggerDef("t1", "people", "BEFORE", "UPDATE", ["age", "city"], "NEW.age > 3",
                         "SELECT 1; DELETE FROM x WHERE a = ';'")
    assert view_ops.build_create_trigger_sql(trigger) == (
        'CREATE TRIGGER "t1"\nBEFORE UPDATE OF "age", "city" ON "people"\nWHEN NEW.age > 3\n'
        "BEGIN\n    SELECT 1;\n    DELETE FROM x WHERE a = ';';\nEND")
    assert view_ops.validate_trigger(trigger) is None
    assert view_ops.validate_trigger(TriggerDef("", "t", body="SELECT 1")) == "empty_name"
    assert view_ops.validate_trigger(TriggerDef("t", "t")) == "empty_body"
    assert view_ops.validate_trigger(TriggerDef("t", "t", body="DROP TABLE x")) == \
        "body_statements"


@pytest.mark.parametrize("event", view_ops.TRIGGER_EVENTS)
def test_create_trigger_works_and_is_checked(people_db, event):
    people_db.execute("CREATE TABLE log (msg TEXT)")
    trigger = TriggerDef("trg", "people", "AFTER", event, body="INSERT INTO log VALUES ('x')")
    view_ops.create_trigger(people_db, trigger)
    people_db.execute({"INSERT": "INSERT INTO people (name) VALUES ('Ece')",
                       "UPDATE": "UPDATE people SET age = 1 WHERE id = 1",
                       "DELETE": "DELETE FROM people WHERE id = 1"}[event])
    assert people_db.fetchall("SELECT msg FROM log") == [("x",)]
    bad = TriggerDef("bad", "people", "AFTER", event, body="INSERT INTO nowhere VALUES (1)")
    with pytest.raises(sqlite3.Error):
        view_ops.create_trigger(people_db, bad)
    assert schema.list_triggers(people_db) == ["trg"]


def test_instead_of_trigger_makes_a_view_writable(people_db):
    view_ops.create_view(people_db, "v", "SELECT id, name FROM people")
    view_ops.create_trigger(people_db, TriggerDef(
        "v_ins", "v", "INSTEAD OF", "INSERT", body="INSERT INTO people (name) VALUES (NEW.name)"))
    people_db.execute("INSERT INTO v (name) VALUES ('Umut')")
    assert people_db.fetchone("SELECT COUNT(*) FROM people WHERE name = 'Umut'") == (1,)
    with pytest.raises(sqlite3.Error):
        view_ops.create_trigger(people_db, TriggerDef(
            "v_bad", "v", "INSTEAD OF", "DELETE", body="DELETE FROM missing"))
