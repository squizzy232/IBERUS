"""Las búsquedas guardadas, en guardadas.db (SQLite): de cada usuario o correo, sus resultados.

Se guardan con el nombre de lo que se buscó: guardar otra vez el mismo cambia lo que había.
"""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

RUTA = Path(__file__).with_name("guardadas.db")


def _abrir():
    nueva = not RUTA.exists()
    con = sqlite3.connect(RUTA)
    if nueva:
        RUTA.chmod(0o600)  # solo la lee tu usuario
    con.execute("""CREATE TABLE IF NOT EXISTS busquedas (
        modo       TEXT NOT NULL,            -- usuario o correo
        objetivo   TEXT NOT NULL COLLATE NOCASE,
        fecha      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        resultados TEXT NOT NULL,            -- JSON: los de busqueda.py
        PRIMARY KEY (modo, objetivo))""")
    return con


def guardar(modo, objetivo, resultados):
    with closing(_abrir()) as con, con:
        con.execute("DELETE FROM busquedas WHERE modo = ? AND objetivo = ?", (modo, objetivo))
        con.execute("INSERT INTO busquedas (modo, objetivo, resultados) VALUES (?, ?, ?)",
                    (modo, objetivo, json.dumps(resultados, ensure_ascii=False)))


def eliminar(modo, objetivo):
    with closing(_abrir()) as con, con:
        con.execute("DELETE FROM busquedas WHERE modo = ? AND objetivo = ?", (modo, objetivo))


def existe(modo, objetivo):
    return any(m == modo and o.lower() == objetivo.lower() for m, o in lista())


def lista():
    """[(modo, objetivo)], de la última guardada a la primera."""
    if not RUTA.exists():
        return []
    with closing(_abrir()) as con:
        return con.execute("SELECT modo, objetivo FROM busquedas ORDER BY rowid DESC").fetchall()


def resultados(modo, objetivo):
    with closing(_abrir()) as con:
        fila = con.execute("SELECT resultados FROM busquedas WHERE modo = ? AND objetivo = ?",
                           (modo, objetivo)).fetchone()
    return json.loads(fila[0]) if fila else []
