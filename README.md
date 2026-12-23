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

## Testler ve doğrulama

```bash
python -m pytest -q                         # core + offscreen GUI testleri
python -c "import app.ui.main_window"       # import kontrolü
QT_QPA_PLATFORM=offscreen python main.py --smoke-test   # pencereyi kurar, sekmeleri dener, exit 0
```
(Windows PowerShell: `$env:QT_QPA_PLATFORM="offscreen"; python main.py --smoke-test`)

## Mimari

- `app/core/` — saf Python (Qt yok): `DatabaseManager` (elle transaction yönetimi, merkezi SQL log), şema okuma, SQL bölme/çalıştırma, DDL üretimi, CSV/SQL dump, pragmalar. pytest ile GUI açmadan test edilir.
- `app/ui/` — PySide6 arayüzü: ana pencere, 4 sekme, 3 panel, diyaloglar. Tüm metinler `app/ui/i18n.py` üzerinden.
- Değişiklikler daima bir transaction içinde tutulur; **Değişiklikleri Yaz** (`Ctrl+S`) kalıcı yapar, **Geri Al** iptal eder.

Özellik listesi için bkz. [FEATURES.md](FEATURES.md).
