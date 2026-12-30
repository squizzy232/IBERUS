"""Bases de datos para investigar: metes un archivo y se puede ver y buscar en él,
aunque tenga millones de filas.

Lee CSV (y cualquier texto con separadores, como "email:contraseña"), JSON,
SQLite (.db) y volcados .sql de MySQL, PostgreSQL o SQL Server.

Es independiente del resto del tablón: guarda todo en su propio archivo,
bases.db, y funciona también sin ventana:
    python bases_de_datos.py importar archivo.csv
    python bases_de_datos.py listar
    python bases_de_datos.py buscar <id de la tabla> texto [columna]
    python bases_de_datos.py borrar <id de la base>

Cómo guarda los datos:
  bases    una fila por archivo importado (nombre, de dónde salió, formato)
  tablas   las tablas de cada base: un CSV tiene una; un .db o un .sql, varias
  t<id>    una tabla de búsqueda (FTS5) por cada tabla importada, con una
           columna c0, c1, c2... por cada columna del archivo (sus nombres de
           verdad están en "tablas"). El índice "trigram" encuentra cualquier
           trozo de texto (de un email, de un teléfono...) al momento, en todas
           las columnas o solo en una (más rápido todavía).
"""
import codecs
import csv
import io
import json
import re
import sqlite3
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path

RUTA = Path(__file__).with_name("bases.db")
TANDA = 5000              # filas que se guardan de golpe al importar
MAX_CONTAR = 100_000      # al buscar, se cuenta hasta aquí ("más de 100.000")
# Súbelo cuando cambie cómo se leen o se guardan los archivos: las bases
# importadas antes se borran (el tablón las vuelve a importar solas)
VERSION = 3

FORMATOS = {".csv": "csv", ".tsv": "csv", ".txt": "csv", ".json": "json", ".jsonl": "jsonl",
            ".ndjson": "jsonl", ".db": "sqlite", ".sqlite": "sqlite", ".sqlite3": "sqlite",
            ".db3": "sqlite", ".sql": "sql"}
