"""Archivos que se sueltan en los tablones.

Cada archivo se copia a la carpeta archivos/ del proyecto, así aunque
borres el original (de Descargas, por ejemplo) sigue en el tablón.
"""
import filecmp
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

CARPETA = Path(__file__).with_name("archivos")

IMAGENES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".ico"}
TEXTOS = {".txt", ".md", ".csv", ".json", ".log", ".xml", ".html", ".htm", ".yaml",
          ".yml", ".ini", ".cfg", ".py", ".js", ".sh", ".sql", ".eml", ".vcf"}


def tipo_de(ruta):
    """Dice cómo se enseña un archivo: "imagen", "texto" o "archivo"."""
    ruta = Path(ruta)
    extension = ruta.suffix.lower()
    if extension in IMAGENES:
        return "imagen"
    if extension in TEXTOS:
        return "texto"
    # Sin extensión conocida: si el principio se lee como texto, es texto
    try:
        with open(ruta, "rb") as f:
            principio = f.read(2048)
        if principio and b"\0" not in principio:
            principio.decode("utf-8")
            return "texto"
    except (OSError, UnicodeDecodeError):
        pass
    return "archivo"


def _nombre_libre(nombre):
    """Nombre único para guardar: "a1b2c3d4_foto.png"."""
    return f"{uuid.uuid4().hex[:8]}_{nombre}"


def copiar(ruta):
    """Copia el archivo a la carpeta archivos/ y devuelve el nombre guardado."""
    CARPETA.mkdir(exist_ok=True)
    guardado = _nombre_libre(Path(ruta).name)
    shutil.copy2(ruta, CARPETA / guardado)
    return guardado


def ya_guardado(ruta):
    """Si ruta ya está guardado, su nombre guardado; si no, None. Así no se copia dos veces.

    Ya está guardado si es uno de los archivos de la carpeta, un enlace a uno (como los
    que pone el Baúl al arrastrar) o uno idéntico: mismo nombre original y mismo contenido.
    """
    try:
        ruta = Path(ruta)
        estado = ruta.stat()
        if ruta.resolve().parent == CARPETA.resolve():
            return ruta.name
        for guardado in CARPETA.iterdir():
            otro = guardado.stat()
            if (otro.st_dev, otro.st_ino) == (estado.st_dev, estado.st_ino):
                return guardado.name
            # "a1b2c3d4_foto.png" es la copia de "foto.png" (ver _nombre_libre)
            if (guardado.name.partition("_")[2] == ruta.name and otro.st_size == estado.st_size
                    and filecmp.cmp(guardado, ruta, shallow=False)):
                return guardado.name
    except OSError:
        pass
    return None


def nota_del_baul(ruta):
    """Si ruta es una nota arrastrada desde el Baúl, {"texto", "color"}; si no, None.

    El Baúl suelta sus notas como un .txt (es lo que entiende el chat de la IA) y deja
    al lado un .nota.json con su texto y su color: así aquí vuelve a ser una nota, y no
    un archivo de texto. Ver BAUL/baul.py (preparar).
    """
    ruta = Path(ruta)
    marca = ruta.with_name(".nota.json")
    if ruta.suffix.lower() != ".txt" or not marca.is_file():
        return None
    try:
        nota = json.loads(marca.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return nota if isinstance(nota, dict) and isinstance(nota.get("texto"), str) else None


def guardar_imagen(imagen, nombre="pegada.png"):
    """Guarda una imagen de Pillow (por ejemplo, pegada con Ctrl+V)."""
    CARPETA.mkdir(exist_ok=True)
    guardado = _nombre_libre(nombre)
    imagen.save(CARPETA / guardado)
    return guardado


def ruta(guardado):
    """Ruta completa de un archivo guardado."""
    return CARPETA / guardado


def leer_texto(guardado, maximo=4000):
    """Primeros caracteres de un archivo de texto guardado ("" si no se puede)."""
    try:
        with open(ruta(guardado), encoding="utf-8", errors="replace") as f:
            return f.read(maximo)
    except OSError:
        return ""


def abrir(guardado):
    """Abre el archivo con el programa que tenga el sistema para ese tipo."""
    destino = str(ruta(guardado))
    if sys.platform.startswith("win"):
        os.startfile(destino)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", destino])
    else:
        subprocess.Popen(["xdg-open", destino])


def limpiar(usados):
    """Borra los archivos guardados que ya no usa ningún elemento.

    Se hace al abrir el programa y no al borrar un elemento: así
    "deshacer" puede recuperar el elemento con su archivo.
    """
    if not CARPETA.is_dir():
        return
    for archivo in CARPETA.iterdir():
        if archivo.is_file() and archivo.name not in usados:
            archivo.unlink()
