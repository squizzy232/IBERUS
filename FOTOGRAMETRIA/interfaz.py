"""FOTOGRAMETRÍA: medir en una foto a partir de algo de medida conocida (fotogrametría de una foto).

A la izquierda, las herramientas. Primero, una referencia:
- Escala: una línea sobre algo de medida conocida. Con ella, Distancia mide lo que está
  en el mismo plano y a la misma distancia (una regla de tres).
- Perspectiva: las 4 esquinas de algo rectangular del suelo, y lo que mide. Con ella se
  puede ver el suelo desde arriba (VER: Desde arriba) y medir ahí cualquier cosa del suelo.
- Horizonte: si no hay nada rectangular en el suelo pero se ve el horizonte.
Luego, lo que se quiera medir: Distancia, Altura (de algo que está de pie en el suelo,
comparándolo con otra cosa vertical conocida) o Ángulo.

Cada medida lleva su margen (±): lo que puede variar por no marcar los puntos exactos.
Las cuentas, en geometria.py.

Rueda: zoom. Arrastrar con el botón derecho o el del medio (o con el izquierdo, sin
herramienta): moverse. Los puntos se pueden mover después; mientras, sale una lupa.
Clic derecho en una medida: cambiarla o borrarla. Supr: borrar la elegida. Ctrl+Z:
deshacer.

Uso: python interfaz.py [foto]
"""
import json
import math
import os
import subprocess
import sys
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageTk, UnidentifiedImageError

import idioma  # antes de crear ninguna ventana: así todo sale traducido
import al_tablon
import geometria as geo
import unidades
from estilo import (ACENTO, COLORES, COLUMNA, FONDO, FUENTE, FUENTE_TITULO, GRIS, SUPERFICIE,
                    TEXTO, Boton, _en_pantalla, campo, menu, mostrar_menu, pedir_texto)
from idioma import t

# Arrastrar archivos desde fuera: si no está tkinterdnd2, todo lo demás funciona
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    VentanaBase = TkinterDnD.Tk
except ImportError:
    DND_FILES, VentanaBase = None, tk.Tk

TIPOS = [("Imágenes", "*.jpg *.jpeg *.png *.tif *.tiff *.webp *.bmp *.gif"), ("Todos", "*")]
LADO_MAXIMO = 12000    # una foto más grande se reduce a esto (por la memoria)
NIVEL_MINIMO = 1024    # las copias pequeñas para dibujar deprisa bajan hasta aquí

ROJO, AMARILLO, VERDE, AZUL, LILA, BLANCO = COLORES  # los del tablón
COLOR = {"escala": AMARILLO, "distancia": LILA, "angulo": AZUL, "plano": VERDE,
         "horizonte": BLANCO, "altura": ROJO}
SOMBRA = "#07050c"     # el borde oscuro de las líneas, para que se vean en cualquier foto
AVISO = "#ffb454"

# (clave, texto) de cada herramienta, por grupos; y cuántos puntos se marcan con cada una
GRUPOS = (("REFERENCIA", (("escala", "Escala"), ("plano", "Perspectiva"),
                          ("horizonte", "Horizonte"))),
          ("MEDIR", (("distancia", "Distancia"), ("altura", "Altura"), ("angulo", "Ángulo"))))
PUNTOS = {"escala": 2, "distancia": 2, "angulo": 3, "plano": 4, "horizonte": 2, "altura": 2}
SOLO_EN_LA_FOTO = {"escala", "plano", "horizonte", "altura"}  # no desde arriba
UNA_SOLA = {"escala", "plano", "horizonte"}

AGARRE = 9             # a cuántos píxeles de pantalla se coge un punto
CERCA = 6              # y una línea
ARRASTRE = 4           # lo que hay que mover el ratón para que cuente como arrastrar
ZOOM_PASO = 1.25
ZOOM_MAXIMO = 40       # píxeles de pantalla por píxel de la foto
LUPA = 150             # lado de la lupa, en píxeles de pantalla
FALLO = 1.0            # lo que se puede fallar al marcar un punto, en píxeles de pantalla
VACIO = COLUMNA        # lo que queda fuera de la foto en el suelo visto desde arriba


# ---------- La ventanita de las medidas ----------
def pedir_medidas(padre, titulo, campos, unidad="m", opcional=None, nota=None):
    """Ventanita para escribir medidas. campos: [(etiqueta, metros o None), ...]; opcional:
    si se da, los campos se pueden dejar vacíos (ese texto sale debajo); nota: un texto
    debajo del título. Devuelve ([metros o None, ...], unidad) o None si se cancela."""
    ventana = tk.Toplevel(padre)
    ventana.withdraw()  # escondida hasta saber dónde va: si no, el escritorio la pone a su aire
    ventana.title(titulo)
    ventana.configure(bg=FONDO)
    ventana.resizable(False, False)
    ventana.transient(padre.winfo_toplevel())
    caja = tk.Frame(ventana, bg=FONDO, padx=22, pady=18)
    caja.pack()
    tk.Label(caja, text=titulo, bg=FONDO, fg=TEXTO, font=(FUENTE, 12, "bold")).pack(
        anchor="w", pady=(0, 4 if nota else 10))
    if nota:
        tk.Label(caja, text=nota, bg=FONDO, fg=GRIS, font=(FUENTE, 9), justify="left",
                 wraplength=330).pack(anchor="w", pady=(0, 10))
    entradas = []
    for etiqueta, metros in campos:
        if etiqueta:
            tk.Label(caja, text=etiqueta, bg=FONDO, fg=GRIS, font=(FUENTE, 8, "bold")).pack(anchor="w")
        valor = tk.StringVar(value=unidades.en_unidad(metros, unidad) if metros else "")
        entrada = campo(caja, valor, width=26)
        entrada.pack(fill="x", ipady=5, pady=(2, 10))
        entradas.append((valor, entrada))
    # La unidad: una marcada
    fila = tk.Frame(caja, bg=FONDO)
    fila.pack(fill="x")
    elegida, botones = tk.StringVar(value=unidad), {}

    def elegir(otra):
        elegida.set(otra)
        for clave, boton in botones.items():
            boton.marcar(clave == otra)
    for clave in unidades.UNIDADES:
        botones[clave] = Boton(fila, clave, lambda c=clave: elegir(c), padx=10, pady=4)
        botones[clave].pack(side="left", padx=(0, 4))
    elegir(unidad)
    if opcional:
        tk.Label(caja, text=opcional, bg=FONDO, fg=GRIS, font=(FUENTE, 9), justify="left",
                 wraplength=330).pack(anchor="w", pady=(12, 0))
    error = tk.Label(caja, text="", bg=FONDO, fg=AVISO, font=(FUENTE, 9))
    error.pack(anchor="w", pady=(6, 0))
    resultado = []

    def aceptar(_e=None):
        valores = []
        for valor, _entrada in entradas:
            texto = valor.get().strip()
            if not texto and opcional:
                valores.append(None)
                continue
            try:
                valores.append(unidades.leer(texto) * unidades.UNIDADES[elegida.get()])
            except ValueError:
                error.configure(text="Escribe un número mayor que 0")
                return
        if opcional and None in valores and any(v is not None for v in valores):
            error.configure(text="Escribe todas las medidas, o ninguna")
            return
        resultado.append((valores, elegida.get()))
        ventana.destroy()

    abajo = tk.Frame(caja, bg=FONDO)
    abajo.pack(fill="x", pady=(10, 0))
    Boton(abajo, "Aceptar", aceptar, principal=True).pack(side="right")
    Boton(abajo, "Cancelar", ventana.destroy).pack(side="right", padx=6)
    for _valor, entrada in entradas:
        entrada.bind("<Return>", aceptar)
    ventana.bind("<Escape>", lambda _e: ventana.destroy())
    # Centrada sobre la ventana (metida en la suite, se le pregunta a X dónde está)
    ventana.update_idletasks()
    x, y = _en_pantalla(padre)
    ventana.geometry(f"+{max(0, x + (padre.winfo_width() - ventana.winfo_reqwidth()) // 2)}"
                     f"+{max(0, y + (padre.winfo_height() - ventana.winfo_reqheight()) // 3)}")
    ventana.deiconify()
    entradas[0][1].focus_set()
    entradas[0][1].select_range(0, "end")
    try:
        ventana.grab_set()  # no deja tocar la ventana de atrás mientras está abierta
    except tk.TclError:
        pass
    ventana.wait_window()
    return resultado[0] if resultado else None


