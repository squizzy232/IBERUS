"""La animación de arranque, dibujada directamente sobre el escritorio: sin ventana ni fondo.

Tk no sabe hacer ventanas con transparencia por píxeles, así que se usa Xlib a pelo (con
ctypes): una ventana de 32 bits, sin marco, que no recibe clics y donde solo se ve el dibujo.
Los fotogramas están en intro.zip, el color y la opacidad aparte.

Va por el reloj: si el ordenador va apurado se salta alguno, pero no se alarga.
"""
import ctypes as C
import io
import math
import random
import shutil
import subprocess
import time
import zipfile
from pathlib import Path

from PIL import Image, ImageChops

from lineas import rayar

FOTOGRAMAS = Path(__file__).resolve().parent / "intro.zip"
SONIDO = Path(__file__).resolve().parent / "IBERUS-apertura.wav"
# Con qué se reproduce: el primero que haya (PipeWire, PulseAudio, ALSA o ffmpeg)
REPRODUCTORES = (("pw-play", "--latency", "20ms"), ("paplay", "--latency-msec=20"), ("aplay", "-q"),
                 ("ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"))
TARDA_SONIDO = 0.03              # segundos desde que se lanza hasta que suena
POR_SEGUNDO = 60
# El vídeo: hasta FORMADA la bola se está formando, y eso va RAPIDO veces más deprisa;
# luego, ya formada, gira QUIETA segundos (el resto del vídeo no se ve) y llega el glitch
FORMADA = 126                    # fotograma en que la bola acaba de formarse
RAPIDO = 1.6
QUIETA = 0.6
TIRON = 0.42                     # segundos de glitch fuerte entre el vídeo y el vuelo
TIRON_PASO = 1 / 30              # cada cuánto cambia el destrozo (como un vídeo a 30)
VUELO = 1.1                      # segundos que tarda el logo en llegar a su sitio
LOGO_VIDEO = (114, 30, 732)      # la bola en el vídeo: x, y y lo que mide de ancho el fuego
LOGO_SUITE = (648, 528, 60)      # en logo_grande.zip: el ancho total, el del fuego y dónde empieza
RELEVO = 0.2                     # segundos en dejar paso al logo de la suite, ya encima de él
_P, _U, _I, _UI = C.c_void_p, C.c_ulong, C.c_int, C.c_uint


class _Visual(C.Structure):
    _fields_ = [("visual", _P), ("id", _U), ("pantalla", _I), ("bits", _I), ("clase", _I),
                ("rojo", _U), ("verde", _U), ("azul", _U), ("colores", _I), ("por_color", _I)]


class _Atributos(C.Structure):
    _fields_ = [("fondo", _U), ("color_fondo", _U), ("borde", _U), ("color_borde", _U),
                ("gravedad", _I), ("gravedad_v", _I), ("guardar", _I), ("planos", _U),
                ("pixel", _U), ("guardar_debajo", _I), ("eventos", C.c_long), ("no_pasar", C.c_long),
                ("sin_gestor", _I), ("colores", _U), ("cursor", _U)]


class _Imagen(C.Structure):  # solo el principio de XImage, que es lo que se usa
    _fields_ = [("ancho", _I), ("alto", _I), ("xoffset", _I), ("formato", _I), ("datos", _P)]


