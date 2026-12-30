"""Llevar lo encontrado al tablón (la herramienta DATOS) como una identidad.

Escribe en DATOS/tablones.db con el propio basedatos.py de DATOS, como hace MUTUALS. Si el
tablón está abierto, nota el cambio y lo enseña solo.
"""
import importlib.util
from pathlib import Path

CARPETA_DATOS = Path(__file__).resolve().parent.parent / "DATOS"
RUTA = None  # None: la base de datos de verdad del tablón (las pruebas ponen otra)

TAM_PERSONA = (260, 130)
COLOR_NOTA, COLOR_FLECHA = "#ffd166", "#ff4d6d"
SEPARACION = 30
CABEN = 12  # líneas en la identidad; si hay más, van en una nota unida a ella


def _abrir():
    spec = importlib.util.spec_from_file_location("basedatos_del_tablon", CARPETA_DATOS / "basedatos.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.BaseDatos(RUTA)


def escritorios():
    """[(id, nombre), ...] de los escritorios del tablón."""
    bd = _abrir()
    try:
        return [(t["id"], t["nombre"]) for t in bd.tablones()]
    finally:
        bd.cerrar()


def _medida(lineas):
    """Que la línea más larga no se parta (unos 13 px por letra, más la silueta) y se lean todas."""
    ancho = min(760, max(TAM_PERSONA[0], 120 + 13 * max(map(len, lineas))))
    renglones = sum(-(-13 * max(len(linea), 1) // (ancho - 120)) for linea in lineas)
    return ancho, max(TAM_PERSONA[1], 76 + 33 * renglones)


def anadir_identidad(objetivo, webs, tablon_id=None, nombre=None, nombre_nuevo="Escritorio",
                     rotulo=None):
    """Pone una identidad: su nombre, "ana aparece en:" (rotulo) y los nombres de las webs. Si son
    muchas, eso va en una nota unida a ella. nombre: None para el propio usuario o correo. tablon_id: None
    para un escritorio nuevo llamado nombre_nuevo. Si donde va ya hay algo, se pone debajo. Devuelve el id."""
    en_nota = len(webs) > CABEN
    nombre = nombre or objetivo
    lista = [rotulo or f"{objetivo} aparece en:", *webs]
    lineas = [nombre] + (lista if not en_nota else [objetivo] if objetivo != nombre else [])
    ancho, alto = _medida(lineas)
    ancho_nota = min(760, max(240, 40 + 13 * max(map(len, lista))))
    alto_nota = 40 + 33 * len(lista)
    total = (ancho + 3 * SEPARACION + ancho_nota, max(alto, alto_nota)) if en_nota else (ancho, alto)
    bd = _abrir()
    try:
        if tablon_id is None:
            tablon_id = bd.crear_tablon(nombre_nuevo)
        ox, oy, zoom = bd.vista(tablon_id)
        x, y = ox + 60 / zoom, oy + 60 / zoom
        for e in sorted(bd.elementos(tablon_id), key=lambda e: e["y"]):
            if (e["x"] < x + total[0] and e["x"] + e["ancho"] > x
                    and e["y"] < y + total[1] and e["y"] + e["alto"] > y):
                y = e["y"] + e["alto"] + SEPARACION
        persona = bd.crear_elemento(tablon_id, "persona", x, y, ancho, alto, texto="\n".join(lineas))
        if en_nota:
            nota = bd.crear_elemento(tablon_id, "nota", x + ancho + 3 * SEPARACION, y, ancho_nota,
                                     alto_nota, texto="\n".join(lista), color=COLOR_NOTA)
            bd.crear_conexion(tablon_id, nota, persona, "flecha", COLOR_FLECHA)
        return tablon_id
    finally:
        bd.cerrar()