# Las que el tablón abre directamente como base de datos (un .txt puede ser
# cualquier cosa: ese se convierte a mano con el clic derecho)
EXTENSIONES = set(FORMATOS) - {".txt"}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS bases (
    id        INTEGER PRIMARY KEY,
    nombre    TEXT NOT NULL,
    origen    TEXT NOT NULL,            -- ruta del archivo importado
    formato   TEXT NOT NULL,            -- csv, json, jsonl, sqlite o sql
    importada TEXT NOT NULL,            -- fecha
    completa  INTEGER NOT NULL DEFAULT 0  -- 0 mientras se importa (o si se cortó a medias)
);
CREATE INDEX IF NOT EXISTS bases_origen ON bases(origen);
CREATE TABLE IF NOT EXISTS tablas (
    id       INTEGER PRIMARY KEY,
    base_id  INTEGER NOT NULL REFERENCES bases(id) ON DELETE CASCADE,
    nombre   TEXT NOT NULL,
    columnas TEXT NOT NULL,             -- JSON: ["email", "nombre", ...]
    filas    INTEGER NOT NULL DEFAULT 0
);
"""


def numero(n):
    """12345 -> "12.345"."""
    return f"{n:,}".replace(",", ".")


class Bases:
    """Las bases de datos importadas. Cada hilo tiene que crear la suya."""

    def __init__(self, ruta=None):
        self.con = sqlite3.connect(Path(ruta or RUTA))
        self.con.execute("PRAGMA foreign_keys = ON")
        # WAL: se puede leer mientras otro hilo está importando
        self.con.execute("PRAGMA journal_mode = WAL")
        self.con.execute("PRAGMA synchronous = NORMAL")
        self.con.executescript(ESQUEMA)
        self.trigram = self._hay_trigram()
        if self.con.execute("PRAGMA user_version").fetchone()[0] < VERSION:
            for (base_id,) in self.con.execute("SELECT id FROM bases").fetchall():
                self.borrar(base_id)
            self.con.execute(f"PRAGMA user_version = {VERSION}")

    def cerrar(self):
        self.con.close()

    def _hay_trigram(self):
        """El índice trigram necesita SQLite 3.34 o más nuevo."""
        try:
            self.con.execute("CREATE VIRTUAL TABLE temp.prueba USING fts5(x, tokenize='trigram')")
            self.con.execute("DROP TABLE temp.prueba")
            return True
        except sqlite3.Error:
            return False

    # ---------- Importar ----------
    def importar(self, ruta, nombre=None, progreso=None):
        """Mete un archivo como base de datos nueva. Devuelve su id.

        progreso(filas) se llama de vez en cuando con las filas que lleva.
        Si el archivo no se puede leer, no queda nada a medias y salta ValueError.
        """
        ruta = Path(ruta).resolve()
        formato = formato_de(ruta)
        with self.con:
            base_id = self.con.execute(
                "INSERT INTO bases (nombre, origen, formato, importada) VALUES (?, ?, ?, ?)",
                (nombre or ruta.name, str(ruta), formato,
                 datetime.now().strftime("%Y-%m-%d %H:%M:%S"))).lastrowid
        lector = {"csv": _leer_csv, "json": _leer_json, "jsonl": _leer_jsonl,
                  "sqlite": _leer_sqlite, "sql": _leer_sql}[formato]
        tablas = {}  # nombre -> {"id", "columnas", "filas", "pendientes"}
        total = 0
        try:
            for suceso, nombre_tabla, datos in lector(ruta):
                t = tablas.get(nombre_tabla)
                if t is None:
                    t = tablas[nombre_tabla] = self._nueva_tabla(base_id, nombre_tabla)
                if suceso == "columnas":
                    _juntar_columnas(t["columnas"], datos)
                    continue
                valores = ["" if v is None else str(v) for v in datos]
                if len(valores) > len(t["columnas"]):  # fila más larga que la cabecera
                    _juntar_columnas(t["columnas"], [f"Columna {i + 1}" for i in
                                                     range(len(t["columnas"]), len(valores))])
                t["pendientes"].append(valores)
                t["filas"] += 1
                total += 1
                if len(t["pendientes"]) >= TANDA:
                    self._guardar_filas(t)
                    if progreso:
                        progreso(total)
            for t in tablas.values():
                self._guardar_filas(t)
                if t["filas"]:
                    self._ajustar_columnas(t)  # columnas que salieron después de la última tanda
        except (OSError, UnicodeError, ValueError, sqlite3.Error, csv.Error) as error:
            self.borrar(base_id)
            raise ValueError(str(error)) from error
        except BaseException:
            self.borrar(base_id)
            raise
        if not total:
            self.borrar(base_id)
            raise ValueError("El archivo no tiene filas.")
        with self.con:
            for t in tablas.values():
                if not t["filas"]:  # CREATE TABLE sin datos: no se guarda
                    self.con.execute("DELETE FROM tablas WHERE id = ?", (t["id"],))
                    continue
                self.con.execute("UPDATE tablas SET columnas = ?, filas = ? WHERE id = ?",
                                 (json.dumps(t["columnas"], ensure_ascii=False), t["filas"], t["id"]))
            self.con.execute("UPDATE bases SET completa = 1 WHERE id = ?", (base_id,))
        if progreso:
            progreso(total)
        return base_id

    def _nueva_tabla(self, base_id, nombre):
        with self.con:
            tabla_id = self.con.execute(
                "INSERT INTO tablas (base_id, nombre, columnas) VALUES (?, ?, '[]')",
                (base_id, nombre)).lastrowid
        # "hechas": columnas que tiene ya su tabla de búsqueda (0: aún no existe)
        return {"id": tabla_id, "columnas": [], "filas": 0, "pendientes": [], "hechas": 0}

    def _crear_busqueda(self, nombre, n):
        """Tabla de búsqueda con n columnas: c0, c1, c2..."""
        separar = "trigram" if self.trigram else "unicode61"
        columnas = ", ".join(f"c{i}" for i in range(n))
        self.con.execute(f"CREATE VIRTUAL TABLE {nombre} USING fts5({columnas}, tokenize='{separar}')")

    def _ajustar_columnas(self, t):
        """Crea la tabla de búsqueda o, si han salido columnas nuevas (un JSON con
        claves nuevas, por ejemplo), la rehace con más columnas."""
        n = max(len(t["columnas"]), 1)
        if n <= t["hechas"]:
            return
        with self.con:
            if not t["hechas"]:
                self._crear_busqueda(f"t{t['id']}", n)
            else:
                viejas = ", ".join(f"c{i}" for i in range(t["hechas"]))
                self._crear_busqueda(f"t{t['id']}_nueva", n)
                self.con.execute(f"INSERT INTO t{t['id']}_nueva (rowid, {viejas}) "
                                 f"SELECT rowid, {viejas} FROM t{t['id']}")
                self.con.execute(f"DROP TABLE t{t['id']}")
                self.con.execute(f"ALTER TABLE t{t['id']}_nueva RENAME TO t{t['id']}")
        t["hechas"] = n

    def _guardar_filas(self, t):
        if not t["pendientes"]:
            return
        self._ajustar_columnas(t)
        n = t["hechas"]
        nombres = ", ".join(f"c{i}" for i in range(n))
        with self.con:
            self.con.executemany(f"INSERT INTO t{t['id']} ({nombres}) VALUES ({', '.join('?' * n)})",
                                 ((f + [""] * (n - len(f)))[:n] for f in t["pendientes"]))
        t["pendientes"].clear()

    # ---------- Consultar ----------
    def listar(self):
        """Todas las bases importadas (con sus tablas)."""
        ids = [f[0] for f in self.con.execute("SELECT id FROM bases WHERE completa = 1 ORDER BY id")]
        return [self.base(i) for i in ids]

    def base(self, base_id):
        """{"id", "nombre", "origen", "formato", "importada", "tablas": [...]} o None."""
        fila = self.con.execute(
            "SELECT id, nombre, origen, formato, importada FROM bases WHERE id = ? AND completa = 1",
            (base_id,)).fetchone()
        if fila is None:
            return None
        base = dict(zip(("id", "nombre", "origen", "formato", "importada"), fila))
        base["tablas"] = [
            {"id": i, "nombre": n, "columnas": json.loads(c), "filas": f}
            for i, n, c, f in self.con.execute(
                "SELECT id, nombre, columnas, filas FROM tablas WHERE base_id = ? ORDER BY id",
                (base_id,))]
        return base

    def por_origen(self, ruta):
        """Id de la base importada desde ese archivo (o None)."""
        fila = self.con.execute(
            "SELECT id FROM bases WHERE origen = ? AND completa = 1 ORDER BY id DESC LIMIT 1",
            (str(Path(ruta).resolve()),)).fetchone()
        return fila[0] if fila else None

    def columnas(self, tabla_id):
        fila = self.con.execute("SELECT columnas FROM tablas WHERE id = ?", (tabla_id,)).fetchone()
        return json.loads(fila[0]) if fila else []

    def filas(self, tabla_id, buscar="", columna=None, despues_de=0, limite=200):
        """Filas de una tabla: [(número de fila, [valores]), ...].

        buscar: solo las filas que contengan ese texto.
        columna: buscarlo solo en esa columna (su posición: 0, 1, 2...). None: en todas.
        despues_de: para ir cargando de 200 en 200, el número de la última fila que ya tienes.
        """
        n = len(self.columnas(tabla_id))
        tabla = f"t{int(tabla_id)}"
        condicion, parametros = self._condicion(tabla, n, buscar, columna)
        nombres = ", ".join(f"c{i}" for i in range(n))
        consulta = (f"SELECT rowid, {nombres} FROM {tabla} WHERE {condicion} AND rowid > ? "
                    "ORDER BY rowid LIMIT ?")
        return [(f[0], ["" if v is None else v for v in f[1:]])
                for f in self.con.execute(consulta, (*parametros, despues_de, limite))]

    def contar(self, tabla_id, buscar="", columna=None):
        """Cuántas filas hay (o cuántas tienen el texto, contando hasta MAX_CONTAR + 1)."""
        if not buscar.strip():
            fila = self.con.execute("SELECT filas FROM tablas WHERE id = ?", (tabla_id,)).fetchone()
            return fila[0] if fila else 0
        tabla = f"t{int(tabla_id)}"
        condicion, parametros = self._condicion(tabla, len(self.columnas(tabla_id)), buscar, columna)
        return self.con.execute(
            f"SELECT count(*) FROM (SELECT 1 FROM {tabla} WHERE {condicion} LIMIT ?)",
            (*parametros, MAX_CONTAR + 1)).fetchone()[0]

    def _condicion(self, tabla, n, buscar, columna):
        buscar = buscar.strip()
        if not buscar:
            return "1", ()
        if columna is not None and not 0 <= int(columna) < n:
            columna = None
        if self.trigram and len(buscar) >= 3:
            frase = '"' + buscar.replace('"', '""') + '"'
            return f"{tabla} MATCH ?", (f"c{int(columna)} : {frase}" if columna is not None else frase,)
        # Textos cortos (el índice trabaja de 3 en 3 letras): se recorre la tabla
        escapado = buscar.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        donde = [int(columna)] if columna is not None else range(n)
        condicion = " OR ".join(f"c{i} LIKE ? ESCAPE '\\'" for i in donde)
        return f"({condicion})", (f"%{escapado}%",) * len(donde)

    # ---------- Borrar ----------
    def borrar(self, base_id):
        with self.con:
            for (tabla_id,) in self.con.execute("SELECT id FROM tablas WHERE base_id = ?",
                                                (base_id,)).fetchall():
                self.con.execute(f"DROP TABLE IF EXISTS t{tabla_id}")
            self.con.execute("DELETE FROM bases WHERE id = ?", (base_id,))

    def borrar_huerfanas(self, carpeta):
        """Borra las importaciones cortadas a medias y las bases de archivos de
        carpeta que ya no existen (las del tablón, cuando se borra su elemento).
        Las importadas desde cualquier otro sitio no se tocan."""
        carpeta = Path(carpeta).resolve()
        for base_id, origen, completa in self.con.execute(
                "SELECT id, origen, completa FROM bases").fetchall():
            origen = Path(origen)
            if not completa or (origen.parent == carpeta and not origen.exists()):
                self.borrar(base_id)


def _juntar_columnas(columnas, nuevas):
    """Añade a columnas las que no estén. Las repetidas en nuevas se renombran
    ("email", "email (2)") y las vacías pasan a "Columna N"."""
    vistas = {}
    for nombre in nuevas:
        nombre = str(nombre).strip() or f"Columna {len(columnas) + 1}"
        vistas[nombre] = vistas.get(nombre, 0) + 1
        if vistas[nombre] > 1:
            nombre = f"{nombre} ({vistas[nombre]})"
        if nombre not in columnas:
            columnas.append(nombre)


# ---------- Leer cada formato ----------
# Cada lector va diciendo lo que encuentra:
#   ("columnas", tabla, [nombres])   cómo se llaman las columnas
#   ("fila", tabla, [valores])       una fila, en el orden de las columnas

def formato_de(ruta):
    ruta = Path(ruta)
    with open(ruta, "rb") as f:
        if f.read(16) == b"SQLite format 3\x00":
            return "sqlite"
    return FORMATOS.get(ruta.suffix.lower(), "csv")  # lo desconocido, como texto con separadores


def _codificacion(ruta):
    """utf-8 si el principio del archivo se lee bien así; si no, latin-1 (nunca falla)."""
    with open(ruta, "rb") as f:
        principio = f.read(1 << 20)
    if principio.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return "utf-16"
    try:
        codecs.getincrementaldecoder("utf-8-sig")().decode(principio, final=False)
        return "utf-8-sig"
    except UnicodeDecodeError:
        return "latin-1"


def _leer_csv(ruta):
    csv.field_size_limit(2**31 - 1)  # hay volcados con campos enormes
    tabla = ruta.stem
    with open(ruta, newline="", encoding=_codificacion(ruta), errors="replace") as f:
        muestra = f.read(65536)
        f.seek(0)
        try:
            dialecto = csv.Sniffer().sniff(muestra, delimiters=",;\t|:")
        except csv.Error:
            dialecto = csv.excel  # no hay separador claro: una sola columna
        lector = csv.reader(f, dialecto)
        primera = next(lector, None)
        if primera is None:
            return
        if _es_cabecera(muestra, dialecto, primera):
            yield "columnas", tabla, primera
        else:
            yield "columnas", tabla, [f"Columna {i + 1}" for i in range(len(primera))]
            yield "fila", tabla, primera
        for fila in lector:
            if any(c.strip() for c in fila):
                yield "fila", tabla, fila


def _parece_dato(celda):
    """Un email, un número, una fecha, una IP o algo muy largo: eso no es un nombre de columna."""
    celda = celda.strip()
    letras = sum(c.isalpha() for c in celda)
    cifras = sum(c.isdigit() for c in celda)
    return not celda or "@" in celda or cifras > letras or len(celda) > 60


def _es_cabecera(muestra, dialecto, primera):
    """¿La primera línea son los nombres de las columnas?

    Sí, si ninguna celda parece un dato (password_md5 o direccion2 valen) y la
    segunda línea sí tiene datos, o si el detector de Python lo cree.
    """
    if any(_parece_dato(c) for c in primera):
        return False
    lineas = list(csv.reader(io.StringIO(muestra), dialecto))
    segunda = lineas[1] if len(lineas) > 1 else []
    if any(_parece_dato(c) or re.search(r"[\d@.]", c) for c in segunda):
        return True
    try:
        return csv.Sniffer().has_header(muestra)
    except csv.Error:
        return False


def _filas_de_objetos(tabla, objetos):
    """Lista de diccionarios (o de lo que sea) -> columnas y filas."""
    columnas = []
    for obj in objetos:
        if isinstance(obj, dict):
            nuevas = [k for k in obj if k not in columnas]
            if nuevas:
                columnas += nuevas
                yield "columnas", tabla, list(columnas)
            yield "fila", tabla, [_texto_json(obj.get(c)) for c in columnas]
        elif isinstance(obj, list):
            yield "fila", tabla, [_texto_json(v) for v in obj]
        else:
            yield "fila", tabla, [_texto_json(obj)]


def _texto_json(valor):
    if valor is None:
        return ""
    if isinstance(valor, (dict, list)):
        return json.dumps(valor, ensure_ascii=False)
    return str(valor)


def _leer_json(ruta):
    with open(ruta, encoding=_codificacion(ruta), errors="replace") as f:
        try:
            datos = json.load(f)
        except json.JSONDecodeError as error:
            raise ValueError(f"No es un JSON válido: {error}") from error
    if isinstance(datos, list):
        yield from _filas_de_objetos(ruta.stem, datos)
        return
    if isinstance(datos, dict):
        # {"usuarios": [...], "pedidos": [...]}: una tabla por cada lista
        listas = {k: v for k, v in datos.items() if isinstance(v, list)}
        if listas:
            for nombre, lista in listas.items():
                yield from _filas_de_objetos(nombre, lista)
            return
    yield from _filas_de_objetos(ruta.stem, [datos])


def _leer_jsonl(ruta):
    """Un objeto JSON por línea."""
    def objetos():
        with open(ruta, encoding=_codificacion(ruta), errors="replace") as f:
            for n, linea in enumerate(f, 1):
                if linea.strip():
                    try:
                        yield json.loads(linea)
                    except json.JSONDecodeError as error:
                        raise ValueError(f"Línea {n}: no es un JSON válido ({error})") from error
    yield from _filas_de_objetos(ruta.stem, objetos())


def _leer_sqlite(ruta):
    with closing(sqlite3.connect(f"{ruta.as_uri()}?mode=ro", uri=True)) as con:
        nombres = [n for (n,) in con.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
        for nombre in nombres:
            seguro = nombre.replace('"', '""')
            try:
                columnas = [c[1] for c in con.execute(f'PRAGMA table_info("{seguro}")')]
                filas = con.execute(f'SELECT * FROM "{seguro}"')
            except sqlite3.Error:
                continue  # tablas internas de otros programas que no se pueden leer
            yield "columnas", nombre, columnas
            for fila in filas:
                yield "fila", nombre, [_texto_sqlite(v) for v in fila]


def _texto_sqlite(valor):
    if valor is None:
        return ""
    if isinstance(valor, bytes):
        return f"(binario, {len(valor)} bytes)"
    return str(valor)


# ----- Volcados .sql -----
CREAR = re.compile(r"\s*CREATE\s+(?:TEMPORARY\s+|TEMP\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?"
                   r"((?:[`\"\[]?[^\s(]+?[`\"\]]?\.)?[`\"\[]?[^\s(]+[`\"\]]?)\s*\(", re.I)
INSERTAR = re.compile(r"\s*(?:INSERT|REPLACE)\s+(?:(?:LOW_PRIORITY|DELAYED|HIGH_PRIORITY|IGNORE)\s+)*"
                      r"(?:INTO\s+)?([^\s(]+)\s*(?:\(([^)]*)\))?\s*VALUES\s*", re.I)
COPIAR = re.compile(r"COPY\s+([^\s(]+)\s*(?:\(([^)]*)\))?\s+FROM\s+stdin", re.I)
NO_SON_COLUMNAS = {"PRIMARY", "KEY", "UNIQUE", "CONSTRAINT", "INDEX", "FOREIGN", "CHECK",
                   "FULLTEXT", "SPATIAL", "EXCLUDE", "PERIOD"}
PIEZA = re.compile(r"""'((?:[^'\\]|\\.|'')*)'|"((?:[^"\\]|\\.|"")*)"|(\()|(\))|(,)|([^\s,()'"]+)""",
                   re.S)
