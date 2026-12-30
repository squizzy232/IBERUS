"""El tablón: el lienzo donde se sueltan, mueven, conectan y dibujan las cosas.

Coordenadas:
  - "mundo": posición en el tablón. Es lo que se guarda en la base de datos.
  - "pantalla": píxel dentro de la ventana.
  Se pasa de una a otra con a_pantalla() y a_mundo(), usando dónde estás
  mirando (self.ox, self.oy = punto del tablón en la esquina de arriba a la
  izquierda) y el zoom.

Cada cosa dibujada lleva etiquetas (tags) para encontrarla después:
  "mundo"        todo lo que se mueve al desplazarte por el tablón
  "el", "el12"   piezas del elemento 12
  "con", "con3"  piezas de la conexión 3
  "tr", "tr7"    el trazo 7
  "sel"          el recuadro de selección; "asa" su esquina para cambiar tamaño
"""
import importlib.util
import json
import math
import os
import queue
import sys
import tempfile
import threading
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import messagebox

import archivos
import bases_de_datos
import idioma
import portapapeles
from bases_de_datos import numero
from visor_bases import Visor, texto_persona
from estilo import (ACENTO, ACENTO_HOVER, BORDE, COLORES, FONDO, FUENTE, GRIS, PUNTOS, SUPERFICIE,
                    SUPERFICIE2, TEXTO, menu, mostrar_menu, pedir_texto)

try:
    from PIL import Image, ImageDraw, ImageGrab, ImageOps, ImageTk
except ImportError:  # sin Pillow las imágenes salen como tarjeta con su nombre
    Image = ImageDraw = ImageGrab = ImageOps = ImageTk = None

# El Baúl (otra herramienta de la suite) se queda con todo lo del tablón. Antes de borrar
# algo de aquí se le pasa, por si aún no lo tiene: ver al_baul. None: sin Baúl.
BAUL = Path(__file__).resolve().parent.parent / "BAUL" / "baul.py"
_baul = []  # el módulo del Baúl, cargado la primera vez que hace falta


def al_baul(bd):
    """Que el Baúl se quede ya con todo lo que hay en el tablón de bd (si está instalado).

    Se llama justo antes de borrar algo: así, lo que borras aquí sigue en el Baúl aunque
    el Baúl no esté abierto o no haya tenido tiempo de verlo (por ejemplo, una nota
    escrita y borrada enseguida). Si algo falla, se dice por la salida de errores, pero
    no impide borrar.
    """
    if BAUL is None or not BAUL.is_file():
        return
    try:
        if not _baul:
            spec = importlib.util.spec_from_file_location("baul_de_la_suite", BAUL)
            modulo = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(modulo)
            _baul.append(modulo)
        _baul[0].sincronizar(ruta_bd=bd.ruta, carpeta=archivos.CARPETA)
    except Exception as error:  # el Baúl no debe poder romper el tablón
        print(f"No se pudo pasar al Baúl lo que se va a borrar: {error!r}", file=sys.stderr)


# Tamaños al crear (en unidades del tablón)
LADO_IMAGEN = 320          # lado más largo de una imagen nueva
TAM_TEXTO = (280, 200)
TAM_NOTA = (200, 150)
TAM_PERSONA = (260, 130)
TAM_ARCHIVO = (240, 84)
# El tamaño de la letra de las personas, las bases de datos y las notas (a zoom 1)
LETRA_NOMBRE = 24   # el nombre de una persona
LETRA_DATOS = 19    # el nombre de una base y su nota
LETRA_ESTADO = 15   # las líneas pequeñas de una base (filas, "Doble clic para abrir")
LETRA_NOTA = 22     # el texto de una nota, y los datos de una identidad (son iguales)
# La foto de una persona (una imagen soltada encima), en lugar de la silueta: con su forma
# (y su transparencia, si la tiene), como mucho de LADO_FOTO de ancho o de alto
LADO_SILUETA = 64
LADO_FOTO = 220
TAM_BASE = (300, 140)      # base de datos (ver bases_de_datos.py)
NOTA_BASE = 132             # donde empieza la nota de una base, contando desde arriba
RELLENO_PIE = 10           # márgenes del texto de debajo de una foto (su "info")
TAM_MINIMO = 50
COLOR_NOTA = COLORES[1]    # el amarillo pósit de antes: las que lo tienen, en morado (ver _borde_nota)


def _borde_nota(e):
    """El color del borde de una nota: el suyo, o morado como las identidades (también las
    de antes, que eran amarillas por defecto)."""
    return ACENTO if e["color"] in ("", None, COLOR_NOTA) else e["color"]
GROSOR_TRAZO = 3

ZOOM_MIN, ZOOM_MAX = 0.1, 4.0
PASO_REJILLA = 40          # separación de los puntitos de fondo
LADO_MAX_IMAGEN = 1600     # las imágenes se reducen a esto al cargarlas (memoria)
MAX_PASOS = 100            # cuántas veces se puede deshacer

HERRAMIENTAS = ("mover", "nota", "persona", "conectar", "dibujar", "goma")
CURSORES = {"mover": "arrow", "nota": "plus", "persona": "plus", "conectar": "hand2",
            "dibujar": "pencil", "goma": "circle"}
# Elementos en los que se escribe (doble clic): la persona es una nota con otra
# pinta; la primera línea de su texto es el nombre y el resto, sus datos.
CON_TEXTO = ("nota", "persona")


def _cabe(fuente, palabra, ancho):
    """Cuántas letras de palabra caben en ancho píxeles (búsqueda binaria)."""
    bajo, alto = 1, len(palabra)
    while bajo < alto:
        medio = (bajo + alto + 1) // 2
        if fuente.measure(palabra[:medio]) <= ancho:
            bajo = medio
        else:
            alto = medio - 1
    return bajo


def envolver(texto, fuente, ancho, max_lineas):
    """Parte texto en líneas que caben en ancho píxeles.

    Si no cabe todo en max_lineas, corta y termina en "…".
    """
    lineas = []
    for parrafo in texto.replace("\t", "    ").splitlines() or [""]:
        actual = ""
        for palabra in parrafo.split(" "):
            prueba = f"{actual} {palabra}" if actual else palabra
            if fuente.measure(prueba) <= ancho:
                actual = prueba
                continue
            if actual:
                lineas.append(actual)
            # Palabra más larga que la línea (una URL, por ejemplo): se trocea
            while len(palabra) > 1 and fuente.measure(palabra) > ancho:
                corte = _cabe(fuente, palabra, ancho)
                lineas.append(palabra[:corte])
                palabra = palabra[corte:]
            actual = palabra
            if len(lineas) > max_lineas:
                break
        lineas.append(actual)
        if len(lineas) > max_lineas:
            break
    if len(lineas) > max_lineas:
        lineas = lineas[:max_lineas]
        ultima = lineas[-1]
        while ultima and fuente.measure(ultima + "…") > ancho:
            ultima = ultima[:-1]
        lineas[-1] = ultima + "…"
    return lineas


def _borde(caja, hacia):
    """Punto del borde de caja (x1, y1, x2, y2) en la recta desde su centro hacia "hacia".

    Sirve para que las flechas empiecen y acaben en el borde, no en el centro.
    """
    x1, y1, x2, y2 = caja
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    dx, dy = hacia[0] - cx, hacia[1] - cy
    if dx == 0 and dy == 0:
        return cx, cy
    escalas = []
    if dx:
        escalas.append((x2 - x1) / 2 / abs(dx))
    if dy:
        escalas.append((y2 - y1) / 2 / abs(dy))
    t = min(escalas)
    return cx + dx * t, cy + dy * t


def _avisar_suite(aviso):
    """Le cuenta a la suite lo que se está haciendo (ver SUITE/tareas.py). Suelto, a nadie."""
    try:
        os.write(int(os.environ["IBERUS_AVISOS"]), (json.dumps(aviso) + "\n").encode())
    except (KeyError, ValueError, OSError):
        pass


