"""Copia consistente de SQLite; no modifica la base original."""
import sqlite3, os
from datetime import datetime
from pathlib import Path
source=Path(os.environ.get('EXKLUSIVE_DB',str(Path(__file__).with_name('taller.db'))))
if not source.is_file():raise SystemExit('No existe una base de datos para respaldar.')
folder=Path(__file__).with_name('backups');folder.mkdir(exist_ok=True)
dest=folder/f'taller_{datetime.now():%Y%m%d_%H%M%S_%f}.db'
with sqlite3.connect(source) as src, sqlite3.connect(dest) as dst:src.backup(dst)
print('Copia creada:',dest)