ESCAPES = {"0": "\0", "b": "\b", "n": "\n", "r": "\r", "t": "\t", "Z": "\x1a"}


def _nombre_sql(texto):
    """`bd`.`usuarios` o [dbo].[usuarios] -> usuarios."""
    return texto.strip().split(".")[-1].strip('`"[] ')


def _lista_columnas(texto):
    return [_nombre_sql(c) for c in texto.split(",") if c.strip()]


def _partir(texto):
    """Separa por comas que no estén dentro de paréntesis (varchar(10), decimal(5,2)...)."""
    trozos, actual, nivel = [], "", 0
    for letra in texto:
        if letra == "(":
            nivel += 1
        elif letra == ")":
            nivel -= 1
        if letra == "," and nivel == 0:
            trozos.append(actual)
            actual = ""
        else:
            actual += letra
    trozos.append(actual)
    return trozos


def _desescapar(texto, comilla):
    return re.sub(r"\\(.)|" + comilla * 2,
                  lambda m: ESCAPES.get(m.group(1), m.group(1)) if m.group(1) is not None
                  else comilla, texto, flags=re.S)


def _tuplas(texto):
    """'(1,'Ana','a@b.com'),(2,NULL,'c\\'d')' -> [['1','Ana','a@b.com'], ['2','',"c'd"]]."""
    fila, partes, cadena, nivel = None, [], False, 0
    for m in PIEZA.finditer(texto):
        simple, doble, abre, cierra, coma, suelto = m.groups()
        if abre:
            nivel += 1
            if nivel == 1:
                fila, partes, cadena = [], [], False
            else:
                partes.append("(")
        elif cierra:
            nivel -= 1
            if nivel == 0 and fila is not None:
                fila.append(_valor(partes, cadena))
                yield fila
                fila = None
            elif nivel > 0:
                partes.append(")")
        elif nivel == 0:
            continue  # comas entre tuplas, el ; del final...
        elif coma and nivel == 1:
            fila.append(_valor(partes, cadena))
            partes, cadena = [], False
        elif simple is not None:
            partes, cadena = [_desescapar(simple, "'")], True  # tira el _utf8 o N de antes
        elif doble is not None:
            partes, cadena = [_desescapar(doble, '"')], True
        else:
            partes.append(suelto or coma)


