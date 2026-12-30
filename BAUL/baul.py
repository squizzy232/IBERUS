"""Lo que hay en el baúl. El baúl manda: todo lo de la suite acaba aquí y aquí se queda.

- Lo que pones en el tablón (DATOS) entra solo en el baúl: sus archivos (imágenes,
  bases de datos, PDF...) y sus notas y fichas de persona. Ver sincronizar().
- Si lo borras del tablón, en el baúl se queda.
- Si lo borras del baúl, se borra de todo: también del tablón (ver borrar()).
- Lo que sueltas dentro del baúl se guarda en él (ver meter()).

Dónde se guarda:
- baul.db (SQLite): una fila por cosa (archivo o nota) y, en "enlaces", qué
  elementos del tablón son esa misma cosa. Las notas guardan aquí su texto: mientras
  sigan en el tablón, si las cambias allí se cambian aquí.
- guardados/: los archivos, con su nombre. Los que vienen del tablón son un enlace al
  suyo (no ocupan el doble) y siguen aquí aunque el tablón borre el suyo.

Una cosa idéntica a otra que ya está (mismo contenido; en las notas, mismo texto) no
se repite: se une a la que hay. Así, deshacer un borrado en el tablón, o poner otra vez
la misma imagen, no la clona aquí. Si dos notas unidas así dejan de ser iguales (cambias
una en el tablón), se separan otra vez.

Se pone al día el propio baúl, cada poco; y el tablón, justo antes de borrar algo (ver
DATOS/lienzo.py, al_baul): así no se pierde nada aunque el baúl no esté abierto. Los
dos pueden escribir a la vez en baul.db: cada puesta al día va entera, una detrás de otra.

Al arrastrar una nota fuera (al chat de la IA, por ejemplo) se suelta como un .txt.
"""
import filecmp
import importlib.util
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DATOS = AQUI.parent / "DATOS"
RUTA_BD = DATOS / "tablones.db"       # la base de datos de los tablones
CARPETA = DATOS / "archivos"          # donde guarda el tablón sus archivos
RUTA = AQUI / "baul.db"               # lo que hay en el baúl
GUARDADOS = AQUI / "guardados"        # los archivos del baúl
ARRASTRE = AQUI / "arrastre"          # las notas hechas .txt para soltarlas fuera

# Clases del baúl, en el orden de los filtros
CLASES = ("imagen", "base", "pdf", "texto", "nota", "otro")
IMAGENES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".ico", ".heic"}
# Las que el tablón abre como base de datos (como en DATOS/bases_de_datos.py)
BASES = {".csv", ".tsv", ".json", ".jsonl", ".ndjson", ".db", ".sqlite", ".sqlite3", ".db3",
         ".sql"}
# Las que el tablón enseña como texto (como en DATOS/archivos.py)
TEXTOS = {".txt", ".md", ".log", ".xml", ".html", ".htm", ".yaml", ".yml", ".ini", ".cfg",
          ".py", ".js", ".sh", ".eml", ".vcf"}
COLOR_PERSONA = "#c084fc"  # las fichas de persona no tienen color propio: lila

ESQUEMA = """
CREATE TABLE IF NOT EXISTS cosas (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,  -- sin reutilizar ids de cosas borradas
    tipo    TEXT NOT NULL,              -- archivo o nota
    nombre  TEXT NOT NULL DEFAULT '',   -- el archivo, dentro de guardados/
    texto   TEXT NOT NULL DEFAULT '',   -- lo escrito, si es una nota
    color   TEXT NOT NULL DEFAULT '',
    creado  REAL NOT NULL               -- cuándo entró (las últimas salen primero)
);
CREATE TABLE IF NOT EXISTS enlaces (    -- elementos del tablón que son esa cosa
    cosa      INTEGER NOT NULL REFERENCES cosas(id) ON DELETE CASCADE,
    elemento  INTEGER NOT NULL,         -- su id en DATOS/tablones.db
    archivo   TEXT NOT NULL DEFAULT '', -- su archivo allí (un id puede volver a usarse)
    PRIMARY KEY (elemento, archivo)
);
"""


def clase_de(nombre, tipo=""):
    """imagen, base, pdf, texto u otro, según cómo lo enseña el tablón y su extensión."""
    extension = Path(nombre).suffix.lower()
    if tipo == "imagen" or extension in IMAGENES:
        return "imagen"
    if tipo == "base" or extension in BASES:
        return "base"
    if extension == ".pdf":
        return "pdf"
    if tipo == "texto" or extension in TEXTOS:
        return "texto"
    return "otro"