# ---------- Lo que se ve en el lienzo ----------
class Vista:
    """Una imagen del lienzo (la foto, o el suelo visto desde arriba), con su zoom y por
    dónde va. Guarda también copias a la mitad, a la cuarta parte...: para dibujarla
    pequeña se usa la que va mejor, que es mucho más rápido que reducir la grande."""

    def __init__(self, imagen):
        self.niveles = [imagen]
        while max(self.niveles[-1].size) > NIVEL_MINIMO * 2:
            self.niveles.append(self.niveles[-1].reduce(2))
        self.escala = None         # píxeles de pantalla por píxel de la imagen (None: sin colocar)
        self.origen = (0.0, 0.0)   # el punto de la imagen en la esquina de arriba a la izquierda
        self.encuadrada = True     # encuadrada: si el lienzo cambia de tamaño, se vuelve a encuadrar
        self.lienzo = None         # el tamaño del lienzo con el que se encuadró
        self.zona = None           # lo que se encuadra la primera vez (None: toda)

    @property
    def imagen(self):
        return self.niveles[0]

    def encuadrar(self, ancho, alto, zona=None):
        """Que se vea entera; o, si se da, esa zona (x1, y1, x2, y2) de la imagen."""
        x1, y1, x2, y2 = zona or (0, 0, *self.imagen.size)
        self.escala = min(ancho / (x2 - x1), alto / (y2 - y1)) * 0.96
        self.origen = ((x1 + x2) / 2 - ancho / 2 / self.escala, (y1 + y2) / 2 - alto / 2 / self.escala)
        self.encuadrada, self.lienzo, self.zona = True, (ancho, alto), zona

    def a_pantalla(self, p):
        return ((p[0] - self.origen[0]) * self.escala, (p[1] - self.origen[1]) * self.escala)

    def a_imagen(self, x, y):
        return (self.origen[0] + x / self.escala, self.origen[1] + y / self.escala)

    def acercar(self, factor, x, y, ancho, alto):
        """Zoom hacia (x, y) del lienzo: ese punto de la imagen se queda bajo el ratón."""
        p = self.a_imagen(x, y)
        w, h = self.imagen.size
        self.escala = max(min(ancho / w, alto / h) * 0.5, min(ZOOM_MAXIMO, self.escala * factor))
        self.origen = (p[0] - x / self.escala, p[1] - y / self.escala)
        self.encuadrada = False

    def mover(self, origen, dx, dy, ancho, alto):
        """Desde origen, arrastrada (dx, dy) píxeles de pantalla; sin que se vaya del todo."""
        w, h = self.imagen.size
        queda = 60 / self.escala  # lo que se sigue viendo de ella, como poco
        x = min(max(origen[0] - dx / self.escala, queda - ancho / self.escala), w - queda)
        y = min(max(origen[1] - dy / self.escala, queda - alto / self.escala), h - queda)
        self.origen, self.encuadrada = (x, y), False

    def trozo(self, ancho, alto, fino):
        """(imagen, x, y): lo que se ve, ya a su tamaño en pantalla, y dónde va. None si no
        se ve nada. fino: mejor calidad (más lento: cuando el zoom se queda quieto)."""
        w, h = self.imagen.size
        x1, y1 = max(0.0, self.origen[0]), max(0.0, self.origen[1])
        x2 = min(float(w), self.origen[0] + ancho / self.escala)
        y2 = min(float(h), self.origen[1] + alto / self.escala)
        if x2 - x1 < 1e-6 or y2 - y1 < 1e-6:
            return None
        tamano = (max(1, round((x2 - x1) * self.escala)), max(1, round((y2 - y1) * self.escala)))
        nivel = 0  # la copia más pequeña que aún tiene más detalle que la pantalla
        while nivel + 1 < len(self.niveles) and self.escala * 2 ** (nivel + 1) <= 1:
            nivel += 1
        copia = self.niveles[nivel]
        fx, fy = copia.width / w, copia.height / h
        filtro = (Image.Resampling.NEAREST if self.escala >= 3 else
                  Image.Resampling.LANCZOS if fino else Image.Resampling.BILINEAR)
        imagen = copia.resize(tamano, filtro, box=(x1 * fx, y1 * fy, x2 * fx, y2 * fy))
        return imagen, (x1 - self.origen[0]) * self.escala, (y1 - self.origen[1]) * self.escala


def _tuplas(puntos):
    return [tuple(p) for p in puntos]


def _recta_en_caja(a, b, caja):
    """El trozo de la recta que pasa por a y b que cae dentro de caja (x1, y1, x2, y2), o
    None (Liang-Barsky)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    if math.hypot(dx, dy) < 1e-9:
        return None
    bajo, alto = -math.inf, math.inf
    for p, q in ((-dx, a[0] - caja[0]), (dx, caja[2] - a[0]), (-dy, a[1] - caja[1]),
                 (dy, caja[3] - a[1])):
        if abs(p) < 1e-12:
            if q < 0:
                return None
            continue
        r = q / p
        if p < 0:
            bajo = max(bajo, r)
        else:
            alto = min(alto, r)
    if bajo > alto:
        return None
    return [(a[0] + dx * bajo, a[1] + dy * bajo), (a[0] + dx * alto, a[1] + dy * alto)]


def _normal_hacia_arriba(a, b):
    """La perpendicular (de largo 1) al segmento de a a b que apunta hacia arriba (o, si es
    vertical, a la derecha): hacia ahí va el texto de la medida."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    largo = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / largo, dx / largo
    if ny > 0 or (abs(ny) < 1e-9 and nx < 0):
        nx, ny = -nx, -ny
    return nx, ny


def _focal_35mm(imagen):
    """La focal equivalente en 35 mm que guarda la foto (EXIF), o None."""
    try:
        return imagen.getexif().get_ifd(0x8769).get(0xA405)
    except (AttributeError, KeyError, ValueError, TypeError, OSError):
        return None


_RUTA_FUENTE = {}  # nombre -> archivo, para los textos de la imagen que se guarda


def _fuente(tamano):
    """Noto Sans en negrita (la de la ventana) para escribir en la imagen que se guarda; en
    árabe, DejaVu Sans, que tiene sus letras."""
    nombre = "DejaVu Sans:bold" if idioma.actual == "ar" else "Noto Sans:bold"
    if nombre not in _RUTA_FUENTE:
        try:
            ruta = subprocess.run(["fc-match", "-f", "%{file}", nombre], text=True,
                                  capture_output=True, timeout=3).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            ruta = ""
        _RUTA_FUENTE[nombre] = ruta
    try:
        return ImageFont.truetype(_RUTA_FUENTE[nombre], tamano,
                                  layout_engine=ImageFont.Layout.BASIC)  # (el árabe ya va ordenado)
    except (OSError, ValueError):
        return ImageFont.load_default(tamano)