def _valor(partes, cadena):
    valor = "".join(partes)
    return "" if not cadena and valor.upper() == "NULL" else valor


def _desescapar_copy(valor):
    """Valores de un COPY de PostgreSQL: \\N es vacío y \\t, \\n... son escapes."""
    if valor == r"\N":
        return ""
    return re.sub(r"\\(.)", lambda m: ESCAPES.get(m.group(1), m.group(1)), valor)


def _leer_sql(ruta):
    columnas = {}  # tabla -> nombres de columnas conocidos
    with open(ruta, encoding=_codificacion(ruta), errors="replace") as f:
        trozos, copiando = [], None
        for linea in f:
            if copiando:  # filas de un COPY de PostgreSQL, separadas por tabuladores
                linea = linea.rstrip("\r\n")
                if linea == "\\.":
                    copiando = None
                else:
                    yield "fila", copiando, [_desescapar_copy(v) for v in linea.split("\t")]
                continue
            if not trozos:
                m = COPIAR.match(linea)
                if m:
                    copiando = _nombre_sql(m.group(1))
                    if m.group(2):
                        yield "columnas", copiando, _lista_columnas(m.group(2))
                    continue
                if not linea.strip() or linea.startswith(("--", "#")):
                    continue
            trozos.append(linea)
            if linea.rstrip().endswith(";"):
                yield from _sentencia("".join(trozos), columnas)
                trozos = []
        if trozos:
            yield from _sentencia("".join(trozos), columnas)