def _conectar(ruta=None):
    # isolation_level=None: las transacciones las abre _transaccion (ver ahí)
    con = sqlite3.connect(Path(ruta or RUTA), timeout=15, isolation_level=None)
    con.execute("PRAGMA foreign_keys = ON")  # sin esto no se borran los enlaces en cadena
    con.executescript(ESQUEMA)
    return con


class _transaccion:
    """Todo o nada, y una detrás de otra: BEGIN IMMEDIATE coge el turno antes de leer.
    Si el baúl y el tablón se ponen al día a la vez, el segundo espera al primero y ve lo
    que este ha hecho (si no, los dos meterían la misma cosa nueva: repetida)."""

    def __init__(self, con):
        self.con = con

    def __enter__(self):
        self.con.execute("BEGIN IMMEDIATE")
        return self.con

    def __exit__(self, tipo, _valor, _traza):
        self.con.execute("ROLLBACK" if tipo else "COMMIT")
        return False


def firma(ruta_bd=None):
    """Algo que cambia cada vez que el tablón guarda algo o cambia la carpeta del baúl
    (para saber cuándo hay que ponerse al día).

    Del tablón, además de la hora y el tamaño de su archivo, el contador de cambios de
    su cabecera: SQLite lo sube con cada cambio guardado. La hora sola no basta: Linux
    la redondea a unos milisegundos, y dos cambios muy seguidos (y de igual tamaño)
    parecerían uno solo.
    """
    resultado = []
    for ruta in (Path(ruta_bd or RUTA_BD), GUARDADOS):
        try:
            estado = ruta.stat()
            resultado.append((estado.st_mtime_ns, estado.st_size, _contador(ruta)))
        except OSError:
            resultado.append(None)
    return tuple(resultado)


def _contador(ruta):
    """El contador de cambios de la cabecera de una base de datos SQLite (bytes 24 a 27);
    None si no es una base de datos (una carpeta, por ejemplo)."""
    if not ruta.is_file():
        return None
    with open(ruta, "rb") as archivo:
        cabecera = archivo.read(28)
    return int.from_bytes(cabecera[24:28], "big") if len(cabecera) == 28 else None


# ---------- Ponerse al día con el tablón ----------
def _leer_tablon(ruta_bd=None):
    """{"elementos": los archivos, notas y personas del tablón, "escritorios": {id: nombre}};
    None si ahora no se puede leer (y entonces no se toca nada: que no parezca que se ha
    borrado todo)."""
    ruta_bd = Path(ruta_bd or RUTA_BD)
    if not ruta_bd.is_file():
        return {"elementos": [], "escritorios": {}}
    try:
        with closing(sqlite3.connect(ruta_bd.resolve().as_uri() + "?mode=ro", uri=True)) as con:
            con.row_factory = sqlite3.Row
            escritorios = dict(con.execute("SELECT id, nombre FROM tablones").fetchall())
            return {"escritorios": escritorios, "elementos": [dict(f) for f in con.execute(
                "SELECT e.id, e.tipo, e.archivo, e.nombre, e.texto, e.color,"
                " t.id AS tablon_id, t.nombre AS escritorio"
                " FROM elementos e JOIN tablones t ON t.id = e.tablon_id"
                " WHERE e.archivo != '' OR e.tipo IN ('nota', 'persona') ORDER BY e.id")]}
    except sqlite3.Error:
        return None  # justo se está escribiendo, o no es del tablón: a la próxima


