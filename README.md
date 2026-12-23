# PyDB Browser

Python + PySide6 ile yazılmış, [DB Browser for SQLite](https://sqlitebrowser.org) benzeri masaüstü SQLite yönetim aracı.

## Kurulum

```powershell
# Windows
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python sample_data\create_sample_db.py   # sample_data\demo.db oluşturur
python main.py sample_data\demo.db
```

```bash
# macOS / Linux
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python sample_data/create_sample_db.py && python main.py sample_data/demo.db
```

## Testler

```bash
python -m pytest -q
```

Özellik listesi için bkz. [FEATURES.md](FEATURES.md).