def _sentencia(texto, columnas):
    m = CREAR.match(texto)
    if m:
        tabla = _nombre_sql(m.group(1))
        cuerpo = texto[m.end():texto.rfind(")")]
        nombres = []
        for definicion in _partir(cuerpo):
            palabras = definicion.split()
            if palabras and palabras[0].upper().strip('`"[]') not in NO_SON_COLUMNAS:
                nombres.append(_nombre_sql(palabras[0]))
        columnas[tabla] = nombres
        yield "columnas", tabla, nombres
        return
    m = INSERTAR.match(texto)
    if not m:
        return  # SET, LOCK TABLES, índices...: no son datos
    tabla = _nombre_sql(m.group(1))
    conocidas = columnas.setdefault(tabla, [])
    posiciones = None
    if m.group(2):  # INSERT INTO t (a, b) VALUES ...: se colocan en su columna
        propias = _lista_columnas(m.group(2))
        if any(c not in conocidas for c in propias):
            _juntar_columnas(conocidas, propias)
            yield "columnas", tabla, list(conocidas)
        posiciones = [conocidas.index(c) for c in propias]
    for tupla in _tuplas(texto[m.end():]):
        if posiciones is None or posiciones == list(range(len(tupla))):
            yield "fila", tabla, tupla
        else:
            fila = [""] * len(conocidas)
            for i, valor in zip(posiciones, tupla):
                fila[i] = valor
            yield "fila", tabla, fila