def sincronizar(ruta_bd=None, ruta=None, carpeta=None):
    """Mete en el baúl lo nuevo del tablón y apunta qué hay en cada sitio.

    Lo que ya no está en el tablón se queda en el baúl (solo se quita su enlace).
    Devuelve lo leído del tablón (ver _leer_tablon; None si no se pudo).
    """
    carpeta = Path(carpeta or CARPETA)
    with closing(_conectar(ruta)) as con, _transaccion(con):
        tablon = _leer_tablon(ruta_bd)  # ya con el turno: nadie más se pone al día ahora
        _al_dia_con_guardados(con)
        if tablon is None:
            return None
        vivos = {(e["id"], e["archivo"]): e for e in tablon["elementos"]}
        enlaces = {(el, ar): cosa for cosa, el, ar in
                   con.execute("SELECT cosa, elemento, archivo FROM enlaces")}
        for clave in set(enlaces) - set(vivos):  # borrado del tablón: aquí se queda
            con.execute("DELETE FROM enlaces WHERE elemento = ? AND archivo = ?", clave)
        for clave, e in vivos.items():
            cosa = enlaces.get(clave)
            if e["tipo"] in ("nota", "persona"):
                texto = e["texto"].strip()
                color = e["color"] or (COLOR_PERSONA if e["tipo"] == "persona" else "")
                if cosa is not None:
                    if not texto:
                        continue  # vacía: aquí se queda lo que tenía
                    antes = con.execute("SELECT texto FROM cosas WHERE id = ?", (cosa,)).fetchone()
                    if antes is not None and antes[0] == texto:
                        # Solo si ha cambiado: escribir sin necesidad también cuenta
                        con.execute("UPDATE cosas SET color = ? WHERE id = ? AND color != ?",
                                    (color, cosa, color))
                        continue
                    otras = con.execute("SELECT COUNT(*) FROM enlaces WHERE cosa = ?",
                                        (cosa,)).fetchone()[0]
                    if otras <= 1:  # solo es esta: la cambias en el tablón, se cambia aquí
                        con.execute("UPDATE cosas SET texto = ?, color = ? WHERE id = ?",
                                    (texto, color, cosa))
                        continue
                    # Estaba unida a otra nota igual y ya no lo es: se separa
                    con.execute("DELETE FROM enlaces WHERE elemento = ? AND archivo = ?", clave)
                elif not texto:
                    continue  # una nota que aún se está escribiendo
                cosa = _misma_nota(con, texto) or _nueva(con, "nota", texto=texto, color=color)
                if e["tipo"] == "persona" and e["archivo"]:  # su foto (ver foto_de)
                    con.execute("UPDATE cosas SET nombre = ? WHERE id = ? AND tipo = 'nota'",
                                (e["archivo"], cosa))
            else:
                if cosa is not None:
                    continue
                origen = carpeta / e["archivo"]
                if not origen.is_file():
                    continue
                cosa = _mismo_archivo(con, origen) or _guardar(
                    con, origen, nombre_bonito(e["nombre"], e["archivo"]), enlazar=True)
            con.execute("INSERT OR IGNORE INTO enlaces (cosa, elemento, archivo) VALUES (?, ?, ?)",
                        (cosa, e["id"], e["archivo"]))
    return tablon


def _al_dia_con_guardados(con):
    """La carpeta guardados/ manda sobre baul.db: lo que se metió ahí a mano entra, y lo
    que ya no está ahí sale."""
    try:
        en_carpeta = {r.name: r for r in GUARDADOS.iterdir() if r.is_file()}
    except OSError:
        en_carpeta = {}
    apuntados = dict(con.execute("SELECT nombre, id FROM cosas WHERE tipo = 'archivo'"))
    for nombre, cosa in apuntados.items():
        if nombre not in en_carpeta:
            con.execute("DELETE FROM cosas WHERE id = ?", (cosa,))
    for nombre, ruta in en_carpeta.items():
        if nombre not in apuntados:
            _nueva(con, "archivo", nombre=nombre, creado=ruta.stat().st_mtime)


def _nueva(con, tipo, nombre="", texto="", color="", creado=None):
    return con.execute("INSERT INTO cosas (tipo, nombre, texto, color, creado) VALUES (?, ?, ?, ?, ?)",
                       (tipo, nombre, texto, color, creado or time.time())).lastrowid


def _misma_nota(con, texto):
    fila = con.execute("SELECT id FROM cosas WHERE tipo = 'nota' AND texto = ?", (texto,)).fetchone()
    return fila[0] if fila else None


def _mismo_archivo(con, origen):
    """La cosa del baúl que es ese mismo archivo (el mismo, o uno con el mismo contenido)."""
    origen, tamano = Path(origen), Path(origen).stat().st_size
    for cosa, nombre in con.execute("SELECT id, nombre FROM cosas WHERE tipo = 'archivo'"):
        ruta = GUARDADOS / nombre
        try:
            if ruta.samefile(origen) or (ruta.stat().st_size == tamano
                                         and filecmp.cmp(ruta, origen, shallow=False)):
                return cosa
        except OSError:
            continue
    return None


def _guardar(con, origen, nombre, enlazar=False):
    """Pone el archivo en guardados/ con ese nombre (con (2), (3)... si ya hay uno) y lo
    apunta. enlazar: un enlace al original en vez de una copia (no ocupa el doble)."""
    GUARDADOS.mkdir(parents=True, exist_ok=True)
    ruta, n = Path(nombre), 2
    destino = GUARDADOS / ruta.name
    while destino.exists():
        destino = GUARDADOS / f"{ruta.stem} ({n}){ruta.suffix}"
        n += 1
    try:
        if not enlazar:
            raise OSError
        os.link(origen, destino)
    except OSError:  # una copia: lo que sueltas tú, u otro disco
        shutil.copy2(origen, destino)
    return _nueva(con, "archivo", nombre=destino.name)