# ---------- La ventana ----------
class App(VentanaBase):
    def __init__(self, ruta=None):
        super().__init__()
        self.title("Fotogrametría")
        self.geometry("1100x760")
        self.minsize(860, 560)
        self.configure(bg=FONDO)
        self.ruta = None            # la foto abierta
        self.foto = None            # su Vista
        self.arriba = None          # la Vista del suelo desde arriba (con perspectiva y medidas)
        self.desde_arriba = None    # sus cuentas (geometria.DesdeArriba)
        self.firma_arriba = None    # con qué perspectiva se hizo (si cambia, se rehace)
        self.en_arriba = False      # ¿se ve desde arriba?
        self.centro = None          # el de la foto: ahí se supone el centro óptico
        self.focal = None           # la de la cámara en píxeles, si la foto la trae
        self.medidas = []           # dicts: id, tipo, vista, puntos (de la foto), sigmas, valor
        self.siguiente = 1          # el id de la próxima
        self.herramienta = None
        self.creando = None         # la medida que se está marcando
        self.arrastre = None        # moviéndose (la vista o un punto)
        self.elegida = None         # el id de la medida elegida
        self.unidad = "m"           # la última que se ha escrito (y con ella, métrico o no)
        self.atras, self.adelante = [], []
        self.margenes = {}          # los márgenes ya calculados (calcularlos cuesta)
        self.escenas = {}           # lo mismo con las escenas (horizonte y verticales)
        self.foto_tk = None
        self.lupa_tk = None
        self._fino = None
        self._borrar_estado = None
        self.ordenes = {"abrir": lambda datos: self.abrir(datos["ruta"])}  # desde la suite

        self._construir_lateral()
        self._construir_derecha()
        self._teclas()
        self._botones()
        idioma.al_cambiar(self._pintar)  # los textos del lienzo no se traducen solos
        if DND_FILES:
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._soltar)
        if ruta:
            self.after(60, lambda: self.abrir(ruta))

    # ---------- Construir ----------
    def _construir_lateral(self):
        lat = tk.Frame(self, bg=COLUMNA, width=180, padx=12, pady=16)
        lat.pack(side="left", fill="y")
        lat.pack_propagate(False)  # que no cambie de ancho según lo que tenga dentro
        Boton(lat, "＋  Abrir foto", self.elegir_foto, principal=True).pack(fill="x", pady=(0, 4))
        self.botones = {}
        for titulo, herramientas in GRUPOS:
            self._titulo_grupo(lat, titulo)
            for clave, texto in herramientas:
                boton = Boton(lat, texto, lambda c=clave: self.usar(c), anchor="w")
                boton.pack(fill="x", pady=1)
                self.botones[clave] = boton
        self._titulo_grupo(lat, "VER")
        self.btn_arriba = Boton(lat, "Desde arriba", self.alternar_arriba, anchor="w")
        self.btn_arriba.pack(fill="x", pady=1)
        self.btn_guardar = Boton(lat, "Guardar imagen…", self.guardar_imagen)
        self.btn_guardar.pack(side="bottom", fill="x", pady=(6, 0))
        self.btn_tablon = Boton(lat, "Mandar al tablón", self._menu_tablon)
        self.btn_tablon.pack(side="bottom", fill="x")

    @staticmethod
    def _titulo_grupo(padre, texto):
        tk.Label(padre, text=texto, bg=COLUMNA, fg=GRIS, font=(FUENTE_TITULO, 8, "bold")).pack(
            anchor="w", pady=(16, 6))

    def _construir_derecha(self):
        raiz = tk.Frame(self, bg=FONDO, padx=22, pady=16)
        raiz.pack(side="left", fill="both", expand=True)
        arriba = tk.Frame(raiz, bg=FONDO)
        arriba.pack(fill="x")
        tk.Label(arriba, text="FOTOGRAMETRÍA", bg=FONDO, fg=TEXTO,
                 font=(FUENTE_TITULO, 24, "bold")).pack(side="left")
        self.estado = tk.Label(arriba, text="", bg=FONDO, fg=GRIS, font=(FUENTE, 10), anchor="w")
        self.estado.pack(side="left", fill="x", expand=True, padx=18)
        # A la derecha: encuadrar, zoom, deshacer y rehacer (como en el tablón)
        Boton(arriba, "Encuadrar", self.encuadrar, padx=10, pady=5).pack(side="right")
        self.lbl_zoom = tk.Label(arriba, bg=FONDO, fg=GRIS, font=(FUENTE, 9), width=6)
        self.lbl_zoom.pack(side="right", padx=6)
        self.btn_rehacer = Boton(arriba, "↷", self.rehacer, padx=10, pady=4)
        self.btn_rehacer.pack(side="right", padx=(4, 0))
        self.btn_deshacer = Boton(arriba, "↶", self.deshacer, padx=10, pady=4)
        self.btn_deshacer.pack(side="right")

        lz = self.lienzo = tk.Canvas(raiz, bg=SUPERFICIE, highlightthickness=0, bd=0,
                                     cursor="fleur", takefocus=1)
        lz.pack(fill="both", expand=True, pady=(12, 0))
        self.dibujo = lz.create_image(0, 0, anchor="nw", state="hidden")
        lz.bind("<Configure>", lambda _e: self._pintar())
        lz.bind("<ButtonPress-1>", self._pulsar)
        lz.bind("<B1-Motion>", self._arrastrar)
        lz.bind("<ButtonRelease-1>", self._soltar_boton)
        lz.bind("<Motion>", self._pasar)
        lz.bind("<Leave>", lambda _e: self.creando is None and self._quitar_lupa())
        for boton in (2, 3):  # el del medio y el derecho: moverse (y el derecho, su menú)
            lz.bind(f"<ButtonPress-{boton}>", self._pulsar_otro)
            lz.bind(f"<B{boton}-Motion>", self._arrastrar_otro)
            lz.bind(f"<ButtonRelease-{boton}>", lambda ev, b=boton: self._soltar_otro(ev, b))
        lz.bind("<Button-4>", lambda ev: self._rueda(ev, ZOOM_PASO))
        lz.bind("<Button-5>", lambda ev: self._rueda(ev, 1 / ZOOM_PASO))
        lz.bind("<MouseWheel>", lambda ev: self._rueda(ev, ZOOM_PASO if ev.delta > 0 else 1 / ZOOM_PASO))

    def _teclas(self):
        # En la ventana (no en las ventanitas de las medidas, que tienen campos de texto)
        self.bind("<Escape>", lambda _e: self._escape())
        self.bind("<Delete>", lambda _e: self.borrar(self.elegida))
        self.bind("<Control-z>", lambda _e: self.deshacer())
        self.bind("<Control-Z>", lambda _e: self.rehacer())  # Ctrl+Mayús+Z
        self.bind("<Control-y>", lambda _e: self.rehacer())
        self.bind("<Control-o>", lambda _e: self.elegir_foto())
        self.bind("<Control-s>", lambda _e: self.guardar_imagen())
        self.bind("<Control-0>", lambda _e: self.encuadrar())

    def _se_puede(self, clave):
        """¿Se puede usar ahora esa herramienta? Las alturas, con horizonte; el horizonte a
        mano, si no sale ya de la perspectiva; desde arriba, solo distancias y ángulos."""
        if self.foto is None or (self.en_arriba and clave in SOLO_EN_LA_FOTO):
            return False
        if clave == "altura":
            return self._fuente_altura() is not None
        if clave == "horizonte":
            return self._una("plano") is None
        return True

    def _botones(self):
        """Pone los botones al día: qué se puede usar ahora y qué está marcado."""
        hay = self.foto is not None
        if self.herramienta is not None and not self._se_puede(self.herramienta):
            self.herramienta = None  # (al borrar la perspectiva, por ejemplo)
            self.lienzo.configure(cursor="fleur")
        for clave, boton in self.botones.items():
            boton.habilitar(self._se_puede(clave))
            boton.marcar(clave == self.herramienta)
        self.btn_arriba.habilitar(self.arriba is not None)
        self.btn_arriba.marcar(self.en_arriba)
        self.btn_guardar.habilitar(hay)
        self.btn_tablon.habilitar(hay)
        self.btn_deshacer.habilitar(bool(self.atras))
        self.btn_rehacer.habilitar(bool(self.adelante))

    def _decir(self, texto):
        """Un mensaje arriba, que se borra solo al rato."""
        self.estado.configure(text=texto)
        if self._borrar_estado is not None:
            self.after_cancel(self._borrar_estado)
        self._borrar_estado = self.after(7000, lambda: self.estado.configure(text=""))

    # ---------- La foto ----------
    def elegir_foto(self):
        ruta = filedialog.askopenfilename(parent=self, title="Abrir foto", filetypes=TIPOS)
        if ruta:
            self.abrir(ruta)

    def _soltar(self, ev):
        rutas = self.tk.splitlist(ev.data)  # splitlist: rutas con espacios bien
        if rutas:
            self.abrir(rutas[0])
        return ev.action

    def abrir(self, ruta):
        """Abre la foto (girada como la vería un visor) y empieza de cero."""
        try:
            with Image.open(ruta) as original:
                focal_35mm = _focal_35mm(original)
                imagen = ImageOps.exif_transpose(original).convert("RGB")
        except (OSError, UnidentifiedImageError, ValueError, Image.DecompressionBombError):
            messagebox.showerror("No se pudo abrir", "No es una imagen o está dañada.", parent=self)
            return
        if max(imagen.size) > LADO_MAXIMO:
            imagen.thumbnail((LADO_MAXIMO, LADO_MAXIMO), Image.Resampling.LANCZOS)
        self.ruta = Path(ruta)
        self.foto = Vista(imagen)
        self.centro = (imagen.width / 2, imagen.height / 2)
        self.focal = geo.focal_de_exif(focal_35mm, *imagen.size)
        self.medidas, self.siguiente, self.atras, self.adelante = [], 1, [], []
        self.margenes.clear()
        self.escenas.clear()
        self.arriba = self.desde_arriba = self.firma_arriba = None
        self.en_arriba = False
        self.creando = self.arrastre = self.elegida = None
        self.herramienta = None
        self.lienzo.configure(cursor="fleur")
        self.estado.configure(text="")  # lo de la foto de antes, fuera
        self._botones()
        self._pintar()

    @property
    def vista(self):
        return self.arriba if self.en_arriba else self.foto

    @property
    def nombre_vista(self):
        return "arriba" if self.en_arriba else "foto"

    def encuadrar(self):
        if self.vista is not None:
            self.vista.encuadrar(self.lienzo.winfo_width(), self.lienzo.winfo_height())
            self._pintar()

    def alternar_arriba(self):
        """Pasa de la foto al suelo visto desde arriba, o al revés."""
        if self.arriba is None:
            return
        self.en_arriba = not self.en_arriba
        self.creando = self.elegida = None
        if self.en_arriba and self.herramienta in SOLO_EN_LA_FOTO:
            self.herramienta = None
        self._quitar_lupa()
        self._botones()
        self._pintar()

    # ---------- Herramientas ----------
    def usar(self, clave):
        """Elige una herramienta (pulsar la que ya está la quita)."""
        if self.foto is None:
            return
        self.creando = None
        if clave == self.herramienta or (clave is not None and not self._se_puede(clave)):
            clave = None
        self.herramienta = clave
        self.lienzo.configure(cursor="crosshair" if clave else "fleur")
        self._botones()
        self._dibujar()

    def _escape(self):
        if self.creando is not None:
            self.creando = None
            self._quitar_lupa()
        elif self.elegida is not None:
            self.elegida = None
        else:
            self.usar(None) if self.herramienta else None
        self._dibujar()

    # ---------- El ratón ----------
    def _sigma(self, x, y):
        """Lo que se puede haber fallado al marcar ahí (en píxeles de la foto)."""
        sigma = FALLO / self.vista.escala
        if self.en_arriba:
            sigma *= self.desde_arriba.aumento(self.vista.a_imagen(x, y))
        return max(0.5, sigma)

    def _en_foto(self, x, y, enganchar=False):
        """El punto de la foto que hay en (x, y) del lienzo (None: por encima del horizonte,
        mirando desde arriba). enganchar: si hay un punto de otra medida cerca, ese mismo
        (para empezar una medida donde acaba otra)."""
        if enganchar:
            asa = self._asa_en(x, y)
            if asa is not None:
                return self._puntos_vistos(asa[0])[asa[1]]
        p = self.vista.a_imagen(x, y)
        if not self.en_arriba:
            return p
        try:
            return self.desde_arriba.a_foto(p)
        except geo.SinSolucion:
            return None

    def _a_vista(self, p):
        """El punto p de la foto en la imagen que se ve (None si ahí no se ve)."""
        return p if not self.en_arriba else self.desde_arriba.de_foto(p)

    def _pulsar(self, ev):
        self.lienzo.focus_set()
        if self.vista is None:
            return
        if self.creando is not None:
            self._fijar(ev.x, ev.y)
            return
        asa = self._asa_en(ev.x, ev.y) if self.herramienta is None else None
        if asa is not None:  # sin herramienta, un punto de una medida: se mueve
            self._guardar_paso()
            medida, indice = asa
            self.elegida = medida["id"]
            self.arrastre = {"tipo": "punto", "medida": medida, "indice": indice}
            self._mostrar_lupa(ev.x, ev.y)
            self._dibujar()
            return
        if self.herramienta is not None:
            self._empezar(ev.x, ev.y)
            return
        medida = self._medida_en(ev.x, ev.y)
        self.elegida = medida["id"] if medida else None
        self.arrastre = {"tipo": "vista", "desde": (ev.x, ev.y), "origen": self.vista.origen}
        self._dibujar()

    def _arrastrar(self, ev):
        a = self.arrastre
        if a is not None and a["tipo"] == "punto":
            p = self._en_foto(ev.x, ev.y)
            if p is not None:
                a["medida"]["puntos"][a["indice"]] = list(p)
                a["medida"]["sigmas"][a["indice"]] = self._sigma(ev.x, ev.y)
                self._mostrar_lupa(ev.x, ev.y)
                self._dibujar()
        elif a is not None and a["tipo"] == "vista":
            self._mover_vista(a, ev)
        elif self.creando is not None:
            self._pasar(ev)

    def _soltar_boton(self, ev):
        a, self.arrastre = self.arrastre, None
        if a is not None and a["tipo"] == "punto":
            self._quitar_lupa()
            m = a["medida"]
            if m["tipo"] == "plano" and not geo.convexo(_tuplas(m["puntos"])):
                self._poner_paso(self.atras.pop())  # cruzado ya no es un rectángulo: como estaba
                return
            self._cambiado()
            return
        if a is not None and a["tipo"] == "vista":
            return
        c = self.creando
        if c is not None and c["fijos"] == 1 and math.dist(c["pulsado"], (ev.x, ev.y)) >= ARRASTRE:
            self._fijar(ev.x, ev.y)  # arrastrando: el segundo punto, donde se suelta

    def _pasar(self, ev):
        """El ratón por encima: lo que se está marcando le sigue, y el cursor dice qué hay."""
        if self.vista is None:
            return
        c = self.creando
        if c is not None:
            p = self._en_foto(ev.x, ev.y, enganchar=True)
            if p is not None:
                c["puntos"][c["fijos"]] = list(p)
                c["sigmas"][c["fijos"]] = self._sigma(ev.x, ev.y)
                self._mostrar_lupa(ev.x, ev.y)
                self._dibujar()
            return
        if self.arrastre is None:
            if self.herramienta is not None:
                self.lienzo.configure(cursor="crosshair")
            else:
                self.lienzo.configure(cursor="hand2" if self._asa_en(ev.x, ev.y) else "fleur")

    def _empezar(self, x, y):
        p = self._en_foto(x, y, enganchar=True)
        if p is None:
            return
        s = self._sigma(x, y)
        self.creando = {"id": None, "tipo": self.herramienta, "vista": self.nombre_vista,
                        "puntos": [list(p), list(p)], "sigmas": [s, s], "valor": None,
                        "fijos": 1, "pulsado": (x, y)}
        self.elegida = None
        self._mostrar_lupa(x, y)
        self._dibujar()

    def _fijar(self, x, y):
        """Deja el punto que se está marcando donde está el ratón y pasa al siguiente."""
        c = self.creando
        p = self._en_foto(x, y, enganchar=True)
        if p is None:
            return
        c["puntos"][c["fijos"]] = list(p)
        c["sigmas"][c["fijos"]] = self._sigma(x, y)
        c["fijos"] += 1
        if c["fijos"] == PUNTOS[c["tipo"]]:
            self._quitar_lupa()
            self._terminar()
            return
        c["puntos"].append(list(p))
        c["sigmas"].append(c["sigmas"][-1])
        self._dibujar()

    def _pulsar_otro(self, ev):
        if self.vista is not None:
            self.arrastre = {"tipo": "otro", "desde": (ev.x, ev.y), "origen": self.vista.origen,
                             "movido": False}

    def _arrastrar_otro(self, ev):
        a = self.arrastre
        if a is not None and a["tipo"] == "otro":
            if a["movido"] or math.dist(a["desde"], (ev.x, ev.y)) >= ARRASTRE:
                a["movido"] = True
                self._mover_vista(a, ev)

    def _soltar_otro(self, ev, boton):
        a, self.arrastre = self.arrastre, None
        if a is not None and a["tipo"] == "otro" and not a["movido"] and boton == 3:
            self._menu_medida(ev)

    def _mover_vista(self, a, ev):
        lz = self.lienzo
        self.vista.mover(a["origen"], ev.x - a["desde"][0], ev.y - a["desde"][1],
                         lz.winfo_width(), lz.winfo_height())
        self._pintar()

    def _rueda(self, ev, factor):
        if self.vista is None:
            return
        lz = self.lienzo
        self.vista.acercar(factor, ev.x, ev.y, lz.winfo_width(), lz.winfo_height())
        self._pintar()
        if self.creando is not None or (self.arrastre and self.arrastre["tipo"] == "punto"):
            self._mostrar_lupa(ev.x, ev.y)

    def _asa_en(self, x, y):
        """(medida, índice) del punto que hay en (x, y) del lienzo, o None."""
        mejor, cerca = None, AGARRE
        for m in reversed(self.medidas):
            if m["vista"] != self.nombre_vista:
                continue
            for i, p in enumerate(self._puntos_vistos(m)):
                q = self._a_vista(p)
                if q is None:
                    continue
                d = math.dist(self.vista.a_pantalla(q), (x, y))
                if d < cerca:
                    mejor, cerca = (m, i), d
        return mejor

    def _medida_en(self, x, y):
        """La medida que pasa por (x, y) del lienzo, o None."""
        for m in reversed(self.medidas):
            if m["vista"] != self.nombre_vista:
                continue
            vistos = [self._a_vista(p) for p in self._puntos_vistos(m)]
            if None in vistos:
                continue
            pantalla = [self.vista.a_pantalla(p) for p in vistos]
            if m["tipo"] == "angulo":
                tramos = [(pantalla[0], pantalla[1]), (pantalla[0], pantalla[2])]
            elif m["tipo"] == "plano":
                tramos = [(pantalla[i], pantalla[(i + 1) % 4]) for i in range(4)]
            else:
                tramos = [(pantalla[0], pantalla[1])]
            if any(_a_segmento((x, y), a, b) < CERCA for a, b in tramos):
                return m
        return None

    # ---------- Medidas ----------
    def _una(self, tipo):
        return next((m for m in self.medidas if m["tipo"] == tipo), None)

    def _referencia(self):
        """La altura que se ha dado como referencia (con su medida), si hay."""
        return next((m for m in self.medidas if m["tipo"] == "altura" and m["valor"]), None)

    def _fuente_altura(self):
        """De dónde sale el horizonte: la perspectiva, o el horizonte dibujado."""
        return self._una("plano") or self._una("horizonte")

    def _camara(self):
        return geo.Camara(self.focal, self.centro) if self.focal else None

    def _hacer_escena(self, fuente):
        """La función que, con los puntos de fuente (movidos o no), da la Escena."""
        if fuente["tipo"] == "plano":
            lados = tuple(fuente["valor"]) if fuente["valor"] else None
            centro, focal = self.centro, self.focal
            return lambda q: geo.Escena.del_plano(geo.Plano(q, lados, centro, focal))
        camara = self._camara()
        return lambda q: geo.Escena.del_horizonte(q[0], q[1], camara)

    def _escena(self):
        """La Escena con los puntos tal como están (o None)."""
        fuente = self._fuente_altura()
        if fuente is None:
            return None
        clave = (fuente["tipo"], json.dumps(fuente["puntos"]), json.dumps(fuente["valor"]), self.focal)
        if clave not in self.escenas:
            if len(self.escenas) > 200:
                self.escenas.clear()
            try:
                self.escenas[clave] = self._hacer_escena(fuente)(_tuplas(fuente["puntos"]))
            except geo.SinSolucion:
                self.escenas[clave] = None
        return self.escenas[clave]

    def _puntos_vistos(self, m):
        """Los puntos de la medida tal como se dibujan (en la foto): los de una altura, con
        el de arriba llevado a la vertical del otro."""
        puntos = _tuplas(m["puntos"])
        if m["tipo"] == "altura" and len(puntos) == 2:
            escena = self._escena()
            if escena is not None:
                try:
                    puntos[1] = escena.en_vertical(puntos[0], puntos[1])
                except geo.SinSolucion:
                    pass
        return puntos

    def _calculo(self, m):
        """(puntos, sigmas, calcular, firma) de una medida: calcular(puntos) da lo que vale
        (metros o grados) con esos puntos; firma, lo demás de lo que depende. None si no se
        puede medir (no hay escala, ni referencia...)."""
        tipo, vista = m["tipo"], m["vista"]
        puntos, sigmas = _tuplas(m["puntos"]), list(m["sigmas"])
        n = len(puntos)
        if vista == "arriba":  # distancia o ángulo en el suelo de verdad
            plano = self._una("plano")
            if plano is None or not plano["valor"]:
                return None
            lados, centro, focal = tuple(plano["valor"]), self.centro, self.focal

            def calcular(q):
                suelo = geo.Plano(q[n:], lados, centro, focal)
                en_suelo = [suelo.en_el_suelo(p) for p in q[:n]]
                return geo.distancia(*en_suelo) if tipo == "distancia" else geo.angulo(*en_suelo)
            return (puntos + _tuplas(plano["puntos"]), sigmas + list(plano["sigmas"]), calcular,
                    ("suelo", lados, focal))
        if tipo == "distancia":
            escala = self._una("escala")
            if escala is None or not escala["valor"]:  # sin escala (o aún preguntándola)
                return None
            metros = escala["valor"]

            def calcular(q):
                largo = geo.distancia(q[2], q[3])
                if largo < 1e-9:
                    raise geo.SinSolucion("la escala no tiene largo")
                return geo.distancia(q[0], q[1]) / largo * metros
            return (puntos + _tuplas(escala["puntos"]), sigmas + list(escala["sigmas"]), calcular,
                    ("escala", metros))
        if tipo == "angulo":
            return puntos, sigmas, lambda q: geo.angulo(*q), ("angulo",)
        if tipo in ("altura", "camara"):
            fuente, referencia = self._fuente_altura(), self._referencia()
            if fuente is None or (tipo == "altura" and referencia is m):
                return None
            hacer = self._hacer_escena(fuente)
            extra = _tuplas(referencia["puntos"]) if referencia else []
            extra_s = list(referencia["sigmas"]) if referencia else []
            metros = referencia["valor"] if referencia else None
            k = n + len(extra)

            def calcular(q):
                escena = hacer(q[k:])
                ref = (*escena.ordenar(q[n], q[n + 1]), metros) if metros else None
                if tipo == "camara":
                    return escena.altura_camara(ref)
                return escena.altura(*escena.ordenar(q[0], q[1]), referencia=ref)
            firma = (fuente["tipo"], json.dumps(fuente["valor"]), metros, self.focal)
            return (puntos + extra + _tuplas(fuente["puntos"]),
                    sigmas + extra_s + list(fuente["sigmas"]), calcular, firma)
        return None

    def _ocupado(self):
        return self.creando is not None or (self.arrastre is not None and
                                            self.arrastre["tipo"] == "punto")

    def _resultado(self, m):
        """(valor, margen) de una medida (margen None si aún no se ha calculado), o None si
        no se puede medir."""
        calculo = self._calculo(m)
        if calculo is None:
            return None
        puntos, sigmas, calcular, firma = calculo
        try:
            valor = calcular(puntos)
        except (geo.SinSolucion, ZeroDivisionError, ValueError, OverflowError):
            return None
        clave = (m["tipo"], m["vista"], tuple(puntos), tuple(sigmas), firma)
        if clave not in self.margenes:
            if self._ocupado():
                return valor, None  # se calcula al soltar: mientras, sin margen
            if len(self.margenes) > 500:
                self.margenes.clear()
            self.margenes[clave] = geo.margen(calcular, puntos, sigmas)
        return valor, self.margenes[clave]

    def _sistema(self):
        return unidades.sistema_de(self.unidad)

    def _texto(self, m):
        """Lo que se escribe junto a la medida."""
        tipo, sistema = m["tipo"], self._sistema()
        creando = m is self.creando
        if tipo == "escala":
            if creando or m["valor"] is None:  # aún sin medida (marcándola o preguntándola)
                return unidades.pixeles(geo.distancia(*m["puntos"]))
            return f"{t('Escala')}  {unidades.longitud(m['valor'], sistema)}"
        if tipo == "altura" and m["valor"]:
            return f"{t('Referencia')}  {unidades.longitud(m['valor'], sistema)}"
        resultado = self._resultado(m)
        if resultado is None:
            if tipo == "distancia" and m["vista"] == "foto":
                return unidades.pixeles(geo.distancia(*m["puntos"]))
            if tipo == "altura" and creando:
                return unidades.pixeles(geo.distancia(*self._puntos_vistos(m)))
            if tipo == "altura":  # le han quitado la referencia o el horizonte
                return t("Sin horizonte") if self._escena() is None else t("Sin referencia")
            return "?"
        valor, margen = resultado
        if tipo == "angulo":
            return unidades.grados(valor, margen)
        return unidades.longitud(valor, sistema, margen)

    # ---------- Terminar, cambiar y borrar ----------
    def _guardar_paso(self):
        """Apunta cómo está todo, para poder deshacer lo que venga."""
        self.atras.append(json.dumps({"medidas": self.medidas, "siguiente": self.siguiente}))
        del self.atras[:-100]
        self.adelante.clear()

    def _poner_paso(self, paso):
        datos = json.loads(paso)
        self.medidas, self.siguiente = datos["medidas"], datos["siguiente"]
        self.creando = self.arrastre = None
        if self.elegida not in {m["id"] for m in self.medidas}:
            self.elegida = None
        self._cambiado()

    def _estado_actual(self):
        return json.dumps({"medidas": self.medidas, "siguiente": self.siguiente})

    def deshacer(self):
        if self.atras:
            self.adelante.append(self._estado_actual())
            self._poner_paso(self.atras.pop())

    def rehacer(self):
        if self.adelante:
            self.atras.append(self._estado_actual())
            self._poner_paso(self.adelante.pop())

    def _preguntar(self, titulo, campos, opcional=None, nota=None):
        respuesta = pedir_medidas(self.lienzo, titulo, campos, self.unidad, opcional, nota)
        if respuesta is None:
            return None
        valores, self.unidad = respuesta
        return valores

    def _terminar(self):
        """La medida marcada, terminada: si hace falta, se pregunta lo que mide."""
        c, self.creando = self.creando, None
        tipo = c["tipo"]
        m = {"id": self.siguiente, "tipo": tipo, "vista": c["vista"], "puntos": c["puntos"],
             "sigmas": c["sigmas"], "valor": None}
        if tipo == "plano":  # marcadas en cualquier orden: se ponen sin que se crucen
            orden = _sin_cruzar(_tuplas(m["puntos"]))
            if orden is None:  # tres en línea, o casi: eso no es un rectángulo
                self._dibujar()
                return
            m["puntos"] = [m["puntos"][i] for i in orden]
            m["sigmas"] = [m["sigmas"][i] for i in orden]
        self.medidas.append(m)  # ya se ve, mientras se pregunta
        self._dibujar()
        valor = None
        if tipo == "escala":
            respuestas = self._preguntar("¿Cuánto mide en la realidad?", [("", None)])
            if respuestas is None:
                return self._descartar(m)
            valor = respuestas[0]
        elif tipo == "plano":
            m["preguntando"] = True
            self._dibujar()
            respuestas = self._preguntar(
                "¿Cuánto mide el rectángulo?", [("LADO A  (1 → 2)", None), ("LADO B  (2 → 3)", None)],
                opcional="Si no lo sabes, déjalo vacío: servirá para el horizonte de las "
                         "alturas, pero no para medir el suelo.")
            del m["preguntando"]
            if respuestas is None:
                return self._descartar(m)
            valor = respuestas if None not in respuestas else None
        elif tipo == "altura" and self._referencia() is None and not self._altura_calibrada():
            respuestas = self._preguntar("¿Cuánto mide de alto?", [("", None)],
                                         nota="Será la referencia: las demás alturas se miden "
                                              "comparándolas con esta.")
            if respuestas is None:
                return self._descartar(m)
            valor = respuestas[0]
        self.medidas.remove(m)
        self._guardar_paso()
        if tipo in UNA_SOLA:  # la nueva sustituye a la que hubiera
            self.medidas = [o for o in self.medidas if o["tipo"] != tipo]
        if tipo == "plano":  # con la perspectiva, el horizonte sale solo
            self.medidas = [o for o in self.medidas if o["tipo"] != "horizonte"]
        m["valor"] = valor
        self.medidas.append(m)
        self.siguiente += 1
        self.elegida = m["id"]
        if tipo in UNA_SOLA:  # de estas solo hay una: se suelta la herramienta (y así sus
            self.herramienta = None  # puntos se pueden retocar ya)
            self.lienzo.configure(cursor="fleur")
        self._cambiado()

    def _descartar(self, m):
        if m in self.medidas:
            self.medidas.remove(m)
        self._dibujar()

    def _altura_calibrada(self):
        """¿Se pueden medir alturas sin referencia? (perspectiva con medidas y la cámara
        calibrada)."""
        escena = self._escena()
        return escena is not None and escena.c is not None

    def _cambiado(self):
        """Después de cualquier cambio: rehace lo que dependa y lo vuelve a dibujar."""
        self._rehacer_arriba()
        self._botones()
        self._dibujar()

    def borrar(self, id_medida):
        m = next((o for o in self.medidas if o["id"] == id_medida), None)
        if m is None:
            return
        self._guardar_paso()
        self.medidas.remove(m)
        if m["tipo"] == "plano":  # lo medido desde arriba ya no se puede medir
            self.medidas = [o for o in self.medidas if o["vista"] != "arriba"]
        self.elegida = None
        self._cambiado()

    def _cambiar_valor(self, m):
        """Cambiar lo que mide una referencia (o hacer referencia una altura)."""
        if m["tipo"] == "plano":
            respuestas = self._preguntar(
                "¿Cuánto mide el rectángulo?",
                [("LADO A  (1 → 2)", (m["valor"] or (None, None))[0]),
                 ("LADO B  (2 → 3)", (m["valor"] or (None, None))[1])],
                opcional="Si no lo sabes, déjalo vacío: servirá para el horizonte de las "
                         "alturas, pero no para medir el suelo.")
            if respuestas is None:
                return
            valor = respuestas if None not in respuestas else None
        else:
            respuestas = self._preguntar("¿Cuánto mide de alto?" if m["tipo"] == "altura"
                                         else "¿Cuánto mide en la realidad?", [("", m["valor"])])
            if respuestas is None:
                return
            valor = respuestas[0]
        self._guardar_paso()
        if m["tipo"] == "altura":  # solo hay una referencia
            for otra in self.medidas:
                if otra["tipo"] == "altura":
                    otra["valor"] = None
        m["valor"] = valor
        if m["tipo"] == "plano" and not valor:
            self.medidas = [o for o in self.medidas if o["vista"] != "arriba"]
        self._cambiado()

    def _quitar_referencia(self, m):
        self._guardar_paso()
        m["valor"] = None
        self._cambiado()

    def _menu_medida(self, ev):
        """Clic derecho en una medida: cambiarla o borrarla."""
        m = self._medida_en(ev.x, ev.y)
        if m is None:
            asa = self._asa_en(ev.x, ev.y)
            m = asa[0] if asa else None
        if m is None:
            return
        self.elegida = m["id"]
        self._dibujar()
        opciones = menu(self)
        if m["tipo"] == "escala":
            opciones.add_command(label="Cambiar la medida…", command=lambda: self._cambiar_valor(m))
        elif m["tipo"] == "plano":
            opciones.add_command(label="Cambiar las medidas…", command=lambda: self._cambiar_valor(m))
        elif m["tipo"] == "altura":
            if m["valor"]:
                opciones.add_command(label="Cambiar la medida…", command=lambda: self._cambiar_valor(m))
                opciones.add_command(label="Quitar la referencia",
                                     command=lambda: self._quitar_referencia(m))
            else:
                opciones.add_command(label="Usar como referencia…",
                                     command=lambda: self._cambiar_valor(m))
        opciones.add_command(label="Borrar", accelerator="Supr", command=lambda: self.borrar(m["id"]))
        mostrar_menu(opciones, ev.x_root, ev.y_root)

    # ---------- El suelo visto desde arriba ----------
    def _rehacer_arriba(self):
        """Si la perspectiva ha cambiado, vuelve a hacer la imagen del suelo desde arriba."""
        plano = self._una("plano")
        firma = (json.dumps(plano["puntos"]), json.dumps(plano["valor"]), self.focal) \
            if plano and plano["valor"] else None
        if firma == self.firma_arriba:
            return
        self.firma_arriba = firma
        self.arriba = self.desde_arriba = None
        if firma is not None:
            try:
                suelo = geo.Plano(_tuplas(plano["puntos"]), plano["valor"], self.centro, self.focal)
                self.desde_arriba = geo.DesdeArriba(suelo, *self.foto.imagen.size)
                self.arriba = Vista(self._imagen_desde_arriba(self.desde_arriba))
                # Al principio, alrededor del rectángulo (el suelo de lejos se ve muy estirado)
                esquinas = [self.desde_arriba.de_foto(p) for p in suelo.esquinas]
                xs, ys = [p[0] for p in esquinas], [p[1] for p in esquinas]
                lado = max(max(xs) - min(xs), max(ys) - min(ys))
                ancho, alto = self.arriba.imagen.size
                self.arriba.zona = (max(0, min(xs) - lado * 1.5), max(0, min(ys) - lado * 1.5),
                                    min(ancho, max(xs) + lado * 1.5), min(alto, max(ys) + lado * 1.5))
            except (geo.SinSolucion, ValueError, ZeroDivisionError, OverflowError, MemoryError):
                self.desde_arriba = self.arriba = None
        if self.arriba is None and self.en_arriba:
            self.en_arriba = False
            self.creando = None
        if self.en_arriba or firma is None:
            self._pintar()

    def _imagen_desde_arriba(self, desde_arriba):
        cursor = self.lienzo.cget("cursor")
        self.lienzo.configure(cursor="watch")
        self.update_idletasks()
        try:
            tamano = desde_arriba.tamano
            imagen = self.foto.imagen.transform(
                tamano, Image.Transform.PERSPECTIVE, desde_arriba.coeficientes(),
                resample=Image.Resampling.BICUBIC, fillcolor=VACIO)
            zona = desde_arriba.zona_valida()  # lo de más allá del horizonte no es suelo
            mascara = Image.new("L", tamano, 0)
            if len(zona) >= 3:
                ImageDraw.Draw(mascara).polygon(zona, fill=255)
            return Image.composite(imagen, Image.new("RGB", tamano, VACIO), mascara)
        finally:
            self.lienzo.configure(cursor=cursor)

    # ---------- Dibujar ----------
    def _pintar(self, fino=False):
        """La imagen (lo que se ve, a su tamaño) y todo lo de encima."""
        lz = self.lienzo
        ancho, alto = lz.winfo_width(), lz.winfo_height()
        lz.delete("vacia")
        v = self.vista
        if v is None:
            lz.itemconfigure(self.dibujo, state="hidden")
            lz.create_text(ancho / 2, alto * 0.45, text=t("Suelta aquí una foto"), fill=TEXTO,
                           font=(FUENTE, 15, "bold"), tags="vacia")
            self.lbl_zoom.configure(text="")
            self._dibujar()
            return
        if ancho < 2 or alto < 2:
            return
        if v.escala is None or (v.encuadrada and v.lienzo != (ancho, alto)):
            v.encuadrar(ancho, alto, v.zona)
        trozo = v.trozo(ancho, alto, fino)
        if trozo is None:
            lz.itemconfigure(self.dibujo, state="hidden")
        else:
            imagen, x, y = trozo
            self.foto_tk = ImageTk.PhotoImage(imagen, master=lz)
            lz.itemconfigure(self.dibujo, image=self.foto_tk, state="normal")
            lz.coords(self.dibujo, round(x), round(y))
        self.lbl_zoom.configure(text=f"{v.escala * 100:.0f} %")
        self._dibujar()
        if self._fino is not None:
            self.after_cancel(self._fino)
            self._fino = None
        if not fino:  # cuando se quede quieta, con más calidad
            self._fino = self.after(160, lambda: self._pintar(fino=True))

    def _piezas(self, vista):
        """Lo que hay que dibujar encima de la imagen de esa vista ("foto" o "arriba"), en
        píxeles de esa imagen. Cada pieza: ("linea", puntos, color, discontinua, gruesa),
        ("punto", p, color, grande), ("arco", vértice, a, b, color) o ("texto", p, texto,
        color, (nx, ny), ancla): ancla None, que va a un lado según (nx, ny)."""
        en_arriba = vista == "arriba"
        a_vista = self.desde_arriba.de_foto if en_arriba else (lambda p: p)
        imagen = (self.arriba if en_arriba else self.foto).imagen
        caja = (0.0, 0.0, float(imagen.width), float(imagen.height))
        piezas = []
        if en_arriba:  # el rectángulo de la perspectiva, de referencia
            plano = self._una("plano")
            if plano is not None:
                vistos = [a_vista(p) for p in _tuplas(plano["puntos"])]
                if None not in vistos:
                    piezas.append(("linea", vistos + [vistos[0]], VERDE, False, False))
                    piezas += self._textos_lados(plano, vistos)
        else:
            piezas += self._piezas_horizonte(caja)
        for m in self.medidas + ([self.creando] if self.creando else []):
            if m["vista"] == vista:
                piezas += self._piezas_de(m, a_vista, caja)
        return piezas

    def _piezas_de(self, m, a_vista, caja):
        tipo = m["tipo"]
        creando = m is self.creando
        grande = m["id"] is not None and m["id"] == self.elegida
        color = AMARILLO if tipo == "altura" and m["valor"] else COLOR[tipo]
        puntos = self._puntos_vistos(m)
        vistos = [a_vista(p) for p in puntos]
        if None in vistos:
            return []
        piezas = []
        if tipo == "horizonte":  # de lado a lado de la foto (lo que pone, en _piezas_horizonte)
            tramo = _recta_en_caja(vistos[0], vistos[1], caja)
            if tramo is not None:
                piezas.append(("linea", tramo, color, True, grande))
            return piezas + [("punto", p, color, grande) for p in vistos]
        if tipo == "plano":
            cerrado = len(vistos) == 4 and not creando
            piezas.append(("linea", vistos + [vistos[0]] if cerrado else vistos, color, False, grande))
            if len(vistos) == 4 and creando:  # el lado que lo cierra, mientras se marca la última
                piezas.append(("linea", [vistos[3], vistos[0]], color, True, False))
            piezas += [("punto", p, color, grande) for p in (vistos if not creando else vistos[:-1])]
            if cerrado:
                piezas += self._textos_lados(m, vistos)
            return piezas
        if tipo == "angulo":
            vertice, *brazos = vistos
            piezas += [("linea", [vertice, b], color, False, grande) for b in brazos]
            piezas += [("punto", p, color, grande) for p in vistos]
            if len(brazos) == 2 and min(math.dist(vertice, b) for b in brazos) > 1e-6:
                piezas.append(("arco", vertice, brazos[0], brazos[1], color))
                u = [(b[0] - vertice[0], b[1] - vertice[1]) for b in brazos]
                u = [(x / math.hypot(x, y), y / math.hypot(x, y)) for x, y in u]
                bisectriz = (u[0][0] + u[1][0], u[0][1] + u[1][1])
                largo = math.hypot(*bisectriz)
                hacia = (bisectriz[0] / largo, bisectriz[1] / largo) if largo > 1e-6 else (
                    -u[0][1], u[0][0])
                piezas.append(("texto", vertice, self._texto(m), color, hacia, "arco"))
            return piezas
        # Escala, distancia y altura: un segmento con lo que mide al lado
        a, b = vistos
        piezas.append(("linea", [a, b], color, False, grande))
        piezas += [("punto", p, color, grande) for p in vistos]
        if math.dist(a, b) > 1e-6:
            medio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            piezas.append(("texto", medio, self._texto(m), color, _normal_hacia_arriba(a, b), None))
        return piezas

    def _textos_lados(self, plano, vistos):
        """Lo que miden los lados A (1→2) y B (2→3) del rectángulo, por fuera."""
        piezas = []
        cx = sum(p[0] for p in vistos) / 4
        cy = sum(p[1] for p in vistos) / 4
        for letra, (a, b), metros in zip("AB", ((vistos[0], vistos[1]), (vistos[1], vistos[2])),
                                         plano["valor"] or (None, None)):
            medio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            dx, dy = b[0] - a[0], b[1] - a[1]
            largo = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / largo, dx / largo
            if nx * (medio[0] - cx) + ny * (medio[1] - cy) < 0:  # hacia fuera
                nx, ny = -nx, -ny
            texto = letra if metros is None else f"{letra}  {unidades.longitud(metros, self._sistema())}"
            if metros is None and not plano.get("preguntando"):
                continue
            piezas.append(("texto", medio, texto, VERDE, (nx, ny), None))
        return piezas

    def _piezas_horizonte(self, caja):
        """El horizonte de lado a lado de la foto, con la altura de la cámara si se sabe:
        cuando se están midiendo alturas (o si está dibujado a mano)."""
        fuente = self._fuente_altura()
        if fuente is None:
            return []
        alturas = any(m["tipo"] == "altura" for m in self.medidas)
        if fuente["tipo"] == "plano" and not (alturas or self.herramienta == "altura"):
            return []
        escena = self._escena()
        if escena is None:
            return []
        a, b, c = escena.horizonte
        if abs(b) >= abs(a):
            p, q = (0.0, -c / b), (1.0, -(c + a) / b)
        else:
            p, q = (-c / a, 0.0), (-(c + b) / a, 1.0)
        tramo = _recta_en_caja(p, q, caja)
        texto = t("Horizonte")
        if self._referencia() is not None or escena.c is not None:
            resultado = self._resultado({"id": None, "tipo": "camara", "vista": "foto",
                                         "puntos": [], "sigmas": [], "valor": None})
            if resultado is not None:
                altura = unidades.longitud(resultado[0], self._sistema(), resultado[1])
                texto = f"{texto} · {t('cámara a {}'.format(altura))}"
        piezas = []
        if tramo is not None:
            if fuente["tipo"] == "plano":
                piezas.append(("linea", tramo, BLANCO, True, False))
            izquierda = min(tramo, key=lambda r: r[0])
            piezas.append(("texto", izquierda, texto, BLANCO, (0.7, -0.7), "sw"))
        elif texto != t("Horizonte"):  # fuera de la foto: la altura de la cámara, arriba
            piezas.append(("texto", ((caja[0] + caja[2]) / 2, caja[1]), texto, BLANCO, (0, 1), "n"))
        return piezas

    def _dibujar(self):
        """Todo lo de encima de la imagen, otra vez."""
        lz = self.lienzo
        lz.delete("encima")
        if self.vista is None:
            return
        v = self.vista
        for pieza in self._piezas(self.nombre_vista):
            clase = pieza[0]
            if clase == "linea":
                _, puntos, color, discontinua, gruesa = pieza
                coords = [c for p in puntos for c in v.a_pantalla(p)]
                ancho = 3 if gruesa else 2
                raya = {"dash": (9, 6)} if discontinua else {}
                lz.create_line(*coords, fill=SOMBRA, width=ancho + 2, tags="encima", **raya)
                lz.create_line(*coords, fill=color, width=ancho, tags="encima", **raya)
            elif clase == "punto":
                _, p, color, grande = pieza
                x, y = v.a_pantalla(p)
                r = 5 if grande else 3.5
                lz.create_oval(x - r, y - r, x + r, y + r, fill=color, outline=SOMBRA, width=1.5,
                               tags="encima")
            elif clase == "arco":
                _, vertice, a, b, color = pieza
                centro, pa, pb = (v.a_pantalla(p) for p in (vertice, a, b))
                radio = min(26, 0.45 * math.dist(centro, pa), 0.45 * math.dist(centro, pb))
                desde = math.degrees(math.atan2(centro[1] - pa[1], pa[0] - centro[0]))
                hasta = math.degrees(math.atan2(centro[1] - pb[1], pb[0] - centro[0]))
                barrido = (hasta - desde + 180) % 360 - 180
                caja = (centro[0] - radio, centro[1] - radio, centro[0] + radio, centro[1] + radio)
                lz.create_arc(*caja, start=desde, extent=barrido, style="arc", outline=SOMBRA,
                              width=4, tags="encima")
                lz.create_arc(*caja, start=desde, extent=barrido, style="arc", outline=color,
                              width=2, tags="encima")
            elif clase == "texto":
                self._texto_en_lienzo(pieza, v)
        lz.tag_raise("lupa")

    def _texto_en_lienzo(self, pieza, v):
        _, p, texto, color, (nx, ny), ancla = pieza
        lz = self.lienzo
        x, y = v.a_pantalla(p)
        if ancla == "arco":
            x, y, ancla = x + nx * 40, y + ny * 40, None
        if ancla is None:  # a un lado del punto, según hacia dónde apunte (nx, ny)
            if abs(nx) > 0.7:
                ancla, x = ("w" if nx > 0 else "e"), x + nx * 12
            else:
                ancla, y = ("s" if ny < 0 else "n"), y + ny * 10
        else:
            x, y = x + nx * 8, y + ny * 8
        texto_id = lz.create_text(x, y, text=texto, fill=color, anchor=ancla,
                                  font=(FUENTE, 10, "bold"), tags="encima")
        x1, y1, x2, y2 = lz.bbox(texto_id)
        fondo = lz.create_rectangle(x1 - 6, y1 - 2, x2 + 6, y2 + 2, fill=SUPERFICIE, outline=color,
                                    tags="encima")
        lz.tag_raise(texto_id, fondo)

    # ---------- La lupa ----------
    def _mostrar_lupa(self, x, y):
        """Al marcar o mover un punto: lo que hay debajo, muy aumentado, con una cruz."""
        v, lz = self.vista, self.lienzo
        aumento = min(16.0, max(1.0, v.escala * 4))
        px, py = v.a_imagen(x, y)
        mitad = LUPA / 2 / aumento
        trozo = v.imagen.transform((LUPA, LUPA), Image.Transform.AFFINE,
                                   (1 / aumento, 0, px - mitad, 0, 1 / aumento, py - mitad),
                                   resample=Image.Resampling.NEAREST, fillcolor=VACIO)
        self.lupa_tk = ImageTk.PhotoImage(trozo, master=lz)
        lx = x + 26 if x + 26 + LUPA < lz.winfo_width() else x - 26 - LUPA
        ly = y + 26 if y + 26 + LUPA < lz.winfo_height() else y - 26 - LUPA
        lz.delete("lupa")
        lz.create_image(lx, ly, image=self.lupa_tk, anchor="nw", tags="lupa")
        lz.create_rectangle(lx, ly, lx + LUPA, ly + LUPA, outline=ACENTO, width=2, tags="lupa")
        cx, cy = lx + LUPA / 2, ly + LUPA / 2
        for x1, y1, x2, y2 in ((cx - 18, cy, cx - 5, cy), (cx + 5, cy, cx + 18, cy),
                               (cx, cy - 18, cx, cy - 5), (cx, cy + 5, cx, cy + 18)):
            lz.create_line(x1, y1, x2, y2, fill=SOMBRA, width=3, tags="lupa")
            lz.create_line(x1, y1, x2, y2, fill=TEXTO, width=1, tags="lupa")
        lz.tag_raise("lupa")

    def _quitar_lupa(self):
        self.lienzo.delete("lupa")

    # ---------- Guardar ----------
    def imagen_con_medidas(self):
        """La imagen que se ve (a su tamaño de verdad) con las medidas dibujadas encima."""
        v = self.vista
        imagen = v.imagen.copy()
        d = ImageDraw.Draw(imagen, "RGBA")
        k = max(1.0, max(imagen.size) / 1400)  # cuánto más grande que en la pantalla
        letra = _fuente(round(14 * k))
        for pieza in self._piezas(self.nombre_vista):
            clase = pieza[0]
            if clase == "linea":
                _, puntos, color, discontinua, _gruesa = pieza
                tramos = _rayas(puntos, 9 * k, 6 * k) if discontinua else [puntos]
                for tramo in tramos:
                    d.line(tramo, fill=SOMBRA, width=round(4 * k), joint="curve")
                for tramo in tramos:
                    d.line(tramo, fill=color, width=max(1, round(2 * k)), joint="curve")
            elif clase == "punto":
                _, (x, y), color, _grande = pieza
                r = 4 * k
                d.ellipse((x - r, y - r, x + r, y + r), fill=color, outline=SOMBRA,
                          width=max(1, round(1.5 * k)))
            elif clase == "arco":
                _, centro, a, b, color = pieza
                radio = min(26 * k, 0.45 * math.dist(centro, a), 0.45 * math.dist(centro, b))
                desde = math.degrees(math.atan2(a[1] - centro[1], a[0] - centro[0]))
                hasta = math.degrees(math.atan2(b[1] - centro[1], b[0] - centro[0]))
                if (hasta - desde) % 360 > 180:
                    desde, hasta = hasta, desde
                caja = (centro[0] - radio, centro[1] - radio, centro[0] + radio, centro[1] + radio)
                d.arc(caja, desde, hasta, fill=SOMBRA, width=round(4 * k))
                d.arc(caja, desde, hasta, fill=color, width=max(1, round(2 * k)))
            elif clase == "texto":
                _, (x, y), texto, color, (nx, ny), ancla = pieza
                texto = idioma.pintar(texto)
                if ancla == "arco":
                    x, y, ancla = x + nx * 40 * k, y + ny * 40 * k, None
                if ancla is None:
                    if abs(nx) > 0.7:
                        ancla, x = ("lm" if nx > 0 else "rm"), x + nx * 12 * k
                    else:
                        ancla, y = ("mb" if ny < 0 else "mt"), y + ny * 10 * k
                else:
                    x, y = x + nx * 8 * k, y + ny * 8 * k
                    ancla = {"se": "rb", "sw": "lb", "n": "mt"}.get(ancla, "mm")
                x1, y1, x2, y2 = d.textbbox((x, y), texto, font=letra, anchor=ancla)
                d.rounded_rectangle((x1 - 6 * k, y1 - 4 * k, x2 + 6 * k, y2 + 4 * k), radius=3 * k,
                                    fill=(21, 17, 31, 225), outline=color, width=max(1, round(k)))
                d.text((x, y), texto, font=letra, fill=color, anchor=ancla)
        return imagen

    def _nombre_final(self):
        return f"{self.ruta.stem}_{'desde_arriba' if self.en_arriba else 'medidas'}.png"

    def guardar_imagen(self):
        if self.vista is None:
            return
        destino = filedialog.asksaveasfilename(
            parent=self, title="Guardar imagen", defaultextension=".png",
            initialfile=self._nombre_final(),
            filetypes=[("Imagen PNG", "*.png"), ("Imagen JPEG", "*.jpg *.jpeg")])
        if not destino:
            return
        try:
            imagen = self.imagen_con_medidas()
            if Path(destino).suffix.lower() in (".jpg", ".jpeg"):
                imagen.save(destino, quality=95)
            else:
                imagen.save(destino)
        except (OSError, ValueError) as error:
            messagebox.showerror("No se pudo guardar", str(error), parent=self)
            return
        self._decir(f"Guardada en {destino}")

    def _menu_tablon(self):
        """Menú con los escritorios del tablón (y uno nuevo) para mandar la imagen."""
        if self.vista is None:
            return
        if not al_tablon.disponible():
            messagebox.showerror("No está el tablón",
                                 "No se encuentra la carpeta DATOS al lado de FOTOGRAMETRIA.", parent=self)
            return
        try:
            escritorios = al_tablon.escritorios()
        except Exception as error:  # la base de datos del tablón no se puede abrir
            messagebox.showerror("No se pudo abrir el tablón", str(error), parent=self)
            return
        m = menu(self)
        for tablon_id, nombre in escritorios:
            # Con icono delante: el nombre es tuyo y no se debe traducir
            m.add_command(label=f"🗂  {nombre}",
                          command=lambda i=tablon_id, n=nombre: self.al_tablon(i, n))
        if escritorios:
            m.add_separator()
        m.add_command(label="＋ Nuevo escritorio", command=self._al_tablon_nuevo)
        m.update_idletasks()
        b = self.btn_tablon
        mostrar_menu(m, b.winfo_rootx(), b.winfo_rooty() - m.winfo_reqheight())

    def _al_tablon_nuevo(self):
        nombre = pedir_texto(self, "Nombre del escritorio nuevo", "Medir")
        if nombre:
            self.al_tablon(None, nombre)

    def al_tablon(self, tablon_id, nombre):
        """Manda la imagen con las medidas al escritorio tablon_id (None: uno nuevo)."""
        carpeta = Path(tempfile.mkdtemp(prefix="medir_"))
        ruta = carpeta / self._nombre_final()  # el tablón se queda con su propia copia
        try:
            imagen = self.imagen_con_medidas()
            imagen.save(ruta)
            al_tablon.anadir_imagen(ruta, *imagen.size, tablon_id, nombre_nuevo=nombre)
        except Exception as error:  # disco lleno, base de datos bloqueada...
            messagebox.showerror("No se pudo mandar al tablón", str(error), parent=self)
            return
        finally:
            ruta.unlink(missing_ok=True)
            carpeta.rmdir()
        self._decir(f"Mandada al tablón: {nombre}")


