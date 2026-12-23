from app.core.history import QueryHistory, default_history_path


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


def test_history_favorites_remove_and_default_path(tmp_path, monkeypatch):
    monkeypatch.setenv("PYDB_DATA_DIR", str(tmp_path / "data"))
    assert default_history_path() == tmp_path / "data" / "history.json"
    h = QueryHistory(default_history_path())
    h.add("SELECT 1")
    snippet = h.add_favorite("  SELECT * FROM urunler  ", "Ürün listesi", "demo.db")
    assert snippet.favorite and snippet.sql == "SELECT * FROM urunler"
    assert h.add_favorite("   ") is None
    assert h.search("ürün LİSTESİ") == [snippet]
    h.remove(snippet)
    assert h.favorites() == [] and len(QueryHistory(default_history_path()).entries) == 1