# ---------- Lo que hay ----------
def todos(ruta_bd=None, ruta=None):
    """Todo lo del baúl, de lo último que entró a lo primero.

    Cada cosa: {"id", "archivo" (una clave única), "nombre", "clase", "ruta" (None en
    las notas), "texto", "color", "tamano", "escritorios" (los nombres de dónde está en
    el tablón; vacío si ya no está), "id_escritorios" (los mismos, por su id: dos pueden
    llamarse igual), "ids" (sus elementos del tablón)}. None si ahora no se puede leer
    el tablón (justo se está escribiendo): mejor esperar que enseñarlo mal.
    """
    tablon = sincronizar(ruta_bd, ruta)
    if tablon is None:
        return None
    del_tablon = {e["id"]: e for e in tablon["elementos"]}
    with closing(_conectar(ruta)) as con:
        cosas = con.execute("SELECT id, tipo, nombre, texto, color FROM cosas"
                            " ORDER BY creado DESC, id DESC").fetchall()
        enlaces = con.execute("SELECT cosa, elemento FROM enlaces ORDER BY elemento DESC").fetchall()
    ids = {}
    for cosa, elemento in enlaces:
        ids.setdefault(cosa, []).append(elemento)
    resultado = []
    for cosa, tipo, nombre, texto, color in cosas:
        suyos = [i for i in ids.get(cosa, []) if i in del_tablon]
        donde = dict.fromkeys((del_tablon[i]["tablon_id"], del_tablon[i]["escritorio"])
                              for i in suyos)
        escritorios = [nombre for _id, nombre in donde]
        id_escritorios = [ident for ident, _nombre in donde]
        if tipo == "nota":
            foto = CARPETA / nombre if nombre else None  # la de una identidad, si tiene
            resultado.append({"id": cosa, "archivo": f"cosa{cosa}", "clase": "nota",
                              "nombre": titulo_de_nota(texto), "ruta": None, "texto": texto,
                              "foto": foto if foto is not None and foto.is_file() else None,
                              "color": color, "tamano": len(texto.encode()),
                              "escritorios": escritorios, "id_escritorios": id_escritorios,
                              "ids": suyos})
            continue
        ruta_archivo = GUARDADOS / nombre
        try:
            tamano = ruta_archivo.stat().st_size
        except OSError:
            continue
        tipo_tablon = del_tablon[suyos[0]]["tipo"] if suyos else ""
        resultado.append({"id": cosa, "archivo": f"cosa{cosa}", "clase": clase_de(nombre, tipo_tablon),
                          "nombre": nombre, "ruta": ruta_archivo, "texto": "", "color": "",
                          "tamano": tamano, "escritorios": escritorios,
                          "id_escritorios": id_escritorios, "ids": suyos})
    return resultado


def escritorios(ruta_bd=None):
    """[(id, nombre)] de los escritorios del tablón, en su orden (para elegir en cuál buscar)."""
    ruta_bd = Path(ruta_bd or RUTA_BD)
    if not ruta_bd.is_file():
        return []
    try:
        with closing(sqlite3.connect(ruta_bd.resolve().as_uri() + "?mode=ro", uri=True)) as con:
            return con.execute("SELECT id, nombre FROM tablones ORDER BY orden, id").fetchall()
    except sqlite3.Error:
        return []


def titulo_de_nota(texto, largo=40):
    """La primera línea con algo escrito, cortada si es muy larga."""
    linea = next((l.strip() for l in texto.splitlines() if l.strip()), "Nota")
    return linea if len(linea) <= largo else linea[:largo - 1].rstrip() + "…"


# ---------- Meter y borrar ----------
def meter(rutas, ruta=None):
    """Guarda esos archivos en el baúl (las carpetas y lo que no es un archivo, no). Uno
    que ya está (mismo contenido) no se repite. Devuelve cuántos ha metido."""
    metidos = 0
    with closing(_conectar(ruta)) as con, _transaccion(con):
        _al_dia_con_guardados(con)
        for origen in map(Path, rutas):
            if not origen.is_file() or _mismo_archivo(con, origen):
                continue
            _guardar(con, origen, origen.name)
            metidos += 1
    return metidos


