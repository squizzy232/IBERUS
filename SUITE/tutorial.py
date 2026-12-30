"""El tutorial (botón AYUDA): la ventana entera de la suite se oscurece, con la columna y las
herramientas, que siguen en marcha por debajo. Encima, la calavera a la derecha, la pregunta
a la izquierda y el botón SALIR, con los glitches, el fuego y las líneas de la primera pantalla.

Dentro de una ventana de Tk no hay transparencias (y las herramientas son otros programas), así
que lo oscuro es otra ventana, negra y sin marco, y es el escritorio quien la hace transparente.
Va enganchada a la de la suite (transient): se minimiza con ella y no se pone por encima de los
demás programas. El telón no vale: ese tapa lo que haya, pero solo dura un momento.
"""
import ctypes as C
import math
import threading
import time
import tkinter as tk
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageChops, ImageDraw, ImageTk

import idioma
import laminas
from ayuda_textos import paginas
from fuego import LineaFuego
from glitch import Tirones
from lineas import Rayas

AQUI = Path(__file__).resolve().parent
OSCURO = 91            # cuánto se oscurece, de 0 a 100
DURA = 0.35            # segundos en oscurecerse, y en volver
# Como los carteles de la primera pantalla (ver Cartel, en suite.py), a esta altura de ventana
ALTO_REFERENCIA = 1000
MARGEN = 32            # de SALIR a los bordes
AIRE = 22              # lo que sobresale el recuadro negro alrededor de las letras...
BRILLO = 34            # ...y lo que ocupa el brillo en sus imágenes, que no cuenta
# Los botones de las herramientas, por columnas y en el orden de la de la suite: las herramientas,
# y luego las del panel lateral y los archivos. Son los nombres de sus imágenes, en ayuda/
BOTONES = (("fotogrametria", "metadatos", "usuarios", "mutuals", "correos", "captura", "tablon", "dorks"),
           ("mapa", "redes_sociales", "navegador", "kerminal", "ia", "drive", "baul"))
BOTONES_DESDE = 170    # a qué altura empiezan, debajo de la pregunta
BOTONES_HASTA = 0.485  # hasta dónde llegan a lo ancho (de 0 a 1), sin tapar las estrellas
BOTON_ALTO = 96        # como SALIR
BOTON_HUECO = 24       # entre las dos columnas
# Al pulsar uno: se van todos y sale su explicación, cada cosa con su glitch y su fogonazo
# Antes, en las que ya tienen páginas, se elige qué ver: cómo se usa o qué es cada botón. También
# son los nombres de sus imágenes, en ayuda/
SECCIONES = ("como", "elementos")
SECCION_HUECO = 40     # entre un botón y otro
CAMBIO = ("roto", "roto", "blanco", "nada", "nada", "blanco", "roto", "roto", "roto")
TEXTO_LETRA = 30       # el tamaño de la del texto (menos, si no cabe)
TEXTO_AIRE = 6         # del texto al círculo de la calavera
EXPLICACION_DESDE = 150  # a qué altura empieza, debajo de su nombre
# Abajo, para pasar las páginas: la flecha de antes, el número y la de después
PAGINA_LETRA = 32
PAGINA_ANCHO, FLECHA_ANCHO, PAGINA_HUECO = 130, 72, 8
PREGUNTA_ANCHO = 0.6   # lo que ocupa la pregunta del ancho de la ventana, como mucho
# Las líneas de tele vieja, que van bajando: cada PERIODO píxeles, NEGRO de ellos en negro y el
# resto con LUZ (gris, sin color)
PERIODO, NEGRO = 6, 3
LUZ = (13, 13, 13)
VELOCIDAD = 24         # píxeles por segundo que bajan (como las de VHS: ver lineas.py)
CALAVERA = AQUI / "calavera.png"
CALAVERA_LADO = 0.97 * 624 / 478  # el corro de estrellas ocupa el 97 % de la mitad derecha de la
                                  # ventana; lo que se desvanece por fuera, algo más

FUERZA_CALAVERA = (18, 6)  # la de sus glitches: lo que se van las franjas y los colores, en píxeles
# Cómo aparece, fotograma a fotograma: roto, y con fogonazo (True) o sin él
ENTRADA_CALAVERA = (True, False, True, False, False, False)
CADA_CALAVERA = (1.2, 3.0)     # segundos entre uno y otro, al azar


def _lineas(ancho, alto):
    columna = Image.new("RGB", (1, alto))
    columna.putdata([(0, 0, 0) if y % PERIODO < NEGRO else LUZ for y in range(alto)])
    return columna.resize((ancho, alto), Image.NEAREST)


