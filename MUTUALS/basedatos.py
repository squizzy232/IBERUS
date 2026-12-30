"""Base de datos de perfiles (SQLite, viene con Python).

Un perfil es una persona, con sus cuentas en cada red ("ig": Instagram, "x": X) y las
listas de cada una. Cada vez que le metes listas nuevas de una red se guarda una "captura" con la fecha, así no se pierde lo
anterior (queda el historial para poder comparar en el futuro).

Tablas:
    perfiles   id, nombre, creado
    cuentas    perfil_id, red, usuario   (su nombre en esa red, sin @)
    capturas   id, perfil_id, fecha, red y, de cada lista (_seguidores y _seguidos):
               estado, sacados, total (el que decía el perfil, o NULL) y exacto (0 si el total
               estaba redondeado)
    personas   captura_id, nombre, es_seguidor, es_seguido

Los mutuals de una captura son las personas con es_seguidor y es_seguido.
Este es el único archivo que toca SQLite: la interfaz solo usa BaseDatos.
"""
import sqlite3
from datetime import datetime
from pathlib import Path

# Junto a este archivo, dentro del proyecto. Guarda nombres de usuario de
# otras personas: está en el .gitignore para que no se suba a git.
RUTA = Path(__file__).with_name("mutuals.db")

# Cómo se guardan las fechas (texto, así se ordenan bien y se leen fácil)
FORMATO = "%Y-%m-%d %H:%M:%S"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS perfiles (
    id      INTEGER PRIMARY KEY,
    nombre  TEXT NOT NULL UNIQUE COLLATE NOCASE,  -- @Pepe y @pepe son el mismo
    creado  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS capturas (
    id         INTEGER PRIMARY KEY,
    perfil_id  INTEGER NOT NULL REFERENCES perfiles(id) ON DELETE CASCADE,
    fecha      TEXT NOT NULL,
    red        TEXT NOT NULL DEFAULT 'ig'
);
CREATE TABLE IF NOT EXISTS cuentas (
    perfil_id  INTEGER NOT NULL REFERENCES perfiles(id) ON DELETE CASCADE,
    red        TEXT NOT NULL,
    usuario    TEXT NOT NULL COLLATE NOCASE,
    PRIMARY KEY (perfil_id, red)
);
CREATE TABLE IF NOT EXISTS personas (
    captura_id   INTEGER NOT NULL REFERENCES capturas(id) ON DELETE CASCADE,
    nombre       TEXT NOT NULL,
    es_seguidor  INTEGER NOT NULL,  -- 1 si te sigue
    es_seguido   INTEGER NOT NULL,  -- 1 si le sigues
    PRIMARY KEY (captura_id, nombre)
);
"""


LISTAS = ("seguidores", "seguidos")
# Cómo está cada lista de una captura (ver Funciones.ESTADOS). Las pone _poner_al_dia, también en una
# base nueva: así hay un solo sitio que las crea
COLUMNAS_ESTADO = [(f"{dato}_{lista}", tipo) for lista in LISTAS for dato, tipo in (
    ("estado", "TEXT NOT NULL DEFAULT 'sin_comprobar'"), ("sacados", "INTEGER"),
    ("total", "INTEGER"), ("exacto", "INTEGER NOT NULL DEFAULT 0"))]


def limpiar(nombre):
    """Quita espacios y la @ del principio: "  @pepe " -> "pepe"."""
    return nombre.strip().lstrip("@")


class BaseDatos:
    """Guarda y lee los perfiles. Se crea una al abrir el programa."""

    def __init__(self, ruta=None):
        ruta = Path(ruta or RUTA)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(ruta)
        # Sin esto SQLite ignora el ON DELETE CASCADE: al borrar un perfil
        # se quedarían sus capturas y personas huérfanas
        self.con.execute("PRAGMA foreign_keys = ON")
        self.con.executescript(ESQUEMA)  # crea las tablas si no existen
        self._poner_al_dia()

    def _poner_al_dia(self):
        """Añade a una base de antes lo que le falte, sin tocar lo que tiene. Los perfiles de antes
        de que hubiera varias redes eran todos de Instagram, y su nombre, el de la cuenta. Las
        capturas de antes de que hubiera estados quedan sin comprobar."""
        def faltan():
            columnas = {c[1] for c in self.con.execute("PRAGMA table_info(capturas)")}
            return "red" not in columnas, [(c, tipo) for c, tipo in COLUMNAS_ESTADO if c not in columnas]
        if not any(faltan()):
            return
        with self.con:
            self.con.execute("BEGIN IMMEDIATE")  # todo o nada, y una sola ventana a la vez
            sin_red, nuevas = faltan()  # otra vez: puede haberlo hecho otra mientras se esperaba
            if sin_red:
                self.con.execute("ALTER TABLE capturas ADD COLUMN red TEXT NOT NULL DEFAULT 'ig'")
                self.con.execute("INSERT OR IGNORE INTO cuentas SELECT id, 'ig', nombre FROM perfiles")
            for columna, tipo in nuevas:
                self.con.execute(f"ALTER TABLE capturas ADD COLUMN {columna} {tipo}")
            if nuevas:
                for lista, es in zip(LISTAS, ("es_seguidor", "es_seguido")):
                    self.con.execute(f"""UPDATE capturas SET sacados_{lista} = (SELECT COUNT(*) FROM personas
                                         WHERE captura_id = capturas.id AND {es}) WHERE sacados_{lista} IS NULL""")

    def existe(self, nombre):
        """True si ya hay un perfil con ese nombre."""
        return self.buscar(nombre) is not None

    def buscar(self, nombre):
        """El id del perfil con ese nombre, o None."""
        fila = self.con.execute("SELECT id FROM perfiles WHERE nombre = ?",
                                (limpiar(nombre),)).fetchone()
        return fila and fila[0]

    def guardar_perfil(self, perfil_id, nombre, cuentas, listas, estados=None):
        """Guarda todo lo de un perfil de una vez. Devuelve su id.

        perfil_id: None para crearlo. cuentas: {red: usuario} ("" para quitarlo).
        listas: {red: (seguidores, seguidos)}, solo las nuevas: cada una es otra captura.
        estados: {red: {"seguidores": estado, "seguidos": estado}} (ver Funciones); de lo que no
        se diga, sin comprobar.
        """
        nombre = limpiar(nombre)
        fecha = datetime.now().strftime(FORMATO)
        # "with self.con" = transacción: o se guarda todo o nada
        with self.con:
            if perfil_id is None:
                perfil_id = self.con.execute("INSERT INTO perfiles (nombre, creado) VALUES (?, ?)",
                                             (nombre, fecha)).lastrowid
            else:
                self.con.execute("UPDATE perfiles SET nombre = ? WHERE id = ?", (nombre, perfil_id))
            for red, usuario in cuentas.items():
                if limpiar(usuario):
                    self.con.execute("INSERT OR REPLACE INTO cuentas VALUES (?, ?, ?)",
                                     (perfil_id, red, limpiar(usuario)))
                else:
                    self.con.execute("DELETE FROM cuentas WHERE perfil_id = ? AND red = ?",
                                     (perfil_id, red))
            for red, (seguidores, seguidos) in listas.items():
                valores = {"perfil_id": perfil_id, "fecha": fecha, "red": red}
                for lista, nombres in zip(LISTAS, (seguidores, seguidos)):
                    suyo = (estados or {}).get(red, {}).get(lista) or {}
                    valores.update({f"estado_{lista}": suyo.get("estado", "sin_comprobar"),
                                    f"sacados_{lista}": len(nombres), f"total_{lista}": suyo.get("total"),
                                    f"exacto_{lista}": int(bool(suyo.get("exacto")))})
                captura_id = self.con.execute(
                    f"INSERT INTO capturas ({', '.join(valores)}) VALUES ({', '.join('?' * len(valores))})",
                    list(valores.values())).lastrowid
                self.con.executemany(
                    "INSERT INTO personas VALUES (?, ?, ?, ?)",
                    [(captura_id, n, n in seguidores, n in seguidos)
                     for n in set(seguidores) | set(seguidos)])
        return perfil_id

    def guardar(self, usuario, seguidores, seguidos, red="ig"):
        """Guarda las listas de la cuenta @usuario de esa red en el perfil que la tenga. Si
        no la tiene ninguno, en el que se llame igual; y si no, en uno nuevo. Devuelve su id."""
        usuario = limpiar(usuario)
        fila = self.con.execute("""SELECT p.id, p.nombre FROM perfiles p JOIN cuentas c
                                   ON c.perfil_id = p.id WHERE c.red = ? AND c.usuario = ?""",
                                (red, usuario)).fetchone()
        if fila:
            perfil_id, nombre = fila
        else:
            nombre, n, perfil_id = usuario, 2, self.buscar(usuario)
            # Se llama igual, pero su cuenta en esa red es otra: no es la misma persona
            while perfil_id is not None and red in self.cuentas(perfil_id):
                nombre, n = f"{usuario} ({n})", n + 1
                perfil_id = self.buscar(nombre)
        return self.guardar_perfil(perfil_id, nombre, {red: usuario}, {red: (seguidores, seguidos)})

    def cuentas(self, perfil_id):
        """{red: usuario} de un perfil."""
        return dict(self.con.execute("SELECT red, usuario FROM cuentas WHERE perfil_id = ?",
                                     (perfil_id,)))

    def listar(self):
        """Devuelve [(id, nombre, fecha última captura, nº mutuals de todas sus redes), ...]."""
        return self.con.execute("""
            SELECT p.id, p.nombre,
                   (SELECT MAX(fecha) FROM capturas WHERE perfil_id = p.id),
                   (SELECT COUNT(*) FROM personas
                    WHERE es_seguidor AND es_seguido AND captura_id IN
                          (SELECT MAX(id) FROM capturas WHERE perfil_id = p.id GROUP BY red))
            FROM perfiles p
            ORDER BY p.nombre COLLATE NOCASE
        """).fetchall()

    def cargar(self, perfil_id, red="ig"):
        """Devuelve (nombre, fecha, seguidores, seguidos) de la última captura de esa red (con
        fecha None y las listas vacías, si de esa red no tiene nada).

        Devuelve None si el perfil no existe.
        """
        fila = self.con.execute("SELECT nombre FROM perfiles WHERE id = ?", (perfil_id,)).fetchone()
        if fila is None:
            return None
        nombre, seguidores, seguidos = fila[0], set(), set()
        captura = self.con.execute("""SELECT id, fecha FROM capturas WHERE perfil_id = ? AND red = ?
                                      ORDER BY id DESC LIMIT 1""", (perfil_id, red)).fetchone()
        if captura is None:
            return nombre, None, seguidores, seguidos
        for persona, es_seguidor, es_seguido in self.con.execute(
                "SELECT nombre, es_seguidor, es_seguido FROM personas WHERE captura_id = ?",
                (captura[0],)):
            if es_seguidor:
                seguidores.add(persona)
            if es_seguido:
                seguidos.add(persona)
        return nombre, captura[1], seguidores, seguidos

    def estados(self, perfil_id, red="ig"):
        """{"seguidores": estado, "seguidos": estado} de la última captura de esa red, como los de
        Funciones, o None si no tiene."""
        columnas = ", ".join(c for c, _tipo in COLUMNAS_ESTADO)
        fila = self.con.execute(f"SELECT {columnas} FROM capturas WHERE perfil_id = ? AND red = ? "
                                "ORDER BY id DESC LIMIT 1", (perfil_id, red)).fetchone()
        if fila is None:
            return None
        return {lista: {"estado": estado, "sacados": sacados or 0, "total": total, "exacto": bool(exacto)}
                for lista, (estado, sacados, total, exacto) in zip(LISTAS, (fila[:4], fila[4:]))}

    def borrar(self, perfil_id):
        """Borra el perfil con todas sus capturas."""
        with self.con:
            self.con.execute("DELETE FROM perfiles WHERE id = ?", (perfil_id,))

    def cerrar(self):
        self.con.close()
