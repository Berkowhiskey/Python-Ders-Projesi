from app.core.history import QueryHistory


def test_history_persistence_and_search(tmp_path):
    path = tmp_path / "h" / "history.json"
    h = QueryHistory(path, max_entries=3)
    assert h.add("  ") is None
    h.add("SELECT 1", "a.db")
    h.add("SELECT 1", "a.db")  # duplicate collapsed
    h.add("SELECT * FROM çalışanlar")
    assert len(h.entries) == 2
    assert h.search("ÇALIŞANLAR")[0].sql == "SELECT * FROM çalışanlar"
    h.set_favorite(h.entries[1], True, title="bir")
    for i in range(5):
        h.add(f"SELECT {i + 10}")
    assert len(h.favorites()) == 1 and len(h.entries) == 4
    reloaded = QueryHistory(path)
    assert [e.sql for e in reloaded.entries] == [e.sql for e in h.entries]
    reloaded.clear()
    assert [e.title for e in reloaded.entries] == ["bir"]


def test_history_corrupt_file(tmp_path):
    path = tmp_path / "history.json"
    path.write_text("{not json", encoding="utf-8")
    assert QueryHistory(path).entries == []
