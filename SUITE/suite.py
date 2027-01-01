"""PROTOTIPO de la suite OSINT: una sola ventana con todas las herramientas.

Al arrancar solo está la pantalla de inicio; con su botón sale, a la izquierda, el menú
(Inicio, con lo que hace cada herramienta, y las herramientas; pulsar el logo lleva a la
primera pantalla). Al abrir una, se mete
dentro de esta misma ventana (ver incrustar.py). Cada herramienta sigue
siendo su propio programa, sin cambiarle nada.
Usa el estilo de DATOS para que todo se vea igual.

Las herramientas también pueden avisar a la suite: tienen un canal (su número
está en la variable de entorno IBERUS_AVISOS) por el que mandan una línea JSON
por aviso: {"lista": true}, que lo manda incrustar.py cuando la herramienta ya se ve
(y se quita la pantalla de carga), y {"soltar": [rutas], "x": x, "y": y}, que lo manda
el Baúl al soltar un archivo fuera de él (x, y: punto de la pantalla). La suite se
lo da a lo que haya en ese punto: el panel lateral (la IA o el navegador) o la
herramienta abierta (al Tablón, por ejemplo).

Dos cosas van aparte de las herramientas y se quedan abiertas aunque cambies de
una a otra: el panel lateral (a la izquierda) y el cajón del Baúl (abajo).

Uso: python suite.py
"""
import json
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PROYECTOS = AQUI.parent
sys.path.append(str(PROYECTOS / "DATOS"))
import idioma  # noqa: E402  (antes de crear ninguna ventana: así todo sale traducido)
from estilo import (ACENTO, BORDE, FONDO, FUENTE, FUENTE_TITULO, GRIS, SUPERFICIE,  # noqa: E402
                    SUPERFICIE2, TEXTO, Boton, menu, mezclar, mostrar_menu)

import seleccion  # noqa: E402
import sonido  # noqa: E402
from actualizar import CARPETAS, Actualizador  # noqa: E402
from tareas import Tareas  # noqa: E402
from guia import CAPTURA, Guia  # noqa: E402

# Arrastrar archivos: al estar metidas aquí dentro, las herramientas no reciben
# lo que se suelta encima; lo recibe la suite y se lo pasa a la que esté abierta
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    VentanaBase = TkinterDnD.Tk
except ImportError:
    DND_FILES, VentanaBase = None, tk.Tk

try:
    from fondo import Fondo, LogoGrande, aro_logo, aro_neon, encoger  # el gif del inicio; necesita Pillow
except ImportError:
    Fondo = encoger = aro_logo = aro_neon = None
try:
    from intro import Intro, Vuelo  # la animación de arranque; también necesita Pillow
except ImportError:
    Intro = Vuelo = None

try:
    from glitch import Glitch, GlitchVentana, Tirones, TironesColumna  # cómo aparece la primera pantalla; también necesita Pillow
except ImportError:
    Glitch = GlitchVentana = None

try:
    from PIL import Image, ImageTk  # las letras del botón de idioma (ver Idiomas)
except ImportError:
    Image = ImageTk = None

try:
    from lineas import Rayas  # las líneas de VHS; también necesita Pillow
except ImportError:
    Rayas = None

try:
    from fuego import LineaFuego  # también necesita Pillow
except ImportError:
    LineaFuego = None

try:
    from captura import Captura  # también necesita Pillow
except ImportError:
    Captura = None
try:
    from tutorial import Tutorial  # también necesita Pillow
except ImportError:
    Tutorial = None

# (nombre, descripción, carpeta del programa o None si aún no existe).
# Ahora solo se ven en el menú de la izquierda las que tienen carpeta; la descripción
# y las que aún no existen se quedan apuntadas aquí (antes salían en tarjetas en el inicio).
HERRAMIENTAS = [
    ("Tablón", "Une imágenes, notas y archivos con flechas, como el corcho de un detective.", "DATOS"),
    ("Mutuals", "Saca los seguidores en común de un perfil a partir de capturas HAR.", "MUTUALS"),
    ("Metadatos", "Lee la fecha, el móvil y la ubicación GPS escondidos en una foto.", "METADATOS"),
    ("Fotogrametría", "Mide distancias, alturas y ángulos en una foto a partir de algo de medida conocida.", "FOTOGRAMETRIA"),
    ("Mapa", "Google Maps aquí dentro: busca sitios y míralos en satélite o con Street View.", "MAPA"),
    ("Informe PDF", "Convierte un tablón en un informe presentable para un cliente o un juzgado.", None),
    ("Rastrear", "Busca en qué webs existe un nombre de usuario.", "USUARIOS"),
    ("Correos", "Escribe un correo con asteriscos donde no sabes la letra.", "CORREOS"),
    ("Dorks", "Busca en qué publicaciones de Instagram sale un usuario.", "DORKS"),
]

# Lo del panel lateral va aparte: no en la zona de las herramientas, sino en un panel
# que se despliega al lado de la columna de la izquierda, con su botón de abajo.
# carpeta -> (botón, título del panel). Se enseña una cada vez; las demás siguen
# abiertas por detrás.
PANELES = {
    "REDES": ("REDES SOCIALES", "REDES SOCIALES"),  # Instagram, Twitter, YouTube o LinkedIn
    "NAVEGADOR": ("NAVEGADOR", "NAVEGADOR"),  # un Chromium para ir a cualquier web
    "KERMINAL": ("KERMINAL", ""),             # tu terminal con tu lista de comandos al lado
                                              # (sin título arriba: ya lleva el suyo)
    "IA": ("IA", "IA"),                       # Claude, ChatGPT o Gemini
}
# Los archivos de la suite, para arrastrarlos (al chat de la IA, por ejemplo): un
# cajón abajo que se queda abierto encima de cualquier herramienta (botón de la izquierda)
BAUL = "BAUL"
ALTO_CAJON = 236
ANCHO_MENU = 200
LOGO_FOTOGRAMA = (176, 168)  # ancho y alto de cada fotograma de logo.png (10 de brillo arriba y abajo)
LOGO_TEXTO = (100, 100)       # centro del nombre sobre la bola (x, y): más y, más abajo
LOGO_FRANJA = (78, 123)      # dónde empieza (la base de las llamas) y acaba la franja negra
SUELO_FOTOGRAMA = (200, 165)  # ancho y alto de cada fotograma de suelo.png
SUELO_VUELTA = 11.0           # segundos que tarda la luz en alejarse y volver
SUELO_NACE = (75, 1.7)        # suelo_nace.png: cuántos fotogramas son y segundos que duran
SOL_NACE = (200, 190)         # de cada fotograma de sol_nace.png, que van a 30 por segundo
SOL_NACE_Y = 45               # lo que sobresale su destello por encima del sol
SOL_LADO = 118                # de cada fotograma de sol.png
SOL_ASOMA = 58                # lo que sube por encima del fotograma de la rejilla
SOL_NACE_RAPIDO = 1.4        # el destello del sol al nacer, cuántas veces más rápido
SOL_VUELTA = 1.0              # segundos que duran sus fotogramas
LOGO_ARRIBA = 10             # su distancia al borde de arriba de la columna
LOGO_RAPIDO = 2.2      # con el ratón encima de la bola: la pausa, por esto (más de 1: más despacio)
LOGO_SALTO = 1         # ...y avanza de uno en uno
LOGO_SATURACION = 1.35  # ...y su color, un poco más saturado
LOGO_PAUSA = 60               # milisegundos entre fotogramas: los del gif del inicio, para ir a una
ANCHO_PANEL = 447         # al abrir la suite; luego se cambia arrastrando su borde derecho
ANCHO_PANEL_MINIMO = 280
ANCHO_INSTAGRAM = 788     # con Instagram en el panel (su web, para verse bien, pide 782 más el borde)
ANCHO_TERMINAL = 788      # con la terminal (su terminal y su lista de comandos, lado a lado)
ANCHO_ZONA_MINIMO = 360   # lo que se le deja siempre a la herramienta de la derecha


# La letra de la columna de la izquierda, la misma de los títulos
MENU_RAYITA = "#d36cff"  # la que va junto al botón marcado
LETRA_MENU = (FUENTE_TITULO, 10, "bold")


# La bola de carga: los 5 fotogramas de carga.png (a partir de ahí el giro se repite igual), ya
# sobre negro
CARGA_LADO = 180
CARGA_PAUSA = 33        # milisegundos entre fotogramas
CARTEL_MARGEN = 32      # del logo y los carteles del inicio a los bordes
CARTEL_AIRE = 22        # lo que sobresale el recuadro negro de los carteles, por los 4 lados
# El logo, las redes y el botón son un bloque: crece y encoge entero con la ventana, con las
# mismas distancias entre ellos. Sus medidas (estas y las de abajo) son para una ventana así
# de alta, la del tamaño con el que se abre la suite
ALTO_BLOQUE = 1000
LOGO_GRANDE = (528, 444)  # lo que mide el logo del inicio, sin contar su brillo
# Las redes sociales de la primera pantalla, de arriba abajo: (icono, texto, a dónde lleva).
# El icono y el texto son imágenes de redes/
REDES = (
    ("instagram", "texto_instagram", "https://www.instagram.com/squ1zzy232/"),
    ("github", "texto_github", "https://github.com/squizzy232"),
    ("youtube", "texto_youtube_1", "https://www.youtube.com/@squizzy_232"),
    ("youtube", "texto_youtube_2", "https://www.youtube.com/@squizzy232"),
)
RED_ANCHO = 478         # de todos los recuadros: lo justo para el texto más largo
RED_ALTO = 68           # de cada recuadro
# Los botones de la columna y los huecos de sus títulos: los de siempre, y cada vez más apretados
# (con la ventana baja: ver _apretar_columna). Con el último, SOPORTE cabe a la altura mínima
BOTON_RELLENO = (8, 7, 6, 5, 4, 3, 2, 1, 0)
SOPORTE_ALTO = 49  # el del letrero más alto
CATEGORIA_HUECO = ((16, 6), (14, 5), (11, 5), (9, 4), (7, 3), (5, 2), (4, 2), (3, 1), (2, 0))
RED_HUECO = 20          # entre uno y otro (que la línea de fuego no roce el de arriba)
RED_ICONO = 46          # del borde izquierdo al centro del icono
RED_TEXTO = 78          # ...y a la imagen del texto (las letras empiezan 14 más allá)
RED_ALTO_BOTON = 96    # el del botón, que va debajo, para centrarlos en el hueco
REDES_ALTO = len(REDES) * (RED_ALTO + RED_HUECO) - RED_HUECO
# Centradas en el hueco que queda entre el logo y el botón
REDES_ARRIBA = (CARTEL_MARGEN + LOGO_GRANDE[1] + ALTO_BLOQUE - CARTEL_MARGEN - RED_ALTO_BOTON - REDES_ALTO) / 2
CARTEL_BRILLO = 34      # lo que ocupa el brillo alrededor de las letras en sus imágenes
FONDO_INICIO = "Arcos-TFR-16x9.gif"
ANIMACION = 0.18       # segundos que tardan el cajón del baúl, el panel lateral y las barritas
FUNDIDO_IDA = 0.14     # segundos en irse a negro al cambiar de herramienta...
FUNDIDO_VUELTA = 0.22  # ...y en volver
FUNDIDO_BOLA = 0.1     # en aparecer la bola de carga, si la herramienta no estaba abierta
INTRO_FUNDIDO = 0.8     # en aparecer la ventana mientras el logo vuela a su sitio
INTRO_TOPE = 9000       # milisegundos: pase lo que pase, la ventana se ve
# Entre la primera pantalla y el resto, con calma y por pasos: se va a negro, se mueve el
# menú y aparece lo nuevo (ver Telon.fundir y _mover_menu)
CALMA_IDA = 0.28
CALMA_MENU = 0.36
CALMA_VUELTA = 0.45
# El logo, mientras tanto, va de un sitio al otro (ver _volar_logo)
VUELO_ESPERA = 0.1
FOGONAZO_ESPERA = 80  # milisegundos desde que se levanta el telón de INICIO hasta el fogonazo de sus llamas
FOGONAZO_DESDE_INICIO = 250  # lo mismo, viniendo de la primera pantalla (tarda más en verse)
GLITCH_ESPERA = 60   # milisegundos desde que llega el logo hasta que entra lo demás
MENU_APAGAR = 0.22     # al volver, primero desaparecen los botones; el logo sale después
MENU_ENCENDER = 0.45   # lo que tardan en aparecer, de arriba abajo, cuando llega el logo
MENU_ESCALON = 1.5     # cuánto se espera cada botón a los de arriba (0: todos a la vez)
VUELO_DURA = 0.85
NEON_ENCENDER = 0.09   # segundos que tarda el aro de los botones en encenderse...
NEON_APAGAR = 0.14     # ...y en apagarse
PESADAS = {"MAPA", "DRIVE", "guia"}  # cambiarlas de tamaño cuesta (un navegador dentro, o en INICIO
                            # todo crece y encoge): el cajón sube encima y se ajustan al final
PASO_MAXIMO = 0.02     # lo más que avanza una animación de una vez, en segundos
ESPERA_ACTUALIZAR = 9000  # milisegundos desde que se abre la suite: que no estorbe al arranque
ESPERA_VERSION = 90   # segundos: si una herramienta tarda más en actualizarse, se abre como estaba
ESPERA_CARGA = 10000  # milisegundos: si una herramienta no avisa, se quita su pantalla de carga


def _dentro(widget, x, y):
    """¿Está el punto (x, y) de la pantalla encima de widget?"""
    x1, y1 = widget.winfo_rootx(), widget.winfo_rooty()
    return x1 <= x < x1 + widget.winfo_width() and y1 <= y < y1 + widget.winfo_height()


class BotonMenu(Boton):
    """Los de la columna: con el morado de la bola y el fuego del logo, que va justo encima,
    y no con el de las herramientas, que tira más a azul."""
    MORADO, MORADO_ENCIMA = "#a42ade", "#b94bf0"

    def marcar(self, marcado):
        """Se enciende o se apaga fundiendo (unos 120 ms), no de golpe."""
        self.marcado = marcado
        self._pintar(suave=True)

    visto = 1  # de 0 (no se ve: del color de la columna) a 1

    def ver(self, visto):
        if visto != self.visto:
            self.visto = visto
            self._pintar()

    def _pintar(self, encima=False, suave=False):
        if self.visto == 1:
            super()._pintar(encima, suave)
            return
        # Apareciendo o desapareciendo: ni caso al ratón
        self._parar_fundido()
        tk.Label.configure(self, cursor="arrow", fg=mezclar(SUPERFICIE, TEXTO, self.visto), bg=mezclar(
            SUPERFICIE, self.MORADO if self.marcado else SUPERFICIE2, self.visto))