class _Lamina:
    """La ventana transparente. Los fotogramas van en BGRA, con el color ya multiplicado."""

    def __init__(self, ancho, alto):
        self.x = x = C.CDLL("libX11.so.6")
        self.formas = C.CDLL("libXfixes.so.3")
        for nombre, devuelve, recibe in (
                ("XOpenDisplay", _P, [_P]), ("XDefaultScreen", _I, [_P]), ("XDefaultRootWindow", _U, [_P]),
                ("XMatchVisualInfo", _I, [_P, _I, _I, _I, _P]), ("XCreateColormap", _U, [_P, _U, _P, _I]),
                ("XCreateWindow", _U, [_P, _U, _I, _I, _UI, _UI, _UI, _I, _UI, _P, _U, _P]),
                ("XCreateGC", _P, [_P, _U, _U, _P]), ("XInternAtom", _U, [_P, C.c_char_p, _I]),
                ("XCreateImage", C.POINTER(_Imagen), [_P, _P, _UI, _I, _I, _P, _UI, _UI, _I, _I]),
                ("XPutImage", _I, [_P, _U, _P, _P, _I, _I, _I, _I, _UI, _UI]),
                ("XMapRaised", _I, [_P, _U]), ("XMoveWindow", _I, [_P, _U, _I, _I]),
                ("XDestroyWindow", _I, [_P, _U]), ("XFree", _I, [_P]), ("XCloseDisplay", _I, [_P]), ("XFlush", _I, [_P]),
                ("XChangeProperty", _I, [_P, _U, _U, _U, _I, _I, _P, _I])):
            funcion = getattr(x, nombre)
            funcion.restype, funcion.argtypes = devuelve, recibe
        self.d = x.XOpenDisplay(None)
        if not self.d:
            raise OSError("no hay pantalla de X")
        self.ancho, self.alto = ancho, alto
        self.pintado = None  # dónde está lo último que se ha dibujado (ver dibujar)
        raiz, info = x.XDefaultRootWindow(self.d), _Visual()
        if not x.XMatchVisualInfo(self.d, x.XDefaultScreen(self.d), 32, 4, C.byref(info)):
            x.XCloseDisplay(self.d)
            raise OSError("la pantalla no admite transparencia")
        atributos = _Atributos(sin_gestor=1, colores=x.XCreateColormap(self.d, raiz, info.visual, 0))
        # CWBackPixel | CWBorderPixel | CWOverrideRedirect | CWColormap
        self.ventana = x.XCreateWindow(self.d, raiz, 0, 0, ancho, alto, 0, 32, 1, info.visual,
                                       (1 << 1) | (1 << 3) | (1 << 9) | (1 << 13), C.byref(atributos))
        self.lapiz = x.XCreateGC(self.d, self.ventana, 0, None)
        self.datos = C.create_string_buffer(ancho * alto * 4)
        self.visual = info.visual
        # Que los clics la atraviesen
        self.formas.XFixesCreateRegion.restype = _U
        self.formas.XFixesCreateRegion.argtypes = [_P, _P, _I]
        self.formas.XFixesSetWindowShapeRegion.argtypes = [_P, _U, _I, _I, _I, _U]
        self.atravesar(self.ventana, True)

    def atravesar(self, ventana, si):
        """Que los clics atraviesen esa ventana (su zona sensible, vacía), o que vuelvan a
        llegarle. 2: ShapeInput."""
        zona = self.formas.XFixesCreateRegion(self.d, None, 0) if si else 0
        self.formas.XFixesSetWindowShapeRegion(self.d, ventana, 2, 0, 0, zona)
        self.x.XFlush(self.d)

    def madre(self, ventana):
        """Tk mete sus ventanas en otra, que es la que conoce el escritorio."""
        raiz, madre, hijas, n = _U(), _U(), _P(), _UI()
        self.x.XQueryTree.argtypes = [_P, _U] + [_P] * 4
        bien = self.x.XQueryTree(self.d, ventana, C.byref(raiz), C.byref(madre), C.byref(hijas), C.byref(n))
        if bien and hijas:
            self.x.XFree(hijas)
        return madre.value if bien and madre.value != raiz.value else ventana

    def mostrar(self, x, y):
        self.x.XMoveWindow(self.d, self.ventana, x, y)
        self.x.XMapRaised(self.d, self.ventana)
        self.x.XMoveWindow(self.d, self.ventana, x, y)

    def pintar(self, bgra, x, y, ancho, alto):
        """Pone esos píxeles en ese sitio (de una vez: no se ve a medias)."""
        C.memmove(self.datos, bgra, len(bgra))
        imagen = self.x.XCreateImage(self.d, self.visual, 32, 2, 0, None, ancho, alto, 32, 0)
        imagen.contents.datos = C.cast(self.datos, _P)
        self.x.XPutImage(self.d, self.ventana, self.lapiz, imagen, 0, 0, x, y, ancho, alto)
        self.x.XFlush(self.d)
        self.x.XFree(imagen)  # solo la descripción: los píxeles son nuestros

    def dibujar(self, imagen, x, y, tamano):
        """Pone la imagen (en BGRA ya multiplicado) a ese tamaño y con la esquina en (x, y),
        que no tienen por qué ser píxeles enteros: así se mueve fino. Borra lo de antes."""
        ancho, alto = imagen.size
        x1, y1 = max(0, math.ceil(x)), max(0, math.ceil(y))
        x2 = min(self.ancho, math.floor(x + ancho * tamano))
        y2 = min(self.alto, math.floor(y + alto * tamano))
        trozo = imagen.resize((x2 - x1, y2 - y1), Image.BILINEAR, box=(
            (x1 - x) / tamano, (y1 - y) / tamano,
            min(ancho, (x2 - x) / tamano), min(alto, (y2 - y) / tamano)))
        antes = self.pintado or (x1, y1, x2, y2)
        a, b = min(x1, antes[0]), min(y1, antes[1])
        c, d = max(x2, antes[2]), max(y2, antes[3])
        trozo = rayar(trozo, y1)  # las líneas de VHS, en su sitio de la pantalla
        todo = Image.new("RGBA", (c - a, d - b))
        todo.paste(trozo, (x1 - a, y1 - b))
        self.pintar(todo.tobytes(), a, b, c - a, d - b)
        self.pintado = (x1, y1, x2, y2)

    def opacidad(self, parte):
        valor = _U(round(0xFFFFFFFF * parte))
        self.x.XChangeProperty(self.d, self.ventana, self.x.XInternAtom(self.d, b"_NET_WM_WINDOW_OPACITY", 0),
                               6, 32, 0, C.byref(valor), 1)  # 6: CARDINAL
        self.x.XFlush(self.d)

    def cerrar(self):
        self.x.XDestroyWindow(self.d, self.ventana)
        self.x.XCloseDisplay(self.d)


