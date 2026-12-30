"""Mandar mutuals al tablón (la herramienta DATOS): una nota con la lista o una persona por usuario;
y los perfiles guardados, cada uno como una identidad.

Escribe en la base de datos del tablón (DATOS/tablones.db) usando el propio
basedatos.py de DATOS, así queda igual que si lo hubieras hecho allí. Si el
tablón está abierto, nota el cambio y lo enseña solo (ver DATOS/interfaz.py).
"""
import importlib.util
from pathlib import Path

CARPETA_DATOS = Path(__file__).resolve().parent.parent / "DATOS"
RUTA = None  # None: la base de datos de verdad del tablón (las pruebas ponen otra)

# Como en DATOS (lienzo.py y estilo.py)
TAM_PERSONA = (260, 130)
COLOR_NOTA = "#ffd166"
POR_FILA = 5            # personas por fila al colocarlas
SEPARACION = 30
REDES = {"ig": "Instagram", "x": "X"}


def disponible():
    """¿Está la herramienta del tablón al lado?"""
    return (CARPETA_DATOS / "basedatos.py").is_file()


def _abrir():
    # Se carga con otro nombre: MUTUALS también tiene su propio basedatos.py
    spec = importlib.util.spec_from_file_location("basedatos_del_tablon",
                                                  CARPETA_DATOS / "basedatos.py")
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


def _medida(textos):
    """Ancho y alto para todas esas personas: que la línea más larga no se parta (unos 13 px por
    letra, más la silueta de la izquierda) y que se lean todas (unos 33 de alto cada una)."""
    largo = max(len(linea) for texto in textos for linea in texto.splitlines())
    datos = max(len(texto.splitlines()) for texto in textos) - 1
    return min(760, max(TAM_PERSONA[0], 120 + 13 * largo)), max(TAM_PERSONA[1], 76 + 33 * (datos + 1))


def anadir_perfil(nombre, cuentas, tablon_id=None, nombre_nuevo="Escritorio", estados=None):
    """Pone un perfil guardado como una identidad: su nombre y, de cada cuenta, la red y su @usuario.

    cuentas: {red: usuario}. estados: {red: líneas que dicen cómo están sus listas}, debajo de su
    cuenta. tablon_id: None para un escritorio nuevo llamado nombre_nuevo.
    Si donde va ya hay algo, se pone debajo. Devuelve el id del escritorio."""
    lineas = [nombre]
    for red, nombre_red in REDES.items():
        suyas = (estados or {}).get(red) or []
        if cuentas.get(red) or suyas:
            lineas.append(f"{nombre_red}: @{cuentas[red]}" if cuentas.get(red) else nombre_red)
        lineas += suyas
    texto = "\n".join(lineas)
    bd = _abrir()
    try:
        if tablon_id is None:
            tablon_id = bd.crear_tablon(nombre_nuevo)
        ox, oy, zoom = bd.vista(tablon_id)
        x, y = ox + 60 / zoom, oy + 60 / zoom
        ancho, alto = _medida([texto])
        for e in sorted(bd.elementos(tablon_id), key=lambda e: e["y"]):
            if (e["x"] < x + ancho and e["x"] + e["ancho"] > x
                    and e["y"] < y + alto and e["y"] + e["alto"] > y):
                y = e["y"] + e["alto"] + SEPARACION
        bd.crear_elemento(tablon_id, "persona", x, y, ancho, alto, texto=texto)
        return tablon_id
    finally:
        bd.cerrar()


def anadir(usuarios, como, tablon_id=None, nombre_nuevo="Mutuals", cabecera="", detalle=""):
    """Pone los usuarios en un escritorio del tablón. Devuelve su id.

    como: "nota" (una nota con la lista; cabecera, lo que va delante) o
          "personas" (una persona por usuario; detalle, lo que va debajo).
    tablon_id: None para crear un escritorio nuevo llamado nombre_nuevo.
    Se colocan arriba a la izquierda de lo que se ve en ese escritorio.
    """
    bd = _abrir()
    try:
        if tablon_id is None:
            tablon_id = bd.crear_tablon(nombre_nuevo)
        ox, oy, zoom = bd.vista(tablon_id)
        x0, y0 = ox + 60 / zoom, oy + 60 / zoom
        if como == "nota":
            lineas = cabecera.splitlines() + [f"@{u}" for u in usuarios]
            alto = 40 + 33 * len(lineas)  # letra de las notas: 22 px (unos 33 de alto)
            bd.crear_elemento(tablon_id, "nota", x0, y0, 240, alto, texto="\n".join(lineas),
                              color=COLOR_NOTA)
            return tablon_id
        textos = [f"@{u}" + (f"\n{detalle}" if detalle else "") for u in usuarios]
        ancho, alto = _medida(textos)
        for i, texto in enumerate(textos):
            fila, columna = divmod(i, POR_FILA)
            bd.crear_elemento(tablon_id, "persona", x0 + columna * (ancho + SEPARACION),
                              y0 + fila * (alto + SEPARACION), ancho, alto, texto=texto)
        return tablon_id
    finally:
        bd.cerrar()