def borrar(cosa, ruta_bd=None, ruta=None):
    """Borra algo del baúl y de todo: también sus elementos del tablón."""
    sincronizar(ruta_bd, ruta)  # por si en el tablón hay uno nuevo de esta cosa
    with closing(_conectar(ruta)) as con, _transaccion(con):
        enlaces = con.execute("SELECT elemento, archivo FROM enlaces WHERE cosa = ?",
                              (cosa["id"],)).fetchall()
        con.execute("DELETE FROM cosas WHERE id = ?", (cosa["id"],))
    if cosa["ruta"] is not None:
        Path(cosa["ruta"]).unlink(missing_ok=True)
    if enlaces:
        _borrar_del_tablon(enlaces, ruta_bd)


def _borrar_del_tablon(enlaces, ruta_bd=None):
    """Borra esos elementos del tablón, con el código del propio tablón (DATOS/basedatos.py:
    así se van también sus flechas). El tablón, si está abierto, lo ve solo."""
    spec = importlib.util.spec_from_file_location("basedatos_del_tablon",
                                                  DATOS / "basedatos.py")
    basedatos = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(basedatos)
    bd = basedatos.BaseDatos(ruta_bd or RUTA_BD)
    try:
        for elemento, archivo in enlaces:
            fila = bd.con.execute("SELECT archivo FROM elementos WHERE id = ?", (elemento,)).fetchone()
            if fila is not None and fila[0] == archivo:  # el mismo (no uno nuevo con su id)
                bd.borrar_elemento(elemento)
    finally:
        bd.cerrar()


# ---------- Soltar fuera ----------
def nombre_bonito(nombre, archivo):
    """El nombre original, con la extensión del guardado (si le faltaba) y sin barras."""
    nombre = (nombre or archivo).replace("/", "_").replace("\\", "_").strip() or archivo
    extension = Path(archivo).suffix
    if extension and Path(nombre).suffix.lower() != extension.lower():
        nombre += extension
    return nombre


def preparar(cosa, carpeta=None):
    """Ruta para soltarlo fuera. Un archivo va tal cual (en guardados/ ya tiene su
    nombre); una nota, como un .txt con su texto (se escribe cada vez: puede cambiar).

    Al lado del .txt queda un .nota.json con su texto y su color: el tablón lo mira y,
    si sueltas ahí la nota, vuelve a ser una nota (ver DATOS/archivos.py, nota_del_baul).
    """
    if cosa["clase"] != "nota":
        return Path(cosa["ruta"])
    nombre = cosa["nombre"].rstrip("…").strip()
    nombre = "".join(c for c in nombre if c not in '/\\:*?"<>|').strip() or "Nota"
    destino = Path(carpeta or ARRASTRE) / cosa["archivo"] / f"{nombre}.txt"
    destino.parent.mkdir(parents=True, exist_ok=True)
    for viejo in destino.parent.glob("*.txt"):  # si cambió de nombre, que no quede el anterior
        viejo.unlink()
    destino.write_text(cosa["texto"] + "\n", encoding="utf-8")
    (destino.parent / ".nota.json").write_text(
        json.dumps({"texto": cosa["texto"], "color": cosa["color"]}, ensure_ascii=False),
        encoding="utf-8")
    return destino


def para_soltar(cosa, carpeta=None):
    """Lo que se manda al soltarla fuera (dentro de la suite): {"soltar": [rutas]} como
    siempre y, si es una nota o una identidad, también "texto" (lo escrito, para la IA, que
    lo escribe en su chat) y "adjuntos" (la foto de la identidad, si tiene, que va con él)."""
    aviso = {"soltar": [str(preparar(cosa, carpeta))]}
    if cosa["clase"] == "nota":
        aviso["texto"] = cosa["texto"]
        if cosa.get("foto"):
            aviso["adjuntos"] = [str(cosa["foto"])]
    return aviso


def vaciar_arrastre(carpeta=None):
    """Borra los .txt de la vez anterior."""
    shutil.rmtree(carpeta or ARRASTRE, ignore_errors=True)


def tamano_legible(n):
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidad == "GB":
            texto = f"{n:.0f}" if unidad == "B" else f"{n:.1f}".replace(".", ",")
            return f"{texto} {unidad}"
        n /= 1024


def abrir(ruta):
    """Abre el archivo con el programa que tenga el sistema para ese tipo."""
    if sys.platform.startswith("win"):
        os.startfile(ruta)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(ruta)])
    else:
        subprocess.Popen(["xdg-open", str(ruta)])