def _romper(imagen, fuerza=1.0):
    """Un fotograma de glitch de imagen (BGRA con la transparencia ya multiplicada, como
    los del vídeo): franjas movidas, el rojo y el azul separados, a veces todo desplazado
    o en blanco. fuerza: de 0 a 1."""
    ancho, alto = imagen.size
    azar = random.random
    if azar() < 0.12:  # un destello: la silueta, toda blanca
        opaco = imagen.getchannel("A")
        return Image.merge("RGBA", (opaco, opaco, opaco, opaco))
    rota = imagen.copy()
    if azar() < 0.3:  # la imagen entera da un salto
        rota = ImageChops.offset(rota, round((azar() - 0.5) * ancho * 0.12 * fuerza),
                                 round((azar() - 0.5) * alto * 0.05 * fuerza))
    for _ in range(random.randint(5, 11)):
        y, grueso = random.randrange(alto), round(alto * random.uniform(0.02, 0.12)) + 1
        franja = rota.crop((0, y, ancho, min(alto, y + grueso)))
        rota.paste(ImageChops.offset(franja, round((azar() - 0.5) * ancho * 0.25 * fuerza), 0),
                   (0, y))
    corrido = round(ancho * random.uniform(0.008, 0.025) * fuerza) * random.choice((-1, 1))
    azul, verde, rojo, opaco = rota.split()
    rojo, opaco_r = (ImageChops.offset(c, corrido, 0) for c in (rojo, opaco))
    azul, opaco_a = (ImageChops.offset(c, -corrido, 0) for c in (azul, opaco))
    return Image.merge("RGBA", (azul, verde, rojo,
                                ImageChops.lighter(opaco, ImageChops.lighter(opaco_r, opaco_a))))