def _sin_marco(ventana):
    """Que el escritorio no le ponga barra de título, pero la siga tratando como una ventana más
    (con overrideredirect iría por encima de todos los programas)."""
    x = C.CDLL("libX11.so.6")
    x.XOpenDisplay.restype = C.c_void_p
    x.XInternAtom.restype = C.c_ulong
    x.XInternAtom.argtypes = [C.c_void_p, C.c_char_p, C.c_int]
    x.XChangeProperty.argtypes = [C.c_void_p, C.c_ulong, C.c_ulong, C.c_ulong, C.c_int, C.c_int,
                                  C.c_void_p, C.c_int]
    x.XQueryTree.argtypes = [C.c_void_p, C.c_ulong] + [C.c_void_p] * 4
    x.XFree.argtypes = x.XCloseDisplay.argtypes = [C.c_void_p]
    pantalla = x.XOpenDisplay(None)
    if not pantalla:
        raise OSError("sin X11")
    pista = x.XInternAtom(pantalla, b"_MOTIF_WM_HINTS", 0)
    valores = (C.c_ulong * 5)(2, 0, 0, 0, 0)  # 2: solo digo lo del marco; y es que no
    # Tk mete la suya en otra, que es la que mira el escritorio
    raiz, madre, hijas, n = C.c_ulong(), C.c_ulong(), C.c_void_p(), C.c_uint()
    x.XQueryTree(pantalla, ventana.winfo_id(), C.byref(raiz), C.byref(madre), C.byref(hijas), C.byref(n))
    if hijas:
        x.XFree(hijas)
    x.XChangeProperty(pantalla, madre.value, pista, pista, 32, 0, valores, 5)
    x.XCloseDisplay(pantalla)


def _sombra(ventana, opaco):
    """Pinta de negro una ventana de las que tienen transparencia propia (visual de 32 bits):
    tan opaca, en cada punto, como diga la imagen L. Tk no sabe; se le pone de fondo por X11."""
    x = C.CDLL("libX11.so.6")
    p, largo, n = C.c_void_p, C.c_ulong, C.c_uint
    for nombre, da, pide in (
            ("XOpenDisplay", p, [C.c_char_p]),
            ("XCreatePixmap", largo, [p, largo, n, n, n]),
            ("XCreateGC", p, [p, largo, largo, p]),
            ("XCreateImage", p, [p, p, n, C.c_int, C.c_int, p, n, n, C.c_int, C.c_int]),
            ("XPutImage", C.c_int, [p, largo, p, p, C.c_int, C.c_int, C.c_int, C.c_int, n, n]),
            ("XSetWindowBackgroundPixmap", C.c_int, [p, largo, largo]),
            ("XClearWindow", C.c_int, [p, largo]), ("XFreePixmap", C.c_int, [p, largo]),
            ("XFreeGC", C.c_int, [p, p]), ("XFree", C.c_int, [p]), ("XCloseDisplay", C.c_int, [p])):
        funcion = getattr(x, nombre)
        funcion.restype, funcion.argtypes = da, pide
    pantalla = x.XOpenDisplay(None)
    if not pantalla:
        raise OSError("sin X11")
    ancho, alto = opaco.size
    nada = Image.new("L", opaco.size)
    datos = C.create_string_buffer(Image.merge("RGBA", (nada, nada, nada, opaco)).tobytes())
    ident = ventana.winfo_id()
    dibujo = x.XCreatePixmap(pantalla, ident, ancho, alto, 32)
    pincel = x.XCreateGC(pantalla, dibujo, 0, None)
    imagen = x.XCreateImage(pantalla, None, 32, 2, 0, C.cast(datos, p), ancho, alto, 32, 0)
    x.XPutImage(pantalla, dibujo, pincel, imagen, 0, 0, 0, 0, ancho, alto)
    x.XSetWindowBackgroundPixmap(pantalla, ident, dibujo)
    x.XClearWindow(pantalla, ident)
    x.XFree(imagen)  # los datos son de Python
    x.XFreeGC(pantalla, pincel)
    x.XFreePixmap(pantalla, dibujo)
    x.XCloseDisplay(pantalla)


def _fogonazo(imagen):
    """La imagen en blanco según lo que brille cada punto (su fondo es negro, no transparente:
    con la silueta saldría un círculo blanco)."""
    rojo, verde, azul, opaco = imagen.split()
    brillo = ImageChops.lighter(ImageChops.lighter(rojo, verde), azul).point(lambda v: min(255, v * 3))
    return Image.merge("RGBA", (brillo, brillo, brillo, opaco))


