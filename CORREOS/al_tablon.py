"""Llevar correos al tablón (la herramienta DATOS), cada uno como una identidad.

Escribe en DATOS/tablones.db con el propio basedatos.py de DATOS, como hacen MUTUALS y USUARIOS. Si
el tablón está abierto, nota el cambio y lo enseña solo.
"""
import importlib.util
from pathlib import Path
from tkinter import font as tkfont

from estilo import FUENTE

CARPETA_DATOS = Path(__file__).resolve().parent.parent / "DATOS"
RUTA = None  # None: la base de datos de verdad del tablón (las pruebas ponen otra)

TAM_PERSONA = (260, 130)
LETRA_NOMBRE = 24  # como en DATOS/lienzo.py
SEPARACION = 30
POR_FILA = 3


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


def anadir(correos, tablon_id=None, nombre_nuevo="Escritorio"):
    """Pone una identidad por correo, en filas, todas igual de anchas: que quepa entero el más
    largo, que el tablón pone el nombre en un renglón y corta lo que sobra. tablon_id: None para un escritorio nuevo llamado
    nombre_nuevo. Si donde van ya hay algo, se ponen debajo. Devuelve el id del escritorio."""
    letra = tkfont.Font(family=FUENTE, size=-LETRA_NOMBRE, weight="bold")
    ancho = max(TAM_PERSONA[0], 120 + max(map(letra.measure, correos)))  # 120: la silueta y los márgenes
    alto = TAM_PERSONA[1]
    filas, columnas = -(-len(correos) // POR_FILA), min(POR_FILA, len(correos))
    total = columnas * (ancho + SEPARACION) - SEPARACION, filas * (alto + SEPARACION) - SEPARACION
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
        for n, correo in enumerate(correos):
            fila, columna = divmod(n, POR_FILA)
            bd.crear_elemento(tablon_id, "persona", x + columna * (ancho + SEPARACION),
                              y + fila * (alto + SEPARACION), ancho, alto, texto=correo)
        return tablon_id
    finally:
        bd.cerrar()