def _sin_cruzar(puntos):
    """El orden de las 4 esquinas en el que el polígono no se cruza: el marcado si ya vale;
    si no, el que deja juntas las dos primeras, si se puede. None si no hay ninguno."""
    for orden in ((0, 1, 2, 3), (0, 1, 3, 2), (0, 2, 1, 3)):
        if geo.convexo([puntos[i] for i in orden]):
            return orden
    return None


def _a_segmento(p, a, b):
    """La distancia de p al segmento de a a b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    largo2 = dx * dx + dy * dy
    if largo2 < 1e-12:
        return math.dist(p, a)
    f = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / largo2))
    return math.dist(p, (a[0] + dx * f, a[1] + dy * f))


def _rayas(puntos, lleno, hueco):
    """Una línea discontinua: los trozos que se pintan."""
    tramos = []
    for a, b in zip(puntos, puntos[1:]):
        largo = math.dist(a, b)
        if largo < 1e-9:
            continue
        dx, dy = (b[0] - a[0]) / largo, (b[1] - a[1]) / largo
        s = 0.0
        while s < largo:
            e = min(largo, s + lleno)
            tramos.append([(a[0] + dx * s, a[1] + dy * s), (a[0] + dx * e, a[1] + dy * e)])
            s = e + hueco
    return tramos


def usar_entorno_del_proyecto():
    """Si falta alguna librería, vuelve a arrancar con el Python del .venv del proyecto."""
    if DND_FILES is not None:
        return  # ya está todo (Pillow se importa arriba: si faltara, ni llegaría aquí)
    carpeta = Path(__file__).resolve().with_name(".venv")
    python = carpeta / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if python.exists() and Path(sys.prefix).resolve() != carpeta.resolve():
        os.execv(python, [str(python), str(Path(__file__).resolve()), *sys.argv[1:]])


if __name__ == "__main__":
    usar_entorno_del_proyecto()
    App(sys.argv[1] if len(sys.argv) > 1 else None).mainloop()