class TironesCalavera(Tirones):
    """Los fallos de la calavera: más seguidos que los de los cuadros, pero más flojos
    y sin fogonazos (menos al aparecer: ver entrar)."""

    cada = CADA_CALAVERA
    entrada = ()  # los fotogramas que le quedan de aparecer (ver ENTRADA_CALAVERA)

    def entrar(self):
        """Aparece, ya fallando y con fogonazos."""
        self.parar()
        if self.pendiente is not None:
            self.lienzo.after_cancel(self.pendiente)
        self.lienzo.itemconfigure(self.grupos[0][0], state="disabled")
        self.entrada = list(ENTRADA_CALAVERA)
        self._empezar(0)

    def _paso(self):
        if self.entrada and self.acaba is not None:  # que no acabe a medio aparecer
            self.acaba = max(self.acaba, time.monotonic() + 0.1)
        super()._paso()

    def _coger(self, grupo):
        super()._coger(grupo)
        if self.dibujo is not None:  # en su sitio: debajo de los cuadros
            self.lienzo.tag_lower(self.dibujo, grupo[0])

    def _cuadro(self):
        self.blancos = [False]  # nunca en blanco (ver _romper)
        if self.entrada:
            blanco = self.entrada.pop(0)
            rota = self._romper(self.imagen, *(3 * f for f in FUERZA_CALAVERA))
            return _fogonazo(rota) if blanco else rota
        return self._romper(self.imagen, *FUERZA_CALAVERA)


