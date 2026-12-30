"""Base de datos de los tablones (SQLite, viene con Python).

Tablas:
    tablones    id, nombre, orden, vista_x, vista_y, zoom
    elementos   lo que hay en un tablón: imágenes, textos, notas, archivos
    conexiones  flechas o líneas entre dos elementos
    trazos      dibujos a mano alzada

Las posiciones se guardan en "coordenadas del tablón" (no de la pantalla),
así no cambian al moverte por él o hacer zoom.
Este es el único archivo que toca SQLite.
"""
import json
import sqlite3
from pathlib import Path

RUTA = Path(__file__).with_name("tablones.db")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS tablones (
    id       INTEGER PRIMARY KEY,
    nombre   TEXT NOT NULL,
    orden    INTEGER NOT NULL,
    vista_x  REAL NOT NULL DEFAULT 0,   -- punto del tablón arriba a la izquierda
    vista_y  REAL NOT NULL DEFAULT 0,
    zoom     REAL NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS elementos (
    id         INTEGER PRIMARY KEY,
    tablon_id  INTEGER NOT NULL REFERENCES tablones(id) ON DELETE CASCADE,
    tipo       TEXT NOT NULL,            -- imagen, texto, nota, archivo
    x REAL NOT NULL, y REAL NOT NULL, ancho REAL NOT NULL, alto REAL NOT NULL,
    z          INTEGER NOT NULL,         -- orden de apilado: más alto, más encima
    texto      TEXT NOT NULL DEFAULT '', -- contenido de las notas
    archivo    TEXT NOT NULL DEFAULT '', -- copia guardada en la carpeta archivos/
    nombre     TEXT NOT NULL DEFAULT '', -- nombre original del archivo
    color      TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS conexiones (
    id         INTEGER PRIMARY KEY,
    tablon_id  INTEGER NOT NULL REFERENCES tablones(id) ON DELETE CASCADE,
    origen     INTEGER NOT NULL REFERENCES elementos(id) ON DELETE CASCADE,
    destino    INTEGER NOT NULL REFERENCES elementos(id) ON DELETE CASCADE,
    estilo     TEXT NOT NULL,            -- flecha o linea
    color      TEXT NOT NULL,
    texto      TEXT NOT NULL DEFAULT ''  -- etiqueta en medio de la línea
);
CREATE TABLE IF NOT EXISTS trazos (
    id         INTEGER PRIMARY KEY,
    tablon_id  INTEGER NOT NULL REFERENCES tablones(id) ON DELETE CASCADE,
    puntos     TEXT NOT NULL,            -- JSON: [x1, y1, x2, y2, ...]
    color      TEXT NOT NULL,
    grosor     REAL NOT NULL
);
"""

# Columnas que se pueden cambiar con actualizar(). Los nombres de columna no
# se pueden pasar como "?" en SQL, así que se comprueban contra esta lista.
EDITABLES = {
    "elementos": {"x", "y", "ancho", "alto", "z", "texto", "color", "tipo", "archivo", "nombre"},
    "conexiones": {"estilo", "color", "texto"},
    "trazos": {"color"},
}


class BaseDatos:
    """Guarda y lee los tablones. Se crea una al abrir el programa."""

    def __init__(self, ruta=None):
        self.ruta = Path(ruta or RUTA)
        self.con = sqlite3.connect(self.ruta)
        self.con.row_factory = sqlite3.Row  # filas como diccionarios: fila["nombre"]
        # Sin esto SQLite ignora ON DELETE CASCADE (borrar en cadena)
        self.con.execute("PRAGMA foreign_keys = ON")
        self.con.executescript(ESQUEMA)

    def cerrar(self):
        self.con.close()

    # ---------- Tablones ----------
    def tablones(self):
        """Devuelve [{id, nombre, ...}, ...] en el orden de la barra lateral."""
        return [dict(f) for f in self.con.execute("SELECT * FROM tablones ORDER BY orden, id")]

    def crear_tablon(self, nombre):
        with self.con:
            orden = self.con.execute("SELECT COALESCE(MAX(orden), 0) + 1 FROM tablones").fetchone()[0]
            return self.con.execute("INSERT INTO tablones (nombre, orden) VALUES (?, ?)",
                                    (nombre, orden)).lastrowid

    def renombrar_tablon(self, tablon_id, nombre):
        with self.con:
            self.con.execute("UPDATE tablones SET nombre = ? WHERE id = ?", (nombre, tablon_id))

    def borrar_tablon(self, tablon_id):
        """Borra el tablón con todo lo que tiene dentro."""
        with self.con:
            self.con.execute("DELETE FROM tablones WHERE id = ?", (tablon_id,))

    def vista(self, tablon_id):
        """Devuelve (x, y, zoom) de donde se quedó mirando el tablón."""
        f = self.con.execute("SELECT vista_x, vista_y, zoom FROM tablones WHERE id = ?",
                             (tablon_id,)).fetchone()
        return tuple(f) if f else (0.0, 0.0, 1.0)

    def guardar_vista(self, tablon_id, x, y, zoom):
        with self.con:
            self.con.execute("UPDATE tablones SET vista_x = ?, vista_y = ?, zoom = ? WHERE id = ?",
                             (x, y, zoom, tablon_id))

    # ---------- Elementos ----------
    def elementos(self, tablon_id):
        """Elementos del tablón, del de más abajo al de más arriba."""
        return [dict(f) for f in self.con.execute(
            "SELECT * FROM elementos WHERE tablon_id = ? ORDER BY z, id", (tablon_id,))]

    def crear_elemento(self, tablon_id, tipo, x, y, ancho, alto,
                       texto="", archivo="", nombre="", color=""):
        """Añade un elemento encima de todos los demás. Devuelve su id."""
        with self.con:
            z = self._z_maximo(tablon_id) + 1
            return self.con.execute(
                "INSERT INTO elementos (tablon_id, tipo, x, y, ancho, alto, z, texto, archivo, nombre, color)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (tablon_id, tipo, x, y, ancho, alto, z, texto, archivo, nombre, color)).lastrowid

    def traer_al_frente(self, elemento_id):
        with self.con:
            tablon_id = self.con.execute("SELECT tablon_id FROM elementos WHERE id = ?",
                                         (elemento_id,)).fetchone()[0]
            self.con.execute("UPDATE elementos SET z = ? WHERE id = ?",
                             (self._z_maximo(tablon_id) + 1, elemento_id))

    def _z_maximo(self, tablon_id):
        return self.con.execute("SELECT COALESCE(MAX(z), 0) FROM elementos WHERE tablon_id = ?",
                                (tablon_id,)).fetchone()[0]

    def borrar_elemento(self, elemento_id):
        """Borra el elemento y sus conexiones (por el ON DELETE CASCADE)."""
        with self.con:
            self.con.execute("DELETE FROM elementos WHERE id = ?", (elemento_id,))

    # ---------- Conexiones ----------
    def conexiones(self, tablon_id):
        return [dict(f) for f in self.con.execute(
            "SELECT * FROM conexiones WHERE tablon_id = ? ORDER BY id", (tablon_id,))]

    def crear_conexion(self, tablon_id, origen, destino, estilo, color):
        with self.con:
            return self.con.execute(
                "INSERT INTO conexiones (tablon_id, origen, destino, estilo, color) VALUES (?, ?, ?, ?, ?)",
                (tablon_id, origen, destino, estilo, color)).lastrowid

    def borrar_conexion(self, conexion_id):
        with self.con:
            self.con.execute("DELETE FROM conexiones WHERE id = ?", (conexion_id,))

    # ---------- Trazos ----------
    def trazos(self, tablon_id):
        filas = self.con.execute("SELECT * FROM trazos WHERE tablon_id = ? ORDER BY id", (tablon_id,))
        return [dict(f, puntos=json.loads(f["puntos"])) for f in filas]

    def crear_trazo(self, tablon_id, puntos, color, grosor):
        with self.con:
            return self.con.execute(
                "INSERT INTO trazos (tablon_id, puntos, color, grosor) VALUES (?, ?, ?, ?)",
                (tablon_id, json.dumps(puntos), color, grosor)).lastrowid

    def borrar_trazo(self, trazo_id):
        with self.con:
            self.con.execute("DELETE FROM trazos WHERE id = ?", (trazo_id,))

    # ---------- Cambios genéricos ----------
    def actualizar(self, tabla, fila_id, **campos):
        """Cambia columnas de un elemento o conexión: actualizar("elementos", 3, x=10)."""
        prohibidas = set(campos) - EDITABLES[tabla]
        if prohibidas:
            raise ValueError(f"No se puede cambiar {prohibidas} en {tabla}")
        if not campos:
            return
        asignaciones = ", ".join(f"{c} = ?" for c in campos)
        with self.con:
            self.con.execute(f"UPDATE {tabla} SET {asignaciones} WHERE id = ?",
                             (*campos.values(), fila_id))

    # ---------- Deshacer ----------
    def foto(self, tablon_id):
        """Copia de todo lo que hay en un tablón (para poder deshacer)."""
        return {"elementos": self.elementos(tablon_id),
                "conexiones": self.conexiones(tablon_id),
                "trazos": self.trazos(tablon_id)}

    def restaurar(self, tablon_id, foto):
        """Deja el tablón exactamente como estaba en la foto (mismos ids)."""
        with self.con:
            # Las conexiones se borran solas al borrar los elementos
            self.con.execute("DELETE FROM elementos WHERE tablon_id = ?", (tablon_id,))
            self.con.execute("DELETE FROM trazos WHERE tablon_id = ?", (tablon_id,))
            for tabla in ("elementos", "conexiones", "trazos"):
                for fila in foto[tabla]:
                    if tabla == "trazos":
                        fila = dict(fila, puntos=json.dumps(fila["puntos"]))
                    columnas = ", ".join(fila)
                    huecos = ", ".join("?" * len(fila))
                    self.con.execute(f"INSERT INTO {tabla} ({columnas}) VALUES ({huecos})",
                                     tuple(fila.values()))

    def archivos_usados(self):
        """Nombres de los archivos guardados que algún elemento usa."""
        return {f[0] for f in self.con.execute("SELECT archivo FROM elementos WHERE archivo != ''")}
