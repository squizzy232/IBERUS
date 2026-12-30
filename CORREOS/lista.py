"""La lista de correos, en lista.db (SQLite): cada uno y en qué letras tenía un asterisco."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

RUTA = Path(__file__).with_name("lista.db")


def _abrir():
    nueva = not RUTA.exists()
    con = sqlite3.connect(RUTA)
    if nueva:
        RUTA.chmod(0o600)  # solo la lee tu usuario
    con.execute("""CREATE TABLE IF NOT EXISTS correos (
        id     INTEGER PRIMARY KEY,
        correo TEXT NOT NULL,
        huecos TEXT NOT NULL)            -- JSON: las posiciones que eran asteriscos""")
    return con


def todos():
    if not RUTA.exists():
        return []
    with closing(_abrir()) as con:
        return [{"id": i, "correo": correo, "huecos": json.loads(huecos)}
                for i, correo, huecos in con.execute("SELECT id, correo, huecos FROM correos ORDER BY id")]


def anadir(correo, huecos):
    with closing(_abrir()) as con, con:
        return con.execute("INSERT INTO correos (correo, huecos) VALUES (?, ?)",
                           (correo, json.dumps(huecos))).lastrowid


def cambiar(cual, correo, huecos):
    with closing(_abrir()) as con, con:
        con.execute("UPDATE correos SET correo = ?, huecos = ? WHERE id = ?", (correo, json.dumps(huecos), cual))


def eliminar(cuales):
    with closing(_abrir()) as con, con:  # todos o ninguno
        con.executemany("DELETE FROM correos WHERE id = ?", [(cual,) for cual in cuales])