class Tutorial:
    """La ventana se hace la primera vez y luego se esconde y se vuelve a enseñar."""

    def __init__(self, suite, boton_neon, idiomas):
        """boton_neon e idiomas: las clases de los botones de la primera pantalla y de su botón
        de idioma (BotonNeon e Idiomas, en suite.py)."""
        self.suite, self.boton_neon, self.crear_idiomas = suite, boton_neon, idiomas
        self.idioma = idioma.actual  # el suyo: empieza con el de la suite, y cambiarlo no la toca
        self.negra = None       # lo que oscurece la ventana
        self.activo = self.saliendo = False
        self.vez = 0            # cambia al empezar y al acabar: para lo que se mueve de antes
        self.oscuro = 0         # de 0 a 100
        self.hechos, self.haciendo = {}, threading.Lock()  # las páginas ya hechas (ver _explicacion)
        self.pagina = 0         # la que se ve de su explicación
        self.marcos = []        # lo que tiene que ser opaco de ella
        self.viendo = None      # la herramienta que se ha elegido; None: los botones de todas
        self.seccion = None     # lo que se ve de ella (ver SECCIONES); None: los botones para elegirlo
        suite.bind("<Configure>", lambda ev: ev.widget is suite and self._colocar(), add="+")

    def _ventana(self, madre, **opciones):
        """Una ventana negra, sin marco y escondida, siempre justo por encima de madre."""
        ventana = tk.Toplevel(self.suite, **{"bg": "#000000", **opciones})
        ventana.withdraw()
        ventana.title("IBERUS")
        ventana.transient(madre)
        ventana.protocol("WM_DELETE_WINDOW", self.salir)
        ventana.bind("<Escape>", lambda _e: self.salir())
        ventana.update_idletasks()  # que exista ya, para quitarle el marco antes de enseñarla
        try:
            _sin_marco(ventana)
        except (OSError, AttributeError):
            pass
        return ventana

    def _crear(self):
        # Debajo de la negra, una placa opaca por cuadro: así detrás de ellos no se ve la suite.
        # Cada ventana va enganchada a la anterior, que es lo que las tiene en ese orden
        self.placas = []  # la de la pregunta, la de SALIR y la de los idiomas
        try:  # y otra para la calavera, que se desvanece por el borde como ella (ver _sombra)
            self.sombra = self._ventana(self.suite, bg="", visual="truecolor 32", colormap="new")
        except tk.TclError:
            self.sombra = None  # sin ella: se transparenta un poco
        for _ in range(3):
            self.placas.append(self._ventana(self.placas[-1] if self.placas else self.sombra or self.suite))
        self.negra = ventana = self._ventana(self.placas[-1])
        self.tele = tele = tk.Canvas(ventana, bg="#000000", bd=0, highlightthickness=0)
        tele.pack(fill="both", expand=True)
        self.lineas = tele.create_image(0, 0, anchor="nw", state="disabled")
        self.calavera = tele.create_image(0, 0, anchor="center", state="disabled")
        self.fotos = {}
        # (recuadro, letras) de cada cosa
        self.pregunta, self.salida = (
            (tele.create_rectangle(0, 0, 0, 0, fill="#000000", width=0),
             tele.create_image(0, 0, anchor="center", state="disabled")) for _ in range(2))
        self.botones = {  # nombre -> (recuadro, letras)
            nombre: (tele.create_rectangle(0, 0, 0, 0, fill="#000000", width=0),
                     tele.create_image(0, 0, anchor="center", state="disabled"))
            for columna in BOTONES for nombre in columna}
        self.secciones = {
            nombre: (tele.create_rectangle(0, 0, 0, 0, fill="#000000", width=0, state="hidden"),
                     tele.create_image(0, 0, anchor="center", state="hidden"))
            for nombre in SECCIONES}
        # La explicación de una: su nombre, donde la pregunta; el texto, y el botón de volver
        self.texto = tele.create_image(0, 0, anchor="nw", state="hidden")
        self.vuelta = (tele.create_rectangle(0, 0, 0, 0, fill="#000000", width=0, state="hidden"),
                       tele.create_image(0, 0, anchor="center", state="hidden"))
        self.hoja, *flechas = (  # el número de página y las flechas para pasarlas
            (tele.create_rectangle(0, 0, 0, 0, fill="#000000", width=0, state="hidden"),
             tele.create_image(0, 0, anchor="center", state="hidden")) for _ in range(3))
        self.flechas = dict(zip((-1, 1), flechas))
        # Arriba a la derecha, el botón de idioma; la medida se le pone en _poner
        self.medida = SimpleNamespace(escala=1, margen=MARGEN)
        self.idiomas = self.crear_idiomas(tele, [self.medida], self._elegir_idioma, arriba=True,
                                           actual=lambda: self.idioma)
        colocar = self.idiomas.colocar
        self.idiomas.colocar = lambda: (colocar(), self._poner_placas())  # al abrirse, crece la suya
        tele.tirones = Tirones(tele, None, self._grupos(),
                               self._quieto)
        self.tirones_calavera = TironesCalavera(tele, None, [(self.calavera,)], self._quieto)
        cuadros = [self.pregunta[0], self.salida[0], self.vuelta[0], self.idiomas.principal[0],
                   self.hoja[0], *(recuadro for recuadro, _l in self.flechas.values()),
                   *(recuadro for recuadro, _l in self.idiomas.lista.values()),
                   *(recuadro for recuadro, _l in self.secciones.values()),
                   *(recuadro for recuadro, _l in self.botones.values())]
        tele.rayas = Rayas(tele, [(c, c) for c in cuadros], se_puede=lambda: self.activo)
        try:
            tele.fuego = LineaFuego(tele)
        except (OSError, ValueError):
            pass
        self.boton_neon(tele, self.salida[0], (self.salida[1],), self.salir)
        self.boton_neon(tele, self.vuelta[0], (self.vuelta[1],), self._volver)
        for hacia, (recuadro, letras) in self.flechas.items():
            self.boton_neon(tele, recuadro, (letras,), lambda h=hacia: self._pasar(h))
        ventana.bind("<Left>", lambda _e: self._pasar(-1))
        ventana.bind("<Right>", lambda _e: self._pasar(1))
        for nombre, (recuadro, letras) in self.botones.items():
            self.boton_neon(tele, recuadro, (letras,), lambda n=nombre: self._elegir(n))
        for nombre, (recuadro, letras) in self.secciones.items():
            self.boton_neon(tele, recuadro, (letras,), lambda n=nombre: self._elegir(self.viendo, n))

    def _volver(self):
        """Un paso atrás: de la explicación a elegir cuál, y de ahí a las herramientas."""
        self._elegir(self.viendo if self.seccion else None)

    def _elegir(self, nombre, seccion=None):
        """Al pulsar el botón de una herramienta: se van todos y salen los de sus secciones, o su
        explicación si no tiene. Con seccion, la explicación de esa; con None, las herramientas."""
        if not self._quieto() or self.tele.tirones.todos_en_marcha:
            return
        # Dentro de la misma herramienta, su nombre y VOLVER se quedan como están
        fijos = (self.pregunta, self.vuelta) if nombre == self.viendo else ()

        def cambiar():
            if self.activo:
                self.viendo, self.seccion, self.pagina = nombre, seccion, 0
                self._ver()
                self._poner_carteles(*self.puesto[:2])
                self._poner_sombra()
        self.tele.tirones.todos(cambiar, en_medio=True, fotogramas=CAMBIO,
                                grupos=lambda: [g for g in self._los_que_cambian() if g not in fijos])

    def _pasar(self, hacia):
        """A la página de antes (-1) o a la de después (1)."""
        if (not self.viendo or not self._quieto() or self.tele.tirones.todos_en_marcha
                or not 0 <= self.pagina + hacia < len(self._paginas())):
            return

        def cambiar():
            if self.activo:
                self.pagina += hacia
                self._ver()
                self._poner_carteles(*self.puesto[:2])
                self._poner_sombra()
        self.tele.tirones.todos(cambiar, en_medio=True, fotogramas=CAMBIO,
                                grupos=lambda: [(self.texto,), *self._de_pasar()])

    def _paginas(self):
        return paginas(self.viendo, self.idioma, self.seccion) if self.seccion else []

    def _eligiendo(self):
        """Si toca elegir qué ver de la herramienta."""
        return bool(self.viendo and not self.seccion and paginas(self.viendo, self.idioma))

    def _de_pasar(self):
        """El número de página y las flechas que se ven: en la primera no hay atrás, ni en la
        última adelante."""
        cuantas = len(self._paginas())
        if cuantas < 2:
            return []
        return [self.hoja, *(f for hacia, f in self.flechas.items() if 0 <= self.pagina + hacia < cuantas)]

    def _los_que_cambian(self):
        """Lo que hay a la izquierda ahora mismo, que es lo que se va o viene."""
        if self._eligiendo():
            return [self.pregunta, *self.secciones.values(), self.vuelta]
        if self.viendo:
            return [self.pregunta, (self.texto,), self.vuelta, *self._de_pasar()]
        return [self.pregunta, *self.botones.values()]

    def _grupos(self):
        """Lo que falla de vez en cuando: todo lo que se ve menos el texto, que hay que leerlo."""
        return [self.salida, self.idiomas.principal,
                *(g for g in self._los_que_cambian() if g != (self.texto,))]

    def _ver(self):
        """Enseña los botones o la explicación, según lo que toque."""
        eligiendo = self._eligiendo()
        for ver, piezas in ((not self.viendo, self.botones.values()),
                            (eligiendo, self.secciones.values()), (self.viendo, (self.vuelta,)),
                            (self.viendo and not eligiendo, ((None, self.texto),)),
                            (False, (self.hoja, *self.flechas.values())), (True, self._de_pasar())):
            for recuadro, letras in piezas:
                if recuadro is not None:
                    self.tele.itemconfigure(recuadro, state="normal" if ver else "hidden")
                self.tele.itemconfigure(letras, state="disabled" if ver else "hidden")
        self.tele.tirones.grupos = self._grupos()

    def _ventanas(self):
        """Todas, de abajo arriba."""
        return [*([self.sombra] if self.sombra else []), *self.placas, self.negra]

    def _quieto(self):
        return self.activo and not self.saliendo and self.tele.winfo_viewable()

    def empezar(self):
        if self.activo:
            return
        self.idioma = idioma.actual
        if self.negra is None:
            self._crear()
        self.activo, self.saliendo = True, False
        self.vez += 1
        self.viendo = self.seccion = None
        self.tele.tirones.parar()
        self._ver()
        self.puesto = None  # el tamaño y el idioma con los que está hecho todo
        self._oscurecer(0)
        self._colocar()
        self.tele.itemconfigure(self.calavera, state="hidden")  # hasta que entre
        for ventana in self._ventanas():
            ventana.deiconify()
        self.negra.focus_force()  # para que llegue el Esc, y no a lo de debajo
        self._bajar_lineas(self.vez)
        self.suite._animar("tutorial", 0, OSCURO, self._oscurecer, self._entrar, DURA, True)

    def _entrar(self):
        """Ya oscuro: la pregunta entra fallando, como los botones al pasar el ratón, y la
        calavera aparece igual."""
        self.tele.tirones.al_pasar(self.pregunta[0])
        self.tirones_calavera.entrar()
        self.suite.after(700, self._preparar_texto)  # ya con todo quieto

    def _oscurecer(self, cuanto):
        self.oscuro = cuanto
        self.negra.attributes("-alpha", cuanto / 100)
        for placa in self._ventanas()[:-1]:  # a la vez, pero acaban opacas del todo
            placa.attributes("-alpha", min(1, cuanto / OSCURO))

    def _colocar(self):
        """Encima justo de la ventana de la suite."""
        if not self.activo:
            return
        s = self.suite
        ancho, alto = s.winfo_width(), s.winfo_height()
        self.negra.geometry(f"{ancho}x{alto}+{s.winfo_rootx()}+{s.winfo_rooty()}")
        if self.puesto != (ancho, alto, self.idioma):  # si no, solo se ha movido
            self.puesto = (ancho, alto, self.idioma)
            self._poner(ancho, alto)
        if self.sombra:
            self.sombra.geometry(f"{ancho}x{alto}+{s.winfo_rootx()}+{s.winfo_rooty()}")
        self._poner_placas()

    def _poner_placas(self):
        """Cada una, justo debajo de su cuadro (la de los idiomas, de los que estén a la vista)."""
        if not self.activo:
            return
        idiomas = [self.idiomas.principal[0]]
        if self.idiomas.abierto:
            idiomas += [r for c, (r, _l) in self.idiomas.lista.items() if c != self.idioma]
        for placa, cuadros in zip(self.placas, ([self.pregunta[0]], [self.salida[0]], idiomas)):
            esquinas = [self.tele.coords(c) for c in cuadros]
            x1, y1 = (round(min(e[i] for e in esquinas)) for i in (0, 1))
            x2, y2 = (round(max(e[i] for e in esquinas)) for i in (2, 3))
            placa.geometry(f"{max(1, x2 - x1)}x{max(1, y2 - y1)}"
                           f"+{self.suite.winfo_rootx() + x1}+{self.suite.winfo_rooty() + y1}")

    def _elegir_idioma(self, codigo):
        """Como en la primera pantalla: fallan todos los cuadros a la vez, y a mitad ya están
        en el idioma nuevo. Solo cambia el tutorial: la suite se queda en el suyo."""
        if codigo != self.idioma:
            def cambiar():
                if not self.activo:
                    return
                self.idioma = codigo
                ancho, alto, _ = self.puesto
                self.puesto = (ancho, alto, codigo)
                self._poner_carteles(ancho, alto)
                self._poner_sombra()  # los cuadros cambian de ancho
            self.tele.tirones.todos(cambiar, en_medio=True, grupos=lambda: [
                self.salida, self.idiomas.principal, *self._los_que_cambian()])

    def _foto(self, dibujo, imagen):
        self.fotos[dibujo] = ImageTk.PhotoImage(imagen, master=self.tele)
        self.tele.itemconfigure(dibujo, image=self.fotos[dibujo])

    def _poner(self, ancho, alto):
        """Todo, a la medida de la ventana."""
        self.tele.tirones.parar()
        self.tirones_calavera.parar()
        # Un poco más altas que la ventana: es lo que bajan antes de volver a empezar
        self._foto(self.lineas, _lineas(ancho, alto + PERIODO))
        # La calavera, en el centro de la mitad derecha
        lado = round(min(ancho / 2, alto) * CALAVERA_LADO)
        self.opaco = Image.new("L", (ancho, alto))
        try:
            with Image.open(CALAVERA) as imagen:
                calavera = imagen.convert("RGBA").resize((lado, lado), Image.LANCZOS)
            self._foto(self.calavera, calavera)
            # Su sombra, sin lo que se saldría de la ventana
            self.opaco.paste(calavera.getchannel("A"), (round(ancho * 0.75) - lado // 2, alto // 2 - lado // 2))
        except OSError:
            pass  # sin ella
        self.tele.coords(self.calavera, round(ancho * 0.75), alto // 2)
        self._poner_carteles(ancho, alto)
        self._poner_sombra()

    def _poner_sombra(self):
        """Detrás de la calavera y de los botones que se ven, para que no se transparenten."""
        if not self.sombra:
            return
        opaco = self.opaco.copy()
        pintar = ImageDraw.Draw(opaco)
        # La pregunta tiene su placa, y el texto no lleva cuadro
        cuadros = [g[0] for g in self._los_que_cambian() if g not in (self.pregunta, (self.texto,))]
        for x1, y1, x2, y2 in [*(self.tele.coords(r) for r in cuadros),
                               *(self.marcos if self.viendo and not self._eligiendo() else ())]:
            pintar.rectangle((x1, y1, x2 - 1, y2 - 1), fill=255)
        _sombra(self.sombra, opaco)

    def _poner_carteles(self, ancho, alto):
        escala = alto / ALTO_REFERENCIA
        # La pregunta, arriba a la izquierda; y SALIR, abajo a la derecha
        self._cartel(self.pregunta, f"ayuda/{self.viendo}" if self.viendo else "pregunta", escala, ancho * PREGUNTA_ANCHO,
                     lambda w, h: (MARGEN * escala, MARGEN * escala))
        self._cartel(self.salida, "salir", escala, ancho / 4,
                     lambda w, h: (ancho - MARGEN * escala - w, alto - MARGEN * escala - h))
        self.medida.escala, self.medida.margen = escala, round(MARGEN * escala)
        self.idiomas.colocar()
        if self._eligiendo():
            self._poner_secciones(ancho, alto, escala)
        elif self.viendo:
            self._poner_explicacion(ancho, alto, escala)
        else:
            self._poner_botones(ancho, alto, escala)
        self._poner_placas()

    def _preparar_texto(self):
        """Cada página tarda unas décimas en hacerse: de fondo, las que se pueden pedir ahora."""
        if not self.activo:
            return
        if self._eligiendo():
            cuales = [(self.viendo, 0, seccion) for seccion in SECCIONES]
        elif self.viendo:
            cuales = [(self.viendo, self.pagina + h, self.seccion) for h in (1, -1)
                      if 0 <= self.pagina + h < len(self._paginas())]
        else:
            cuales = [(nombre, 0) for nombre in self.botones]
        hacer = [self._explicacion(*self.puesto[:2], *cual)[0] for cual in cuales]
        threading.Thread(target=lambda: [h() for h in hacer], daemon=True).start()

    def _explicacion(self, ancho, alto, nombre, n, seccion=None):
        """Pone VOLVER en su sitio y devuelve la función que hace la página n de esa herramienta
        (ver laminas.pagina), que se acuerda de las últimas, y su esquina."""
        escala = alto / ALTO_REFERENCIA
        margen = MARGEN * escala
        self._poner_vuelta(ancho, alto, escala)
        arriba, abajo = EXPLICACION_DESDE * escala, self.tele.coords(self.vuelta[0])[1] - margen * 0.7
        # Con el brillo dentro del borde de los cuadros negros, no asomando por la izquierda
        izquierda = margen + TEXTO_LETRA * 0.3 * escala
        # Por la derecha, sin tocar el círculo de la calavera, ni lo que se desvanece de él
        radio = min(ancho / 2, alto) * CALAVERA_LADO / 2 + TEXTO_AIRE * escala

        def libre(y1, y2):
            lejos = max(0, arriba + y1 - alto / 2, alto / 2 - arriba - y2)  # del centro, en vertical
            return ancho * 0.75 - math.sqrt(max(0, radio ** 2 - lejos ** 2)) - izquierda
        suyas = paginas(nombre, self.idioma, seccion)
        habla = self.idioma
        clave = (nombre, seccion, n, self.idioma, ancho, alto, abajo)

        def hacer():
            with self.haciendo:  # si ya se está haciendo de fondo, la espera
                if clave not in self.hechos:
                    while len(self.hechos) >= 16:
                        del self.hechos[next(iter(self.hechos))]
                    self.hechos[clave] = (
                        laminas.pagina(suyas[n], habla, escala, abajo - arriba, libre))
                return self.hechos[clave]
        return hacer, izquierda, arriba

    def _poner_explicacion(self, ancho, alto, escala):
        hacer, izquierda, arriba = self._explicacion(
            ancho, alto, self.viendo, self.pagina, self.seccion)
        imagen, aire, marcos = hacer()
        self._foto(self.texto, imagen)
        izquierda, arriba = round(izquierda), round(arriba)
        self.tele.coords(self.texto, izquierda - aire, arriba - aire)
        self.marcos = [(izquierda + x1, arriba + y1, izquierda + x2, arriba + y2) for x1, y1, x2, y2 in marcos]
        # Las flechas y el número, a la derecha de VOLVER y de su alto
        cuantas = len(self._paginas())
        if cuantas > 1:
            _x, y1, x, y2 = self.tele.coords(self.vuelta[0])
            hueco = PAGINA_HUECO * escala
            x += 3 * hueco
            rotulo = laminas.rotulo(f"{self.pagina + 1}/{cuantas}", round(PAGINA_LETRA * escala))
            for (recuadro, letras), w, imagen in (
                    (self.flechas[-1], FLECHA_ANCHO * escala, laminas.flecha(round(34 * escala), -1)),
                    (self.hoja, PAGINA_ANCHO * escala, rotulo),
                    (self.flechas[1], FLECHA_ANCHO * escala, laminas.flecha(round(34 * escala), 1))):
                if imagen.width > w:
                    imagen = imagen.resize((round(w), round(imagen.height * w / imagen.width)), Image.LANCZOS)
                self._foto(letras, imagen)
                self.tele.coords(recuadro, round(x), y1, round(x + w), y2)
                self.tele.coords(letras, round(x + w / 2), (y1 + y2) // 2)
                x += w + hueco
        self.suite.after(700, self._preparar_texto)  # las de al lado

    def _poner_vuelta(self, ancho, alto, escala):
        self._cartel(self.vuelta, "volver", escala, ancho / 4,
                     lambda w, h: (MARGEN * escala, alto - MARGEN * escala - h))

    def _poner_secciones(self, ancho, alto, escala):
        """Uno encima de otro, a media altura: con la misma letra y cada uno tan ancho como la suya."""
        self._poner_vuelta(ancho, alto, escala)
        margen, h, hueco = MARGEN * escala, round(BOTON_ALTO * escala), SECCION_HUECO * escala
        imagenes = {}
        for nombre in self.secciones:
            with Image.open(AQUI / "ayuda" / f"{nombre}_{self.idioma}.png") as imagen:
                imagenes[nombre] = imagen.convert("RGBA")
        sobra = 2 * (AIRE - BRILLO)  # de la imagen al recuadro (ver _cartel)
        letra = min(escala, (ancho * BOTONES_HASTA - margen) / (max(i.width for i in imagenes.values()) + sobra))
        y = alto / 2 - (len(imagenes) * (h + hueco) - hueco) / 2
        for nombre, imagen in imagenes.items():
            recuadro, letras = self.secciones[nombre]
            w = (imagen.width + sobra) * letra
            self._foto(letras, imagen.resize((round(imagen.width * letra), round(imagen.height * letra)),
                                             Image.LANCZOS))
            self.tele.coords(recuadro, round(margen), round(y), round(margen + w), round(y) + h)
            self.tele.coords(letras, round(margen + w / 2), round(y) + h // 2)
            y += h + hueco
        self.suite.after(700, self._preparar_texto)

    def _poner_botones(self, ancho, alto, escala):
        """Todos igual de grandes, y con la letra del mismo tamaño: la que le quepa al más largo."""
        margen, hueco = MARGEN * escala, BOTON_HUECO * escala
        w = round((ancho * BOTONES_HASTA - margen - hueco) / 2)
        h = round(BOTON_ALTO * escala)
        imagenes = {}
        for nombre in self.botones:
            archivo = AQUI / "ayuda" / f"{nombre}_{self.idioma}.png"
            with Image.open(archivo) as imagen:
                imagenes[nombre] = imagen.convert("RGBA")
        # El brillo no cuenta; y como mucho, algo más pequeña que la de SALIR
        letra = min(0.75 * escala, (w - 2 * AIRE * escala)
                    / (max(i.width for i in imagenes.values()) - 2 * BRILLO))
        for i, columna in enumerate(BOTONES):
            paso = (alto - margen - h - BOTONES_DESDE * escala) / (max(map(len, BOTONES)) - 1)
            for j, nombre in enumerate(columna):
                recuadro, letras = self.botones[nombre]
                x, y = round(margen + i * (w + hueco)), round(BOTONES_DESDE * escala + j * paso)
                imagen = imagenes[nombre]
                self._foto(letras, imagen.resize((round(imagen.width * letra), round(imagen.height * letra)),
                                                 Image.LANCZOS))
                self.tele.coords(recuadro, x, y, x + w, y + h)
                self.tele.coords(letras, x + w // 2, y + h // 2)

    def _cartel(self, cual, nombre, escala, ancho_maximo, donde):
        """Las letras (nombre_XX.png, según el idioma) sobre su recuadro negro."""
        recuadro, letras = cual
        extra = 2 * (AIRE - BRILLO)  # del tamaño de la imagen al del recuadro
        archivo = AQUI / f"{nombre}_{self.idioma}.png"
        with Image.open(archivo if archivo.exists() else AQUI / f"{nombre}_es.png") as imagen:
            if self.viendo and cual is self.pregunta:  # las de ayuda/ traen aire arriba y abajo
                _x, y1, _x, y2 = imagen.getchannel("A").getbbox()
                imagen = imagen.crop((0, max(0, y1 - 8), imagen.width, min(imagen.height, y2 + 8)))
            escala = min(escala, ancho_maximo / (imagen.width + extra))
            self._foto(letras, imagen.convert("RGBA").resize(
                (round(imagen.width * escala), round(imagen.height * escala)), Image.LANCZOS))
            w, h = round((imagen.width + extra) * escala), round((imagen.height + extra) * escala)
        x, y = (round(n) for n in donde(w, h))
        self.tele.coords(recuadro, x, y, x + w, y + h)
        self.tele.coords(letras, x + w // 2, y + h // 2)

    def _bajar_lineas(self, vez):
        if self.vez != vez:
            return  # se ha salido
        self.tele.coords(self.lineas, 0, int(time.monotonic() * VELOCIDAD) % PERIODO - PERIODO)
        self.suite.after(round(1000 / VELOCIDAD), self._bajar_lineas, vez)

    def salir(self):
        """Vuelve la luz, y fuera."""
        if not self.activo or self.saliendo:
            return
        self.saliendo = True
        self.idiomas.cerrar()
        self.suite._animar("tutorial", self.oscuro, 0, self._oscurecer, self._quitar, DURA, True)

    def _quitar(self):
        self.activo = False
        self.vez += 1
        self.tele.tirones.parar()
        self.tirones_calavera.parar()
        if getattr(self.tele, "fuego", None) is not None:
            self.tele.fuego.apagar_todo()
        for ventana in reversed(self._ventanas()):
            ventana.withdraw()
        self.suite.focus_force()