class Lienzo(tk.Canvas):
    """Un tablón. Se le dice cuál enseñar con cargar(tablon_id)."""

    def __init__(self, padre, bd, al_cambiar=None):
        super().__init__(padre, bg=FONDO, highlightthickness=0, takefocus=True)
        self.bd = bd
        self.avisar = al_cambiar or (lambda: None)  # para que la barra se actualice
        # Los pone la ventana: abrir una base en el panel de la derecha, y avisar
        # cuando se cambia de escritorio (para cerrar ese panel)
        self.abrir_panel = None
        self.al_cambiar_tablon = lambda: None

        self.tablon_id = None
        self.ox = self.oy = 0.0   # punto del tablón en la esquina de arriba a la izquierda
        self.zoom = 1.0
        self.herramienta = "mover"
        self.color = COLORES[0]
        self.estilo = "flecha"

        # Lo que hay en el tablón, por id (copias de lo que hay en la base de datos)
        self.elementos, self.conexiones, self.trazos = {}, {}, {}
        self.seleccion = None      # ("el", id), ("con", id), ("tr", id) o None
        self.origen = None         # primer elemento al conectar
        self.arrastre = None       # qué se está arrastrando ahora mismo
        self.editor = None         # nota que se está escribiendo
        self.pasos_atras, self.pasos_adelante = [], []  # deshacer / rehacer

        # Cachés de imágenes: Pillow tarda en redimensionar, así que se guardan
        self.imagenes = {}         # archivo -> imagen original (reducida)
        self.miniaturas = {}       # archivo -> imagen pequeña, para repintar rápido
        self.fotos = {}            # (archivo, ancho, alto, calidad) -> PhotoImage
        self.fotos_visibles = []   # tkinter borra las imágenes sin referencia
        self.textos = {}           # archivo -> su texto
        self.fuentes = {}
        self.hay_recortes = False
        self._esperas = {}         # tareas con retraso (ver _luego)

        # Bases de datos: tienen su propio archivo (bases.db) y se importan en
        # otro hilo, porque las grandes tardan
        self.bases = bases_de_datos.Bases()
        self.bases.borrar_huerfanas(archivos.CARPETA)
        self.info_bases = {}       # archivo -> su base ya importada
        self.nombres_base = {}  # archivo que se está importando -> cómo se llama
        self.importando = {}       # archivo -> filas que lleva importadas
        self.fallos_base = {}      # archivo -> por qué no se pudo importar
        self._cola_bases = queue.Queue()

        self.bind("<ButtonPress-1>", self._pulsar)
        self.bind("<B1-Motion>", self._arrastrar)
        self.bind("<ButtonRelease-1>", self._soltar_boton)
        self.bind("<Double-Button-1>", self._doble_clic)
        self.bind("<ButtonPress-2>", self._empezar_desplazamiento)
        self.bind("<B2-Motion>", self._arrastrar)
        self.bind("<ButtonRelease-2>", self._soltar_boton)
        # Al soltar y no al pulsar: si no, el soltar puede caer encima del menú recién abierto
        self.bind("<ButtonRelease-3>", self._menu_contextual)
        self.bind("<Motion>", self._mover_raton)
        self.bind("<Button-4>", lambda e: self._rueda(e, 1))   # rueda en Linux
        self.bind("<Button-5>", lambda e: self._rueda(e, -1))
        self.bind("<MouseWheel>", lambda e: self._rueda(e, 1 if e.delta > 0 else -1))
        self.bind("<Configure>", lambda _e: self._luego("redibujar", 60, self.redibujar))

        # Atajos de teclado. Con una nota abierta, las teclas que lleguen aquí son para
        # ella (ver _a_la_nota): si no, escribir "c" cambiaría de herramienta y borrar
        # una letra borraría la nota entera
        for tecla, herramienta in (("v", "mover"), ("n", "nota"), ("p", "persona"),
                                   ("c", "conectar"), ("d", "dibujar"), ("e", "goma")):
            self.bind(f"<KeyPress-{tecla}>",
                      lambda e, h=herramienta: self._a_la_nota(e) or self.usar(h))
        for tecla in ("<Delete>", "<BackSpace>"):
            self.bind(tecla, lambda e: self._a_la_nota(e) or self.borrar_seleccion())
        self.bind("<Control-z>", lambda e: self._a_la_nota(e) or self.deshacer())
        self.bind("<Control-y>", lambda e: self._a_la_nota(e) or self.rehacer())
        self.bind("<Control-Z>", lambda e: self._a_la_nota(e) or self.rehacer())  # Ctrl+Mayús+Z
        self.bind("<Control-v>", lambda e: self._a_la_nota(e) or self.pegar())
        self.bind("<Control-0>", lambda e: self._a_la_nota(e) or self.ajustar_vista())
        self.bind("<Escape>", lambda _e: self.terminar_edicion() if self.editor else self._escape())
        self.bind("<Key>", self._a_la_nota)  # cualquier otra letra, con una nota abierta

    # ---------- Coordenadas ----------
    def a_pantalla(self, x, y):
        return (x - self.ox) * self.zoom, (y - self.oy) * self.zoom

    def a_mundo(self, x, y):
        return x / self.zoom + self.ox, y / self.zoom + self.oy

    def _caja(self, e):
        """Rectángulo de un elemento en la pantalla: (x1, y1, x2, y2)."""
        x1, y1 = self.a_pantalla(e["x"], e["y"])
        return x1, y1, x1 + e["ancho"] * self.zoom, y1 + e["alto"] * self.zoom

    def _centro_pantalla(self):
        return self.winfo_width() / 2, self.winfo_height() / 2

    def _raton(self):
        """Posición del ratón en el lienzo, o el centro si está fuera."""
        x = self.winfo_pointerx() - self.winfo_rootx()
        y = self.winfo_pointery() - self.winfo_rooty()
        if 0 <= x < self.winfo_width() and 0 <= y < self.winfo_height():
            return x, y
        return self._centro_pantalla()

    def _luego(self, nombre, ms, funcion):
        """Ejecuta funcion dentro de ms milisegundos; si se vuelve a pedir antes, espera otra vez.

        Así, por ejemplo, al girar la rueda 10 veces seguidas solo se repinta
        en buena calidad una vez, al final.
        """
        if nombre in self._esperas:
            self.after_cancel(self._esperas[nombre])
        self._esperas[nombre] = self.after(ms, lambda: (self._esperas.pop(nombre, None), funcion()))

    # ---------- Cargar y guardar ----------
    def cargar(self, tablon_id):
        """Enseña otro tablón."""
        self.al_cambiar_tablon()
        self.terminar_edicion()
        self.guardar_vista()
        self.tablon_id = tablon_id
        self.ox, self.oy, self.zoom = self.bd.vista(tablon_id)
        self.pasos_atras, self.pasos_adelante = [], []
        self.seleccion = self.origen = self.arrastre = None
        self._recargar()

    def vaciar(self):
        """Deja el lienzo sin tablón (cuando no queda ningún escritorio)."""
        self.al_cambiar_tablon()
        self.terminar_edicion()
        self.tablon_id = None
        self.elementos, self.conexiones, self.trazos = {}, {}, {}
        self.pasos_atras, self.pasos_adelante = [], []
        self.seleccion = self.origen = self.arrastre = None
        self.redibujar()
        self.avisar()

    def _recargar(self):
        """Vuelve a leer el tablón de la base de datos y lo repinta entero."""
        if self.tablon_id is None:
            return
        self.elementos = {e["id"]: e for e in self.bd.elementos(self.tablon_id)}
        self.conexiones = {c["id"]: c for c in self.bd.conexiones(self.tablon_id)}
        self.trazos = {t["id"]: t for t in self.bd.trazos(self.tablon_id)}
        if self.seleccion and self.seleccion[1] not in self._coleccion(self.seleccion[0]):
            self.seleccion = None
        if self.origen not in self.elementos:
            self.origen = None
        self.redibujar()
        self.avisar()

    def _coleccion(self, clase):
        return {"el": self.elementos, "con": self.conexiones, "tr": self.trazos}[clase]

    def guardar_vista(self):
        if self.tablon_id is not None:
            self.bd.guardar_vista(self.tablon_id, self.ox, self.oy, self.zoom)

    # ---------- Deshacer ----------
    def guardar_paso(self):
        """Apunta cómo está el tablón antes de un cambio, para poder deshacerlo."""
        self.pasos_atras.append(self.bd.foto(self.tablon_id))
        del self.pasos_atras[:-MAX_PASOS]
        self.pasos_adelante.clear()

    def deshacer(self):
        self._viajar(self.pasos_atras, self.pasos_adelante)

    def rehacer(self):
        self._viajar(self.pasos_adelante, self.pasos_atras)

    def _viajar(self, desde, hacia):
        self.terminar_edicion()
        if not desde:
            return
        hacia.append(self.bd.foto(self.tablon_id))
        al_baul(self.bd)  # deshacer puede quitar cosas: que el Baúl las tenga antes
        self.bd.restaurar(self.tablon_id, desde.pop())
        self._recargar()

    # ---------- Dibujar ----------
    def redibujar(self, calidad=True):
        """Borra el lienzo y lo pinta todo otra vez.

        calidad=False redimensiona las imágenes rápido (para mientras haces
        zoom); luego se repinta en buena calidad.
        """
        self.delete("all")
        self.fotos_visibles = []
        self.hay_recortes = False
        if self.tablon_id is None:
            cx, cy = self._centro_pantalla()
            self.create_text(cx, cy - 12, text=idioma.t("No hay ningún escritorio"), fill=TEXTO,
                             font=(FUENTE, 15, "bold"))
            self.create_text(cx, cy + 16, text=idioma.t("Crea uno nuevo o cárgalo desde un archivo"),
                             fill=GRIS, font=(FUENTE, 10))
            return
        self._dibujar_rejilla()
        for c in self.conexiones.values():
            self._dibujar_conexion(c)
        for e in self.elementos.values():
            self._dibujar_elemento(e, calidad)
        for t in self.trazos.values():
            self._dibujar_trazo(t)
        self._dibujar_seleccion()
        self._dibujar_origen()
        self._dibujar_pista()
        if self.editor:  # la nota que se escribe se queda encima de todo
            x1, y1, x2, y2 = self._caja_editor(self.elementos[self.editor["id"]])
            self.editor["ventana"] = self.create_window(
                x1, y1, window=self.editor["caja"], anchor="nw", width=max(80, x2 - x1),
                height=max(50, y2 - y1), tags=("mundo",))

    def _dibujar_rejilla(self):
        """Puntitos de fondo, solo en la parte que se ve."""
        self.delete("rejilla")
        paso = PASO_REJILLA * self.zoom
        while paso < 28:  # alejado, menos puntos (si no, serían miles)
            paso *= 2
        paso_mundo = paso / self.zoom
        x0, y0 = self.a_pantalla(math.floor(self.ox / paso_mundo) * paso_mundo,
                                 math.floor(self.oy / paso_mundo) * paso_mundo)
        ancho, alto = self.winfo_width(), self.winfo_height()
        y = y0
        while y < alto:
            x = x0
            while x < ancho:
                self.create_rectangle(x, y, x + 2, y + 2, fill=PUNTOS, outline="",
                                      tags=("mundo", "rejilla"))
                x += paso
            y += paso
        self.tag_lower("rejilla")

    def _ordenar_capas(self):
        """Las conexiones van por debajo de los elementos (como hilos detrás de las fotos)."""
        if self.find_withtag("rejilla"):
            self.tag_raise("con", "rejilla")
        else:
            self.tag_lower("con")

    def _fuente(self, px, negrita=False):
        """Fuente de px píxeles (guardada para no crear cientos)."""
        clave = (px, negrita)
        if clave not in self.fuentes:
            self.fuentes[clave] = tkfont.Font(family=FUENTE, size=-px,
                                              weight="bold" if negrita else "normal")
        return self.fuentes[clave]

    def _texto_en_caja(self, texto, caja, tam, color, etiquetas, relleno=10, negrita=False):
        """Escribe texto dentro de caja, cortándolo si no cabe."""
        px = round(tam * self.zoom)
        if px < 5:  # tan pequeño que no se lee: no se pinta
            return
        x1, y1, x2, y2 = caja
        margen = relleno * self.zoom
        fuente = self._fuente(px, negrita)
        ancho, alto = x2 - x1 - 2 * margen, y2 - y1 - 2 * margen
        max_lineas = int(alto // fuente.metrics("linespace"))
        if ancho < 10 or max_lineas < 1:
            return
        lineas = envolver(texto, fuente, ancho, max_lineas)
        self.create_text(x1 + margen, y1 + margen, text="\n".join(lineas), anchor="nw",
                         fill=color, font=fuente, tags=etiquetas)

    def _dibujar_elemento(self, e, calidad=True):
        caja = x1, y1, x2, y2 = self._caja(e)
        etiquetas = ("mundo", "el", f"el{e['id']}")
        z = self.zoom
        if e["tipo"] == "imagen" and self._dibujar_imagen(
                e, (x1, y1, x2, y1 + self._alto_foto(e) * z), calidad, etiquetas):
            if e["texto"]:  # la info, en una franja debajo de la foto
                arriba = y1 + self._alto_foto(e) * z
                self.create_rectangle(x1, arriba, x2, y2, fill=SUPERFICIE, outline="",
                                      tags=etiquetas)
                self.create_line(x1, arriba, x2, arriba, fill=BORDE, tags=etiquetas)
                self._texto_en_caja(e["texto"], (x1, arriba, x2, y2), 12, TEXTO, etiquetas,
                                    relleno=RELLENO_PIE)
            self.create_rectangle(*caja, outline=BORDE, tags=etiquetas)
        elif e["tipo"] == "nota":
            # Como una identidad: sombra, fondo oscuro y borde de su color
            self.create_rectangle(x1 + 4 * z, y1 + 4 * z, x2 + 4 * z, y2 + 4 * z,
                                  fill="#05040a", outline="", tags=etiquetas)
            self.create_rectangle(*caja, fill=SUPERFICIE, outline=_borde_nota(e),
                                  width=max(1, 2 * z), tags=etiquetas)
            self._texto_en_caja(e["texto"], caja, LETRA_NOTA, TEXTO, etiquetas)
        elif e["tipo"] == "persona":
            self._dibujar_persona(e, caja, etiquetas)
        elif e["tipo"] == "base":
            self._dibujar_base(e, caja, etiquetas)
        elif e["tipo"] == "texto":
            cabecera = 30 * z
            self.create_rectangle(*caja, fill=SUPERFICIE, outline=BORDE, tags=etiquetas)
            self.create_rectangle(x1, y1, x2, y1 + cabecera, fill=SUPERFICIE2, outline=BORDE,
                                  tags=etiquetas)
            self._texto_en_caja(e["nombre"], (x1, y1, x2, y1 + cabecera + 6 * z), 12, GRIS,
                                etiquetas, relleno=8, negrita=True)
            self._texto_en_caja(self._texto_de(e["archivo"]), (x1, y1 + cabecera, x2, y2),
                                12, TEXTO, etiquetas)
        else:  # archivo cualquiera (o imagen que no se puede abrir)
            self.create_rectangle(*caja, fill=SUPERFICIE, outline=BORDE, tags=etiquetas)
            # Icono de documento con la esquina doblada y la extensión dentro
            ix, iy, iw, ih = x1 + 14 * z, y1 + 14 * z, 40 * z, min(52 * z, y2 - y1 - 28 * z)
            if ih > 10:
                doblez = 12 * z
                self.create_polygon(ix, iy, ix + iw - doblez, iy, ix + iw, iy + doblez,
                                    ix + iw, iy + ih, ix, iy + ih, fill=ACENTO, outline="",
                                    tags=etiquetas)
                extension = Path(e["nombre"]).suffix[1:5].upper() or "?"
                if round(10 * z) >= 5:
                    self.create_text(ix + iw / 2, iy + ih * 0.62, text=extension, fill=TEXTO,
                                     font=self._fuente(round(10 * z), True), tags=etiquetas)
            self._texto_en_caja(e["nombre"], (ix + iw, y1 + 4 * z, x2, y2 - 20 * z), 12, TEXTO,
                                etiquetas, negrita=True)
            if round(10 * z) >= 5:
                self.create_text(ix + iw + 10 * z, y2 - 14 * z, text=idioma.t("Doble clic para abrir"),
                                 anchor="w", fill=GRIS, font=self._fuente(round(10 * z)),
                                 tags=etiquetas)

    def _dibujar_base(self, e, caja, etiquetas):
        """Tarjeta de una base de datos: cilindro, nombre y cuántas filas tiene."""
        x1, y1, x2, y2 = caja
        z = self.zoom
        self.create_rectangle(*caja, fill=SUPERFICIE, outline=BORDE, tags=etiquetas)
        ix, iy, iw = x1 + 16 * z, y1 + 16 * z, 40 * z
        ih = min(52 * z, y2 - y1 - 32 * z)
        if ih > 12:
            tapa = min(14 * z, ih / 3)
            self.create_rectangle(ix, iy + tapa / 2, ix + iw, iy + ih - tapa / 2, fill=ACENTO,
                                  outline="", tags=etiquetas)
            self.create_oval(ix, iy + ih - tapa, ix + iw, iy + ih, fill=ACENTO, outline="",
                             tags=etiquetas)
            for k in (1, 2):  # las rayas que separan los "discos"
                y = iy + (ih - tapa) * k / 3
                self.create_arc(ix, y, ix + iw, y + tapa, start=180, extent=180, style="arc",
                                outline=SUPERFICIE, width=max(1, 2 * z), tags=etiquetas)
            self.create_oval(ix, iy, ix + iw, iy + tapa, fill=ACENTO_HOVER, outline="",
                             tags=etiquetas)
        # Todo cuenta desde arriba: al cambiar el tamaño de la tarjeta no se mueve nada
        izquierda = ix + iw
        self._texto_en_caja(e["nombre"], (izquierda, y1 + 4 * z, x2, min(y2, y1 + 72 * z)),
                            LETRA_DATOS, TEXTO, etiquetas, negrita=True)
        if round(LETRA_ESTADO * z) >= 5:
            estado, color = self._estado_base(e)
            fuente = self._fuente(round(LETRA_ESTADO * z))
            for texto, color, alto in ((estado, color, 86), (idioma.t("Doble clic para abrir"), GRIS, 114)):
                if y1 + (alto + 7) * z <= y2:  # si la tarjeta es muy baja, lo que no cabe no se pinta
                    self.create_text(izquierda + 10 * z, y1 + alto * z, text=texto, anchor="w",
                                     fill=color, font=fuente, tags=etiquetas)
        # La nota, debajo de todo lo anterior (también fija, contando desde arriba)
        arriba = y1 + NOTA_BASE * z
        if e["texto"] and arriba + 10 * z < y2:
            self.create_line(x1 + 14 * z, arriba, x2 - 14 * z, arriba, fill=BORDE, tags=etiquetas)
            self._texto_en_caja(e["texto"], (x1 + 4 * z, arriba, x2, y2), LETRA_DATOS, TEXTO, etiquetas)

    def _estado_base(self, e):
        """Texto de abajo de la tarjeta de una base y su color."""
        archivo = e["archivo"]
        if archivo in self.fallos_base:
            return idioma.t("No se pudo leer"), COLORES[0]
        if archivo in self.importando:
            return idioma.t(f"Leyendo… {numero(self.importando[archivo])} filas"), ACENTO_HOVER
        base = self._info_base(archivo, e["nombre"])
        if base is None:
            return idioma.t("Leyendo…"), ACENTO_HOVER
        filas = numero(sum(t["filas"] for t in base["tablas"]))
        if len(base["tablas"]) > 1:
            return idioma.t(f"{len(base['tablas'])} tablas · {filas} filas"), GRIS
        return idioma.t(f"{filas} filas · {len(base['tablas'][0]['columnas'])} columnas"), GRIS

    def _info_base(self, archivo, nombre=""):
        """La base importada de ese archivo. Si aún no está, empieza a importarla y da None."""
        if archivo in self.info_bases:
            return self.info_bases[archivo]
        base_id = self.bases.por_origen(archivos.ruta(archivo))
        if base_id is None:
            if archivo not in self.importando and archivo not in self.fallos_base:
                self._importar_base(archivo, nombre)
            return None
        self.info_bases[archivo] = self.bases.base(base_id)
        return self.info_bases[archivo]

    def _importar_base(self, archivo, nombre):
        """Importa en otro hilo y va avisando por una cola (tkinter no se puede
        tocar desde otro hilo: la cola se lee cada 200 ms con _leer_cola_bases)."""
        self.importando[archivo] = 0
        self.nombres_base[archivo] = nombre
        _avisar_suite({"tarea": archivo, "parte": None})
        cola = self._cola_bases

        def trabajo():
            bases = bases_de_datos.Bases()  # cada hilo, su propia conexión
            try:
                bases.importar(archivos.ruta(archivo), nombre or None,
                               progreso=lambda n: cola.put(("filas", archivo, n)))
                cola.put(("hecho", archivo, None))
            except Exception as error:  # cualquier fallo se enseña en la tarjeta
                cola.put(("fallo", archivo, str(error) or type(error).__name__))
            finally:
                bases.cerrar()

        threading.Thread(target=trabajo, daemon=True).start()
        if len(self.importando) == 1:  # si ya había otra, la cola ya se está leyendo
            self.after(200, self._leer_cola_bases)

    def _leer_cola_bases(self):
        cambio = False
        while not self._cola_bases.empty():
            que, archivo, dato = self._cola_bases.get()
            cambio = True
            if que == "filas":
                self.importando[archivo] = dato
            else:
                self.importando.pop(archivo, None)
                nombre = self.nombres_base.pop(archivo, "") or archivo
                _avisar_suite({"tarea": archivo, "fin": True, "hecho": f"Base de datos lista: {nombre}"
                               if que == "hecho" else f"No se pudo leer la base de datos: {nombre}"})
                if que == "fallo":
                    self.fallos_base[archivo] = dato
        if cambio:
            self.redibujar()
        if self.importando:
            self.after(200, self._leer_cola_bases)

    def _dibujar_persona(self, e, caja, etiquetas):
        """Tarjeta de persona: silueta a la izquierda, nombre en negrita y datos debajo."""
        x1, y1, x2, y2 = caja
        z = self.zoom
        color = e["color"] or ACENTO
        self.create_rectangle(x1 + 4 * z, y1 + 4 * z, x2 + 4 * z, y2 + 4 * z,
                              fill="#05040a", outline="", tags=etiquetas)
        self.create_rectangle(*caja, fill=SUPERFICIE, outline=color, width=max(1, 2 * z),
                              tags=etiquetas)
        # Su foto, si tiene; si no, la silueta: círculo de fondo, cabeza y hombros
        ax, ay = x1 + 14 * z, y1 + 14 * z
        lado = min(LADO_SILUETA * z, y2 - y1 - 24 * z)
        foto = None
        if e["archivo"]:
            ancho, alto = self._medida_foto(e["archivo"])
            cabe = min(z, (y2 - y1 - 28 * z) / alto) if alto else 0  # si la tarjeta es baja, encoge
            if ancho * cabe > 8:
                foto = self._foto_persona(e["archivo"], round(ancho * cabe), round(alto * cabe))
        if foto is not None:
            self.create_image(ax, ay, image=foto, anchor="nw", tags=etiquetas)
            self.fotos_visibles.append(foto)
            lado = foto.width()
        elif lado > 8:
            self.create_oval(ax, ay, ax + lado, ay + lado, fill=color, outline="", tags=etiquetas)
            c = ax + lado / 2
            self.create_oval(c - lado * .17, ay + lado * .2, c + lado * .17, ay + lado * .54,
                             fill=SUPERFICIE, outline="", tags=etiquetas)
            self.create_arc(c - lado * .3, ay + lado * .6, c + lado * .3, ay + lado * 1.1,
                            start=0, extent=180, fill=SUPERFICIE, outline="", tags=etiquetas)
        nombre, _, datos = e["texto"].partition("\n")
        izquierda = ax + max(lado, 0) + 4 * z
        self._texto_en_caja(nombre or idioma.t("Sin nombre"), (izquierda, y1 + 10 * z, x2, y1 + 58 * z),
                            LETRA_NOMBRE, TEXTO if nombre else GRIS, etiquetas, relleno=6, negrita=True)
        self._texto_en_caja(datos, (izquierda, y1 + 54 * z, x2, y2), LETRA_NOTA, TEXTO, etiquetas,
                            relleno=6)

    def _dibujar_imagen(self, e, caja, calidad, etiquetas):
        """Pinta la imagen de un elemento. Devuelve False si no se puede abrir."""
        base = self._imagen(e["archivo"])
        if base is None:
            return False
        x1, y1, x2, y2 = caja
        ancho, alto = max(1, round(x2 - x1)), max(1, round(y2 - y1))
        filtro = Image.Resampling.LANCZOS if calidad else Image.Resampling.BILINEAR
        if ancho * alto <= 8_000_000:
            clave = (e["archivo"], ancho, alto, calidad)
            foto = self.fotos.get(clave)
            if foto is None:
                if len(self.fotos) > 150:  # que la caché no crezca sin fin
                    self.fotos.clear()
                # En calidad rápida se parte de la miniatura: mucho menos que redimensionar
                origen = base if calidad else self._miniatura(e["archivo"], base)
                foto = self.fotos[clave] = ImageTk.PhotoImage(origen.resize((ancho, alto), filtro))
            self.create_image(x1, y1, image=foto, anchor="nw", tags=etiquetas)
        else:
            # Imagen enorme en pantalla (mucho zoom): solo se prepara el trozo que se ve
            vx1, vy1 = max(x1, 0), max(y1, 0)
            vx2, vy2 = min(x2, self.winfo_width()), min(y2, self.winfo_height())
            self.hay_recortes = True
            if vx2 - vx1 < 1 or vy2 - vy1 < 1:
                return True
            fx, fy = base.width / (x2 - x1), base.height / (y2 - y1)
            trozo = ((vx1 - x1) * fx, (vy1 - y1) * fy, (vx2 - x1) * fx, (vy2 - y1) * fy)
            foto = ImageTk.PhotoImage(base.resize((round(vx2 - vx1), round(vy2 - vy1)),
                                                  filtro, box=trozo))
            self.create_image(vx1, vy1, image=foto, anchor="nw", tags=etiquetas)
        self.fotos_visibles.append(foto)
        return True

    def _imagen(self, archivo):
        """Imagen original de un archivo guardado (reducida y cacheada), o None."""
        if Image is None:
            return None
        if archivo not in self.imagenes:
            try:
                imagen = Image.open(archivos.ruta(archivo))
                imagen = ImageOps.exif_transpose(imagen)  # fotos de móvil giradas
                imagen.thumbnail((LADO_MAX_IMAGEN, LADO_MAX_IMAGEN))
                if imagen.mode not in ("RGB", "RGBA"):
                    imagen = imagen.convert("RGBA")
            except (OSError, ValueError, Image.DecompressionBombError):
                imagen = None
            self.imagenes[archivo] = imagen
        return self.imagenes[archivo]

    def _medida_foto(self, archivo):
        """Lo que ocupa (a zoom 1) la foto de una persona: la imagen entera, sin recortar,
        como mucho de LADO_FOTO de lado. Sin foto, lo de la silueta."""
        base = self._imagen(archivo) if archivo else None
        if base is None:
            return LADO_SILUETA, LADO_SILUETA
        escala = LADO_FOTO / max(base.width, base.height)
        return max(1, round(base.width * escala)), max(1, round(base.height * escala))

    def _foto_persona(self, archivo, ancho, alto):
        clave = ("persona", archivo, ancho, alto)
        if clave not in self.fotos:
            if len(self.fotos) > 150:
                self.fotos.clear()
            self.fotos[clave] = ImageTk.PhotoImage(
                self._imagen(archivo).resize((ancho, alto), Image.Resampling.LANCZOS))
        return self.fotos[clave]

    def _cambiar_foto(self, persona_id, guardado="", nombre=""):
        """Pone (o quita, con guardado "") la foto de una persona. La tarjeta se ensancha o
        estrecha lo que cambia el hueco de la izquierda, y crece si la foto no cabe."""
        e = self.elementos[persona_id]
        antes = self._medida_foto(e["archivo"])[0]
        self.imagenes.pop(guardado, None)
        ancho, alto = self._medida_foto(guardado)
        self.guardar_paso()
        self.bd.actualizar("elementos", persona_id, archivo=guardado, nombre=nombre,
                           ancho=max(TAM_PERSONA[0], e["ancho"] + ancho - antes),
                           alto=max(e["alto"], alto + 28) if guardado else e["alto"])
        self._recargar()
        self.seleccionar(("el", persona_id))

    def _poner_foto(self, persona_id, rutas):
        """La primera imagen de rutas pasa a ser la foto de esa persona. La tarjeta crece lo
        que haga falta para que quepa. Devuelve las rutas que no se han usado."""
        for i, ruta in enumerate(rutas):
            ruta = Path(str(ruta))
            if not ruta.is_file() or archivos.nota_del_baul(ruta) is not None:
                continue
            try:
                with Image.open(ruta) as imagen:
                    imagen.verify()
            except Exception:  # no es una imagen
                continue
            guardado = archivos.ya_guardado(ruta) or archivos.copiar(ruta)
            self._cambiar_foto(persona_id, guardado, ruta.name)
            return list(rutas[:i]) + list(rutas[i + 1:])
        return list(rutas)

    def _miniatura(self, archivo, base):
        if archivo not in self.miniaturas:
            pequena = base.copy()
            pequena.thumbnail((400, 400))
            self.miniaturas[archivo] = pequena
        return self.miniaturas[archivo]

    def _texto_de(self, archivo):
        if archivo not in self.textos:
            self.textos[archivo] = archivos.leer_texto(archivo)
        return self.textos[archivo]

    def _dibujar_conexion(self, c):
        a, b = self.elementos.get(c["origen"]), self.elementos.get(c["destino"])
        if not a or not b:
            return
        caja_a, caja_b = self._caja(a), self._caja(b)
        centro = lambda k: ((k[0] + k[2]) / 2, (k[1] + k[3]) / 2)
        p1, p2 = _borde(caja_a, centro(caja_b)), _borde(caja_b, centro(caja_a))
        etiquetas = ("mundo", "con", f"con{c['id']}")
        grosor = max(1.0, 2.5 * self.zoom)
        # Línea invisible más gorda debajo: así es fácil hacerle clic
        self.create_line(*p1, *p2, width=max(12, grosor + 10), fill="", tags=etiquetas)
        flecha = {"arrow": "last", "arrowshape": (14 * self.zoom, 16 * self.zoom, 6 * self.zoom)}
        self.create_line(*p1, *p2, fill=c["color"], width=grosor, capstyle="round",
                         tags=etiquetas + ("linea",), **(flecha if c["estilo"] == "flecha" else {}))
        if c["texto"] and round(11 * self.zoom) >= 5:
            mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
            texto = self.create_text(mx, my, text=c["texto"], fill=TEXTO,
                                     font=self._fuente(round(11 * self.zoom), True), tags=etiquetas)
            x1, y1, x2, y2 = self.bbox(texto)
            m = 5 * self.zoom
            fondo = self.create_rectangle(x1 - m, y1 - m / 2, x2 + m, y2 + m / 2, fill=FONDO,
                                          outline=c["color"], tags=etiquetas)
            self.tag_lower(fondo, texto)

    def _dibujar_trazo(self, t):
        puntos = []
        for i in range(0, len(t["puntos"]) - 1, 2):
            puntos += self.a_pantalla(t["puntos"][i], t["puntos"][i + 1])
        if len(puntos) < 4:
            return
        self.create_line(*puntos, fill=t["color"], width=max(1.0, t["grosor"] * self.zoom),
                         capstyle="round", joinstyle="round", smooth=True, splinesteps=8,
                         tags=("mundo", "tr", f"tr{t['id']}"))

    def _redibujar_conexiones_de(self, elemento_id):
        for c in self.conexiones.values():
            if elemento_id in (c["origen"], c["destino"]):
                self.delete(f"con{c['id']}")
                self._dibujar_conexion(c)
        self._ordenar_capas()

    def _dibujar_seleccion(self):
        self.delete("sel")
        self._ordenar_capas()
        if not self.seleccion:
            return
        clase, ident = self.seleccion
        if clase == "el" and ident in self.elementos:
            x1, y1, x2, y2 = self._caja(self.elementos[ident])
            m, asa = 4, 6
            self.create_rectangle(x1 - m, y1 - m, x2 + m, y2 + m, outline=ACENTO, width=2,
                                  tags=("mundo", "sel"))
            self.create_rectangle(x2 + m - asa, y2 + m - asa, x2 + m + asa, y2 + m + asa,
                                  fill=ACENTO, outline=TEXTO, tags=("mundo", "sel", "asa"))
        elif clase in ("con", "tr"):
            # Brillo morado por debajo de la línea elegida
            for item in self.find_withtag(f"{clase}{ident}"):
                if self.type(item) == "line" and self.itemcget(item, "fill"):
                    grosor = float(self.itemcget(item, "width"))
                    brillo = self.create_line(*self.coords(item), fill=ACENTO, width=grosor + 6,
                                              capstyle="round", smooth=self.itemcget(item, "smooth"),
                                              tags=("mundo", "sel"))
                    self.tag_lower(brillo, item)

    def _dibujar_origen(self):
        """Marca el primer elemento elegido al conectar."""
        self.delete("origen")
        if self.origen in self.elementos:
            x1, y1, x2, y2 = self._caja(self.elementos[self.origen])
            self.create_rectangle(x1 - 4, y1 - 4, x2 + 4, y2 + 4, outline=self.color, width=2,
                                  dash=(6, 4), tags=("mundo", "origen"))

    def _dibujar_pista(self):
        """Texto de ayuda en el centro cuando el tablón está vacío."""
        self.delete("pista")
        if self.elementos or self.trazos:
            return
        cx, cy = self._centro_pantalla()
        self.create_text(cx, cy - 12, text=idioma.t("Suelta aquí imágenes o archivos"), fill=TEXTO,
                         font=(FUENTE, 15, "bold"), tags="pista")
        self.create_text(cx, cy + 16, text=idioma.t("Doble clic para crear una nota  ·  Ctrl+V para pegar"),
                         fill=GRIS, font=(FUENTE, 10), tags="pista")

    # ---------- Ratón ----------
    def _que_hay(self, x, y):
        """Lo que está debajo del ratón (lo de más arriba): ("el", id), ("asa", id)... o None."""
        for item in reversed(self.find_overlapping(x - 3, y - 3, x + 3, y + 3)):
            etiquetas = self.gettags(item)
            if "asa" in etiquetas:
                return ("asa", self.seleccion[1])
            for etiqueta in etiquetas:
                for clase in ("el", "con", "tr"):
                    numero = etiqueta[len(clase):]
                    if etiqueta.startswith(clase) and numero.isdigit():
                        return (clase, int(numero))
        return None

    def _pulsar(self, ev):
        self.focus_set()  # para que funcionen las teclas
        self.terminar_edicion()
        self.arrastre = None
        if self.tablon_id is None:
            return
        cosa = self._que_hay(ev.x, ev.y)
        h = self.herramienta
        if h == "mover":
            if cosa and cosa[0] == "asa":
                e = self.elementos[cosa[1]]
                self.arrastre = {"modo": "tamaño", "id": cosa[1], "x": ev.x, "y": ev.y,
                                 "ancho": e["ancho"], "alto": e["alto"], "cambiado": False}
            else:
                self.seleccionar(cosa)
                if cosa and cosa[0] == "el":
                    self.arrastre = {"modo": "mover", "id": cosa[1], "x": ev.x, "y": ev.y,
                                     "cambiado": False}
                elif not cosa:
                    self.arrastre = {"modo": "desplazar", "x": ev.x, "y": ev.y}
        elif h in CON_TEXTO:
            self.usar("mover")  # antes de crearla: usar() cierra la nota que se escribe
            self.nueva_nota(*self.a_mundo(ev.x, ev.y), tipo=h)
        elif h == "conectar":
            if cosa and cosa[0] == "el":
                if self.origen in (None, cosa[1]):
                    self.origen = cosa[1]
                else:
                    self.conectar(self.origen, cosa[1])
                    self.origen = None
            else:
                self.origen = None
            self.delete("elastica")
            self._dibujar_origen()
            self.avisar()
        elif h == "dibujar":
            grosor = max(1.0, GROSOR_TRAZO * self.zoom)
            linea = self.create_line(ev.x, ev.y, ev.x + 0.5, ev.y, fill=self.color, width=grosor,
                                     capstyle="round", joinstyle="round", smooth=True,
                                     tags=("mundo",))
            self.arrastre = {"modo": "trazo", "linea": linea, "pantalla": [ev.x, ev.y],
                             "puntos": list(self.a_mundo(ev.x, ev.y))}
        elif h == "goma":
            self.arrastre = {"modo": "goma", "borrado": False}
            self._borrar_con_goma(ev)

    def _empezar_desplazamiento(self, ev):
        """Rueda pulsada (botón del medio): moverse por el tablón con cualquier herramienta."""
        self.terminar_edicion()
        self.arrastre = {"modo": "desplazar", "x": ev.x, "y": ev.y}

    def _arrastrar(self, ev):
        a = self.arrastre
        if not a:
            return
        modo = a["modo"]
        if modo == "desplazar":
            self._desplazar(ev.x - a["x"], ev.y - a["y"])
            a["x"], a["y"] = ev.x, ev.y
        elif modo == "mover":
            dx, dy = ev.x - a["x"], ev.y - a["y"]
            if not a["cambiado"]:
                if abs(dx) + abs(dy) < 3:  # un clic con pulso tembloroso no es mover
                    return
                self.guardar_paso()
                a["cambiado"] = True
            e = self.elementos[a["id"]]
            self.move(f"el{a['id']}", dx, dy)
            self.move("sel", dx, dy)
            e["x"] += dx / self.zoom
            e["y"] += dy / self.zoom
            a["x"], a["y"] = ev.x, ev.y
            self._redibujar_conexiones_de(a["id"])
        elif modo == "tamaño":
            if not a["cambiado"]:
                self.guardar_paso()
                a["cambiado"] = True
            e = self.elementos[a["id"]]
            ancho = max(TAM_MINIMO, a["ancho"] + (ev.x - a["x"]) / self.zoom)
            alto = max(TAM_MINIMO, a["alto"] + (ev.y - a["y"]) / self.zoom)
            if e["tipo"] == "imagen":  # las fotos no se deforman; la info se recoloca debajo
                alto = self._alto_imagen(e, ancho)
            e["ancho"], e["alto"] = ancho, alto
            self.redibujar(calidad=False)
        elif modo == "trazo":
            ultimo_x, ultimo_y = a["pantalla"][-2:]
            if abs(ev.x - ultimo_x) + abs(ev.y - ultimo_y) >= 2:
                a["pantalla"] += [ev.x, ev.y]
                a["puntos"] += self.a_mundo(ev.x, ev.y)
                self.coords(a["linea"], *a["pantalla"])
        elif modo == "goma":
            self._borrar_con_goma(ev)

    def _soltar_boton(self, ev):
        a, self.arrastre = self.arrastre, None
        if not a:
            return
        modo = a["modo"]
        if modo == "desplazar":
            self.guardar_vista()
        elif modo == "mover" and a["cambiado"]:
            e = self.elementos[a["id"]]
            self.bd.actualizar("elementos", a["id"], x=e["x"], y=e["y"])
            self.avisar()
        elif modo == "tamaño" and a["cambiado"]:
            e = self.elementos[a["id"]]
            self.bd.actualizar("elementos", a["id"], ancho=e["ancho"], alto=e["alto"])
            self.redibujar()
            self.avisar()
        elif modo == "trazo":
            puntos = a["puntos"]
            if len(puntos) == 2:  # un clic sin mover: un punto
                puntos += [puntos[0] + 0.5 / self.zoom, puntos[1]]
            self.guardar_paso()
            trazo_id = self.bd.crear_trazo(self.tablon_id, puntos, self.color, GROSOR_TRAZO)
            self.trazos[trazo_id] = {"id": trazo_id, "puntos": puntos, "color": self.color,
                                     "grosor": GROSOR_TRAZO}
            self.delete(a["linea"])
            self._dibujar_trazo(self.trazos[trazo_id])
            self.delete("pista")
            self.avisar()
        elif modo == "goma" and a["borrado"]:
            self._recargar()

    def _borrar_con_goma(self, ev):
        """Borra los dibujos que toca la goma."""
        r = 8
        for item in self.find_overlapping(ev.x - r, ev.y - r, ev.x + r, ev.y + r):
            for etiqueta in self.gettags(item):
                numero = etiqueta[2:]
                if etiqueta.startswith("tr") and numero.isdigit() and int(numero) in self.trazos:
                    if not self.arrastre["borrado"]:
                        self.guardar_paso()
                        self.arrastre["borrado"] = True
                    self.bd.borrar_trazo(int(numero))
                    del self.trazos[int(numero)]
                    self.delete(etiqueta)

    def _doble_clic(self, ev):
        if self.herramienta != "mover" or self.tablon_id is None:
            return
        cosa = self._que_hay(ev.x, ev.y)
        if cosa is None:
            self.nueva_nota(*self.a_mundo(ev.x, ev.y))
        elif cosa[0] == "el":
            e = self.elementos[cosa[1]]
            arriba = self._caja(e)[1]
            if e["tipo"] in CON_TEXTO or (e["tipo"] == "base" and e["texto"] and
                                          ev.y > arriba + NOTA_BASE * self.zoom) or (
                    e["tipo"] == "imagen" and e["texto"] and
                    ev.y > arriba + self._alto_foto(e) * self.zoom):
                self.editar_nota(cosa[1])
            else:
                self.abrir(cosa[1])
        elif cosa[0] == "con":
            self.editar_etiqueta(cosa[1])

    def _mover_raton(self, ev):
        """Cambia el cursor según lo que hay debajo y dibuja la goma elástica al conectar."""
        if self.herramienta == "conectar" and self.origen in self.elementos:
            self.delete("elastica")
            x1, y1, x2, y2 = self._caja(self.elementos[self.origen])
            inicio = _borde((x1, y1, x2, y2), (ev.x, ev.y))
            self.create_line(*inicio, ev.x, ev.y, fill=self.color, width=2, dash=(6, 4),
                             arrow="last" if self.estilo == "flecha" else "none", tags="elastica")
        elif self.herramienta == "mover":
            cosa = self._que_hay(ev.x, ev.y)
            cursor = {"asa": "bottom_right_corner", "el": "fleur", "con": "hand2",
                      "tr": "hand2"}.get(cosa[0] if cosa else None, "arrow")
            if self.cget("cursor") != cursor:
                self.configure(cursor=cursor)

    def _rueda(self, ev, sentido):
        """Zoom con la rueda, hacia donde está el ratón."""
        if self.tablon_id is None:
            return
        self.terminar_edicion()
        nuevo = self.zoom * (1.15 if sentido > 0 else 1 / 1.15)
        nuevo = min(ZOOM_MAX, max(ZOOM_MIN, nuevo))
        if nuevo == self.zoom:
            return
        # El punto del tablón bajo el ratón se queda bajo el ratón
        x, y = self.a_mundo(ev.x, ev.y)
        self.zoom = nuevo
        self.ox, self.oy = x - ev.x / nuevo, y - ev.y / nuevo
        self.redibujar(calidad=False)
        self._luego("calidad", 250, lambda: (self.redibujar(), self.guardar_vista()))
        self.avisar()

    def _desplazar(self, dx, dy):
        """Mueve la vista dx, dy píxeles (todo lo del tablón se desplaza)."""
        self.move("mundo", dx, dy)
        self.ox -= dx / self.zoom
        self.oy -= dy / self.zoom
        # Al parar, rellenar los puntos de fondo que faltan por los bordes
        self._luego("rejilla", 120,
                    lambda: self.redibujar() if self.hay_recortes else self._dibujar_rejilla())

    def _escape(self):
        if self.origen is not None:
            self.origen = None
            self.delete("elastica")
            self._dibujar_origen()
        elif self.herramienta != "mover":
            self.usar("mover")
        else:
            self.seleccionar(None)
        self.avisar()

    # ---------- Acciones ----------
    def usar(self, herramienta):
        """Cambia de herramienta: mover, nota, persona, conectar, dibujar o goma."""
        self.terminar_edicion()
        self.herramienta = herramienta
        self.origen = None
        if herramienta != "mover":
            # Si no, elegir color para dibujar cambiaría el de lo seleccionado
            self.seleccion = None
            self._dibujar_seleccion()
        self.delete("elastica")
        self._dibujar_origen()
        self.configure(cursor=CURSORES[herramienta])
        self.avisar()

    def seleccionar(self, cosa):
        self.seleccion = cosa if cosa and cosa[0] != "asa" else None
        self._dibujar_seleccion()
        self.avisar()

    def borrar_seleccion(self):
        if not self.seleccion:
            return
        clase, ident = self.seleccion
        self.guardar_paso()
        if clase == "el":
            al_baul(self.bd)  # que el Baúl se lo quede antes
            self.bd.borrar_elemento(ident)
        elif clase == "con":
            self.bd.borrar_conexion(ident)
        else:
            self.bd.borrar_trazo(ident)
        self.seleccion = None
        self._recargar()

    def limpiar(self):
        """Quita todo lo del escritorio. Se puede deshacer, y el Baúl se queda con lo suyo."""
        if self.tablon_id is None:
            return
        self.al_cambiar_tablon()  # el panel de una base que ya no va a estar
        self.terminar_edicion()
        self.guardar_paso()
        al_baul(self.bd)
        self.bd.restaurar(self.tablon_id, {"elementos": [], "conexiones": [], "trazos": []})
        self.seleccion = self.origen = self.arrastre = None
        self._recargar()

    def poner_color(self, color):
        """Elige color para lo próximo y, si hay algo seleccionado, se lo cambia."""
        self.color = color
        if self.seleccion:
            clase, ident = self.seleccion
            if clase == "el" and self.elementos[ident]["tipo"] in CON_TEXTO:
                self.guardar_paso()
                self.bd.actualizar("elementos", ident, color=color)
            elif clase == "con":
                self.guardar_paso()
                self.bd.actualizar("conexiones", ident, color=color)
            elif clase == "tr":
                self.guardar_paso()
                self.bd.actualizar("trazos", ident, color=color)
            self._recargar()
        self._dibujar_origen()
        self.avisar()

    def poner_estilo(self, estilo):
        """Flecha o línea para las conexiones nuevas (y la seleccionada)."""
        self.estilo = estilo
        if self.seleccion and self.seleccion[0] == "con":
            self.guardar_paso()
            self.bd.actualizar("conexiones", self.seleccion[1], estilo=estilo)
            self._recargar()
        self.avisar()

    def nueva_nota(self, x, y, texto="", editar=True, tipo="nota"):
        """Crea una nota (o persona) centrada en (x, y) y, si editar, se pone a escribir."""
        self.guardar_paso()
        ancho, alto = TAM_PERSONA if tipo == "persona" else TAM_NOTA
        color = ""  # morado, como las identidades
        nota_id = self.bd.crear_elemento(self.tablon_id, tipo, x - ancho / 2, y - alto / 2,
                                         ancho, alto, texto=texto, color=color)
        self._recargar()
        self.seleccionar(("el", nota_id))
        if editar:
            self.editar_nota(nota_id, nueva=True)
        return nota_id

    def anadir_archivos(self, rutas, x=None, y=None):
        """Pone archivos en el tablón, empezando en el punto (x, y) de la pantalla.

        Las URLs (http...) se convierten en notas. Se puede poner el mismo archivo las
        veces que quieras: si ya está guardado, se usa esa copia (no se guarda otra).
        Devuelve los ids creados.
        """
        if self.tablon_id is None:
            return []
        bases = []
        if x is None:
            x, y = self._centro_pantalla()
        else:  # soltada encima de una persona, una imagen es su foto; y una base, suya
            cosa = self._que_hay(x, y)
            if Image is not None and cosa and cosa[0] == "el" and (
                    self.elementos[cosa[1]]["tipo"] == "persona"):
                rutas = self._poner_foto(cosa[1], list(rutas))
                bases, rutas = self._pasar_bases(cosa[1], rutas)
                if not rutas:
                    return bases
        mx, my = self.a_mundo(x, y)
        self.guardar_paso()
        creados = []
        for ruta in rutas:
            ruta = str(ruta)
            # Si hay varios, se colocan un poco desplazados, en cascada
            px, py = mx + len(creados) * 30, my + len(creados) * 30
            if ruta.startswith(("http://", "https://")):
                ancho, alto = TAM_NOTA
                creados.append(self.bd.crear_elemento(
                    self.tablon_id, "nota", px - ancho / 2, py - alto / 2, ancho, alto,
                    texto=ruta, color=COLOR_NOTA))
                continue
            ruta = Path(ruta)
            if not ruta.is_file():
                continue
            nota = archivos.nota_del_baul(ruta)
            if nota is not None:  # una nota arrastrada desde el Baúl: vuelve a ser nota
                ancho, alto = TAM_NOTA
                creados.append(self.bd.crear_elemento(
                    self.tablon_id, "nota", px - ancho / 2, py - alto / 2, ancho, alto,
                    texto=nota["texto"], color=nota.get("color") or COLOR_NOTA))
                continue
            # Uno que ya está guardado (arrastrado desde el Baúl, o soltado otra vez) no se
            # copia de nuevo: todos los que lo usan comparten la misma copia
            guardado = archivos.ya_guardado(ruta) or archivos.copiar(ruta)
            creados.append(self._crear_desde_archivo(guardado, ruta.name, px, py))
        if not creados:
            self.pasos_atras.pop()  # no ha cambiado nada: no hay nada que deshacer
            return bases
        self._recargar()
        self.seleccionar(("el", creados[-1]))
        return bases + creados

    def _pasar_bases(self, persona_id, rutas):
        """Las bases de datos de rutas se ponen a la derecha de esa persona, una debajo de otra,
        unidas a ella con una flecha. Devuelve (los ids creados, las rutas que no eran bases)."""
        suyas = [Path(str(r)) for r in rutas if Path(str(r)).suffix.lower() in bases_de_datos.EXTENSIONES
                 and Path(str(r)).is_file()]
        if not suyas:
            return [], list(rutas)
        self.guardar_paso()
        e, (ancho, alto) = self.elementos[persona_id], TAM_BASE
        x, y = e["x"] + e["ancho"] + 120, e["y"]
        ocupado = [o["y"] + o["alto"] for o in self.elementos.values()
                   if o["x"] < x + ancho and o["x"] + o["ancho"] > x and o["y"] + o["alto"] > y]
        if ocupado:  # debajo de lo que ya haya ahí (las de la vez anterior, por ejemplo)
            y = max(ocupado) + 30
        creadas = []
        for ruta in suyas:
            guardado = archivos.ya_guardado(ruta) or archivos.copiar(ruta)
            base = self._crear_desde_archivo(guardado, ruta.name, x + ancho / 2, y + alto / 2)
            self.bd.crear_conexion(self.tablon_id, base, persona_id, "flecha", self.color)
            creadas.append(base)
            y += alto + 30
        self._recargar()
        self.seleccionar(("el", persona_id))
        return creadas, [r for r in rutas if Path(str(r)) not in suyas]

    def _crear_desde_archivo(self, guardado, nombre, x, y):
        """Crea el elemento de un archivo ya guardado, centrado en (x, y) del tablón."""
        if Path(nombre).suffix.lower() in bases_de_datos.EXTENSIONES:
            ancho, alto = TAM_BASE  # se importa sola al dibujarla (ver _info_base)
            return self.bd.crear_elemento(self.tablon_id, "base", x - ancho / 2, y - alto / 2,
                                          ancho, alto, archivo=guardado, nombre=nombre)
        tipo = archivos.tipo_de(archivos.ruta(guardado))
        if tipo == "imagen":
            imagen = self._imagen(guardado)
            if imagen is None:
                tipo = "archivo"  # no se puede abrir: se enseña como archivo
            else:
                escala = LADO_IMAGEN / max(imagen.size)
                ancho, alto = imagen.width * escala, imagen.height * escala
        if tipo == "texto":
            ancho, alto = TAM_TEXTO
        elif tipo == "archivo":
            ancho, alto = TAM_ARCHIVO
        return self.bd.crear_elemento(self.tablon_id, tipo, x - ancho / 2, y - alto / 2,
                                      ancho, alto, archivo=guardado, nombre=nombre)

    def _imagen_copiada(self):
        """La imagen que haya copiada, con Qt (ver portapapeles.py). None si es otra cosa."""
        try:
            self.clipboard_get()
            return None  # es texto
        except tk.TclError:
            pass
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "pegada.png"
            if not portapapeles.leer_imagen(ruta):
                return None
            with Image.open(ruta) as imagen:
                return imagen.copy()

    def pegar(self):
        """Ctrl+V: pega una imagen (captura de pantalla), archivos o texto como nota."""
        if self.tablon_id is None:
            return
        x, y = self._raton()
        contenido = None
        if ImageGrab is not None:
            try:
                contenido = ImageGrab.grabclipboard()
            except Exception:  # sin wl-paste/xclip instalado, Pillow no puede leerlo
                contenido = self._imagen_copiada()
        if Image is not None and isinstance(contenido, Image.Image):
            self.guardar_paso()
            guardado = archivos.guardar_imagen(contenido)
            elemento = self._crear_desde_archivo(guardado, "pegada.png", *self.a_mundo(x, y))
            self._recargar()
            self.seleccionar(("el", elemento))
            return
        if isinstance(contenido, list) and contenido:
            self.anadir_archivos(contenido, x, y)
            return
        try:
            texto = self.clipboard_get().strip()
        except tk.TclError:
            return
        if not texto:
            return
        if "\n" not in texto and Path(texto).is_file():
            self.anadir_archivos([texto], x, y)
        else:
            self.nueva_nota(*self.a_mundo(x, y), texto=texto, editar=False)

    def conectar(self, origen, destino):
        self.guardar_paso()
        conexion_id = self.bd.crear_conexion(self.tablon_id, origen, destino, self.estilo, self.color)
        self._recargar()
        return conexion_id

    def editar_etiqueta(self, conexion_id):
        """Texto en medio de una conexión (por ejemplo: "usa el email")."""
        texto = pedir_texto(self.winfo_toplevel(), "Texto de la conexión",
                            self.conexiones[conexion_id]["texto"])
        if texto is None:
            return
        self.guardar_paso()
        self.bd.actualizar("conexiones", conexion_id, texto=texto)
        self._recargar()

    def traer_al_frente(self, elemento_id):
        self.guardar_paso()
        self.bd.traer_al_frente(elemento_id)
        self._recargar()

    def abrir(self, elemento_id):
        """Abre el archivo de un elemento con el programa del sistema."""
        e = self.elementos[elemento_id]
        if not archivos.ruta(e["archivo"]).is_file():
            messagebox.showerror("No encuentro el archivo",
                                 f"Falta la copia guardada de {e['nombre']}.")
            return
        if e["tipo"] == "base":
            self.abrir_base(elemento_id)
        else:
            archivos.abrir(e["archivo"])

    # ---------- Bases de datos ----------
    def _base_lista(self, elemento_id):
        """La base de un elemento, si ya está importada. Si no, avisa y da None."""
        e = self.elementos[elemento_id]
        if e["archivo"] in self.fallos_base:
            messagebox.showerror("No se pudo leer la base de datos", self.fallos_base[e["archivo"]])
            return None
        base = self._info_base(e["archivo"], e["nombre"])
        if base is None:
            messagebox.showinfo("Todavía se está leyendo",
                                "Espera a que termine de leer la base de datos.")
        return base

    def abrir_base(self, elemento_id):
        """Abre la ventana para ver y buscar en la base de datos."""
        base = self._base_lista(elemento_id)
        if base:
            return Visor(self.winfo_toplevel(), self.bases, base["id"],
                         al_tablon=lambda c, f: self.filas_al_tablon(elemento_id, c, f))

    def abrir_en_panel(self, elemento_id):
        """La abre en la columna de la derecha del tablón (la pone la ventana)."""
        base = self._base_lista(elemento_id)
        if base and self.abrir_panel:
            return self.abrir_panel(base["id"],
                                    lambda c, f: self.filas_al_tablon(elemento_id, c, f))

    # Lo que ocupa a la izquierda la silueta de una persona y los márgenes del texto
    # (a zoom 1, como en _dibujar_persona)
    HUECO_SILUETA = 14 + LADO_SILUETA + 4 + 12

    def _ancho_persona(self, texto, maximo=560):
        """Ancho para que cada dato de la persona quepa en una sola línea (sin pasar de maximo)."""
        nombre, _, datos = texto.partition("\n")
        largo = max([self._fuente(LETRA_NOMBRE, True).measure(nombre)] +
                    [self._fuente(LETRA_NOTA).measure(linea) for linea in datos.splitlines()])
        # +16 de margen: al alejar el zoom la letra se redondea y ocupa algo más
        return min(max(TAM_PERSONA[0], largo + self.HUECO_SILUETA + 16), maximo)

    def _alto_persona(self, texto, ancho=TAM_PERSONA[0]):
        """Alto que necesita una persona para que se lean todos sus datos (a zoom 1)."""
        datos = texto.partition("\n")[2]
        fuente = self._fuente(LETRA_NOTA)
        # Mismo hueco que en _dibujar_persona: lo que queda a la derecha de la silueta
        lineas = len(envolver(datos, fuente, ancho - self.HUECO_SILUETA, 999)) if datos else 0
        # +1 línea de margen: al alejar el zoom la letra se redondea y puede partir distinto
        alto = 54 + 12 + (lineas + 1) * fuente.metrics("linespace") + 10
        return min(max(TAM_PERSONA[1], alto), 600)

    def _alto_base(self, nota, ancho):
        """Alto de una base para que su nota se lea entera (a zoom 1)."""
        if not nota:
            return TAM_BASE[1]
        fuente = self._fuente(LETRA_DATOS)
        lineas = len(envolver(nota, fuente, ancho - 4 - 20, 999)) + 1  # +1 de margen por el zoom
        return NOTA_BASE + 20 + lineas * fuente.metrics("linespace")

    def _proporcion(self, e):
        """Alto / ancho de la foto de un elemento (la de verdad, aunque tenga info debajo)."""
        imagen = self._imagen(e["archivo"]) if e["tipo"] == "imagen" else None
        if imagen is None:
            return e["alto"] / e["ancho"]
        return imagen.height / imagen.width

    def _alto_foto(self, e):
        """Alto de la foto de una imagen (a zoom 1). Lo que sobra por debajo es su info."""
        if not e["texto"] or self._imagen(e["archivo"]) is None:
            return e["alto"]
        return min(e["alto"], e["ancho"] * self._proporcion(e))

    def _alto_pie(self, texto, ancho):
        """Alto de la franja de info de una foto para que se lea entera (a zoom 1)."""
        if not texto:
            return 0
        fuente = self._fuente(12)
        lineas = len(envolver(texto, fuente, ancho - 2 * RELLENO_PIE, 999)) + 1  # +1 por el zoom
        return 2 * RELLENO_PIE + lineas * fuente.metrics("linespace")

    def _alto_imagen(self, e, ancho, texto=None):
        """Alto de una imagen de ese ancho: la foto sin deformar más su info."""
        texto = e["texto"] if texto is None else texto
        return ancho * self._proporcion(e) + self._alto_pie(texto, ancho)

    def filas_al_tablon(self, base_elemento_id, columnas, filas):
        """Cada fila elegida en el visor pasa a ser una persona, unida a su base con
        una flecha. Devuelve cuántas se han creado (0 si su escritorio ya no está abierto)."""
        e = self.elementos.get(base_elemento_id)
        if e is None or not filas:
            return 0
        self.terminar_edicion()
        self.guardar_paso()
        textos = [texto_persona(columnas, valores) for valores in filas]
        # Todas igual de anchas: lo justo para que el dato más largo quepa en una línea
        ancho = max(self._ancho_persona(texto) for texto in textos)
        x = e["x"] + e["ancho"] + 120
        # Debajo de lo que ya haya en esa columna (por ejemplo, las de la vez anterior)
        ocupado = [o["y"] + o["alto"] for o in self.elementos.values()
                   if o["x"] < x + ancho and o["x"] + o["ancho"] > x and o["y"] + o["alto"] > e["y"]]
        y = max(ocupado) + 30 if ocupado else e["y"]
        creadas = []
        for texto in textos:
            alto = self._alto_persona(texto, ancho)
            if creadas and y + alto > e["y"] + 1400:  # columna llena: se empieza otra al lado
                x += ancho + 40
                y = e["y"]
            persona = self.bd.crear_elemento(self.tablon_id, "persona", x, y, ancho, alto,
                                             texto=texto)
            self.bd.crear_conexion(self.tablon_id, base_elemento_id, persona, "flecha", self.color)
            creadas.append(persona)
            y += alto + 30
        self._recargar()
        self.seleccionar(("el", creadas[-1]))
        return len(creadas)

    def ajustar_vista(self):
        """Encuadra todo lo que hay en el tablón (Ctrl+0)."""
        if self.tablon_id is None:
            return
        xs, ys = [], []
        for e in self.elementos.values():
            xs += [e["x"], e["x"] + e["ancho"]]
            ys += [e["y"], e["y"] + e["alto"]]
        for t in self.trazos.values():
            xs += t["puntos"][0::2]
            ys += t["puntos"][1::2]
        ancho, alto = max(self.winfo_width(), 1), max(self.winfo_height(), 1)
        if not xs:
            self.zoom, self.ox, self.oy = 1.0, -ancho / 2, -alto / 2
        else:
            margen = 60
            ancho_mundo = max(max(xs) - min(xs), 1)
            alto_mundo = max(max(ys) - min(ys), 1)
            self.zoom = min(1.5, (ancho - 2 * margen) / ancho_mundo, (alto - 2 * margen) / alto_mundo)
            self.zoom = min(ZOOM_MAX, max(ZOOM_MIN, self.zoom))
            cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
            self.ox, self.oy = cx - ancho / 2 / self.zoom, cy - alto / 2 / self.zoom
        self.redibujar()
        self.guardar_vista()
        self.avisar()

    # ---------- Escribir en notas ----------
    def _caja_editor(self, e):
        """Dónde va el cuadro de texto al escribir en un elemento (en la pantalla)."""
        x1, y1, x2, y2 = self._caja(e)
        if e["tipo"] == "base":  # la nota va debajo de la cabecera de la base
            y1 += NOTA_BASE * self.zoom
            y2 = max(y2, y1 + 100 * self.zoom)
        elif e["tipo"] == "imagen":  # la info, justo debajo de la foto
            y1 += self._alto_foto(e) * self.zoom
            y2 = max(y2, y1 + 90 * self.zoom)
        return x1, y1, x2, y2

    def editar_nota(self, nota_id, nueva=False):
        """Pone un cuadro de texto encima de la nota (o debajo de la foto) para escribir."""
        self.terminar_edicion()
        e = self.elementos[nota_id]
        x1, y1, x2, y2 = self._caja_editor(e)
        if e["tipo"] in ("base", "imagen"):
            fondo, letra = SUPERFICIE2, TEXTO
        elif e["tipo"] == "persona":
            fondo, letra = SUPERFICIE, TEXTO
        else:  # la nota, como una identidad
            fondo, letra = SUPERFICIE, TEXTO
        caja = tk.Text(self, bg=fondo, fg=letra, insertbackground=letra,
                       relief="flat", wrap="word", undo=True, highlightthickness=2,
                       highlightcolor=ACENTO, highlightbackground=ACENTO,
                       font=self._fuente(max(9, round((LETRA_NOTA if e["tipo"] in CON_TEXTO else 12) * self.zoom))),
                       padx=round(8 * self.zoom), pady=round(8 * self.zoom))
        caja.insert("1.0", e["texto"])
        ventana = self.create_window(x1, y1, window=caja, anchor="nw", width=max(80, x2 - x1),
                                     height=max(50, y2 - y1), tags=("mundo",))
        # original: el texto al empezar (para saber al final si ha cambiado algo);
        # paso: si ya se ha apuntado para deshacer (ver _guardar_lo_escrito)
        self.editor = {"id": nota_id, "caja": caja, "ventana": ventana, "nueva": nueva,
                       "original": e["texto"], "paso": nueva}
        terminar = lambda _e: (self.terminar_edicion(), "break")[1]
        caja.bind("<Escape>", terminar)
        caja.bind("<Control-Return>", terminar)
        caja.bind("<FocusOut>", lambda _e: self.after_idle(self._al_perder_teclado))
        caja.focus_set()
        caja.mark_set("insert", "end")

    def _a_la_nota(self, ev):
        """Una tecla que llega al tablón con una nota abierta es para la nota (el teclado
        a veces llega al tablón antes que a ella): se escribe allí y se le pasa el teclado.
        Devuelve "break" (no es un atajo) o None si no hay nota abierta."""
        if not self.editor:
            return None
        caja = self.editor["caja"]
        caja.focus_force()
        if ev.state & 0x4:  # con Ctrl: deshacer, pegar... los de la propia nota
            evento = {"z": "<<Undo>>", "Z": "<<Redo>>", "y": "<<Redo>>", "v": "<<Paste>>"}
            if ev.keysym in evento:
                caja.event_generate(evento[ev.keysym])
        elif ev.keysym == "BackSpace":
            caja.delete("insert-1c")
        elif ev.keysym == "Delete":
            caja.delete("insert")
        elif ev.keysym in ("Return", "KP_Enter"):
            caja.insert("insert", "\n")
        elif ev.char and ev.char.isprintable():
            caja.insert("insert", ev.char)
        caja.see("insert")
        return "break"

    def _al_perder_teclado(self):
        """El cuadro de la nota ha perdido el teclado.

        Si se ha ido a otra cosa de esta ventana (el tablón, la lista de escritorios...),
        se acaba de escribir. Si se ha ido fuera (a otra herramienta de la suite, a otro
        programa, o un momento a la suite al recuperar el teclado), la nota sigue abierta
        para seguir escribiendo al volver; pero lo escrito se guarda ya, por si se cierra
        todo de golpe.
        """
        ed = self.editor
        if not ed:
            return
        seleccion = getattr(self._root(), "seleccion", None)
        if seleccion is not None and seleccion.campo is ed["caja"]:
            return  # se ha abierto su menú de Pegar: vuelve enseguida
        try:
            ahora = self.focus_get()
        except KeyError:  # el teclado está en algo que tkinter no conoce (un menú)
            ahora = self
        if ahora is not None and ahora is not ed["caja"]:
            self.terminar_edicion()
        else:
            self._guardar_lo_escrito()

    def _guardar_lo_escrito(self):
        """Guarda el texto de la nota que se está escribiendo, sin cerrarla."""
        ed = self.editor
        e = self.elementos.get(ed["id"])
        texto = ed["caja"].get("1.0", "end-1c").rstrip()
        if e is None or not texto.strip() or texto == e["texto"]:
            return
        if not ed["paso"]:  # una sola vez, para que deshacer vuelva a como estaba antes
            self.guardar_paso()
            ed["paso"] = True
        self.bd.actualizar("elementos", ed["id"], texto=texto)
        e["texto"] = texto

    def terminar_edicion(self):
        """Guarda lo escrito en la nota y quita el cuadro de texto."""
        ed, self.editor = self.editor, None
        if not ed:
            return
        texto = ed["caja"].get("1.0", "end-1c").rstrip()
        self.delete(ed["ventana"])
        ed["caja"].destroy()
        e = self.elementos.get(ed["id"])
        if e is None:
            return
        if ed["nueva"] and not texto.strip():
            # Nota nueva que se deja vacía: se quita, como si no se hubiera creado
            self.bd.borrar_elemento(ed["id"])
            if self.pasos_atras:
                self.pasos_atras.pop()
            self.seleccion = None
            self._recargar()
        elif texto != ed["original"]:
            if not ed["paso"]:  # en las nuevas ya se guardó el paso al crearlas
                self.guardar_paso()
            self.bd.actualizar("elementos", ed["id"], texto=texto)
            if e["tipo"] == "base":  # que la tarjeta crezca hasta que se lea la nota entera
                alto = self._alto_base(texto, e["ancho"])
                if alto > e["alto"]:
                    self.bd.actualizar("elementos", ed["id"], alto=alto)
            elif e["tipo"] == "imagen":  # la franja de la info, justa para que se lea entera
                alto = self._alto_imagen(e, e["ancho"], texto)
                self.bd.actualizar("elementos", ed["id"], alto=alto)
            self._recargar()
        if self.winfo_exists():
            self.focus_set()

    # ---------- Menú del clic derecho ----------
    def _nombres_en(self, e, x, y):
        """Los usuarios y correos que se pueden copiar de un elemento: el que se ha pulsado o, si no
        es ninguno, todos si son pocos."""
        import seleccion
        todos, cx, cy = seleccion.nombres(e["texto"] or ""), self.canvasx(x), self.canvasy(y)
        for item in reversed(self.find_overlapping(cx, cy, cx, cy)):
            if self.type(item) == "text":
                texto = str(self.tk.call(self._w, "itemcget", item, "-text"))
                pulsado = seleccion.nombres(texto, self.index(item, f"@{round(cx)},{round(cy)}"))
                if len(pulsado) == 1 and pulsado[0] in todos:  # si no está, es que lo ha partido el ancho
                    return pulsado
                break
        return todos if len(todos) <= seleccion.MAXIMO else []

    def _menu_contextual(self, ev):
        self.terminar_edicion()
        if self.tablon_id is None:
            return
        cosa = self._que_hay(ev.x, ev.y)
        m = menu(self)
        if cosa and cosa[0] == "asa":
            cosa = ("el", cosa[1])
        if cosa:
            self.seleccionar(cosa)
        clase, ident = cosa if cosa else (None, None)
        if clase == "el":
            e = self.elementos[ident]
            seleccion = getattr(self._root(), "seleccion", None)  # solo dentro de la suite
            if seleccion is not None:
                seleccion.opciones(m, self._nombres_en(e, ev.x, ev.y))
            if e["tipo"] in CON_TEXTO:
                m.add_command(label="Editar texto", command=lambda: self.editar_nota(ident))
                if e["tipo"] == "persona" and e["archivo"]:
                    m.add_command(label="Quitar la imagen", command=lambda: self._cambiar_foto(ident))
            else:
                m.add_command(label="Abrir", command=lambda: self.abrir(ident))
            if e["tipo"] == "base" and self.abrir_panel:
                m.add_command(label="Abrir en el panel lateral",
                              command=lambda: self.abrir_en_panel(ident))
            if e["tipo"] == "base":
                m.add_command(label="Editar nota" if e["texto"] else "Escribir nota",
                              command=lambda: self.editar_nota(ident))
            if e["tipo"] == "imagen" and self._imagen(e["archivo"]) is not None:
                m.add_command(label="Editar info" if e["texto"] else "Añadir info debajo",
                              command=lambda: self.editar_nota(ident))
            m.add_command(label="Traer al frente", command=lambda: self.traer_al_frente(ident))
        elif clase == "con":
            c = self.conexiones[ident]
            m.add_command(label="Escribir texto", command=lambda: self.editar_etiqueta(ident))
            otro = "linea" if c["estilo"] == "flecha" else "flecha"
            m.add_command(label="Cambiar a línea" if otro == "linea" else "Cambiar a flecha",
                          command=lambda: self.poner_estilo(otro))
        if clase:
            m.add_separator()
            m.add_command(label="Borrar", accelerator="Supr", command=self.borrar_seleccion)
        else:
            x, y = self.a_mundo(ev.x, ev.y)
            m.add_command(label="Nueva nota aquí", command=lambda: self.nueva_nota(x, y))
            m.add_command(label="Pegar", accelerator="Ctrl+V", command=self.pegar)
            m.add_separator()
            m.add_command(label="Encuadrar todo", accelerator="Ctrl+0", command=self.ajustar_vista)
        mostrar_menu(m, ev.x_root, ev.y_root)