# ---------- Uso sin ventana ----------
def _consola(argumentos):
    bases = Bases()
    orden = argumentos[0] if argumentos else ""
    if orden == "importar" and len(argumentos) == 2:
        base_id = bases.importar(argumentos[1], progreso=lambda n: print(f"\r{numero(n)} filas…",
                                                                         end="", flush=True))
        print(f"\nImportada como base {base_id}")
        argumentos, orden = [], "listar"
    if orden == "listar":
        for b in bases.listar():
            print(f"[{b['id']}] {b['nombre']}  ({b['formato']}, {b['importada']})")
            for t in b["tablas"]:
                print(f"     tabla {t['id']}: {t['nombre']} · {numero(t['filas'])} filas · "
                      f"{', '.join(t['columnas'][:8])}")
    elif orden == "buscar" and len(argumentos) in (3, 4):
        tabla_id, texto = int(argumentos[1]), argumentos[2]
        columna = None
        if len(argumentos) == 4:  # por nombre de columna
            nombres = bases.columnas(tabla_id)
            if argumentos[3] not in nombres:
                print(f"Esa columna no existe. Hay: {', '.join(nombres)}")
                return
            columna = nombres.index(argumentos[3])
        for _n, valores in bases.filas(tabla_id, texto, columna, limite=50):
            print(" | ".join(valores))
        print(f"({numero(bases.contar(tabla_id, texto, columna))} filas coinciden)")
    elif orden == "borrar" and len(argumentos) == 2:
        bases.borrar(int(argumentos[1]))
        print("Borrada")
    elif orden != "listar":
        print(__doc__.split("Cómo guarda")[0].split("independiente del resto del tablón:")[1])
    bases.cerrar()


if __name__ == "__main__":
    _consola(sys.argv[1:])
