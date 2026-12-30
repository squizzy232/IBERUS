"""Mandar las fotos medidas al tablón (la herramienta DATOS) como una imagen más.

Usa el propio código de DATOS: archivos.py copia la imagen a DATOS/archivos/ y
basedatos.py la apunta en DATOS/tablones.db, igual que si la hubieras soltado
allí. Si el tablón está abierto, nota el cambio y la enseña sola.
"""
import importlib.util
from pathlib import Path

CARPETA_DATOS = Path(__file__).resolve().parent.parent / "DATOS"
RUTA = None              # None: la base de datos de verdad del tablón (las pruebas ponen otra)
CARPETA_ARCHIVOS = None  # None: DATOS/archivos/ (las pruebas ponen otra)

LADO_IMAGEN = 320  # como en DATOS/lienzo.py: lado más largo de una imagen nueva


def disponible():
    """¿Está la herramienta del tablón al lado?"""
    return (CARPETA_DATOS / "basedatos.py").is_file() and (CARPETA_DATOS / "archivos.py").is_file()


def _cargar(nombre):
    # Con otro nombre, para no confundirlo con un módulo de MEDIR que se llame igual
    spec = importlib.util.spec_from_file_location(f"{nombre}_del_tablon",
                                                  CARPETA_DATOS / f"{nombre}.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _abrir():
    return _cargar("basedatos").BaseDatos(RUTA)


def escritorios():
    """[(id, nombre), ...] de los escritorios del tablón."""
    bd = _abrir()
    try:
        return [(t["id"], t["nombre"]) for t in bd.tablones()]
    finally:
        bd.cerrar()


def anadir_imagen(ruta, ancho, alto, tablon_id=None, nombre_nuevo="Medir"):
    """Pone la imagen de ruta (de ancho x alto píxeles) en un escritorio. Devuelve su id.

    tablon_id: None para crear un escritorio nuevo llamado nombre_nuevo.
    Sale arriba a la izquierda de lo que se ve en ese escritorio, del tamaño
    con el que el tablón pone las imágenes que se le sueltan.
    """
    archivos = _cargar("archivos")
    if CARPETA_ARCHIVOS is not None:
        archivos.CARPETA = Path(CARPETA_ARCHIVOS)
    guardado = archivos.copiar(ruta)
    bd = _abrir()
    try:
        if tablon_id is None:
            tablon_id = bd.crear_tablon(nombre_nuevo)
        ox, oy, zoom = bd.vista(tablon_id)
        escala = LADO_IMAGEN / max(ancho, alto)
        bd.crear_elemento(tablon_id, "imagen", ox + 60 / zoom, oy + 60 / zoom,
                          ancho * escala, alto * escala, archivo=guardado, nombre=Path(ruta).name)
        return tablon_id
    finally:
        bd.cerrar()