class Intro:
    """Primero el vídeo, centrado donde está la ventana de la suite (que aún no se ve). Luego
    el logo, sin dejar de girar, vuela encogiendo hasta el suyo de la primera pantalla: lleva
    el mismo fotograma que él (suite.logo_n), así que al cambiar uno por otro no se nota."""

    def __init__(self, suite, al_volar, al_acabar):
        """al_volar(): ha acabado el vídeo y empieza el vuelo. al_acabar(entera): se acabó;
        entera es False si la han saltado."""
        self.suite, self.al_volar, self.al_acabar = suite, al_volar, al_acabar
        self.video, self.logos = [], {}  # (color, opacidad) en JPEG; los del logo, por su número
        with zipfile.ZipFile(FOTOGRAMAS) as z:
            nombres = sorted(z.namelist())
            for color, opacidad in zip(nombres[::2], nombres[1::2]):
                par = (z.read(color), z.read(opacidad))
                if color.startswith("v"):
                    self.logos[int(color[4:7])] = par
                    self.ultimo = getattr(self, "ultimo", int(color[4:7]))
                else:
                    self.video.append(par)
        self.ancho, self.alto = Image.open(io.BytesIO(self.video[0][0])).size
        self.n = -1
        self.sitio = self.lamina = self.logo = None
        self.acabada = False
        self.ventanas = ()
        self.sonido = None  # el programa que lo reproduce

    @staticmethod
    def _fotograma(par):
        color, opacidad = (Image.open(io.BytesIO(datos)) for datos in par)
        rojo, verde, azul = color.split()
        return Image.merge("RGBA", (azul, verde, rojo, opacidad))

    def empezar(self):
        """Cuando la ventana de la suite ya está colocada (y quieta)."""
        s = self.suite
        sitio = s.winfo_rootx(), s.winfo_rooty(), s.winfo_width(), s.winfo_height()
        if not s.winfo_viewable() or sitio != self.sitio:
            self.sitio = sitio
            s.after(60, self.empezar)
            return
        x, y, ancho, alto = sitio
        self.x, self.y = (ancho - self.ancho) // 2, (alto - self.alto) // 2  # dentro de la lámina
        # La lámina ocupa lo que la ventana, o más si el vídeo no cabe en ella
        izquierda, arriba = min(0, self.x), min(0, self.y)
        self.x, self.y = self.x - izquierda, self.y - arriba
        self.origen = x + izquierda, y + arriba
        try:
            self.lamina = _Lamina(max(ancho, self.ancho), max(alto, self.alto))
        except (OSError, AttributeError):
            self._fin(False)
            return
        # La ventana de la suite ya está ahí aunque no se vea: que no se quede con los clics
        self.ventanas = s.winfo_id(), self.lamina.madre(s.winfo_id())
        for ventana in self.ventanas:
            self.lamina.atravesar(ventana, True)
        self.lamina.mostrar(*self.origen)
        self._sonar()
        self.empieza = time.monotonic() + (TARDA_SONIDO if self.sonido else 0)
        self._paso()

    def _paso(self):
        if self.acabada:
            return
        n = self._que_fotograma(time.monotonic() - self.empieza)
        if n >= min(len(self.video), FORMADA + round(QUIETA * POR_SEGUNDO)):
            self.empieza = time.monotonic()
            self.quieta = self._fotograma(self.video[self.n])
            self._tiron()
            return
        if n != self.n:
            self.n = n
            self.lamina.pintar(rayar(self._fotograma(self.video[n]), self.y).tobytes(),
                               self.x, self.y, self.ancho, self.alto)
        self._luego(self._paso, self.empieza + self._cuando(n + 1))

    @staticmethod
    def _que_fotograma(segundos):
        """El fotograma que toca a esos segundos del principio (ver FORMADA y RAPIDO)."""
        formacion = FORMADA / (POR_SEGUNDO * RAPIDO)
        if segundos < formacion:
            return max(0, int(segundos * POR_SEGUNDO * RAPIDO))
        return FORMADA + int((segundos - formacion) * POR_SEGUNDO)

    @staticmethod
    def _cuando(n):
        """Al revés: en qué segundo empieza el fotograma n."""
        if n <= FORMADA:
            return n / (POR_SEGUNDO * RAPIDO)
        return FORMADA / (POR_SEGUNDO * RAPIDO) + (n - FORMADA) / POR_SEGUNDO

    def _tiron(self):
        """Antes de salir volando, la bola se rompe un momento: franjas que se van de lado,
        los colores separados, saltos y algún destello en blanco."""
        if self.acabada:
            return
        ahora = time.monotonic()
        if ahora - self.empieza >= TIRON:
            self.lamina.pintar(rayar(self.quieta, self.y).tobytes(), self.x, self.y, self.ancho,
                               self.alto)
            self.suite.logo_n = self.ultimo  # desde aquí, los dos logos van por el mismo
            self.empieza = time.monotonic()
            self.lamina.pintado = (self.x, self.y, self.x + self.ancho, self.y + self.alto)
            self.al_volar()
            self._volar()
            return
        rota = _romper(self.quieta, fuerza=1 - 0.5 * (ahora - self.empieza) / TIRON)
        self.lamina.pintar(rayar(rota, self.y).tobytes(), self.x, self.y, self.ancho, self.alto)
        self._luego(self._tiron, ahora + TIRON_PASO)

    def _sonar(self):
        for reproductor in REPRODUCTORES:
            if SONIDO.is_file() and shutil.which(reproductor[0]):
                try:
                    self.sonido = subprocess.Popen([*reproductor, str(SONIDO)], stdin=subprocess.DEVNULL,
                                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return
                except OSError:
                    continue  # a ver el siguiente; si no hay ninguno, en silencio

    def callar(self):
        if self.sonido is not None and self.sonido.poll() is None:
            self.sonido.terminate()

    def _luego(self, funcion, cuando):
        self.suite.after(max(1, round((cuando - time.monotonic()) * 1000)), funcion)

    def _volar(self):
        if self.acabada:
            return
        ahora = time.monotonic()
        parte = min(1, (ahora - self.empieza) / VUELO)
        hecho = parte ** 3 * (parte * (6 * parte - 15) + 10)  # arranca y frena muy suave
        # Dónde acaba: justo donde está dibujado el logo de la suite, y a su tamaño
        ancho, izquierda, arriba = self.suite.logo_grande.donde()
        escala = ancho / LOGO_SUITE[0]
        final = escala * LOGO_SUITE[1] / LOGO_VIDEO[2]
        dx = self.suite.winfo_rootx() - self.origen[0] + izquierda + LOGO_SUITE[2] * escala
        dy = self.suite.winfo_rooty() - self.origen[1] + arriba
        tamano = 1 + (final - 1) * hecho
        x = self.x + LOGO_VIDEO[0] + (dx - self.x - LOGO_VIDEO[0]) * hecho - LOGO_VIDEO[0] * tamano
        y = self.y + LOGO_VIDEO[1] + (dy - self.y - LOGO_VIDEO[1]) * hecho - LOGO_VIDEO[1] * tamano
        self._pintar_logo(x, y, tamano)
        if parte < 1:
            self._luego(self._volar, ahora + 1 / POR_SEGUNDO)
        else:
            self.final = x, y, tamano
            self.empieza = time.monotonic()
            self._fin(True)
            self._relevo()

    def _relevo(self):
        """Encima del logo de la suite, que ya está ahí debajo: se desvanece girando con él."""
        parte = min(1, (time.monotonic() - self.empieza) / RELEVO)
        self.lamina.opacidad(1 - parte)
        if parte < 1:
            self._pintar_logo(*self.final)
            self._luego(self._relevo, time.monotonic() + 1 / POR_SEGUNDO)
        else:
            self.lamina.cerrar()

    def _pintar_logo(self, x, y, tamano):
        n = self.suite.logo_n
        if self.logo is None or self.logo[0] != n and n in self.logos:
            self.logo = (n, self._fotograma(self.logos.get(n) or self.logos[self.ultimo]))
        self.lamina.dibujar(self.logo[1], x, y, tamano)

    def _fin(self, entera):
        self.acabada = True
        if self.lamina is not None:
            for ventana in self.ventanas:
                self.lamina.atravesar(ventana, False)
        self.al_acabar(entera)

    def saltar(self):
        if not self.acabada and self.lamina is not None:
            self.callar()
            self._fin(False)


class Vuelo:
    """El logo, yendo de la primera pantalla a la columna y al revés. Como en el arranque: se
    dibuja en una lámina transparente por encima de todo (del telón también), por el mismo
    fotograma que los dos logos de la suite, que mientras están escondidos."""

    def __init__(self, suite, fotogramas, dura):
        """fotogramas: los del logo grande, en WebP."""
        self.suite, self.fotogramas, self.dura = suite, fotogramas, dura
        self.lamina = _Lamina(suite.winfo_width(), suite.winfo_height())
        self.logo = None
        self.donde = None      # (x, y, tamaño) ahora mismo, en la ventana
        self.llegado = False   # ya está en su sitio, desvaneciéndose
        self.etapa = 0         # cambia en cada ir(): los pasos del viaje anterior se paran

    def ir(self, desde, hasta, espera, listo, al_salir, al_llegar):
        """Va de desde a hasta() (x, y, tamaño; se pregunta en cada paso). Si ya iba de camino a
        otro sitio, sale de donde esté. Al llegar espera a que listo() y llama a al_llegar(),
        que pone el logo de verdad; entonces la lámina se desvanece encima de él."""
        self.etapa += 1
        nueva = self.donde is None
        parada = nueva or self.llegado
        self.llegado = False
        self.desde = desde if nueva else self.donde
        self.hasta, self.listo, self.al_llegar = hasta, listo, al_llegar
        self.empieza = time.monotonic() + (espera if parada else 0)
        self.lamina.opacidad(1)
        if nueva:
            self._dibujar(*self.desde)
            self.lamina.mostrar(self.suite.winfo_rootx(), self.suite.winfo_rooty())
            self._dibujar(*self.desde)  # otra vez: lo de antes de salir no se guarda
        # Con la lámina ya en pantalla, fuera los de verdad
        self.suite.after(25, al_salir)
        self._paso(self.etapa)

    def _dibujar(self, x, y, tamano):
        n = self.suite.logo_n % len(self.fotogramas)
        if self.logo is None or self.logo[0] != n:
            rojo, verde, azul, opaco = Image.open(io.BytesIO(self.fotogramas[n])).convert("RGBa").split()
            self.logo = (n, Image.merge("RGBA", (azul, verde, rojo, opaco)))
        self.lamina.dibujar(self.logo[1], x, y, tamano)
        self.donde = (x, y, tamano)

    def _paso(self, etapa):
        if etapa != self.etapa:
            return
        ahora = time.monotonic()
        parte = max(0, min(1, (ahora - self.empieza) / self.dura))
        hecho = parte ** 3 * (parte * (6 * parte - 15) + 10)  # arranca y frena muy suave
        self._dibujar(*(a + (b - a) * hecho for a, b in zip(self.desde, self.hasta())))
        if parte == 1 and self.listo():
            self.llegado = True
            self.al_llegar()
            self._relevo(etapa, time.monotonic())
            return
        self._luego(self._paso, ahora, etapa)

    def _relevo(self, etapa, empieza):
        if etapa != self.etapa:
            return
        ahora = time.monotonic()
        parte = min(1, (ahora - empieza) / RELEVO)
        self.lamina.opacidad(1 - parte)
        if parte < 1:
            self._dibujar(*self.hasta())
            self._luego(self._relevo, ahora, etapa, empieza)
        else:
            self.cerrar()

    def _luego(self, funcion, ahora, *datos):
        self.suite.after(max(1, round((ahora + 1 / POR_SEGUNDO - time.monotonic()) * 1000)), funcion, *datos)

    def cerrar(self):
        self.etapa += 1
        self.lamina.cerrar()
        self.suite.vuelo = None