class BotonAccion(BotonMenu):
    """El que hace algo en vez de abrir una herramienta (la captura): sin relleno, con un
    borde fino morado y el texto centrado, para que no parezca una más de la lista."""

    def __init__(self, padre, texto, comando):
        super().__init__(padre, texto, comando, pady=6, bd=0, highlightthickness=1)
        self.configure(font=LETRA_MENU)

    def _pintar(self, encima=False, suave=False):
        if self.marcado:  # pulsado (el de tutorial): relleno de morado
            fondo = self.MORADO_ENCIMA if encima and self.visto == 1 else self.MORADO
            fondo = mezclar(SUPERFICIE, fondo, self.visto)
        else:
            fondo = mezclar(SUPERFICIE, self.MORADO, 0.35) if encima and self.visto == 1 else SUPERFICIE
        borde = mezclar(SUPERFICIE, self.MORADO, min(1, 0.5 + self.visto))  # la línea, ya encendida
        if suave:
            self._fundir(fondo)
        else:
            self._parar_fundido()
            tk.Label.configure(self, bg=fondo)
        tk.Label.configure(self, fg=mezclar(SUPERFICIE, TEXTO, self.visto), cursor="hand2",
                           highlightbackground=borde, highlightcolor=borde)


class BotonSonido(BotonAccion):
    """El altavoz, en la esquina de arriba a la izquierda de la columna: calla el zumbido de
    al pasar el ratón. El mismo que hay en la primera pantalla (ver Altavoz)."""
    LADO, SITIO, ICONO = 30, 8, 26  # del botón, su distancia a la esquina, y del dibujo

    def __init__(self, padre, comando):
        self.fotos = {}  # (archivo, de 0 a 10 cuánto se ve) -> imagen
        super().__init__(padre, "", comando)
        self.configure(padx=0, pady=0)
        self.refrescar()

    def refrescar(self):
        """El dibujo que toca: con el sonido puesto o quitado, y según lo que se vea el botón."""
        if self.visto == 0:
            self.place_forget()
            return
        if Image is None:
            self.configure(text="×" if sonido.mudo() else "♪")
        else:
            clave = "altavoz_no" if sonido.mudo() else "altavoz", round(self.visto * 10)
            if clave not in self.fotos:
                icono = Image.open(AQUI / "redes" / f"{clave[0]}.png").convert("RGBA")
                icono = icono.crop(icono.getchannel("A").point(lambda v: 255 if v > 90 else 0).getbbox())
                icono.thumbnail((self.ICONO, self.ICONO), Image.LANCZOS)
                icono.putalpha(icono.getchannel("A").point(lambda v: v * clave[1] // 10))
                self.fotos[clave] = ImageTk.PhotoImage(icono, master=self)
            self.configure(image=self.fotos[clave])
        self.place(x=self.SITIO, y=self.SITIO, width=self.LADO, height=self.LADO)
        self.lift()

    def ver(self, visto):
        super().ver(visto)
        self.refrescar()


class BotonNeon:
    """Convierte en botón un recuadro de un Canvas: al pasar el ratón se enciende poco a poco
    un aro de neón rosa a su alrededor, al salir se apaga, y al pulsarlo llama a funcion().
    Lo dibujado encima no cuenta para el ratón, que sus imágenes son más grandes que el
    recuadro (por el brillo)."""

    fuego = True  # al pasar el ratón, la línea de fuego encima (si el lienzo tiene)

    def __init__(self, lienzo, recuadro, encima, funcion, niveles=None, fuego=True):
        self.fuego = fuego
        """niveles: las imágenes del brillo, si no es el aro de un recuadro sino uno propio,
        del tamaño del lienzo entero."""
        self.lienzo, self.recuadro, self.funcion = lienzo, recuadro, funcion
        self.niveles = niveles
        self.encima = encima
        self.luz = 0         # de 0 (apagado) a 1
        self.destino = 0
        self.pendiente = None
        self.aro = lienzo.create_image(0, 0, anchor="center", state="hidden")
        for dibujo in encima:
            lienzo.itemconfigure(dibujo, state="disabled")
        lienzo.tag_bind(recuadro, "<Enter>", lambda _e: self._ir_a(1))
        lienzo.tag_bind(recuadro, "<Leave>", lambda _e: self._ir_a(0))
        lienzo.tag_bind(recuadro, "<Button-1>", lambda _e: self._pulsar())
        lienzo.bind("<Configure>", lambda _e: self._pintar(), add="+")

    def _pulsar(self):
        if self.fuego:  # los que suenan al pasar el ratón
            sonido.clic(self.lienzo)
        self._ir_a(0)
        self.funcion()

    def _ir_a(self, destino):
        self.lienzo.configure(cursor="hand2" if destino else "")
        tirones = getattr(self.lienzo, "tirones", None)  # al entrar, falla sí o sí
        if tirones is not None and destino:
            tirones.al_pasar(self.recuadro, suena=bool(self.fuego))
        rayas = getattr(self.lienzo, "rayas", None)  # y, tras el fallo, sin líneas: elegido
        if rayas is not None:
            if destino:
                fallo = tirones.acaba if tirones is not None and tirones.acaba else time.monotonic()
                rayas.quitar(self.recuadro, max(0.0, fallo - time.monotonic()))
            else:
                rayas.poner_de_nuevo(self.recuadro)
        hay_fuego = self.fuego() if callable(self.fuego) else self.fuego
        fuego = getattr(self.lienzo, "fuego", None) if hay_fuego else None  # la de encima
        if fuego is not None:
            caja = lambda: (lambda c: (c[0], c[1], c[2]))(self.lienzo.coords(self.recuadro))  # noqa: E731
            fuego.ver(self.recuadro, caja, bool(destino))
        self.destino, self.antes = destino, time.monotonic()
        if self.pendiente is None:
            self._paso()

    def _paso(self):
        self.pendiente = None
        ahora = time.monotonic()
        avance, self.antes = min(ahora - self.antes, PASO_MAXIMO), ahora
        if self.destino > self.luz:
            self.luz = min(1, self.luz + avance / NEON_ENCENDER)
        else:
            self.luz = max(0, self.luz - avance / NEON_APAGAR)
        self._pintar()
        if self.luz != self.destino:
            self.pendiente = self.lienzo.after(12, self._paso)

    def _pintar(self):
        if self.luz == 0:
            self.lienzo.itemconfigure(self.aro, state="hidden")
            return
        if self.niveles is None:
            x1, y1, x2, y2 = (round(n) for n in self.lienzo.coords(self.recuadro))
        else:
            x1, y1, x2, y2 = 0, 0, self.lienzo.winfo_width(), self.lienzo.winfo_height()
        if aro_neon is None:  # sin Pillow no hay brillo: una línea
            self.lienzo.itemconfigure(self.recuadro, outline="#D646F0",
                                      width=2 if self.destino else 0)
            return
        niveles = self.niveles or aro_neon(self.lienzo, x2 - x1, y2 - y1)
        # Suave al empezar y al acabar
        fuerza = self.luz * self.luz * (3 - 2 * self.luz)
        nivel = max(0, round(fuerza * len(niveles)) - 1)
        self.lienzo.coords(self.aro, (x1 + x2) // 2, (y1 + y2) // 2)
        self.lienzo.itemconfigure(self.aro, image=niveles[nivel], state="disabled")
        self.lienzo.tag_raise(self.aro)  # por encima de los recuadros de al lado...
        for dibujo in self.encima:
            self.lienzo.tag_raise(dibujo)  # ...pero sin teñir el logo ni las letras


class Cartel:
    """Una imagen sobre un recuadro negro, en una esquina de un Canvas: esquina es
    ("arriba" o "abajo", "izquierda" o "derecha"). Todos los del grupo (una lista) y el logo
    grande, que va arriba a la izquierda, llevan la misma escala y el mismo margen: crecen y
    encogen a la vez, con la ventana. brillo: lo que ocupa el resplandor
    en los bordes de la imagen (no cuenta). El panel lateral y el cajón del baúl tapan parte
    del Canvas: solo se cuenta con lo que queda a la vista (ver tapar)."""

    def __init__(self, lienzo, grupo, esquina, brillo=0):
        self.lienzo, self.grupo, self.esquina, self.brillo = lienzo, grupo, esquina, brillo
        grupo.append(self)
        self.ruta = self.entera = self.imagen = None
        self.escala, self.margen = 1, CARTEL_MARGEN
        self.tapado = (0, 0)  # píxeles tapados por la izquierda y por abajo
        self.recuadro = lienzo.create_rectangle(0, 0, 0, 0, fill="#000000", width=0)
        self.dibujo = lienzo.create_image(0, 0, anchor="center")
        lienzo.bind("<Configure>", self._colocar, add="+")

    def al_pulsar(self, funcion):
        BotonNeon(self.lienzo, self.recuadro, (self.dibujo,), funcion)

    def _tamano(self):
        """El del recuadro, sin encoger."""
        if self.entera is None:
            return 0, 0
        extra = 2 * (CARTEL_AIRE - self.brillo)  # del tamaño de la imagen al del recuadro
        return self.entera.width() + extra, self.entera.height() + extra

    def _escala(self, ancho_total, alto_total):
        """La del bloque entero, para que llene la ventana de arriba abajo (ver ALTO_BLOQUE).
        Si fuera tan estrecha que no cupiera a lo ancho, la que quepa."""
        escala = min(alto_total / ALTO_BLOQUE, ancho_total / (LOGO_GRANDE[0] + 2 * CARTEL_MARGEN))
        return max(0.05, escala)

    def poner(self, ruta):
        try:
            self.entera = self.imagen = tk.PhotoImage(master=self.lienzo, file=str(ruta))
        except tk.TclError:
            return  # sin la imagen, se queda la que hubiera
        self.ruta = ruta
        self.lienzo.itemconfigure(self.dibujo, image=self.imagen)
        self._colocar()

    def tapar(self, izquierda, abajo):
        self.tapado = (izquierda, abajo)
        self._colocar()

    def _colocar(self, _ev=None):
        if self.entera is None:
            return
        izquierda, abajo = self.tapado
        derecha, alto_total = self.lienzo.winfo_width(), self.lienzo.winfo_height() - abajo
        ancho_total = derecha - izquierda
        ancho, alto = self._tamano()
        escala = self._escala(ancho_total, alto_total)
        if encoger is None:
            escala = 1
        self.escala, self.margen = escala, round(CARTEL_MARGEN * escala)
        ancho_imagen = round(self.entera.width() * escala)
        if ancho_imagen != self.imagen.width():
            self.imagen = (self.entera if escala == 1
                           else encoger(self.lienzo, self.ruta, ancho_imagen))
            self.lienzo.itemconfigure(self.dibujo, image=self.imagen)
        ancho, alto = round(ancho * escala), round(alto * escala)
        vertical, horizontal = self.esquina
        x = izquierda + self.margen if horizontal == "izquierda" else derecha - self.margen - ancho
        y = self.margen if vertical == "arriba" else round((ALTO_BLOQUE - CARTEL_MARGEN) * escala) - alto
        self.lienzo.coords(self.recuadro, x, y, x + ancho, y + alto)
        self.lienzo.coords(self.dibujo, x + ancho // 2, y + alto // 2)


class Idiomas:
    """Abajo a la derecha de la primera pantalla: las iniciales del idioma (ES, EN...) en un
    recuadro como los de las redes. Al pulsarlo, se despliegan hacia arriba los demás, pegados
    (un solo bloque negro) y sin línea de fuego;
    al elegir uno, al_elegir(código). Lleva la escala y el margen de los carteles.
    En el tutorial, igual pero arriba (arriba=True): se despliega hacia abajo. actual(): el
    idioma puesto, si no es el de la suite (el tutorial lleva el suyo)."""

    def __init__(self, lienzo, carteles, al_elegir, arriba=False, actual=None):
        self.arriba = arriba
        self.actual = actual or (lambda: idioma.actual)
        self.lienzo, self.cartel, self.al_elegir = lienzo, carteles[0], al_elegir
        self.abierto = False
        self.letras = {}   # código -> imagen PIL (recortada a lo que ocupan las letras)
        for codigo in idioma.IDIOMAS if Image is not None else ():
            try:
                imagen = Image.open(AQUI / "redes" / f"idioma_{codigo.upper()}.png").convert("RGBA")
                self.letras[codigo] = imagen.crop(imagen.getchannel("A").getbbox())
            except (OSError, TypeError, ValueError):
                pass
        self.fotos = {}
        # El de abajo (el del idioma que se usa) y uno por idioma para la lista, escondidos
        # El de abajo, con su línea de fuego al pasar el ratón, pero solo con la lista cerrada
        self.principal = self._boton(self.alternar, fuego=lambda: not self.abierto)
        self.lista = {codigo: self._boton(lambda c=codigo: self._elegir(c), escondido=True)
                      for codigo in self.letras}
        lienzo.bind("<Configure>", lambda _e: self.colocar(), add="+")

    def _boton(self, funcion, escondido=False, fuego=False):
        estado = "hidden" if escondido else "normal"
        recuadro = self.lienzo.create_rectangle(0, 0, 0, 0, fill="#000000", width=0, state=estado)
        letras = self.lienzo.create_image(0, 0, anchor="center", state="hidden" if escondido else "disabled")
        BotonNeon(self.lienzo, recuadro, (letras,), funcion, fuego=fuego)
        return recuadro, letras

    def _foto(self, codigo, escala):
        clave = (codigo, round(escala, 3))
        if clave not in self.fotos:
            imagen = self.letras[codigo]
            medida = (max(1, round(imagen.width * escala)), max(1, round(imagen.height * escala)))
            self.fotos[clave] = ImageTk.PhotoImage(imagen.resize(medida, Image.LANCZOS),
                                                   master=self.lienzo)
        return self.fotos[clave]

    def colocar(self):
        if self.actual() not in self.letras:
            return
        escala, margen = self.cartel.escala, self.cartel.margen
        ancho, alto = round(110 * escala), round(RED_ALTO * escala)
        x2 = self.lienzo.winfo_width() - margen
        y2 = (margen + alto if self.arriba
              else round((ALTO_BLOQUE - CARTEL_MARGEN) * escala))  # abajo, como el botón de INICIO
        otros = [c for c in self.letras if c != self.actual()]
        for codigo, (recuadro, letras) in [(self.actual(), self.principal)] + [
                (c, self.lista[c]) for c in otros]:
            self.lienzo.coords(recuadro, x2 - ancho, y2 - alto, x2, y2)
            self.lienzo.coords(letras, x2 - ancho / 2, y2 - alto / 2)
            self.lienzo.itemconfigure(letras, image=self._foto(codigo, escala))
            y2 += alto if self.arriba else -alto  # pegados: un solo bloque
        tirones = getattr(self.lienzo, "tirones", None)
        if tirones is None or not (tirones.todos_en_marcha or tirones.dibujo is not None):
            # Si no hay ningún fallo en marcha, sus letras se ven sí o sí
            self.lienzo.itemconfigure(self.principal[1], state="disabled")
        for codigo, (recuadro, letras) in self.lista.items():
            ver = self.abierto and codigo != self.actual()
            self.lienzo.itemconfigure(recuadro, state="normal" if ver else "hidden")
            self.lienzo.itemconfigure(letras, state="disabled" if ver else "hidden")

    def alternar(self):
        self.abierto = not self.abierto
        fuego = getattr(self.lienzo, "fuego", None)
        if self.abierto and fuego is not None:  # al abrirla, fuera las llamas
            recuadro = self.principal[0]
            fuego.ver(recuadro, lambda: tuple(self.lienzo.coords(recuadro)[:3]), False)
        self.colocar()

    def cerrar(self):
        if self.abierto:
            self.abierto = False
            self.colocar()

    def _elegir(self, codigo):
        self.cerrar()
        self.al_elegir(codigo)


class Altavoz:
    """A la izquierda del botón de idioma de la primera pantalla, y como él: el altavoz que calla
    el zumbido de al pasar el ratón (ver sonido.py)."""

    def __init__(self, lienzo, idiomas, al_pulsar):
        self.lienzo, self.idiomas = lienzo, idiomas
        self.fotos = {}  # (archivo, escala) -> imagen
        self.pieza = (lienzo.create_rectangle(0, 0, 0, 0, fill="#000000", width=0),
                      lienzo.create_image(0, 0, anchor="center", state="disabled"))
        BotonNeon(lienzo, self.pieza[0], self.pieza[1:], al_pulsar)
        lienzo.bind("<Configure>", lambda _e: self.colocar(), add="+")

    def colocar(self):
        if Image is None:
            return
        escala = self.idiomas.cartel.escala
        x, y1, _x2, y2 = self.lienzo.coords(self.idiomas.principal[0])
        x -= round(RED_HUECO * escala)
        lado = y2 - y1
        self.lienzo.coords(self.pieza[0], x - lado, y1, x, y2)
        self.lienzo.coords(self.pieza[1], x - lado / 2, (y1 + y2) / 2)
        clave = "altavoz_no" if sonido.mudo() else "altavoz", round(escala, 3)
        if clave not in self.fotos:
            icono = Image.open(AQUI / "redes" / f"{clave[0]}.png").convert("RGBA")
            medida = max(1, round(icono.width * escala))
            self.fotos[clave] = ImageTk.PhotoImage(icono.resize((medida, medida), Image.LANCZOS), master=self.lienzo)
        self.lienzo.itemconfigure(self.pieza[1], image=self.fotos[clave])


class Redes:
    """Los recuadros de las redes sociales, uno debajo de otro entre el logo grande y el
    botón de abajo a la izquierda, todos igual de anchos. El icono va a la izquierda y el
    texto, a su lado. Al pulsarlos se abre el perfil en el navegador. Llevan la escala y el margen de los carteles."""

    def __init__(self, lienzo, carteles):
        self.lienzo, self.cartel = lienzo, carteles[0]
        self.tapado = (0, 0)
        self.escala = None  # la de las imágenes que se ven
        self.enteros = {}   # imagen -> su foto, sin encoger
        self.filas = []     # (recuadro, icono, texto) del Canvas
        self.dibujos = []   # (dibujo del Canvas, qué imagen es)
        for icono, texto, enlace in REDES:
            fila = (lienzo.create_rectangle(0, 0, 0, 0, fill="#000000", width=0),
                    lienzo.create_image(0, 0, anchor="center"),
                    lienzo.create_image(0, 0, anchor="w"))
            self.filas.append(fila)
            # En el navegador de siempre, que es donde está la sesión iniciada
            BotonNeon(lienzo, fila[0], fila[1:], lambda e=enlace: webbrowser.open(e))
            self.dibujos += [(fila[1], icono), (fila[2], texto)]
        for _dibujo, imagen in self.dibujos:
            if imagen not in self.enteros:
                try:
                    self.enteros[imagen] = tk.PhotoImage(master=lienzo, file=str(self._ruta(imagen)))
                except tk.TclError:
                    self.enteros[imagen] = None  # sin ella, ese sitio vacío
        self.fotos = self.enteros
        lienzo.bind("<Configure>", self._colocar, add="+")  # después que los carteles

    @staticmethod
    def _ruta(imagen):
        return AQUI / "redes" / f"{imagen}.png"

    def tapar(self, izquierda, abajo):
        self.tapado = (izquierda, abajo)
        self._colocar()

    def _colocar(self, _ev=None):
        escala, margen = self.cartel.escala, self.cartel.margen
        if escala != self.escala:
            self.escala = escala
            self.fotos = {
                imagen: foto if foto is None or escala == 1 or encoger is None
                else encoger(self.lienzo, self._ruta(imagen), max(1, round(foto.width() * escala)))
                for imagen, foto in self.enteros.items()}
            for dibujo, imagen in self.dibujos:
                self.lienzo.itemconfigure(dibujo, image=self.fotos[imagen] or "")
        izquierda, _abajo = self.tapado
        x, y = izquierda + margen, REDES_ARRIBA * escala
        ancho, alto = round(RED_ANCHO * escala), round(RED_ALTO * escala)
        for i, (recuadro, icono, texto) in enumerate(self.filas):
            y1 = round(y + i * (RED_ALTO + RED_HUECO) * escala)
            self.lienzo.coords(recuadro, x, y1, x + ancho, y1 + alto)
            self.lienzo.coords(icono, x + round(RED_ICONO * escala), y1 + alto // 2)
            self.lienzo.coords(texto, x + round(RED_TEXTO * escala), y1 + alto // 2)


class Telon:
    """Funde a negro una parte de la suite, hace el cambio sin que se vea y vuelve desde negro.

    Dentro de una ventana de Tk no hay transparencias (y las herramientas son otros
    programas): el telón es una ventana aparte, negra y sin marco, justo encima, y es el
    escritorio quien la hace transparente. area() dice qué tapa: (x, y, ancho, alto).

    Si lo que toca enseñar aún está cargando (cargando()), se queda en negro con la bola: de
    eso se encarga la pantalla de carga, que también es negra. Cuando ya está, destapar()."""

    def __init__(self, suite, nombre, area, cargando):
        self.suite, self.nombre, self.area = suite, f"telon {nombre}", area
        self.cargando = cargando
        self.negro = 0        # de 0 (no se ve) a 100
        self.calma = False    # despacio: entre la primera pantalla y el resto
        self.cambios = []     # lo que hay que hacer cuando esté todo negro
        self.ventana = tk.Toplevel(suite, bg="#000000")
        self.ventana.withdraw()
        self.ventana.overrideredirect(True)
        self.carga = None     # la bola, mientras se desvanece con el telón (ver destapar)

    def fundir(self, cambio, calma=False):
        if not self.suite.winfo_viewable():  # minimizada: el telón saldría encima de otra cosa
            cambio()
            return
        self.cambios.append(cambio)
        if len(self.cambios) > 1:
            return  # ya está oscureciendo: se hará todo a la vez
        self.suite.pausar_fondo()
        self._mostrar(self.negro)
        self.calma = calma
        self.suite._animar(self.nombre, self.negro, 100, self._poner, self._cambiar,
                           CALMA_IDA if calma else FUNDIDO_IDA, calma)

    def _cambiar(self):
        cambios, self.cambios = self.cambios, []
        for cambio in cambios:
            cambio()
        self.suite.pausar_fondo()
        self.suite.update_idletasks()
        if not self.suite.menu_en_marcha():  # si no, sigue en negro hasta que acabe
            self.volver()

    def volver(self):
        """Aparece desde negro lo que haya debajo."""
        # Las llamas de INICIO, con su fogonazo cuando ya se empieza a ver (no a oscuras)
        pendiente, self.suite.fogonazo_pendiente = getattr(self.suite, "fogonazo_pendiente", None), None
        if pendiente is not None:
            self.suite.after(pendiente, self.suite.guia.llamas.fogonazo)
        # Si toca la pantalla de carga, debajo está igual de negro: solo aparece la bola
        self._levantar(FUNDIDO_BOLA if self.cargando()
                       else CALMA_VUELTA if self.calma else FUNDIDO_VUELTA)

    def _mostrar(self, negro):
        self._poner(negro)
        self.ventana.deiconify()
        self.ventana.lift()

    def _levantar(self, dura):
        self.suite._animar(self.nombre, 100, 0, self._poner, self._quitar, dura, self.calma)

    def _quitar(self):
        self.ventana.withdraw()
        self._quitar_bola()

    def _quitar_bola(self):
        if self.carga is not None:
            self.carga.destroy()
            self.carga = None

    def destapar(self, cambio):
        """De la pantalla de carga a la herramienta, sin volver a oscurecer: el telón sale ya
        en negro y con la misma bola, y todo junto se desvanece. cambio() quita la carga."""
        if self.cambios or not self.suite.winfo_viewable():
            self.fundir(cambio)  # ya se está yendo a negro
            return
        self.suite._parar_animacion(self.nombre)
        self._quitar_bola()
        self.carga = self.suite._pantalla_carga(self.ventana)
        self.carga.pack(fill="both", expand=True)
        self._mostrar(100)

        def seguir():  # con el telón ya en pantalla: si no, se vería el cambio
            cambio()
            if not self.cambios and self.nombre not in self.suite.animaciones:
                self._levantar(FUNDIDO_VUELTA)
        self.suite.after(50, seguir)

    def _poner(self, negro):
        self.negro = negro
        self.seguir()
        self.ventana.attributes("-alpha", negro / 100)

    def seguir(self):
        """Se pone encima de lo que tapa, que puede estar moviéndose con el menú o un panel."""
        x, y, ancho, alto = self.area()
        self.ventana.geometry(f"{max(1, ancho)}x{max(1, alto)}+{x}+{y}")


class Suite(VentanaBase):
    def __init__(self):
        super().__init__()
        self.title("IBERUS")
        self._icono()
        self.geometry("1584x1000")
        self.minsize(1140, 820)
        self.configure(bg=FONDO)

        self.procesos = {}  # carpeta -> proceso de la herramienta abierta
        self.actualizador = Actualizador()  # lo de fuera, al día por detrás (ver actualizar.py)
        self.actualizador.aplicar()  # lo que quedó listo la última vez
        self.esperan_version = set()  # las que se han abierto mientras se actualizaban
        self.por_lanzar = set()  # las que se arrancan cuando el telón esté en negro
        self.huecos = {}    # carpeta -> marco donde se dibuja esa herramienta
        self.menu = {}      # "guia" o carpeta -> botón del menú
        self.categorias = []  # los títulos grises de la columna (HERRAMIENTAS...)
        self.soporte = None   # SOPORTE, encima de IDIOMA: lo pone _suelo en el paisaje
        self.columna_apretada = None  # ver _apretar_columna
        self.marcados = {}  # nombre de la barrita -> su botón (ver _poner_marca)
        self.actual = None
        self.logo_n = 0     # el fotograma del logo que se ve (ver _animar_logo)
        self.logo_columna = None
        self.glitch_espera = False  # la primera pantalla, vacía hasta que llegue el logo
        self.menu_visto = 100    # los botones de la columna: 0, escondidos (ver _ver_menu)
        self.logo_viene = False  # está volando hacia la columna
        self.bolas = None   # los fotogramas de la bola de carga (ver _girar_carga)
        self.telon = None   # (ver Telon)
        self.suelo_tiempo, self.suelo_antes = 0, time.monotonic()  # (ver _animar_suelo)
        self.naciendo = False  # la malla, dibujándose
        self.sol_tiempo, self.sol_sale = 0, False  # el del sol; y si se está encendiendo
        self.tirones_columna = None  # los del logo de la columna
        self.tirones = None  # ...y sus fallos sueltos, cuando ya está quieta
        self.glitch = None  # la primera pantalla, apareciendo como un VHS (ver glitch.py)
        self.vuelo = None   # el logo, yendo de la primera pantalla a la columna o al revés
        self.intro = None   # la animación de arranque, mientras dura
        self.cargas = {}    # carpeta -> la pantalla de carga que tapa su hueco
        self.animaciones = {}  # nombre -> la animación en marcha (ver _animar)
        self.captura = None if Captura is None else Captura(self)
        self.tutorial = None if Tutorial is None else Tutorial(self, BotonNeon, Idiomas)
        self.encargos = {}  # carpeta -> lo que hay que pedirle cuando arranque (ver _ordenar)
        self.avisos = queue.Queue()  # (carpeta, aviso) que mandan las herramientas
        self.reinicios_baul = 0      # veces que el baúl se ha cerrado solo y se ha vuelto a abrir

        self.tareas = Tareas(self, self._boton_de, self._se_ve, self.abrir_de_la_guia)
        self.mutuals_pendientes = []  # listas que han acabado mientras se hacía otra cosa

        seleccion.instalar(self)  # marcar texto arrastrando
        self._lateral()
        self.panel = self._panel()  # escondido hasta que se pulsa uno de sus botones
        # A la derecha del menú, cada cosa en su sitio con _recolocar: la herramienta (la
        # zona) o la pantalla de inicio, y por encima el cajón del baúl y el panel lateral
        self.zona = tk.Frame(self, bg=FONDO)
        self.guia = Guia(self.zona, self.abrir_de_la_guia)
        self.guia.alto_escala = self.winfo_height  # su escala no cambia con el cajón del Baúl
        self.inicio = self._pantalla_inicio(self)
        self.cajon = self._cajon_baul()  # escondido hasta que se pulsa su botón
        # Los píxeles que asoman ahora. Al arrancar no hay menú: solo la pantalla de inicio
        self.menu_visible = self.panel_visible = self.cajon_visible = 0
        self.menu_abierto = False
        self.deslizando = set()  # "menu", "panel" y "cajon", mientras se mueven
        for w in (self.cajon, self.panel, self.columna):  # de abajo arriba
            w.lift()
        self._recolocar()
        self.telon = Telon(self, "zona", self._area_zona, lambda: self.actual in self.cargas)
        self.telon_panel = Telon(self, "panel", self._area_panel,
                                 lambda: self.en_panel in self.cargas)
        self.mostrar("inicio")

        self.protocol("WM_DELETE_WINDOW", self.cerrar)
        self._vigilar()
        self._leer_avisos()
        self.after(ESPERA_ACTUALIZAR, self.actualizador.empezar)
        self._poner_intro()
        if DND_FILES:
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._soltar)

    # ---------- Arranque ----------
    def _poner_intro(self):
        """La animación de arranque se dibuja sobre el escritorio (ver intro.py) mientras la
        suite se prepara, con su ventana ya colocada pero invisible. Al acabar, una se
        desvanece y la otra aparece. Escape la salta. Con la variable
        de entorno IBERUS_SIN_INTRO, o si falta algo, se empieza directamente."""
        try:
            if Intro is None or os.environ.get("IBERUS_SIN_INTRO"):
                raise OSError
            if self.logo_grande is None:
                raise OSError
            self.intro = Intro(self, self._volar_intro, self._quitar_intro)
        except (OSError, AttributeError, ValueError):
            self.after(300, self.arrancar_baul)  # con la ventana ya en pantalla
            self.after(1500, self.preparar_guia)
            return
        # Hasta que la ventana no existe del todo no hace caso a la opacidad: se crea
        # escondida, se hace invisible y solo entonces sale
        self.withdraw()
        self.update_idletasks()
        self.attributes("-alpha", 0)
        self.deiconify()
        self.saltar_intro = [(tecla, self.bind(tecla, lambda _e: self.intro and self.intro.saltar(), add="+"))
                             for tecla in ("<Escape>",)]
        if self.glitch is not None:
            self.glitch.esconder()  # la ventana sale vacía: lo demás, cuando llegue el logo
        self.pausar_fondo()
        self.after(60, self.intro.empezar)
        # Por si algo fallara a medias: que la ventana no se quede invisible
        self.after(INTRO_TOPE, lambda: self.attributes("-alpha", 1))

    def _volar_intro(self):
        """El logo sale volando hacia su sitio: aparece la ventana, aún sin el suyo."""
        self.inicio.itemconfigure(self.logo_grande.dibujo, state="hidden")
        self._animar("intro", 0, 100, lambda n: self.attributes("-alpha", n / 100),
                     dura=INTRO_FUNDIDO, suave=True)

    def _quitar_intro(self, entera):
        """El logo ha llegado (entera): se cambia por el de verdad, que va por el mismo
        fotograma. Si la han saltado, aparece la ventana y la animación se desvanece."""
        for tecla, enganche in self.saltar_intro:
            self.unbind(tecla, enganche)
        intro, self.intro = self.intro, None
        self.pausar_fondo()  # ya no: en marcha
        self.inicio.itemconfigure(self.logo_grande.dibujo, state="normal")
        self.logo_grande.pintar(gira=True)
        self.update_idletasks()
        if self.glitch is not None:
            self.after(GLITCH_ESPERA, self.glitch.empezar)
        self.after(1500, self.arrancar_baul)  # cuando ya esté todo quieto
        self.after(2500, self.preparar_guia)
        if entera:
            self.attributes("-alpha", 1)
            return  # la animación se desvanece sola, encima del de verdad

        def mover(parte):
            self.attributes("-alpha", max(parte / 100, self.attributes("-alpha")))
            if intro.lamina is not None:
                intro.lamina.opacidad(1 - parte / 100)
        self._animar("intro", 0, 100, mover, intro.lamina and intro.lamina.cerrar, suave=True, dura=0.35)

    # ---------- Animaciones ----------
    def _animar(self, nombre, desde, hasta, mover, al_acabar=None, dura=ANIMACION,
                suave=False):
        """Llama a mover(valor) de desde a hasta, frenando al llegar, y luego a al_acabar().
        suave: también arranca poco a poco.
        Otra con el mismo nombre para la que hubiera."""
        self._parar_animacion(nombre)
        llevo, antes = 0, time.monotonic()

        def paso():
            nonlocal llevo, antes
            ahora = time.monotonic()
            # Si algo la ha parado un momento (repintar el fondo), sigue sin dar un salto
            llevo, antes = llevo + min(ahora - antes, PASO_MAXIMO), ahora
            parte = min(1, llevo / dura)
            hecho = parte * parte * (3 - 2 * parte) if suave else 1 - (1 - parte) ** 3
            mover(round(desde + (hasta - desde) * hecho))
            if parte < 1:
                self.animaciones[nombre] = self.after(12, paso)
                return
            self.animaciones.pop(nombre, None)
            if al_acabar is not None:
                al_acabar()
        paso()

    def _parar_animacion(self, nombre):
        pendiente = self.animaciones.pop(nombre, None)
        if pendiente is not None:
            self.after_cancel(pendiente)

    def _recolocar(self):
        """Pone cada cosa en su sitio según lo que asoman el menú, el panel y el cajón.

        La herramienta va pegada al panel, que la empuja; su ancho cambia una sola vez (al
        acabar de abrirse o al empezar a cerrarse) y, mientras, lo que no cabe se sale por la
        derecha. Con el cajón va encogiendo a la vez que sube, menos las PESADAS.
        En el inicio el menú y el panel empujan el fondo y el logo, y el cajón, el fondo y el botón. El
        que se saldría de la ventana se queda en su esquina."""
        menu, panel, cajon = self.menu_visible, self.panel_visible, self.cajon_visible
        izquierda = menu + panel
        # El menú solo se mueve en negro o volviendo de él: la zona tiene ya su ancho final
        ancho = -((ANCHO_MENU if self.menu_abierto else 0)
                  + (0 if "panel" in self.deslizando else panel))
        self.columna.place(x=menu - ANCHO_MENU, y=0, width=ANCHO_MENU, relheight=1)
        a_la_vez = not ("cajon" in self.deslizando and self.actual in PESADAS)
        self.zona.place(x=izquierda, y=0, relwidth=1, width=ancho, relheight=1,
                        height=-cajon if a_la_vez else 0)
        if panel or self.panel_abierto:
            self.panel.place(x=izquierda - self.ancho_panel, y=0, width=self.ancho_panel,
                             relheight=1)
        else:
            self.panel.place_forget()
        if cajon or self.cajon_abierto:
            self.cajon.place(x=izquierda, rely=1, y=-cajon, relwidth=1, width=ancho,
                             height=ALTO_CAJON)
        else:
            self.cajon.place_forget()
        self.pausar_fondo()
        if self.inicio.winfo_manager():  # si no se ve, se pone todo en su sitio al enseñarla
            if Fondo is not None and isinstance(self.inicio, Fondo):
                self.inicio.desplazar(izquierda, -cajon)
            for cartel in self.carteles:
                cartel.tapar(izquierda, cajon)
            self.redes.tapar(izquierda, cajon)
            if self.logo_grande is not None:
                self.logo_grande.colocar()
        if self.telon is not None and self.telon.negro:
            self.telon.seguir()

    def pausar_fondo(self):
        """El gif del inicio se para mientras algo se mueve o se va a negro: va más fino."""
        if Fondo is not None and isinstance(self.inicio, Fondo):
            self.inicio.quieto = bool(self.deslizando or self.intro
                                      or (self.glitch and self.glitch.estados is not None)
                                      or (self.telon and self.telon.cambios))
        # El de la guía, igual (no hace falta pararlo mientras entra la primera pantalla)
        lienzo = getattr(getattr(self, "guia", None), "lienzo", None)
        if Fondo is not None and isinstance(lienzo, Fondo):
            lienzo.quieto = bool(self.deslizando or (self.telon and self.telon.cambios))

    def _area_zona(self):
        """Lo que queda a la vista entre el menú, el panel y el cajón."""
        izquierda = self.menu_visible + self.panel_visible
        return (self.winfo_rootx() + izquierda, self.winfo_rooty(),
                self.winfo_width() - izquierda, self.winfo_height() - self.cajon_visible)

    def _area_panel(self):
        """Lo de dentro del panel lateral, sin su cabecera ni su borde."""
        hueco = self.huecos.get(self.en_panel)
        arriba = 0 if hueco is None or not hueco.winfo_ismapped() else hueco.winfo_y()
        self.alto_cabecera = arriba or self.alto_cabecera
        return (self.winfo_rootx() + self.menu_visible, self.winfo_rooty() + self.alto_cabecera,
                self.panel_visible - 6, self.winfo_height() - self.alto_cabecera)

    def _deslizar(self, cual, hasta):
        """Abre o cierra, moviéndolo, el "menu", el "panel" o el "cajon": hasta que asome tanto."""
        nombre = f"{cual}_visible"

        def mover(valor):
            setattr(self, nombre, valor)
            self._recolocar()

        def acabar():
            self.deslizando.discard(cual)
            self._recolocar()
            if cual == "menu":
                self._menu_en_su_sitio()
        self.deslizando.add(cual)
        calma = self.menu_en_marcha()  # el menú, y los paneles que se cierran con él
        self._animar(cual, getattr(self, nombre), hasta, mover, acabar,  # desde donde esté
                     CALMA_MENU if calma else ANIMACION, calma)

    def menu_en_marcha(self):
        return "menu" in self.deslizando

    def _icono(self):
        """El icono de la ventana en el escritorio (barra de título y de tareas): es
        el logo en varios tamaños; el escritorio coge el que le va mejor."""
        try:
            self.iconos = [tk.PhotoImage(master=self, file=str(AQUI / "iconos" / f"iberus-{n}.png"))
                           for n in (256, 64, 48, 32, 16)]
            self.iconphoto(True, *self.iconos)
        except tk.TclError:
            pass  # sin las imágenes, el icono de siempre

    # ---------- Menú de la izquierda ----------
    def _lateral(self):
        columna = tk.Frame(self, bg=SUPERFICIE, width=ANCHO_MENU)
        self.columna = columna  # la pone en su sitio _recolocar
        columna.pack_propagate(False)
        self._logo(columna)  # de lado a lado; los botones, con margen
        self.btn_sonido = BotonSonido(columna, self._alternar_sonido)
        lat = tk.Frame(columna, bg=SUPERFICIE, padx=12)
        lat.pack(fill="both", expand=True)

        # Las barritas junto a los botones de lo que está abierto: la de la herramienta, la
        # del baúl y la del panel lateral, que pueden verse a la vez (ver _poner_marca)
        self.marcas = {n: tk.Frame(lat, bg=MENU_RAYITA, width=4)
                       for n in ("inicio", "herramienta", "baul", "panel", "idioma")}
        self._boton_menu(lat, "guia", "INICIO", lambda: self.mostrar("guia"))
        self._categoria(lat, "HERRAMIENTAS")
        # Del nombre más largo al más corto
        # (y entre ellas, la captura de todo lo que se ve en la ventana: ver captura.py)
        botones = [(n, c, lambda c=c: self.abrir(c)) for n, _d, c in HERRAMIENTAS if c]
        botones.append(("Captura", CAPTURA, self._capturar))
        for nombre, clave, comando in sorted(botones, key=lambda b: -len(b[0])):
            self._boton_menu(lat, clave, nombre.upper(), comando)
        self.btn_captura = self.menu[CAPTURA]

        # Las demás categorías, seguidas: el panel lateral, el baúl (los archivos de todas) y
        # el idioma
        self._categoria(lat, "PANEL LATERAL")
        self.botones_panel = {}
        for carpeta, (texto, _titulo) in PANELES.items():
            boton = BotonMenu(lat, texto, lambda c=carpeta: self.alternar_panel(c),
                              anchor="w", pady=8)
            boton.configure(font=LETRA_MENU)
            boton.pack(fill="x", pady=1)
            self.botones_panel[carpeta] = boton

        self._categoria(lat, "ARCHIVOS")
        self.btn_baul = BotonMenu(lat, "BAÚL", self.alternar_baul, anchor="w", pady=8)
        self.btn_baul.configure(font=LETRA_MENU)
        self.btn_baul.pack(fill="x", pady=1)
        # Google Drive, con tu cuenta (como el Mapa: un navegador dentro, ver DRIVE/)
        self._boton_menu(lat, "DRIVE", "DRIVE", lambda: self.abrir("DRIVE"))
        self.btn_drive = self.menu["DRIVE"]
        self.btn_drive.pack_configure(before=self.btn_baul)  # del nombre más largo al más corto
        self.btn_ultimo = self.btn_baul  # el último de la columna (debajo van los de abajo)


        self._suelo(lat)
        # Abajo del todo, encima de la malla: la captura de todo lo que se ve en la ventana
        # (ver captura.py), el idioma y la ayuda (el tutorial: ver tutorial.py)
        self.btn_idioma = BotonAccion(lat, "IDIOMA", self._menu_idioma)
        self.btn_tutorial = BotonAccion(lat, "AYUDA", self._ayuda)
        self.abajo = (self.btn_idioma, self.btn_tutorial)

        def colocar_abajo(_ev=None):
            """Los tres, pegados abajo; si la ventana es baja, nunca encima del baúl. El que
            está escondido, fuera: que no tape la malla."""
            y = lat.winfo_height() - 16
            tope = self.btn_ultimo.winfo_y() + self.btn_ultimo.winfo_height() + 14
            altos = [boton.winfo_reqheight() for boton in self.abajo]
            y = max(y, tope + sum(altos) + 10 * (len(altos) - 1))
            for boton, alto in zip(reversed(self.abajo), reversed(altos)):
                y -= alto
                if boton.visto == 0:
                    boton.place_forget()
                else:  # al aparecer, se abren desde una línea, en su sitio
                    abierto = max(2, round(alto * boton.visto))
                    boton.place(x=0, y=y + (alto - abierto) // 2, relwidth=1, height=abierto)
                    boton.lift()
                y -= 10
            # SOPORTE, en neón, justo encima (por debajo del sol, sin tocarlo), dibujado en el
            # paisaje: así se ve la rejilla alrededor de las letras
            paisaje = getattr(self, "paisaje", None)
            if self.soporte is not None and hasattr(self, "paisaje_y"):
                arriba_sol = self.paisaje_y + SOL_ASOMA  # lo que asoma del sol
                cabe = self.btn_idioma.visto and y - self.foto_soporte.height() >= arriba_sol
                cx = lat.winfo_width() / 2
                # (paisaje_y y no winfo_y(): al cambiar la ventana de tamaño, Tk aún da el de antes)
                abajo = y + 9 - (self.paisaje_y - SOL_NACE_Y)
                paisaje.coords(self.soporte, cx, abajo - self.foto_soporte.height() / 2)
                # El recuadro, justo alrededor de las letras (el brillo sobresale un poco)
                ancho, alto, sobra = self.foto_soporte.width(), self.foto_soporte.height(), 6
                paisaje.coords(self.soporte_caja, cx - ancho / 2 + sobra, abajo - alto + sobra,
                               cx + ancho / 2 - sobra, abajo - sobra)
                antes = paisaje.itemcget(self.soporte, "state") != "hidden"
                for pieza in (self.soporte_caja, self.soporte):
                    paisaje.itemconfigure(pieza, state="normal" if cabe else "hidden")
                    paisaje.tag_raise(pieza)
                if not cabe and hasattr(paisaje, "rayas"):  # si no, al volver salen antes que él
                    paisaje.rayas.esconder()
                tirones = getattr(self, "tirones_soporte", None)
                if cabe and not antes and tirones is not None:  # al aparecer: entra fallando
                    self.after(30, lambda: tirones.al_pasar(self.soporte_caja))
        self._colocar_abajo = colocar_abajo
        lat.bind("<Configure>", colocar_abajo, add="+")
        self.btn_ultimo.bind("<Configure>", colocar_abajo, add="+")
        lat.bind("<Configure>", self._apretar_columna, add="+")
        self._rotular_idioma()

    def _trocear(self, archivo, ancho, alto):
        """Los fotogramas de una imagen que los tiene en cuadrícula."""
        hoja = tk.PhotoImage(master=self, file=str(AQUI / archivo))
        fotos = []
        for y in range(0, hoja.height(), alto):
            for x in range(0, hoja.width(), ancho):
                foto = tk.PhotoImage(master=self, width=ancho, height=alto)
                self.tk.call(foto, "copy", hoja, "-from", x, y, x + ancho, y + alto)
                fotos.append(foto)
        return fotos

    def _suelo(self, lat):
        """El paisaje del fondo de la columna, por detrás de los botones: el sol y, delante,
        la rejilla con sus montañas y una ola de neón que va y viene por las líneas."""
        ancho, alto = SUELO_FOTOGRAMA
        try:
            self.soles = self._trocear("sol.png", SOL_LADO, SOL_LADO)
            self.suelos = self._trocear("suelo.png", ancho, alto)
            self.soles_nace = self._trocear("sol_nace.png", *SOL_NACE)
            self.suelos_nace = self._trocear("suelo_nace.png", ancho, alto)[:SUELO_NACE[0]]
        except tk.TclError:
            return  # sin las imágenes, liso
        total = alto + SOL_ASOMA
        # Por encima, sitio para el destello del sol al encenderse
        paisaje = tk.Canvas(lat, width=ancho, height=total + SOL_NACE_Y, bg=SUPERFICIE, bd=0,
                            highlightthickness=0)
        tk.Misc.lower(paisaje)
        sol = paisaje.create_image(ancho // 2, SOL_NACE_Y, image=self.soles[0], anchor="n")
        suelo = paisaje.create_image(0, SOL_NACE_Y + SOL_ASOMA, image=self.suelos[0], anchor="nw")
        self.paisaje = paisaje
        try:
            self.foto_soporte = tk.PhotoImage(master=self, file=str(self._archivo_soporte()))
            idioma.al_cambiar(self._soporte_idioma)
            # Sobre un recuadro negro, como los botones de la primera pantalla
            self.soporte_caja = paisaje.create_rectangle(0, 0, 0, 0, fill="#000000", width=0,
                                                         state="hidden")
            self.soporte = paisaje.create_image(0, 0, image=self.foto_soporte, anchor="center",
                                                state="hidden")
            # Con sus líneas de VHS y sus fallos, como el logo (y al salir, uno ya)
            se_puede = lambda: (self.menu_abierto and not self.menu_en_marcha()  # noqa: E731
                                and paisaje.winfo_viewable()
                                # (el recuadro: las letras se esconden mientras fallan)
                                and paisaje.itemcget(self.soporte_caja, "state") != "hidden")
            if Rayas is not None:
                paisaje.rayas = Rayas(paisaje, [(self.soporte_caja, self.soporte_caja)], se_puede=se_puede)
            if Tirones is not None:
                paisaje.tirones = self.tirones_soporte = Tirones(
                    paisaje, None, [(self.soporte_caja, self.soporte)], se_puede)
        except tk.TclError:
            self.soporte = None


        def colocar(_ev=None):
            """Pegado abajo; si la ventana es baja, se hunde para no meterse tras los botones."""
            limite = self.btn_ultimo.winfo_y() + self.btn_ultimo.winfo_height() + 10
            y = max(limite, lat.winfo_height() - total) - SOL_NACE_Y
            paisaje.place(x=-12, y=y)
            self.paisaje_y = y + SOL_NACE_Y  # dónde empieza el sol (lo mira colocar_abajo)
            if hasattr(self, "_colocar_abajo"):
                self._colocar_abajo()
        lat.bind("<Configure>", colocar)
        self.btn_ultimo.bind("<Configure>", colocar, add="+")
        self.after(33, self._animar_suelo, paisaje, sol, suelo)  # con la ventana ya hecha

    def _animar_suelo(self, paisaje, sol, suelo):
        ahora = time.monotonic()
        if self.menu_visible:
            # Su propio tiempo, que empieza de cero cada vez que sale el menú (ver _mover_menu).
            # Si algo la retrasa, sigue desde donde iba en vez de dar un salto
            self.suelo_tiempo += min(ahora - self.suelo_antes, 0.05)
            tiempo = self.suelo_tiempo
            if self.naciendo:  # cada vez que se sale de la primera pantalla
                parte = tiempo / SUELO_NACE[1]
                if parte < 1:  # la luz va dejando la malla a su paso, y aún no hay sol
                    paisaje.itemconfigure(sol, state="hidden")
                    paisaje.itemconfigure(
                        suelo, image=self.suelos_nace[int(parte * len(self.suelos_nace))])
                else:
                    # Ya está entera, y la luz al fondo: sigue desde ahí la animación de siempre
                    self.naciendo = False
                    self.suelo_tiempo = tiempo = SUELO_VUELTA / 2
                    self.sol_tiempo, self.sol_sale = 0, True
            # Al nacer, el sol va algo más rápido (SOL_NACE_RAPIDO)
            self.sol_tiempo += min(ahora - self.suelo_antes, 0.05) * (SOL_NACE_RAPIDO if self.sol_sale else 1)
            n = int(self.sol_tiempo / SOL_VUELTA * len(self.soles))
            if self.sol_sale and n >= len(self.soles_nace):
                self.sol_sale = False  # ya está formado: sigue por el fotograma que toca
            if self.sol_sale:  # se enciende con un destello, que sale por detrás de las montañas
                paisaje.coords(sol, SOL_NACE[0] // 2, 0)
                paisaje.itemconfigure(sol, image=self.soles_nace[n], state="normal")
            elif not self.naciendo:
                paisaje.coords(sol, SOL_NACE[0] // 2, SOL_NACE_Y)
                paisaje.itemconfigure(sol, image=self.soles[n % len(self.soles)], state="normal")
            parte = self.suelo_tiempo / SUELO_VUELTA % 1  # de ida (la luz se aleja) y de vuelta
            n = round((1 - abs(2 * parte - 1)) * (len(self.suelos) - 1))
            if not self.naciendo:
                paisaje.itemconfigure(suelo, image=self.suelos[n])
        self.suelo_antes = ahora
        self.after(33, self._animar_suelo, paisaje, sol, suelo)

    def _logo(self, lat):
        """La bola en llamas, girando sin fin, con el nombre encima. Tk no reproduce vídeo: logo.png
        tiene todos los fotogramas en una cuadrícula, ya con el
        color de fondo del menú (SUPERFICIE)."""
        ancho, alto = LOGO_FOTOGRAMA
        try:
            self.logo_hoja = tk.PhotoImage(master=self, file=str(AQUI / "logo.png"))
        except tk.TclError:
            return  # sin la imagen, el menú empieza directamente por Inicio
        self.logo = tk.PhotoImage(master=self, width=ancho, height=alto)
        dibujo = tk.Canvas(lat, width=ANCHO_MENU, height=alto, bg=SUPERFICIE, bd=0,
                           highlightthickness=0)
        dibujo.pack(pady=(LOGO_ARRIBA, 0))
        bola = dibujo.create_image(ANCHO_MENU // 2, 0, image=self.logo, anchor="n")
        self.logo_rapido = self.logo_encima = False
        self.logo_hoja_viva = None
        # Por la posición, no por la pieza: lo que va encima (aro, rayas, nombre) le roba el ratón
        def _sobre_bola(ev):
            caja = dibujo.bbox(bola)
            dentro = bool(caja) and caja[0] <= ev.x <= caja[2] and caja[1] <= ev.y <= caja[3]
            if dentro != self.logo_encima:
                self._logo_vivo(dentro)
        dibujo.bind("<Motion>", _sobre_bola, add="+")
        dibujo.bind("<Leave>", lambda _e: self.logo_encima and self._logo_vivo(False), add="+")
        # Una franja negra entre la bola y el nombre, del ancho justo de las llamas
        lado = (ANCHO_MENU - ancho) // 2
        encima = [dibujo.create_rectangle(lado, LOGO_FRANJA[0], lado + ancho, LOGO_FRANJA[1],
                                          fill="#000000", width=0)]
        # El nombre encima, con su brillo neón: es una imagen
        try:
            self.logo_titulo = tk.PhotoImage(master=self, file=str(AQUI / "titulo.png"))
            encima.append(dibujo.create_image(*LOGO_TEXTO, image=self.logo_titulo))
        except tk.TclError:
            encima.append(dibujo.create_text(*LOGO_TEXTO, text="IBERUS", fill=TEXTO,
                                             font=(FUENTE, 20, "bold")))
        # Pulsarlo lleva a la primera pantalla; al pasar el ratón brilla más
        if aro_logo is not None:
            BotonNeon(dibujo, bola, encima, lambda: self.mostrar("inicio"),
                      aro_logo(dibujo, (ANCHO_MENU, alto), (lado, *LOGO_FRANJA, lado + ancho)))
        else:
            dibujo.configure(cursor="hand2")
            dibujo.bind("<Button-1>", lambda _e: self.mostrar("inicio"))
        if Rayas is not None:  # las líneas de VHS, como el logo grande
            # Solo sobre el dibujo del logo, no sobre el fondo de la columna (ver _silueta_logo)
            # (y más juntas que las demás: al pasar el ratón se nota más que se quitan)
            self.rayas_columna = dibujo.rayas = Rayas(dibujo, [(bola, bola, self._silueta_logo)],
                                                      periodo=3, grosor=2)
        self.logo_columna = dibujo, {pieza: dibujo.itemcget(pieza, "state") or "normal"
                                     for pieza in (bola, *encima)}  # (ver _logo_columna)
        if Glitch is not None:
            self.tirones_columna = dibujo.tirones = TironesColumna(
                dibujo, lambda: self.menu_abierto and not (self.menu_en_marcha() or self.vuelo or self.intro)
                and dibujo.winfo_viewable())
        self._animar_logo(0)

    def _silueta_logo(self):
        """Lo que es dibujo en el fotograma del logo de la columna que se ve (logo.png ya trae
        el fondo de la columna: es lo que no es de ese color). Se guarda cada una."""
        n = self.logo_n
        siluetas = self.__dict__.setdefault("siluetas_logo", {})
        if n not in siluetas:
            if not hasattr(self, "hoja_pil"):
                from PIL import Image as _I
                self.hoja_pil = _I.open(AQUI / "logo.png").convert("RGB")
            from PIL import Image as _I, ImageChops as _C
            ancho, alto = LOGO_FOTOGRAMA
            columnas = self.hoja_pil.width // ancho
            x, y = n % columnas * ancho, n // columnas * alto
            trozo = self.hoja_pil.crop((x, y, x + ancho, y + alto))
            distinto = _C.difference(trozo, _I.new("RGB", trozo.size, SUPERFICIE)).convert("L")
            silueta = distinto.point(lambda v: 255 if v > 40 else 0 if v < 20 else (v - 20) * 12)
            # La franja del título y las letras, enteras: si no, las rayas las cruzarían a
            # trozos (solo donde hay bola detrás)
            if not hasattr(self, "titulo_pil"):
                self.titulo_pil = _I.open(AQUI / "titulo.png").convert("RGBA").getchannel("A")
            lado = (ANCHO_MENU - ancho) // 2
            silueta.paste(255, (0, LOGO_FRANJA[0], ancho, LOGO_FRANJA[1]))
            tx = LOGO_TEXTO[0] - lado - self.titulo_pil.width // 2
            ty = LOGO_TEXTO[1] - self.titulo_pil.height // 2
            letras = _I.new("L", silueta.size)
            letras.paste(self.titulo_pil, (tx, ty))
            siluetas[n] = _C.lighter(silueta, letras)
        return siluetas[n]

    def _animar_logo(self, n):
        self.logo_n = n  # el grande del inicio va por este mismo fotograma
        # Lo mueve el fondo; pero mientras entra lo demás el fondo está parado, y él no
        if (self.glitch is not None and self.glitch.estados is not None and not self.intro
                and self.inicio.itemcget(self.logo_grande.dibujo, "state") != "hidden"
                and self.inicio.winfo_ismapped()):
            self.logo_grande.pintar(gira=True)
        ancho, alto = LOGO_FOTOGRAMA
        columnas = self.logo_hoja.width() // ancho
        total = columnas * (self.logo_hoja.height() // alto)
        x, y = n % columnas * ancho, n // columnas * alto
        # Con el ratón encima (pasado su glitch): más deprisa y con más color (ver _logo_vivo)
        hoja = self.logo_hoja_viva if self.logo_rapido and self.logo_hoja_viva else self.logo_hoja
        self.tk.call(self.logo, "copy", hoja, "-from", x, y, x + ancho, y + alto)
        # Desde el que vaya: la animación de arranque lo pone por el suyo (ver intro.py)
        pausa = round(LOGO_PAUSA * LOGO_RAPIDO) if self.logo_rapido else LOGO_PAUSA
        salto = LOGO_SALTO if self.logo_rapido else 1  # además, salta fotogramas
        self.after(pausa, lambda: self._animar_logo((self.logo_n + salto) % total))

    def _logo_vivo(self, encima):
        """El ratón entra en la bola de la columna (o sale). Al entrar, cuando ya ha pasado su
        glitch y se han quitado las rayas: gira más deprisa y con un poco más de color."""
        self.logo_encima = encima
        if not encima:
            self.logo_rapido = False
            return
        sonido.radio(self)
        tirones = self.tirones_columna
        espera = max(0.0, (tirones.acaba or 0) - time.monotonic()) if tirones else 0.0
        self.after(round(espera * 1000 / 2), self._logo_acelerar)  # a mitad del glitch

    def _logo_acelerar(self):
        if not self.logo_encima:
            return
        if self.logo_hoja_viva is None:  # la primera vez: la hoja, con más saturación
            try:
                from PIL import ImageEnhance
                from PIL import ImageChops
                with Image.open(AQUI / "logo.png") as hoja:
                    hoja = hoja.convert("RGBA")
                viva = ImageEnhance.Color(hoja).enhance(LOGO_SATURACION)
                # El fondo (el color de la columna, que ya trae la hoja), tal cual: si no,
                # se vería un cuadrado alrededor de la bola
                fondo = Image.new("RGBA", hoja.size, hoja.getpixel((0, 0)))
                dibujo = ImageChops.difference(hoja, fondo).convert("L").point(lambda v: 255 if v > 6 else 0)
                viva = Image.composite(viva, hoja, dibujo)
                self.logo_hoja_viva = ImageTk.PhotoImage(viva, master=self)
            except (OSError, AttributeError, TypeError):
                return
        self.logo_rapido = True

    def _categoria(self, lat, titulo):
        """El título gris de una categoría del menú (HERRAMIENTAS, ARCHIVOS...)."""
        etiqueta = tk.Label(lat, text=titulo, bg=SUPERFICIE, fg=GRIS, font=(FUENTE_TITULO, 8, "bold"))
        etiqueta.pack(anchor="w", padx=4, pady=CATEGORIA_HUECO[0])
        self.categorias.append(etiqueta)

    def _apretar_columna(self, _ev=None):
        """Con la ventana baja, lo de abajo (el sol, SOPORTE, idioma y ayuda) no cabe debajo del
        último de la columna: entonces los de la columna se juntan lo justo para que quepa."""
        botones = (*self.menu.values(), *self.botones_panel.values(), self.btn_baul)
        # Lo que mide todo sin contar los huecos que cambian: así no va y viene
        fijo = (sum(b.winfo_reqheight() - 2 * int(str(b.cget("pady"))) + 2 for b in botones)
                + sum(e.winfo_reqheight() for e in self.categorias)
                + 10 + SOL_ASOMA + SOPORTE_ALTO + 10
                + sum(b.winfo_reqheight() for b in self.abajo) + 10 * (len(self.abajo) - 1) + 16)
        alto = self.btn_ultimo.master.winfo_height()
        ultimo = len(BOTON_RELLENO) - 1
        nivel = next((n for n in range(ultimo) if alto >= fijo + 2 * BOTON_RELLENO[n] * len(botones)
                      + sum(CATEGORIA_HUECO[n]) * len(self.categorias)), ultimo)
        if nivel == self.columna_apretada:
            return
        self.columna_apretada = nivel
        for boton in botones:
            boton.configure(pady=BOTON_RELLENO[nivel])
        for etiqueta in self.categorias:
            etiqueta.pack_configure(pady=CATEGORIA_HUECO[nivel])
        self.after(30, self._recolocar_marcas)  # con los botones ya en su sitio

    def _boton_menu(self, padre, clave, texto, comando):
        b = BotonMenu(padre, texto, comando, anchor="w", pady=8)
        b.configure(font=LETRA_MENU)
        b.pack(fill="x", pady=1)
        self.menu[clave] = b

    # ---------- Idioma ----------
    def _rotular_idioma(self):
        """El botón pone siempre IDIOMA (traducido): el que se usa se ve al desplegarlo."""

    def _menu_idioma(self):
        """Todos los idiomas; el que se usa, en un rectángulo morado."""
        m = menu(self)
        m.configure(font=LETRA_MENU, activebackground=BotonMenu.MORADO_ENCIMA)
        for codigo, nombre in idioma.IDIOMAS.items():
            actual = codigo == idioma.actual
            m.add_command(label=f"  {nombre.upper()}  ", command=lambda c=codigo: self.cambiar_idioma(c),
                          background=BotonMenu.MORADO if actual else SUPERFICIE)
        b = self.btn_idioma
        self.lista_idiomas = m
        self._marcar_idioma(True)
        m.bind("<Unmap>", lambda _e: self.lista_idiomas is m and self._marcar_idioma(False))
        m.update_idletasks()  # encima del botón: está abajo del todo
        mostrar_menu(m, b.winfo_rootx(), b.winfo_rooty() - m.winfo_reqheight())

    def _marcar_idioma(self, abierta):
        """El botón en morado y con su barrita mientras la lista está abierta."""
        self.btn_idioma.marcar(abierta)
        self._poner_marca("idioma", self.btn_idioma if abierta else None)

    def cambiar_idioma(self, codigo):
        """Cambia el idioma de la suite y de las herramientas abiertas, y lo guarda."""
        if codigo != idioma.actual:  # los textos glitchean solos al cambiar (ver idioma.py)
            self._cambiar_idioma(codigo)

    # Los navegadores que se ven (Mapa, Drive, o los del panel lateral) no son de Tk: al
    # cambiar de idioma, se tapa cada uno con una foto suya que glitchea, y la web cambia debajo
    GLITCH_NAVEGADOR = ("roto",) * 8  # como poco; los que recargan, hasta que acaban

    def _glitch_navegadores(self):
        if GlitchVentana is None or Captura is None:
            return
        from captura import foto
        zonas = []
        if self.actual in ("MAPA", "DRIVE") and self.actual in self.huecos:
            zonas.append(self.huecos[self.actual])
        if self.panel_abierto and self.en_panel in self.huecos:
            zonas.append(self.huecos[self.en_panel])
        for zona in zonas:
            carpeta = next(c for c, h in self.huecos.items() if h is zona)
            try:
                if not zona.winfo_ismapped():
                    continue
                caja = (zona.winfo_rootx() - self.winfo_rootx(), zona.winfo_rooty() - self.winfo_rooty())
                hasta = None
                if carpeta in ("MAPA", "DRIVE", "NAVEGADOR", "REDES"):  # recargan: hasta que avisen
                    listo = PROYECTOS / carpeta / "perfil" / "idioma_listo"
                    listo.unlink(missing_ok=True)
                    hasta = listo.exists
                GlitchVentana(self, foto(zona), None, caja, self.GLITCH_NAVEGADOR, hasta)
            except (OSError, tk.TclError, ValueError) as error:
                print(f"Sin glitch del navegador: {error!r}", flush=True)

    def _archivo_soporte(self):
        archivo = AQUI / f"soporte_{idioma.actual}.png"
        return archivo if archivo.exists() else AQUI / "soporte.png"

    def _soporte_idioma(self):
        """SOPORTE en el idioma nuevo: falla, y a mitad del fallo cambia la palabra."""
        def poner():
            try:
                self.foto_soporte.configure(width=0, height=0)  # que coja el tamaño de la nueva
                self.foto_soporte.configure(file=str(self._archivo_soporte()))
                self._colocar_abajo()
            except tk.TclError:
                pass
        tirones = getattr(self, "tirones_soporte", None)
        visible = self.soporte is not None and self.paisaje.itemcget(self.soporte_caja, "state") != "hidden"
        if tirones is None or not visible:
            poner()
            return
        tirones.al_pasar(self.soporte_caja)
        espera = max(0.0, (tirones.acaba or 0) - time.monotonic())
        self.after(round(espera * 1000 / 2), poner)

    def _cambiar_idioma(self, codigo):
        if self.actual != "inicio":
            self._glitch_navegadores()
        idioma.cambiar(codigo)
        self._rotular_idioma()
        for proceso in self.procesos.values():
            self._enviar(proceso, {"idioma": codigo})

    # ---------- Panel lateral (la IA o el navegador) ----------
    def _panel(self):
        self.ancho_panel = ANCHO_PANEL
        self.ancho_normal = ANCHO_PANEL  # el de todo lo que no es Instagram (lo cambia el borde)
        self.alto_cabecera = 0  # la de arriba del panel (ver _area_panel)
        panel = tk.Frame(self, bg=SUPERFICIE, width=ANCHO_PANEL)
        panel.pack_propagate(False)  # su ancho no depende de lo que tenga dentro
        # El borde derecho: se arrastra para ensanchar o estrechar el panel
        borde = tk.Frame(panel, bg=BORDE, width=6, cursor="sb_h_double_arrow")
        borde.pack(side="right", fill="y")
        borde.bind("<Enter>", lambda _e: borde.configure(bg=ACENTO))
        borde.bind("<Leave>", lambda _e: borde.configure(bg=BORDE))
        borde.bind("<ButtonPress-1>", self._agarrar_borde)
        borde.bind("<B1-Motion>", self._arrastrar_borde)
        cabecera = tk.Frame(panel, bg=SUPERFICIE, padx=12, pady=8)
        cabecera.pack(fill="x")
        self.titulo_panel = tk.Label(cabecera, text="", bg=SUPERFICIE, fg=TEXTO,
                                     font=(FUENTE_TITULO, 12, "bold"))
        self.titulo_panel.pack(side="left")
        # Junto al título, solo con las redes sociales, y no con YouTube (ahí no hay mutuals):
        # se desvanece (ver _ver_mutuals). Saca las listas del perfil que se ve (lo hace
        # REDES) y, cuando las tiene, las lleva a MUTUALS (ver _mutuals_listos)
        self.btn_mutuals = BotonMenu(cabecera, "Obtener mutuals",
                                     lambda: self._ordenar("REDES", "sacar_mutuals"), padx=10, pady=2)
        self.red_en_panel = None  # la que enseña REDES (lo cuenta ella)
        # Y con el navegador, sus pestañas, cada una con lo suyo (ver NAVEGADOR/interfaz.py)
        self.pestanas = tk.Frame(cabecera, bg=SUPERFICIE)
        self.botones_pestana = []
        for n in range(1, 5):
            boton = Boton(self.pestanas, str(n), lambda n=n: self._ordenar("NAVEGADOR", "pestana", n),
                          padx=8, pady=2)
            boton.pack(side="left", padx=(0, 4))
            self.botones_pestana.append(boton)
        self._marcar_pestana(1)
        Boton(cabecera, "✕", self.recoger_panel, padx=8, pady=2).pack(side="right")
        tk.Frame(panel, bg=BORDE, height=1).pack(fill="x")
        self.panel_abierto = False
        self.en_panel = None  # la carpeta que enseña (o la última que enseñó)
        return panel

    def _marcar_pestana(self, elegida):
        for n, boton in enumerate(self.botones_pestana, 1):
            boton.marcar(n == elegida)

    def _agarrar_borde(self, ev):
        # Distancia del ratón al borde, para que no dé un salto al empezar a arrastrar
        self.agarre = self.panel.winfo_rootx() + self.panel.winfo_width() - ev.x_root

    def _arrastrar_borde(self, ev):
        """Cambia el ancho del panel: el mismo para todo lo que se abre en él."""
        if "panel" in self.deslizando:
            return  # se está abriendo o cerrando
        x = self.panel.winfo_rootx()
        maximo = self.winfo_rootx() + self.winfo_width() - x - ANCHO_ZONA_MINIMO
        ancho = ev.x_root + self.agarre - x
        self.ancho_panel = self.panel_visible = max(ANCHO_PANEL_MINIMO, min(ancho, maximo))
        if not self._con_instagram():  # el de Instagram es fijo: no se guarda
            self.ancho_normal = self.ancho_panel
        self._recolocar()

    def _con_instagram(self):
        """Con lo que necesita un ancho fijo (Instagram o la terminal): no se guarda el suyo."""
        return (self.en_panel == "REDES" and self.red_en_panel in ("instagram", "twitter")
                or self.en_panel == "KERMINAL")

    def _ancho_que_toca(self):
        """Con Instagram, ANCHO_INSTAGRAM; con lo demás, el normal. Sin dejar a la
        herramienta de al lado menos de ANCHO_ZONA_MINIMO."""
        ancho = (ANCHO_TERMINAL if self.en_panel == "KERMINAL"
                 else ANCHO_INSTAGRAM if self._con_instagram() else self.ancho_normal)
        maximo = self.winfo_width() - ANCHO_MENU - ANCHO_ZONA_MINIMO
        return max(ANCHO_PANEL_MINIMO, min(ancho, maximo))

    def _ajustar_ancho_panel(self):
        """Pone el panel del ancho que toca: deslizándose, si está abierto."""
        hasta = self._ancho_que_toca()
        if not self.panel_abierto or "panel" in self.deslizando:
            self.ancho_panel = hasta  # al abrirse ya sale así
            return
        if hasta == self.ancho_panel:
            return

        def mover(ancho):
            self.ancho_panel = self.panel_visible = ancho
            self._recolocar()
        self._animar("ancho panel", self.ancho_panel, hasta, mover, dura=ANIMACION, suave=True)

    def alternar_panel(self, carpeta):
        """Despliega el panel con carpeta (la IA o el navegador), o lo recoge si ya la
        estaba enseñando. Lo que se recoge o se deja de ver sigue abierto por detrás:
        la conversación, la web y las sesiones siguen ahí la próxima vez."""
        if self.panel_abierto and self.en_panel == carpeta:
            self.recoger_panel()
            return
        cambio = self.panel_abierto  # ya enseñaba la otra
        self.en_panel = carpeta
        self._preparar(carpeta, self.panel)
        self._ajustar_ancho_panel()
        if cambio:
            self.telon_panel.fundir(self._ensenar_panel)
        else:
            self.panel_abierto = True
            self._deslizar("panel", self.ancho_panel)
            self._ensenar_panel()
        self._marcar_panel()

    REDES_SIN_MUTUALS = {"linkedin", "youtube"}

    def _ver_mutuals(self, suave=False):
        """El botón de obtener mutuals, a la vista o no según la red (desvaneciéndose)."""
        boton = self.btn_mutuals
        hasta = 0 if self.red_en_panel in self.REDES_SIN_MUTUALS else 100
        self._parar_animacion("mutuals")
        if not suave:
            boton.ver(hasta / 100)
        elif round(boton.visto * 100) != hasta:
            self._animar("mutuals", round(boton.visto * 100), hasta,
                         lambda n: boton.ver(n / 100), dura=0.3, suave=True)

    def _ensenar_panel(self):
        """Pone en el panel lo que toca (en_panel) y esconde lo demás."""
        for carpeta in PANELES:
            if carpeta != self.en_panel and carpeta in self.huecos:
                self.huecos[carpeta].pack_forget()
        self.titulo_panel.configure(text=PANELES[self.en_panel][1])
        if self.en_panel == "REDES":
            self.btn_mutuals.pack(side="left", padx=(12, 0))
            self._ver_mutuals()
        else:
            self.btn_mutuals.pack_forget()
        if self.en_panel == "NAVEGADOR":
            self.pestanas.pack(side="left", padx=(12, 0))
        else:
            self.pestanas.pack_forget()
        hueco = self.huecos.get(self.en_panel)
        if hueco is not None:  # si no, se acaba de cerrar sola
            hueco.pack(fill="both", expand=True)
            self._lanzar_si_falta(self.en_panel)

    def recoger_panel(self):
        """Recoge el panel. Lo que había dentro sigue abierto por detrás."""
        if not self.panel_abierto:
            return
        self.panel_abierto = False
        self._deslizar("panel", 0)
        self._marcar_panel()

    def _marcar_panel(self):
        for carpeta, boton in self.botones_panel.items():
            boton.marcar(self.panel_abierto and carpeta == self.en_panel)
        self._poner_marca("panel", self.botones_panel[self.en_panel] if self.panel_abierto else None)
        self.tareas.vistas()

    # ---------- Cajón del baúl ----------
    def _cajon_baul(self):
        cajon = tk.Frame(self, bg=FONDO, height=ALTO_CAJON)
        cajon.pack_propagate(False)  # su alto no depende de lo que tenga dentro
        tk.Frame(cajon, bg=BORDE, height=1).pack(side="top", fill="x")  # raya con la zona
        self.cajon_abierto = False
        return cajon

    def preparar_guia(self):
        """Lo pesado de la guía (su fondo y sus llamas), después del arranque."""
        if self.guia is not None:
            self.guia.preparar()

    def arrancar_baul(self):
        """El baúl va siempre, aunque el cajón esté cerrado: así recoge todo lo que pase
        en el tablón (lo que pones allí entra en el baúl; ver BAUL/baul.py)."""
        proceso = self.procesos.get(BAUL)
        if proceso is not None and proceso.poll() is None:
            return
        hueco = tk.Frame(self.cajon, bg=FONDO, container=True)
        hueco.pack(fill="both", expand=True)
        self.huecos[BAUL] = hueco
        self.update_idletasks()  # que el hueco exista para darle su id
        self.procesos[BAUL] = self._lanzar(BAUL, hueco)

    def alternar_baul(self):
        """Abre o cierra el cajón del baúl, abajo. Se queda abierto aunque cambies de
        herramienta; cerrado, el baúl sigue funcionando por detrás."""
        self.cajon_abierto = not self.cajon_abierto
        self.btn_baul.marcar(self.cajon_abierto)
        self._poner_marca("baul", self.btn_baul if self.cajon_abierto else None)
        if self.cajon_abierto:
            self.arrancar_baul()  # por si se cerró
        self._deslizar("cajon", ALTO_CAJON if self.cajon_abierto else 0)

    # ---------- Pantalla de inicio ----------
    def _pantalla_inicio(self, padre):
        """El gif de FONDO_INICIO llenándolo todo, con los carteles encima. Si no se
        puede (falta Pillow o el gif), los carteles sobre el fondo liso."""
        try:
            cuerpo = Fondo(padre, AQUI / FONDO_INICIO, bg=FONDO)
        except (TypeError, OSError):  # TypeError: Fondo es None
            cuerpo = tk.Canvas(padre, bg=FONDO, bd=0, highlightthickness=0)
        self.carteles = []
        boton = Cartel(cuerpo, self.carteles, ("abajo", "izquierda"), CARTEL_BRILLO)
        self.boton_inicio = boton
        self.redes = Redes(cuerpo, self.carteles)
        boton.al_pulsar(self._pulsar_inicio)
        # Abajo a la derecha, el idioma (ver Idiomas): al cambiarlo, solo fallan los botones
        self.idiomas = Idiomas(cuerpo, self.carteles, self._idioma_en_el_inicio)
        self.altavoz = Altavoz(cuerpo, self.idiomas, self._alternar_sonido)
        self.logo_grande = None
        if Fondo is not None and isinstance(cuerpo, Fondo):
            try:  # el logo de la columna en grande, arriba a la izquierda, y a la vez que él
                self.logo_grande = LogoGrande(
                    cuerpo, AQUI / "logo_grande.zip", lambda: self.logo_n,
                    lambda: (boton.escala, boton.margen, boton.tapado[0]))
                cuerpo.encima = self.logo_grande.pintar
            except (OSError, ValueError):
                pass  # sin él

        def rotular():  # una imagen por idioma, con el mismo neón del logo
            boton.poner(AQUI / f"boton_{idioma.actual}.png")
            for cartel in self.carteles:  # otra vez: la escala depende de todos
                cartel.tapar(*cartel.tapado)
            self.redes.tapar(*self.redes.tapado)
        rotular()
        idioma.al_cambiar(rotular)
        if LineaFuego is not None:
            try:  # al pasar el ratón por los botones, una línea de fuego encima
                cuerpo.fuego = LineaFuego(cuerpo)
            except (OSError, ValueError):
                pass
        if Glitch is not None and self.logo_grande is not None:
            grupos = [*self.redes.filas, (boton.recuadro, boton.dibujo), self.idiomas.principal,
                      self.altavoz.pieza]
            self.glitch = Glitch(cuerpo, cuerpo.dibujo, grupos, self.logo_grande.dibujo,
                                 self.pausar_fondo)
            self.tirones = Tirones(
                cuerpo, self.logo_grande,
                grupos,
                lambda: not (cuerpo.quieto or self.vuelo or self.glitch_espera
                             or self.glitch.estados is not None) and self.actual == "inicio"
                and cuerpo.winfo_viewable())
            cuerpo.bind("<Configure>", lambda _e: self.tirones.parar(), add="+")
            cuerpo.tirones = self.tirones  # al pasar el ratón por un botón (ver BotonNeon)
            # Las líneas de VHS encima de los botones (las del logo las pone él: ver fondo.py)
            # Atadas al recuadro, que no se esconde cuando el botón falla: así siguen encima
            idiomas = [self.altavoz.pieza[0], self.idiomas.principal[0], *(r for r, _l in self.idiomas.lista.values())]
            self.rayas = Rayas(cuerpo, [(fila[0], fila[0]) for fila in self.redes.filas]
                               + [(boton.recuadro, boton.recuadro)]
                               + [(recuadro, recuadro) for recuadro in idiomas],
                               se_puede=lambda: self.actual == "inicio")
            cuerpo.rayas = self.rayas  # al pasar el ratón, se quitan (ver BotonNeon)
        return cuerpo

    def _alternar_sonido(self):
        """Los dos altavoces, el de la primera pantalla y el de la columna, son el mismo."""
        sonido.alternar()
        self.altavoz.colocar()
        self.btn_sonido.refrescar()

    def _pulsar_inicio(self):
        """El botón de la pantalla de inicio: salen el menú y la guía de las herramientas."""
        self.mostrar("guia")

    # ---------- Cambiar de pantalla ----------
    def mostrar(self, clave):
        """Enseña una herramienta ya abierta, "guia" (el INICIO del menú) o "inicio" (la
        primera pantalla, sin menú ni paneles: lo que hubiera en ellos sigue por detrás)."""
        if clave != self.actual:
            antes = self.actual
            primera = antes is None  # al arrancar no hay nada que fundir
            self.actual = clave
            if primera:
                self._ensenar()
            else:
                # Con calma si hay que sacar o esconder el menú
                calma = (clave != "inicio") != self.menu_abierto
                sonido.esperar(CALMA_IDA + CALMA_MENU + CALMA_VUELTA + 0.7 if calma else FUNDIDO_IDA + FUNDIDO_VUELTA)
                self.telon.fundir(self._ensenar, calma)
                if "inicio" in (clave, antes):
                    self._volar_logo(a_la_columna=antes == "inicio")
        if clave == "inicio":
            self._apagar_menu()
        elif not self.logo_viene:  # si el logo va hacia la columna, al llegar
            self._marcar_menu()
            self._ver_menu(True)

    def _marcar_menu(self):
        """Enciende el botón de lo que se está viendo, con su rayita."""
        for c, b in self.menu.items():
            if b.marcado != (c == self.actual):
                b.marcar(c == self.actual)
        # Cada una con su barrita: no se desliza entre el inicio y las herramientas
        boton = self.menu.get(self.actual)
        self._poner_marca("inicio", boton if self.actual == "guia" else None)
        self._poner_marca("herramienta", boton if self.actual != "guia" else None)
        self.tareas.vistas()
        if self.actual == "MUTUALS" and self.mutuals_pendientes:
            self._mutuals_listos(self.mutuals_pendientes.pop(0))

    def _ayuda(self):
        if self.tutorial is not None:
            self.btn_tutorial._pintar()  # sin el brillo del ratón, que si no sale en la foto
            self.tutorial.empezar()

    def _capturar(self):
        if self.captura is not None:
            self.btn_captura._pintar()  # sin el brillo del ratón, que si no sale en la foto
            self.captura.empezar()

    def _ver_menu(self, ver):
        """Los botones de la columna y sus títulos aparecen, de arriba abajo, o desaparecen al
        revés. Sus huecos se quedan."""
        piezas = [w for w in self.btn_idioma.master.pack_slaves() if isinstance(w, tk.Label)]
        piezas = [self.btn_sonido, *piezas, *self.abajo]  # los últimos en aparecer, los primeros en irse

        def mover(n):
            self.menu_visto = n
            for i, pieza in enumerate(piezas):
                parte = n / 100 * (1 + MENU_ESCALON) - MENU_ESCALON * i / (len(piezas) - 1)
                parte = max(0, min(1, parte))
                if isinstance(pieza, BotonMenu):
                    pieza.ver(parte)
                    if pieza in self.abajo:
                        self._colocar_abajo()  # se van abriendo (ver colocar_abajo)
                else:
                    pieza.configure(fg=mezclar(SUPERFICIE, GRIS, parte))
            self.tareas.repintar()
        hasta = 100 if ver else 0
        self._parar_animacion("botones")
        if self.menu_visto != hasta:
            self._animar("botones", self.menu_visto, hasta, mover, suave=True,
                         dura=MENU_ENCENDER if ver else MENU_APAGAR - 0.03)

    def _apagar_menu(self):
        """Fuera los botones de la columna, deprisa: antes de que el logo despegue."""
        self._ver_menu(False)
        for boton in (*self.menu.values(), self.btn_baul, *self.botones_panel.values()):
            if boton.marcado:
                boton.marcar(False)
        for nombre in self.marcas:
            self._poner_marca(nombre, None, MENU_APAGAR - 0.03)

    def _idioma_en_el_inicio(self, codigo):
        """Desde la primera pantalla: solo fallan sus botones, y el cambio, por debajo."""
        cambiar = lambda: (self._cambiar_idioma(codigo), self.idiomas.colocar())  # noqa: E731
        if self.tirones is not None:
            self.tirones.todos(cambiar)
        else:
            cambiar()

    def _volar_logo(self, a_la_columna):
        """El logo es siempre el mismo: al salir de la primera pantalla encoge hasta su hueco
        en la columna, y al volver, al revés. Va por encima de todo, sin oscurecerse."""
        if getattr(self, "idiomas", None) is not None:
            self.idiomas.cerrar()
        self.logo_viene = False
        for tirones in (self.tirones, self.tirones_columna):
            if tirones is not None:
                tirones.parar()
        if getattr(self.inicio, "fuego", None) is not None:
            self.inicio.fuego.apagar_todo()  # aunque el ratón no haya salido del botón
        if (Vuelo is None or self.logo_grande is None or self.logo_columna is None or self.intro
                or not self.winfo_viewable()):
            return  # cada logo se queda en su sitio, y cambian con lo demás
        try:
            if self.vuelo is None:
                self.vuelo = Vuelo(self, self.logo_grande.fotogramas, VUELO_DURA)
        except (OSError, AttributeError):
            return

        def grande():  # el de la primera pantalla, con la ventana como está ahora
            cartel = self.carteles[0]
            escala = cartel._escala(self.winfo_width(), self.winfo_height())
            margen = round(CARTEL_MARGEN * escala)
            return (margen - round(LogoGrande.BRILLO * escala),
                    margen - round(LogoGrande.BRILLO_BOLA * escala), escala)

        def columna():  # el de la columna es igual, tres veces más pequeño
            ancho, _alto = LOGO_FOTOGRAMA
            tamano = ancho / LOGO_GRANDE[0]
            return ((ANCHO_MENU - ancho) / 2 - LogoGrande.BRILLO * tamano, LOGO_ARRIBA, tamano)

        def esconder():
            self.inicio.itemconfigure(self.logo_grande.dibujo, state="hidden")
            self._logo_columna(False)

        def llegar():
            if self.logo_viene:  # ya está en su hueco: ahora sí, los botones
                self.logo_viene = False
                self._marcar_menu()
                self._ver_menu(True)
            if self.glitch_espera:  # ...y entra lo demás
                self.glitch_espera = False
                self.after(GLITCH_ESPERA, self.glitch.empezar)
            # Los dos: el que no se ve, para cuando haga falta
            self.logo_grande.pintar(gira=True)
            self.inicio.itemconfigure(self.logo_grande.dibujo, state="normal")
            self._logo_columna(True)
            self.update_idletasks()

        sitios = (grande(), columna) if a_la_columna else (columna(), grande)
        self.logo_viene = a_la_columna
        self.glitch_espera = not a_la_columna and self.glitch is not None
        self.vuelo.ir(*sitios, VUELO_ESPERA if a_la_columna else MENU_APAGAR,
                      lambda: not self.menu_en_marcha() and (a_la_columna or self.inicio.winfo_ismapped()),
                      esconder, llegar)

    def _logo_columna(self, ver):
        """Enseña o esconde el logo de la columna (el hueco se queda)."""
        lienzo, estados = self.logo_columna
        for pieza, estado in estados.items():
            lienzo.itemconfigure(pieza, state=estado if ver else "hidden")

    def _ensenar(self):
        """Pone a la vista lo que toca (actual) y esconde lo demás. Con el telón en negro."""
        for w in self.zona.winfo_children():
            w.pack_forget()
        self._mover_menu()
        if self.actual == "inicio" and not self.menu_en_marcha():
            self._poner_inicio()
        if self.actual == "inicio":
            return  # si el menú aún se está escondiendo, la pone _menu_en_su_sitio
        de_inicio = bool(self.inicio.winfo_ismapped())
        self.inicio.place_forget()  # deja a la vista la zona, que está debajo
        if self.actual == "guia":
            if self.guia.llamas is not None:  # cuando ya empieza a verse (sale de negro)
                self.guia.llamas.esconder()
            self.guia.pack(fill="both", expand=True)
            if self.guia.llamas is not None:
                espera = FOGONAZO_DESDE_INICIO if de_inicio else FOGONAZO_ESPERA
                self.fogonazo_pendiente = espera  # lo lanza el telón al levantarse (volver)
                self.after(4000, self.guia.llamas.por_si_acaso)  # sin telón (minimizada...)
            return
        hueco = self.huecos.get(self.actual)
        if hueco is not None:  # si no, se acaba de cerrar sola
            hueco.pack(fill="both", expand=True)
            self._lanzar_si_falta(self.actual)

    def _poner_inicio(self):
        """La primera pantalla; vacía, si el logo aún viene de camino."""
        self.inicio.place(x=0, y=0, relwidth=1, relheight=1)
        self._recolocar()
        if self.glitch is not None:
            if self.glitch_espera:
                self.glitch.esconder()
            else:
                self.glitch.ensenar()

    def _mover_menu(self):
        """Saca el menú, o lo esconde en la pantalla de inicio (con los paneles). Va después
        de irse a negro: antes, se veía recolocarse todo a la vez."""
        con_menu = self.actual != "inicio"
        if con_menu != self.menu_abierto:
            self.menu_abierto = con_menu
            if con_menu and not self.menu_visible:
                # La malla del fondo, desde el principio: se dibuja y luego se enciende el sol
                self.suelo_tiempo, self.naciendo, self.sol_sale = 0, True, False
            self.configure(bg="#000000")  # que por detrás del menú también sea negro
            self.zona.configure(bg="#000000")
            self._deslizar("menu", ANCHO_MENU if con_menu else 0)
        if not con_menu:
            self.recoger_panel()
            if self.cajon_abierto:
                self.alternar_baul()

    def _menu_en_su_sitio(self):
        """El menú ha acabado de salir o de esconderse: ya puede aparecer lo que toca."""
        self.configure(bg=FONDO)
        self.zona.configure(bg=FONDO)
        if self.telon.cambios:
            return  # se ha pulsado otra cosa y aún se está yendo a negro
        if self.actual == "inicio":
            self._poner_inicio()
        self.update_idletasks()
        self.telon.volver()

    def _preparar(self, carpeta, padre):
        """Si no está abierta, le hace su hueco; se arranca al enseñarla (_lanzar_si_falta)."""
        proceso = self.procesos.get(carpeta)
        if carpeta in self.por_lanzar or (proceso is not None and proceso.poll() is None):
            return
        if proceso is not None:  # se cerró y aún no se había quitado
            del self.procesos[carpeta]
            self._quitar_carga(carpeta)
            self.huecos.pop(carpeta).destroy()
        self.huecos[carpeta] = tk.Frame(padre, bg=FONDO, container=True)
        self.por_lanzar.add(carpeta)

    def _lanzar_si_falta(self, carpeta):
        if carpeta not in self.por_lanzar or carpeta in self.esperan_version:
            return
        hueco = self.huecos[carpeta]
        if self.actualizador.ocupada(carpeta):
            self.esperan_version.add(carpeta)
            self._tapar_carga(carpeta, hueco, ESPERA_VERSION * 1000 + ESPERA_CARGA)
            self._esperar_version(carpeta, time.monotonic() + ESPERA_VERSION)
            return
        self._lanzar_ya(carpeta, hueco)

    def _esperar_version(self, carpeta, hasta):
        """Con la pantalla de carga puesta, hasta que acabe de actualizarse."""
        if self.actualizador.ocupada(carpeta) and time.monotonic() < hasta:
            self.after(200, self._esperar_version, carpeta, hasta)
            return
        self.esperan_version.discard(carpeta)
        self._lanzar_ya(carpeta, self.huecos[carpeta])

    def _lanzar_ya(self, carpeta, hueco):
        self.por_lanzar.discard(carpeta)
        self.actualizador.aplicar(carpeta)
        self._tapar_carga(carpeta, hueco)
        self.update_idletasks()  # que el hueco exista para darle su id
        self.procesos[carpeta] = self._lanzar(carpeta, hueco)
        if carpeta in self.encargos:
            self._enviar(self.procesos[carpeta], self.encargos.pop(carpeta))

    def _boton_de(self, carpeta):
        """El de esa herramienta en la columna."""
        return self.btn_baul if carpeta == BAUL else self.menu.get(carpeta) or self.botones_panel.get(carpeta)

    def _se_ve(self, carpeta):
        if carpeta == BAUL:
            return self.cajon_abierto
        return carpeta == self.actual or (self.panel_abierto and carpeta == self.en_panel)

    def _ordenar(self, carpeta, orden, datos=None):
        """Le pide algo a una herramienta (ver incrustar.py), con sus datos si los hay. Si aún
        no ha arrancado, en cuanto lo haga."""
        mensaje = {"orden": orden} if datos is None else {"orden": orden, "datos": datos}
        proceso = self.procesos.get(carpeta)
        if proceso is not None and proceso.poll() is None:
            self._enviar(proceso, mensaje)
        elif carpeta in self.por_lanzar:
            self.encargos[carpeta] = mensaje

    def _mutuals_listos(self, datos):
        """REDES ya tiene las listas de un perfil: MUTUALS, a la vista, con su ventana de
        perfil nuevo ya rellena, en medio del panel lateral."""
        if self.panel_abierto:
            datos["centro"] = (self.panel.winfo_rootx() + self.panel.winfo_width() // 2,
                               self.panel.winfo_rooty() + self.panel.winfo_height() // 3)
        if self.actual != "MUTUALS":
            self.abrir_de_la_guia("MUTUALS")
        self._ordenar("MUTUALS", "nuevo_perfil", datos)

    def _poner_marca(self, nombre, boton, dura=ANIMACION):
        """Lleva esa barrita junto a boton: crece si no se veía, o se desliza desde el otro
        botón. Con boton None, encoge hasta quitarse."""
        marca, animacion = self.marcas[nombre], f"marca {nombre}"
        self.marcados[nombre] = boton
        if boton is None:
            if not marca.winfo_manager():
                return
            centro, alto = marca.winfo_y() + marca.winfo_height() // 2, marca.winfo_height()
            self._animar(animacion, alto, 0, lambda v: marca.place_configure(
                y=centro - v // 2, height=max(1, v)), marca.place_forget, dura)
            return
        if not boton.winfo_ismapped():  # al arrancar: aún no se sabe dónde va cada botón
            self._parar_animacion(animacion)
            self.animaciones[animacion] = self.after(50, self._poner_marca, nombre, boton)
            return
        y, alto = boton.winfo_y(), boton.winfo_height()
        if marca.winfo_manager() and abs(marca.winfo_y() - y) >= alto:  # viene de otro botón
            self._animar(animacion, marca.winfo_y(), y,
                         lambda v: marca.place_configure(y=v, height=alto))
            return
        desde = marca.winfo_height() if marca.winfo_manager() else 0
        marca.place(x=-8, y=y + (alto - desde) // 2, height=max(1, desde))  # en el margen
        self._animar(animacion, desde, alto, lambda v: marca.place_configure(
            y=y + (alto - v) // 2, height=max(1, v)))

    def _recolocar_marcas(self):
        """Las barritas, otra vez a la altura de su botón (la columna se ha apretado)."""
        for nombre, boton in self.marcados.items():
            if boton is not None and boton.winfo_ismapped() and self.marcas[nombre].winfo_manager():
                self._parar_animacion(f"marca {nombre}")
                self.marcas[nombre].place_configure(y=boton.winfo_y(), height=boton.winfo_height())

    # ---------- Pantalla de carga ----------
    def _tapar_carga(self, carpeta, hueco, dura=ESPERA_CARGA):
        """Tapa el hueco con la bola girando hasta que la herramienta avisa de que ya se ve."""
        self._quitar_carga(carpeta)
        carga = self.cargas[carpeta] = self._pantalla_carga(hueco.master)
        carga.place(in_=hueco, x=0, y=0, relwidth=1, relheight=1)  # se esconde con el hueco
        tk.Misc.lift(carga)
        self.after(dura, self._quitar_carga, carpeta, carga)

    def _pantalla_carga(self, padre):
        """Negra, con la bola girando y CARGANDO en el centro. Se para sola al destruirla."""
        carga = tk.Canvas(padre, bg="#000000", bd=0, highlightthickness=0)
        bola = carga.create_image(0, 0)
        texto = carga.create_text(0, 0, text=idioma.t("CARGANDO"), fill=GRIS, font=LETRA_MENU)

        def centrar(ev):
            carga.coords(bola, ev.width // 2, ev.height // 2)
            carga.coords(texto, ev.width // 2, ev.height // 2 + CARGA_LADO // 2 + 24)
        carga.bind("<Configure>", centrar)
        self._girar_carga(carga, bola)
        return carga

    def _girar_carga(self, carga, bola):
        if not carga.winfo_exists():
            return  # ya se ha quitado
        if self.bolas is None:  # la primera vez: carga.png tiene los fotogramas en fila
            try:
                hoja = tk.PhotoImage(master=self, file=str(AQUI / "carga.png"))
            except tk.TclError:
                return  # sin la imagen, solo el texto
            self.bolas = []
            for x in range(0, hoja.width(), CARGA_LADO):
                foto = tk.PhotoImage(master=self, width=CARGA_LADO, height=CARGA_LADO)
                self.tk.call(foto, "copy", hoja, "-from", x, 0, x + CARGA_LADO, CARGA_LADO)
                self.bolas.append(foto)
        # Por el reloj: todas van a la vez, y no se nota el cambio de una a otra
        n = int(time.monotonic() * 1000 / CARGA_PAUSA)
        carga.itemconfigure(bola, image=self.bolas[n % len(self.bolas)])
        self.after(CARGA_PAUSA, self._girar_carga, carga, bola)

    def _levantar_carga(self, carpeta):
        """La herramienta ya se ve: la pantalla de carga se desvanece y aparece."""
        if carpeta == self.actual:
            self.telon.destapar(lambda: self._quitar_carga(carpeta))
        elif carpeta == self.en_panel and self.panel_abierto and "panel" not in self.deslizando:
            self.telon_panel.destapar(lambda: self._quitar_carga(carpeta))
        else:
            self._quitar_carga(carpeta)

    def _quitar_carga(self, carpeta, solo=None):
        """solo: quitarla únicamente si sigue siendo esa (y no la de otra vez)."""
        carga = self.cargas.get(carpeta)
        if carga is not None and solo in (None, carga):
            del self.cargas[carpeta]
            carga.destroy()

    def abrir(self, carpeta):
        """Abre la herramienta aquí dentro. Si ya estaba abierta, solo la enseña; y si
        es la que se está viendo, la quita y queda la guía (ella sigue por detrás)."""
        if self.actual == carpeta:
            self.mostrar("guia")
        else:
            self._preparar(carpeta, self.zona)
            self.mostrar(carpeta)

    def abrir_de_la_guia(self, carpeta):
        """Al pulsar una tarjeta: abre lo que sea, esté donde esté (nunca lo cierra)."""
        if carpeta == BAUL:
            if not self.cajon_abierto:
                self.alternar_baul()
        elif carpeta == CAPTURA:
            self._capturar()
        elif carpeta in PANELES:
            if not (self.panel_abierto and self.en_panel == carpeta):
                self.alternar_panel(carpeta)
        else:
            self.abrir(carpeta)

    def _lanzar(self, carpeta, hueco):
        """Arranca la herramienta de carpeta dibujándose dentro de hueco (ver incrustar.py),
        con su canal para avisar a la suite."""
        ruta = PROYECTOS / CARPETAS.get(carpeta, carpeta)
        python = ruta / ".venv" / "bin" / "python"
        leer, escribir = os.pipe()
        try:
            proceso = subprocess.Popen(
                [str(python if python.exists() else sys.executable), str(AQUI / "incrustar.py"),
                 str(hueco.winfo_id()), str(ruta / "interfaz.py")],
                cwd=ruta, stdin=subprocess.PIPE, text=True, pass_fds=(escribir,),
                env={**os.environ, "IBERUS_AVISOS": str(escribir)})
        except BaseException:
            os.close(leer)
            raise
        finally:
            os.close(escribir)  # la herramienta tiene el suyo; así, al cerrarse, el canal acaba
        threading.Thread(target=self._escuchar, args=(carpeta, leer), daemon=True).start()
        return proceso

    def _escuchar(self, carpeta, canal):
        """Hilo aparte: lee los avisos de una herramienta (tkinter solo desde el principal)."""
        with open(canal, encoding="utf-8") as avisos:
            for linea in avisos:
                try:
                    self.avisos.put((carpeta, json.loads(linea)))
                except ValueError:
                    pass

    def _leer_avisos(self):
        while not self.avisos.empty():
            carpeta, aviso = self.avisos.get()
            if "lista" in aviso:
                self._levantar_carga(carpeta)
            if carpeta == "REDES" and "mutuals_listos" in aviso:
                datos = aviso["mutuals_listos"]
                if self._se_ve("REDES") or self._se_ve("MUTUALS"):
                    self._mutuals_listos(datos)
                else:  # está con otra cosa: que no se le cambie la pantalla
                    self.mutuals_pendientes.append(datos)
                    self.tareas.hecho("MUTUALS", f"Mutuals de @{datos['usuario']} "
                                      + {"incompleta": "incompletos", "completa": "listos"}.get(
                                          datos.get("estado"), "sin comprobar"))
            if carpeta == "NAVEGADOR" and "pestana" in aviso:
                self._marcar_pestana(aviso["pestana"])
            if "tarea" in aviso:
                self.tareas.contar(carpeta, aviso)
            if carpeta == "REDES" and "red" in aviso:
                self.red_en_panel = aviso["red"]
                self._ver_mutuals(suave=True)
                if self.en_panel == "REDES":
                    self._ajustar_ancho_panel()
            if aviso.get("abrir") in (*PANELES, "USUARIOS"):
                self.abrir_de_la_guia(aviso["abrir"])
                self._ordenar(aviso["abrir"], aviso.get("orden"), aviso.get("datos"))
            if "soltar" in aviso:
                self._repartir(aviso["soltar"], aviso["x"], aviso["y"],
                               {k: aviso[k] for k in ("texto", "adjuntos") if k in aviso})
        self.after(40, self._leer_avisos)

    def _soltar(self, ev):
        """Archivos soltados encima de la suite (desde el explorador, por ejemplo)."""
        self._repartir(self.tk.splitlist(ev.data), ev.x_root, ev.y_root)
        return ev.action

    def _repartir(self, rutas, x, y, extra=None):
        """Da los archivos soltados en (x, y) de la pantalla a lo que haya ahí: el panel
        lateral (la IA o el navegador), el baúl o la herramienta que se está viendo (ver
        incrustar.py). extra: el texto de una nota y sus adjuntos, si los hay (los usa la IA)."""
        hueco_panel, hueco_baul = self.huecos.get(self.en_panel), self.huecos.get(BAUL)
        if self.menu_abierto and _dentro(self.btn_baul, x, y):  # encima de su botón: al baúl, y se abre para verlo
            if not self.cajon_abierto:
                self.alternar_baul()
            proceso = self.procesos.get(BAUL)
        elif self.panel_abierto and hueco_panel is not None and _dentro(hueco_panel, x, y):
            proceso = self.procesos.get(self.en_panel)
        elif self.cajon_abierto and hueco_baul is not None and _dentro(hueco_baul, x, y):
            proceso = self.procesos.get(BAUL)
        elif _dentro(self.zona, x, y):
            proceso = self.procesos.get(self.actual)
        else:
            return  # en el resto del menú de la izquierda no hay dónde soltar
        if proceso is not None:
            self._enviar(proceso, {"rutas": list(rutas), "x": x, "y": y, **(extra or {})})

    @staticmethod
    def _enviar(proceso, mensaje):
        """Manda un aviso a una herramienta abierta (lo recibe incrustar.py)."""
        try:
            proceso.stdin.write(json.dumps(mensaje) + "\n")
            proceso.stdin.flush()
        except OSError:
            pass  # la herramienta se acaba de cerrar

    def _vigilar(self):
        """Si una herramienta se cierra sola (o falla), quita su hueco y queda la guía."""
        for carpeta, proceso in list(self.procesos.items()):
            if proceso.poll() is not None:
                del self.procesos[carpeta]
                self.tareas.olvidar(carpeta)
                self._quitar_carga(carpeta)
                self.huecos.pop(carpeta).destroy()
                if self.actual == carpeta:
                    self.mostrar("guia")
                elif carpeta == self.en_panel and self.panel_abierto:
                    self.recoger_panel()  # al volver a abrirlo, arranca otra vez
                elif carpeta == BAUL:  # se ha cerrado solo: que siga recogiendo
                    if self.cajon_abierto:
                        self.alternar_baul()
                    self.reinicios_baul += 1
                    if self.reinicios_baul <= 3:  # si falla siempre, no insistir sin fin
                        self.after(2000, self.arrancar_baul)
        self.after(500, self._vigilar)

    def cerrar(self):
        if self.intro:
            self.intro.callar()  # si se cierra en plena animación de arranque
        if self.vuelo:
            self.vuelo.cerrar()
        self.actualizador.parar()
        for proceso in self.procesos.values():
            proceso.terminate()
        self.destroy()
        hasta = time.monotonic() + 2  # ya sin ventana: que acaben de cerrarse, y a lo nuevo
        for proceso in self.procesos.values():
            try:
                proceso.wait(max(0, hasta - time.monotonic()))
            except subprocess.TimeoutExpired:
                pass
        self.actualizador.aplicar(cerrando=True)


def usar_entorno_del_proyecto():
    """Si falta tkinterdnd2 o Pillow, vuelve a arrancar con el Python del .venv de la suite."""
    if DND_FILES is not None and Fondo is not None:
        return
    carpeta = AQUI / ".venv"
    python = carpeta / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if python.exists() and Path(sys.prefix).resolve() != carpeta.resolve():
        os.execv(python, [str(python), str(Path(__file__).resolve()), *sys.argv[1:]])


if __name__ == "__main__":
    usar_entorno_del_proyecto()
    Suite().mainloop()
