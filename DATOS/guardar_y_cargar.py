"""Guardar un escritorio entero en un solo archivo .escritorio, y volver a cargarlo.

Es un zip con:
    escritorio.json   nombre, vista, elementos, conexiones y trazos
    archivos/...      las imágenes y archivos que usa el escritorio

Uso:
    python guardar_y_cargar.py                            lista los escritorios
    python guardar_y_cargar.py guardar 2 caso.escritorio  guarda el escritorio 2
    python guardar_y_cargar.py cargar caso.escritorio     lo carga como escritorio nuevo
"""
import json
import sys
import zipfile
from pathlib import Path

import archivos
import basedatos

VERSION = 1  # por si el formato cambia en el futuro


def guardar_escritorio(bd, tablon_id, destino):
    """Guarda el escritorio tablon_id en el archivo destino. Devuelve su ruta."""
    tablon = next((t for t in bd.tablones() if t["id"] == tablon_id), None)
    if tablon is None:
        raise ValueError(f"No existe el escritorio {tablon_id}")

    destino = Path(destino)
    if destino.suffix != ".escritorio":
        destino = destino.with_name(destino.name + ".escritorio")

    datos = {
        "version": VERSION,
        "nombre": tablon["nombre"],
        "vista": list(bd.vista(tablon_id)),
        **bd.foto(tablon_id),  # elementos, conexiones y trazos
    }

    # Se escribe en un temporal y luego se renombra: si algo falla a mitad,
    # no se queda un archivo roto ni se pisa uno bueno anterior.
    temporal = destino.with_name(destino.name + ".tmp")
    try:
        with zipfile.ZipFile(temporal, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("escritorio.json", json.dumps(datos, ensure_ascii=False, indent=2))
            for e in datos["elementos"]:
                if e["archivo"]:
                    ruta = archivos.CARPETA / e["archivo"]
                    if ruta.exists():
                        z.write(ruta, f"archivos/{e['archivo']}")
        temporal.replace(destino)
    finally:
        temporal.unlink(missing_ok=True)
    return destino


def cargar_escritorio(bd, origen):
    """Carga un archivo .escritorio como escritorio nuevo. Devuelve su id.

    Los elementos reciben ids nuevos, así no chocan con los que ya hay.
    Si algo falla a mitad, se deshace todo lo creado.
    """
    try:
        with zipfile.ZipFile(origen) as z:
            datos = json.loads(z.read("escritorio.json"))
            if datos.get("version", 0) > VERSION:
                raise ValueError("Este archivo es de una versión más nueva del programa.")

            tablon_id = bd.crear_tablon(_nombre_libre(bd, datos["nombre"]))
            copiados = []
            try:
                ids = {}  # id dentro del archivo -> id nuevo en la base
                for e in datos["elementos"]:  # vienen ordenados de abajo a arriba
                    guardado = ""
                    if e["archivo"]:
                        guardado = _sacar_archivo(z, e)
                        if guardado:
                            copiados.append(guardado)
                    ids[e["id"]] = bd.crear_elemento(
                        tablon_id, e["tipo"], e["x"], e["y"], e["ancho"], e["alto"],
                        texto=e["texto"], archivo=guardado, nombre=e["nombre"], color=e["color"])
                for c in datos["conexiones"]:
                    if c["origen"] in ids and c["destino"] in ids:
                        nueva = bd.crear_conexion(tablon_id, ids[c["origen"]], ids[c["destino"]],
                                                  c["estilo"], c["color"])
                        if c["texto"]:
                            bd.actualizar("conexiones", nueva, texto=c["texto"])
                for t in datos["trazos"]:
                    bd.crear_trazo(tablon_id, t["puntos"], t["color"], t["grosor"])
                bd.guardar_vista(tablon_id, *datos["vista"])
            except Exception:
                bd.borrar_tablon(tablon_id)
                for guardado in copiados:
                    archivos.ruta(guardado).unlink(missing_ok=True)
                raise
    except (zipfile.BadZipFile, KeyError, TypeError, json.JSONDecodeError) as error:
        raise ValueError(f"El archivo no es un escritorio válido ({error}).") from error
    return tablon_id


def _sacar_archivo(z, elemento):
    """Copia un archivo del zip a la carpeta archivos/. Devuelve su nombre guardado.

    Se le da un nombre nuevo (no se usa la ruta que trae el zip), así no
    pisa nada ni puede escribir fuera de la carpeta.
    """
    try:
        contenido = z.read(f"archivos/{elemento['archivo']}")
    except KeyError:
        return ""  # no venía en el archivo: el elemento sale como "falta la copia"
    archivos.CARPETA.mkdir(exist_ok=True)
    guardado = archivos._nombre_libre(Path(elemento["nombre"]).name or "archivo")
    (archivos.CARPETA / guardado).write_bytes(contenido)
    return guardado


def _nombre_libre(bd, nombre):
    """El nombre tal cual, o "nombre (2)", "nombre (3)"... si ya hay uno igual."""
    usados = {t["nombre"] for t in bd.tablones()}
    n, libre = 2, nombre
    while libre in usados:
        libre, n = f"{nombre} ({n})", n + 1
    return libre


if __name__ == "__main__":
    bd = basedatos.BaseDatos()
    orden = sys.argv[1:]
    if orden[:1] == ["guardar"] and len(orden) == 3:
        print("Guardado en", guardar_escritorio(bd, int(orden[1]), orden[2]))
    elif orden[:1] == ["cargar"] and len(orden) == 2:
        print("Cargado como escritorio", cargar_escritorio(bd, orden[1]))
    else:
        for t in bd.tablones():
            print(t["id"], t["nombre"])
        print("\nUso: python guardar_y_cargar.py guardar <id> <destino>")
        print("     python guardar_y_cargar.py cargar <archivo>")
    bd.cerrar()
