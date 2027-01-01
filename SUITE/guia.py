"""La guía: una tarjeta por herramienta con lo que hace y un botón para abrirla.

Es el INICIO del menú, y lo que queda al quitar una herramienta. Las tarjetas se reparten
en columnas según el ancho; si no caben a lo alto, se baja con la rueda. Detrás, un gif.
Los dibujos se hacen aquí mismo con Pillow; sin él, las tarjetas salen sin dibujo.
"""
import random
import threading
import time
import tkinter as tk
from pathlib import Path

from estilo import (ACENTO, ACENTO_HOVER, BORDE, COLORES, COLUMNA, FONDO, FUENTE, FUENTE_TITULO,
                    GRIS, PUNTOS, SUPERFICIE, SUPERFICIE2, TEXTO, Boton, mezclar, repintar_textos)

import idioma
import seleccion
import sonido

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageSequence, ImageTk
    from fondo import Fondo, pantalla_mayor
    from fuego import ESPASMOS, LineaFuego
    from lineas import PASO, desplazamiento, rayar_en
except ImportError:
    Image = Fondo = None

FONDO_GUIA = Path(__file__).resolve().parent / "oimuoo.gif"  # una vidriera morada, animada
# Unas llamas moradas, con transparencia, pegadas abajo de lado a lado (ver Llamas)
LLAMAS = Path(__file__).resolve().parent / "GIF de ChatGPT 20 dic 2026, 22_45_55.gif"

COLUMNAS = 3          # tarjetas por fila
ANCHO_TARJETA = 330   # como poco: de ahí salen las columnas que caben (al tamaño de REFERENCIA)
# El tamaño (de la guía, sin la columna de la suite) al que todo se ve a su medida: es el de
# la suite al abrirse. Más grande, todo crece en proporción (tarjetas, dibujos, letras,
# márgenes) con las mismas columnas; más pequeño, encoge, hasta ESCALA_MINIMA
REFERENCIA = (1384, 1000)
ESCALA_MINIMA = 0.7
SEPARACION = 14       # entre columnas de tarjetas
SEPARACION_FILAS = 26  # entre filas: que la línea de fuego de al pasar el ratón no roce
MARGEN = 22
BORDE_ENCENDER = 0.14  # segundos que tarda en encenderse el borde de una tarjeta...
BORDE_APAGAR = 0.22    # ...y en apagarse
DIBUJO = (280, 104)   # ancho y alto de los dibujos
RAYAS = (3, 1)  # las líneas de VHS de los dibujos: píxeles de una a la siguiente, y de grosor
SANGRADO = 1.8  # cuánto se derrama el color de los dibujos: 0, nada; 1, poco; 3, mucho
# El neón de los dibujos (ver _neon): (radio, a lo ancho y a lo alto, y fuerza) de cada halo. El segundo
# es más ancho que alto: el color se corre hacia los lados, como en una tele vieja
NEON = (((2, 2), 0.7), ((9, 5), 0.75))
CALIDAD = 4           # se dibujan tantas veces más grandes y se reducen: bordes suaves

CAPTURA = "captura"  # no tiene carpeta: la hace la propia suite (ver captura.py)
# carpeta -> (título, qué es y qué hace)
HERRAMIENTAS = {
    "DATOS": ("TABLÓN", (
        "Tablón para organizar una investigación, donde se juntan imágenes, notas, archivos "
        "y bases de datos y se conectan entre sí con flechas para ver cómo se relacionan.")),
    "MUTUALS": ("MUTUALS", (
        "Compara la lista de seguidores de un perfil con la de seguidos para obtener las "
        "cuentas que aparecen en las dos, y guarda el resultado de cada perfil con sus "
        "versiones anteriores.")),
    "METADATOS": ("METADATOS", (
        "Lee los datos que guarda una foto, como la fecha, el móvil o la cámara y la "
        "ubicación GPS, y calcula su huella SHA-256 para poder demostrar que el archivo no "
        "se ha modificado.")),
    "FOTOGRAMETRIA": ("FOTOGRAMETRÍA", (
        "Mide distancias, alturas y ángulos en una foto a partir de algo de medida conocida, "
        "corrige la perspectiva del suelo para medirlo como si se viera desde arriba y da el "
        "margen de error de cada medida.")),
    "MAPA": ("MAPA", (
        "Google Maps integrado en la suite, con vista de satélite, Street View y rutas, y "
        "con capturas de cualquier zona que se pueden guardar o pasar al Tablón.")),
    "USUARIOS": ("RASTREAR", (
        "Busca en qué webs existe un nombre de usuario o está registrado un correo, separa "
        "las que lo confirman de las que no, y guarda cada búsqueda o la lleva al Tablón como "
        "una identidad.")),
    "CORREOS": ("CORREOS", (
        "Escribe un correo al que le faltan letras, con asteriscos en su sitio para probar "
        "cuáles son, y guarda los resultados en una lista que se puede copiar o llevar al "
        "Tablón.")),
    "DORKS": ("DORKS", (
        "Prepara búsquedas avanzadas en Google, Bing, DuckDuckGo o Yandex para encontrar las "
        "publicaciones y los reels de Instagram donde sale un usuario, y las abre en el "
        "Navegador.")),
    CAPTURA: ("CAPTURA", (
        "Congela lo que se ve en la ventana de la suite para recortar cualquier zona, y "
        "copiarla, guardarla en el ordenador o mandarla al Tablón o al Baúl.")),
}
A_MANO = {
    "BAUL": ("BAÚL", (
        "Guarda en un mismo sitio los archivos y las notas de todos los escritorios del "
        "Tablón, incluso los que ya se han borrado de él, para poder usarlos desde cualquier "
        "herramienta.")),
    "DRIVE": ("DRIVE", (
        "Google Drive integrado en la suite, con la propia cuenta, y con capturas de cualquier "
        "zona que se pueden guardar o pasar al Tablón.")),
    "IA": ("IA", (
        "Panel lateral con las webs oficiales de Claude, ChatGPT y Gemini, cada una con su "
        "propia cuenta y sus conversaciones, que se mantienen abiertas al cambiar de "
        "herramienta.")),
    "REDES": ("REDES SOCIALES", (
        "Panel lateral con las webs oficiales de Instagram, Twitter, YouTube y LinkedIn, cada "
        "una en su pestaña y con su propia sesión, que se mantienen abiertas al cambiar de "
        "herramienta.")),
    "NAVEGADOR": ("NAVEGADOR", (
        "Navegador web en el panel lateral para consultar cualquier página sin salir de la "
        "suite, que sigue abierto mientras se trabaja con el resto de herramientas.")),
    "KERMINAL": ("KERMINAL", (
        "Terminal en el panel lateral con una lista de comandos al lado, que se guardan una vez "
        "y se ejecutan con un clic, y que sigue abierta mientras se trabaja con el resto de "
        "herramientas.")),
}


# ---------- Los dibujos ----------
class _Lapiz:
    """Dibuja con las medidas de DIBUJO, aunque por dentro vaya CALIDAD veces más grande."""

    def __init__(self):
        self.imagen = Image.new("RGB", [n * CALIDAD for n in DIBUJO], COLUMNA)
        self.d = ImageDraw.Draw(self.imagen)
        for x in range(10, DIBUJO[0], 20):  # los puntitos del tablón
            for y in range(12, DIBUJO[1], 20):
                self.circulo(x, y, 0.8, PUNTOS)

    @staticmethod
    def _g(*numeros):
        return [n * CALIDAD for n in numeros]

    def caja(self, x1, y1, x2, y2, relleno=None, borde=None, radio=3, grosor=1.5):
        self.d.rounded_rectangle(self._g(x1, y1, x2, y2), radio * CALIDAD, relleno, borde,
                                 round(grosor * CALIDAD) if borde else 0)

    def circulo(self, x, y, r, relleno=None, borde=None, grosor=1.5):
        self.d.ellipse(self._g(x - r, y - r, x + r, y + r), relleno, borde,
                       round(grosor * CALIDAD) if borde else 0)

    def linea(self, *puntos, color, grosor=1.5):
        self.d.line(self._g(*puntos), color, round(grosor * CALIDAD), joint="curve")

    def forma(self, *puntos, relleno):
        self.d.polygon(self._g(*puntos), relleno)

    def rayas(self, x, y, largos, color, paso=7, grosor=2):
        """Unas líneas de texto de mentira."""
        for i, largo in enumerate(largos):
            self.linea(x, y + i * paso, x + largo, y + i * paso, color=color, grosor=grosor)

    def chincheta(self, x, y, color):
        """La de los mapas, con la punta en (x, y)."""
        self.forma(x - 7.4, y - 14, x + 7.4, y - 14, x, y, relleno=color)
        self.circulo(x, y - 17, 8.5, color)
        self.circulo(x, y - 17, 3, COLUMNA)

    def foto(self, x1, y1, x2, y2):
        self.caja(x1, y1, x2, y2, SUPERFICIE2, ACENTO_HOVER)
        ancho, alto = x2 - x1, y2 - y1
        self.circulo(x1 + ancho * .74, y1 + alto * .3, alto * .1, COLORES[1])
        self.forma(x1 + 4, y2 - 4, x1 + ancho * .38, y1 + alto * .36, x1 + ancho * .7, y2 - 4,
                   relleno=ACENTO)
        self.forma(x1 + ancho * .45, y2 - 4, x1 + ancho * .72, y1 + alto * .56, x2 - 4, y2 - 4,
                   relleno=COLORES[4])


def _tablon(p):
    rojo = COLORES[0]
    p.linea(80, 36, 140, 64, color=rojo, grosor=2)
    p.linea(140, 64, 208, 32, color=rojo, grosor=2)
    p.foto(42, 14, 100, 58)
    p.caja(112, 50, 168, 92, COLORES[1])
    p.rayas(119, 61, (38, 30, 36, 20), "#8a6a1c")
    p.caja(182, 14, 240, 52, SUPERFICIE2, ACENTO_HOVER)
    p.circulo(195, 28, 6, COLORES[4])
    p.rayas(207, 25, (24, 18), GRIS)
    p.rayas(189, 42, (40,), BORDE)
    for x, y in ((71, 14), (140, 50), (211, 14)):
        p.circulo(x, y, 3.2, rojo)


def _mutuals(p):
    filas = (22, 52, 82)
    for a, b, comun in ((0, 0, True), (1, 2, True), (2, 1, False), (0, 1, False), (1, 0, False)):
        p.linea(70, filas[a], 210, filas[b], color=ACENTO_HOVER if comun else BORDE,
                grosor=2.4 if comun else 1.2)
    for x, comunes in ((70, (0, 1)), (210, (0, 2))):
        for i, y in enumerate(filas):
            dentro = i in comunes
            p.circulo(x, y, 12, ACENTO if dentro else SUPERFICIE2, COLORES[4] if dentro else BORDE)
            color = TEXTO if dentro else GRIS
            p.circulo(x, y - 3, 3.4, color)
            p.d.pieslice(p._g(x - 6.5, y + 1.5, x + 6.5, y + 14), 180, 360, color)


def _metadatos(p):
    p.foto(34, 18, 130, 86)
    p.linea(130, 52, 152, 52, color=ACENTO_HOVER)
    p.caja(152, 18, 246, 86, SUPERFICIE2, BORDE)
    for y, largo, color in ((31, 44, COLORES[3]), (45, 54, COLORES[2]), (59, 36, COLORES[1])):
        p.circulo(163, y, 2.8, color)
        p.rayas(172, y, (largo,), GRIS)
    p.circulo(163, 73, 2.8, COLORES[0])
    p.rayas(172, 73, (62,), COLORES[4])


def _medir(p):
    # El suelo en perspectiva, con sus baldosas hacia el punto de fuga
    p.forma(46, 94, 234, 94, 178, 40, 102, 40, relleno=SUPERFICIE2)
    fuga = (140, 4)
    for x in (46, 84, 122, 160, 198, 234):
        f = (40 - 94) / (fuga[1] - 94)
        p.linea(x, 94, x + (fuga[0] - x) * f, 40, color=BORDE, grosor=1.2)
    for y, (x1, x2) in ((52, (93, 187)), (66, (82, 198)), (80, (67, 213))):
        p.linea(x1, y, x2, y, color=BORDE, grosor=1.2)
    # Algo rectangular del suelo, de medidas conocidas: la referencia
    esquinas = ((70, 84), (116, 84), (111, 70), (77, 70))
    p.linea(*[c for e in esquinas + esquinas[:1] for c in e], color=COLORES[2], grosor=2)
    for x, y in esquinas:
        p.circulo(x, y, 2.6, COLORES[2])
    # Una distancia por el suelo
    p.linea(130, 90, 172, 52, color=COLORES[4], grosor=2)
    for x, y in ((130, 90), (172, 52)):
        p.circulo(x, y, 2.8, COLORES[4])
    # Algo de pie, y su altura al lado con sus topes
    p.caja(189, 22, 196, 76, TEXTO, radio=1.5)
    p.linea(207, 76, 207, 22, color=COLORES[0], grosor=2)
    for y in (22, 76):
        p.linea(202, y, 212, y, color=COLORES[0], grosor=2)
    # El horizonte, de puntos
    for x in range(40, 240, 9):
        p.linea(x, 14, x + 4, 14, color=GRIS, grosor=1.2)


def _mapa(p):
    p.caja(34, 12, 246, 92, SUPERFICIE2, BORDE)
    for puntos in ((36, 38, 244, 26), (36, 70, 244, 78), (82, 14, 70, 90), (148, 14, 160, 90),
                   (206, 14, 198, 90)):
        p.linea(*puntos, color=BORDE, grosor=4)
    p.forma(88, 42, 142, 39, 148, 68, 84, 68, relleno="#1f3a3a")
    p.linea(54, 82, 74, 72, 78, 38, 151, 31, 156, 62, color=ACENTO_HOVER, grosor=2.6)
    p.circulo(54, 82, 3.6, TEXTO)
    p.chincheta(156, 62, COLORES[0])
    for x in range(126, 222, 10):  # el recuadro de la captura
        for y in (22, 84):
            p.linea(x, y, x + 5, y, color=TEXTO, grosor=1.2)
    for y in range(22, 84, 10):
        for x in (126, 221):
            p.linea(x, y, x, min(y + 5, 84), color=TEXTO, grosor=1.2)


def _baul(p):
    for x, y, color in ((62, 24, COLORES[3]), (118, 14, COLORES[4]), (174, 24, COLORES[1])):
        p.caja(x, y, x + 44, y + 54, SUPERFICIE2, color)
        p.caja(x + 7, y + 8, x + 37, y + 24, color, radio=2)
        p.rayas(x + 8, y + 33, (28, 20), GRIS)
    p.caja(40, 62, 240, 94, SUPERFICIE, ACENTO_HOVER, radio=4)
    p.caja(120, 73, 160, 80, ACENTO, radio=3.5)


def _ia(p):
    p.caja(40, 14, 168, 50, SUPERFICIE2, BORDE, radio=8)
    p.forma(54, 49, 70, 49, 54, 60, relleno=SUPERFICIE2)
    p.rayas(54, 26, (96, 70), GRIS, paso=11)
    p.caja(112, 58, 240, 92, ACENTO, radio=8)
    p.rayas(126, 70, (98, 60), TEXTO, paso=10)
    p.caja(196, 16, 224, 46, SUPERFICIE, COLORES[3])  # un archivo que se suelta en el chat
    p.rayas(202, 26, (16, 16, 9), COLORES[3], paso=6, grosor=1.6)


def _redes(p):
    for x, y, color in ((46, 22, COLORES[0]), (46, 62, COLORES[3])):  # publicaciones
        p.caja(x, y, x + 76, y + 30, SUPERFICIE2, BORDE, radio=4)
        p.circulo(x + 14, y + 15, 7, color)
        p.rayas(x + 28, y + 11, (38, 26), GRIS, paso=8)
    p.caja(142, 14, 238, 92, SUPERFICIE2, ACENTO_HOVER, radio=6)  # un vídeo y su me gusta
    p.caja(150, 22, 230, 66, ACENTO, radio=4)
    p.forma(183, 34, 183, 54, 201, 44, relleno=TEXTO)
    p.circulo(157.5, 76, 4.2, COLORES[0])
    p.circulo(164.5, 76, 4.2, COLORES[0])
    p.forma(153.6, 77.6, 168.4, 77.6, 161, 86, relleno=COLORES[0])
    p.rayas(178, 76, (48, 30), GRIS, paso=8)


def _navegador(p):
    p.caja(40, 12, 240, 96, SUPERFICIE2, ACENTO_HOVER, radio=5)
    p.linea(41, 34, 239, 34, color=BORDE)
    for i, color in enumerate((COLORES[0], COLORES[1], COLORES[2])):
        p.circulo(52 + i * 10, 23, 2.8, color)
    p.caja(84, 17, 230, 29, COLUMNA, BORDE, radio=6)
    p.rayas(94, 23, (60,), COLORES[4])
    p.caja(50, 43, 122, 87, ACENTO)
    p.rayas(134, 48, (92, 80, 92, 64), GRIS, paso=11)


def _rastrear(p):
    for x, y, color in ((40, 14, COLORES[2]), (40, 62, COLORES[0]), (184, 14, COLORES[0]),
                        (184, 62, COLORES[2])):  # las webs: en unas está y en otras no
        p.linea(140, 52, x + 28, y + 14, color=ACENTO_HOVER if color == COLORES[2] else BORDE,
                grosor=2.4 if color == COLORES[2] else 1.2)
        p.caja(x, y, x + 56, y + 28, SUPERFICIE2, color, radio=4)
        p.rayas(x + 9, y + 10, (22, 15), GRIS, paso=8)
        cx, cy = x + 44, y + 14
        if color == COLORES[2]:
            p.linea(cx - 5, cy, cx - 1.5, cy + 4, cx + 5, cy - 4, color=color, grosor=2)
        else:
            p.linea(cx - 4, cy - 4, cx + 4, cy + 4, color=color, grosor=2)
            p.linea(cx - 4, cy + 4, cx + 4, cy - 4, color=color, grosor=2)
    p.linea(154, 66, 169, 81, color=COLORES[4], grosor=5)  # la lupa, con el usuario dentro
    p.circulo(140, 52, 22, SUPERFICIE2, COLORES[4], grosor=2.4)
    p.circulo(140, 46, 5.5, TEXTO)
    p.d.pieslice(p._g(129.5, 54, 150.5, 75), 180, 360, TEXTO)


def _correos(p):
    p.caja(98, 10, 182, 56, SUPERFICIE2, ACENTO_HOVER, radio=4)  # el sobre
    p.linea(100, 13, 140, 38, 180, 13, color=ACENTO_HOVER, grosor=2)
    p.circulo(182, 12, 5, COLORES[0])
    p.caja(40, 66, 240, 92, SUPERFICIE, BORDE, radio=5)  # el correo, con sus huecos
    for i, x in enumerate(range(54, 230, 17)):
        if i == 6:  # la arroba
            p.circulo(x, 79, 5.5, None, COLORES[4], grosor=1.8)
            p.circulo(x, 79, 1.8, COLORES[4])
        elif i in (1, 2, 4):  # lo que no se sabe
            for dx, dy in ((0, 5), (4.3, 2.5), (4.3, -2.5)):
                p.linea(x - dx, 79 - dy, x + dx, 79 + dy, color=COLORES[1], grosor=1.8)
        else:
            p.linea(x - 4.5, 79, x + 4.5, 79, color=TEXTO, grosor=3)


def _dorks(p):
    p.caja(40, 12, 240, 36, SUPERFICIE2, ACENTO_HOVER, radio=12)  # lo que se busca
    p.circulo(56, 23, 4.5, None, TEXTO, grosor=1.8)
    p.linea(59.5, 26.5, 63, 30, color=TEXTO, grosor=2)
    for x, largo, color in ((74, 30, COLORES[4]), (112, 46, COLORES[1]), (166, 26, COLORES[3])):
        p.linea(x, 24, x + largo, 24, color=color, grosor=3)
    for x, color in ((40, COLORES[0]), (110, COLORES[4]), (180, COLORES[3])):  # lo que sale
        p.caja(x, 46, x + 60, 94, SUPERFICIE2, BORDE, radio=4)
        p.caja(x + 6, 52, x + 54, 74, color, radio=2)
        p.rayas(x + 7, 81, (40, 26), GRIS)
    p.forma(135, 56, 135, 70, 147, 63, relleno=TEXTO)  # un reel


def _captura(p):
    p.caja(40, 12, 240, 94, SUPERFICIE2, BORDE, radio=5)  # la ventana, congelada
    p.caja(48, 20, 78, 86, SUPERFICIE, radio=3)
    p.rayas(53, 30, (20, 15, 20, 12, 17), BORDE, paso=11)
    p.foto(112, 34, 208, 82)
    x1, y1, x2, y2 = 102, 26, 218, 89  # el recuadro, con sus esquinas
    for x in range(x1 + 16, x2 - 16, 10):
        for y in (y1, y2):
            p.linea(x, y, x + 5, y, color=TEXTO, grosor=1.2)
    for y in range(y1 + 14, y2 - 14, 10):
        for x in (x1, x2):
            p.linea(x, y, x, y + 5, color=TEXTO, grosor=1.2)
    for x, dx in ((x1, 11), (x2, -11)):
        for y, dy in ((y1, 11), (y2, -11)):
            p.linea(x + dx, y, x, y, x, y + dy, color=COLORES[0], grosor=2.6)


def _drive(p):
    p.forma(44, 20, 86, 20, 94, 29, 44, 29, relleno=ACENTO_HOVER)  # una carpeta
    p.caja(44, 27, 124, 84, ACENTO, ACENTO_HOVER, radio=4)
    p.rayas(54, 66, (44, 30), TEXTO, paso=8)
    p.linea(130, 56, 156, 56, color=COLORES[4], grosor=2)  # va a la nube y vuelve
    p.forma(154, 50, 154, 62, 163, 56, relleno=COLORES[4])
    p.forma(132, 50, 132, 62, 123, 56, relleno=COLORES[4])
    for x, y, r in ((186, 60, 16), (206, 44, 21), (228, 60, 16)):
        p.circulo(x, y, r + 1.5, COLORES[3])
    p.caja(184.5, 50, 229.5, 77.5, COLORES[3], radio=2)
    for x, y, r in ((186, 60, 16), (206, 44, 21), (228, 60, 16)):
        p.circulo(x, y, r - 0.5, SUPERFICIE2)
    p.caja(186, 46, 228, 75.5, SUPERFICIE2, radio=2)
    p.linea(207, 68, 207, 42, color=TEXTO, grosor=2.4)
    p.linea(198, 51, 207, 42, 216, 51, color=TEXTO, grosor=2.4)


def _kerminal(p):
    p.caja(40, 12, 164, 94, COLUMNA, ACENTO_HOVER, radio=5)  # la terminal
    p.linea(41, 31, 163, 31, color=BORDE)
    for i, color in enumerate((COLORES[0], COLORES[1], COLORES[2])):
        p.circulo(52 + i * 10, 22, 2.8, color)
    p.linea(50, 38, 56, 43, 50, 48, color=COLORES[2], grosor=2)
    p.rayas(63, 43, (52,), TEXTO)
    p.rayas(50, 57, (88, 66), GRIS, paso=9)
    p.linea(50, 76, 56, 81, 50, 86, color=COLORES[2], grosor=2)
    p.caja(63, 76, 70, 86, COLORES[4], radio=1)
    for y in (12, 41, 70):  # los comandos, cada uno con su botón
        p.caja(174, y, 240, y + 24, SUPERFICIE2, BORDE, radio=4)
        p.forma(183, y + 6, 183, y + 18, 193, y + 12, relleno=COLORES[4])
        p.rayas(201, y + 9, (30, 20), GRIS)


DIBUJOS = {"DATOS": _tablon, "MUTUALS": _mutuals, "METADATOS": _metadatos, "FOTOGRAMETRIA": _medir, "MAPA": _mapa,
           "BAUL": _baul, "IA": _ia, "REDES": _redes, "NAVEGADOR": _navegador,
           "USUARIOS": _rastrear, "CORREOS": _correos, "DORKS": _dorks, CAPTURA: _captura, "DRIVE": _drive,
           "KERMINAL": _kerminal}


def _dibujar(carpeta):
    """El dibujo de una herramienta, en grande (CALIDAD veces DIBUJO): se reduce al usarlo."""
    lapiz = _Lapiz()
    DIBUJOS[carpeta](lapiz)
    return lapiz.imagen


def _neon(imagen, escala):
    """El dibujo con un halo alrededor de cada trazo, de su mismo color."""
    # Solo brilla lo que destaca: ni el fondo ni sus puntitos
    luz = imagen.point([max(0, v - 56) * 255 // 199 for v in range(256)] * 3)
    # Y el halo, solo alrededor: donde ya hay un color fuerte, ese se queda como está
    rojo, verde, azul = luz.split()
    ocupado = ImageChops.lighter(ImageChops.lighter(rojo, verde), azul)
    detalle = 2 * max(1, round(2 * escala)) + 1  # lo fino y oscuro de dentro (unos renglones) también
    ocupado = ocupado.filter(ImageFilter.MaxFilter(detalle)).filter(ImageFilter.MinFilter(detalle))
    libre = ImageChops.invert(ocupado)
    libre = Image.merge("RGB", (libre,) * 3)
    for radios, fuerza in NEON:
        halo = luz.filter(ImageFilter.GaussianBlur([r * escala for r in radios]))
        halo = ImageChops.multiply(halo.point([min(255, round(v * fuerza * SANGRADO)) for v in range(256)] * 3), libre)
        imagen = ImageChops.screen(imagen, halo)
    return imagen


def _romper(imagen, fuerza=1):
    """Un fotograma de glitch: unas franjas movidas y el rojo y el azul separados."""
    import random
    ancho, alto = imagen.size
    rota = imagen.copy()
    for _ in range(random.randint(3, 6)):
        y = random.randrange(alto)
        franja = rota.crop((0, y, ancho, min(alto, y + random.randint(3, max(4, alto // 6)))))
        rota.paste(ImageChops.offset(franja, round(random.uniform(-ancho / 12, ancho / 12) * fuerza), 0), (0, y))
    rojo, verde, azul = rota.split()
    corrido = random.choice((-1, 1)) * max(1, round(random.randint(3, 7) * fuerza))
    return Image.merge("RGB", (ImageChops.offset(rojo, corrido, 0), verde,
                               ImageChops.offset(azul, -corrido, 0)))


# ---------- Las tarjetas ----------
class Tarjeta(tk.Frame):
    def __init__(self, padre, carpeta, datos, abrir):
        super().__init__(padre, bg=SUPERFICIE, highlightthickness=1, highlightbackground=BORDE,
                         cursor="hand2")
        self.abrir = abrir
        titulo, descripcion = datos
        self.raya = tk.Frame(self, bg=ACENTO, height=3)
        self.raya.pack(fill="x")
        self.grande = _dibujar(carpeta) if Image is not None else None
        self.dibujo = None
        if self.grande is not None:
            self.lbl_dibujo = tk.Label(self, bg=COLUMNA, bd=0)
            self.lbl_dibujo.pack(fill="x")
        self.cuerpo = tk.Frame(self, bg=SUPERFICIE, padx=16, pady=12)
        self.cuerpo.pack(fill="both", expand=True)
        self.titulo = tk.Label(self.cuerpo, text=titulo, bg=SUPERFICIE, fg=TEXTO,
                               font=(FUENTE_TITULO, 14, "bold"))
        self.titulo.pack(anchor="w")
        self.texto = tk.Label(self.cuerpo, text=descripcion, bg=SUPERFICIE, fg=GRIS,
                              justify="left", font=(FUENTE, 10))
        self.texto.pack(anchor="w", pady=(4, 0))
        idioma.al_lado(self.titulo)  # en árabe, los dos pegados a la derecha
        self.escala = None
        self.escalar(1)
        self._enganchar(self)
        self.luz, self.destino, self.pendiente = 0.0, 0, None  # la del borde, de 0 a 1
        self.bind("<Enter>", lambda _e: self._iluminar(1))
        self.bind("<Leave>", self._al_salir)

    def _enganchar(self, widget):
        """Se abre al soltar en cualquier parte de la tarjeta, si no se ha arrastrado: eso es para
        marcar su texto (ver seleccion.py)."""
        widget.seleccionable = True
        widget.bind("<ButtonPress-1>", lambda e: setattr(self, "pulsado", (e.x_root, e.y_root)))
        widget.bind("<ButtonRelease-1>", self._soltar)
        for hijo in widget.winfo_children():
            self._enganchar(hijo)

    pulsado = None  # dónde se ha pulsado, mientras no se suelta

    def _soltar(self, ev):
        pulsado, self.pulsado = self.pulsado, None
        if pulsado and max(abs(ev.x_root - pulsado[0]), abs(ev.y_root - pulsado[1])) < seleccion.MINIMO:
            sonido.clic(self)
            self.abrir()

    def _al_salir(self, ev):
        """También avisa al pasar a algo de dentro: solo cuenta si ha salido de verdad."""
        x, y = ev.x_root - self.winfo_rootx(), ev.y_root - self.winfo_rooty()
        if not (0 < x < self.winfo_width() - 1 and 0 < y < self.winfo_height() - 1):
            self._iluminar(0)

    al_iluminar = None  # a quién avisar al encenderse o apagarse (la guía: su línea de fuego)

    def _iluminar(self, destino):
        """Al entrar el ratón (1): un glitch con dos fogonazos y la raya de arriba, blanca; al
        salir (0), como estaba."""
        if destino != self.destino:
            if self.al_iluminar is not None:
                self.al_iluminar(bool(destino))
            self._efecto(bool(destino))
        self.destino, self.antes = destino, time.monotonic()
        if self.pendiente is None:
            self._paso()

    def _paso(self):
        self.pendiente = None
        ahora = time.monotonic()
        avance, self.antes = min(ahora - self.antes, 0.02), ahora
        if self.destino > self.luz:
            self.luz = min(1, self.luz + avance / BORDE_ENCENDER)
        else:
            self.luz = max(0, self.luz - avance / BORDE_APAGAR)
        if self.luz != self.destino:
            self.pendiente = self.after(12, self._paso)

    def escalar(self, escala):
        """Todo a esa escala: el dibujo, las letras y los márgenes."""
        if escala == self.escala:
            return
        self.escala = escala
        punto = self.winfo_fpixels("1p")  # las letras, en píxeles: así crecen sin saltos
        self.titulo.configure(font=(FUENTE_TITULO, -round(14 * punto * escala), "bold"))
        self.texto.configure(font=(FUENTE, -round(10 * punto * escala)))
        self.texto.pack_configure(pady=(round(4 * escala), 0))
        self.cuerpo.configure(padx=round(16 * escala), pady=round(12 * escala))
        self.raya.configure(height=max(2, round(3 * escala)))
        self.compuesto = None  # el dibujo, a otra escala: se rehace (ver ancho)

    def ancho(self, total):
        """Parte el texto para que quepa en ese ancho, y pone el dibujo de lado a lado."""
        relleno = 2 * round(16 * (self.escala or 1)) + 6
        self.texto.configure(wraplength=max(80, total - relleno))
        if self.grande is not None and (self.compuesto is None or self.compuesto.width != total):
            self.compuesto = self._componer(total)
            self._poner_dibujo(self.compuesto)

    def _componer(self, ancho):
        """El dibujo en medio de un fondo de puntitos que ocupa todo el ancho de la tarjeta.
        Se coloca en un sitio de la misma rejilla de puntos: así no se nota dónde empieza."""
        e = self.escala or 1
        alto = max(1, round(DIBUJO[1] * e))
        paso = 20 * e
        fondo = Image.new("RGB", (ancho * 2, alto * 2), COLUMNA)
        d = ImageDraw.Draw(fondo)
        radio = max(1.0, 0.8 * e * 2)
        x = 10 * e
        while x < ancho:
            y = 12 * e
            while y < alto:
                d.ellipse([2 * x - radio, 2 * y - radio, 2 * x + radio, 2 * y + radio], fill=PUNTOS)
                y += paso
            x += paso
        fondo = fondo.resize((ancho, alto), Image.LANCZOS)
        dibujo = self.grande.resize((max(1, round(DIBUJO[0] * e)), alto), Image.LANCZOS)
        hueco = round(round((ancho - dibujo.width) / 2 / paso) * paso)
        fondo.paste(dibujo, (max(0, hueco), 0))
        return _neon(fondo, e)

    def _poner_dibujo(self, imagen):
        self.sin_rayas, self.fotos = imagen, {}
        self.rayas(desplazamiento(RAYAS[0]))

    def rayas(self, fase):
        """El dibujo con las líneas de VHS en esa fase (ver Guia._bajar_rayas). Cada una se prepara la
        primera vez que toca: luego solo se cambia una foto por otra."""
        if self.sin_rayas is None:
            return
        if fase not in self.fotos:
            self.fotos[fase] = ImageTk.PhotoImage(rayar_en(self.sin_rayas, fase, *RAYAS), master=self)
        self.lbl_dibujo.configure(image=self.fotos[fase])
        self.dibujo = self.fotos[fase]  # después: la de antes, hasta ahora, estaba a la vista

    sin_rayas = None  # lo que se ve en el dibujo, antes de ponerle las líneas

    # El glitch al pasar el ratón: (milisegundos, qué) de cada paso. Dura lo que el zumbido, y
    # afloja con él (ver sonido.py)
    PASOS_EFECTO = ((0, "roto"), (55, "blanco"), (105, "roto"), (160, "blanco"),
                    *((ms, "roto") for ms in range(215, round(sonido.DURA * 1000) - 25, 50)),
                    (round(sonido.DURA * 1000), "fin"))
    efecto_desde = float("-inf")  # cuándo empezó

    def _efecto(self, entra):
        if not entra and time.monotonic() - self.efecto_desde < sonido.DURA:
            self.raya.configure(bg=ACENTO)
            return  # aún suena: que acabe con él, aunque el ratón ya no esté
        for pendiente in getattr(self, "pendientes", []):
            self.after_cancel(pendiente)
        self.pendientes = []
        if getattr(self, "blanco", None) is not None:
            self.blanco.place_forget()
        if not entra:
            self.raya.configure(bg=ACENTO)
            if self.compuesto is not None:
                self._poner_dibujo(self.compuesto)
            return
        if getattr(self, "blanco", None) is None:
            self.blanco = tk.Frame(self, bg="#ffffff")
        self.efecto_desde = time.monotonic()
        for ms, que in self.PASOS_EFECTO:
            self.pendientes.append(self.after(ms, self._paso_efecto, que))

    def _paso_efecto(self, que):
        self.blanco.place_forget()
        if que == "blanco":  # la tarjeta entera, en blanco
            self.blanco.place(x=0, y=0, relwidth=1, relheight=1)
            self.blanco.lift()
        elif que == "roto" and self.compuesto is not None:
            self._poner_dibujo(_romper(
                self.compuesto, 0.2 + 1.1 * sonido.fuerza(time.monotonic() - self.efecto_desde)))
        elif que == "fin":
            if self.compuesto is not None:
                self._poner_dibujo(self.compuesto)
            self.raya.configure(bg="#ffffff" if self.destino else ACENTO)


class Llamas:
    """Un gif con transparencia en el borde de abajo de un Canvas, de lado a lado, encima
    del fondo y debajo de las tarjetas. Se para cuando no se ve o el fondo está quieto."""

    GRANDE = 1.6    # más alto que si cupiera justo a lo ancho de la pantalla (lo que sobra,
                    # por los lados)
    DESVANECE = 0.45  # la parte de arriba que se va desvaneciendo: no se ve dónde se corta
    # El fogonazo al entrar en la pantalla (ver fogonazo): segundos en salir, en blanco, y
    # en volver a su color
    FOGONAZO = (0.45, 0.6)  # subiendo desde abajo, en blanco; y volviendo a su color

    def __init__(self, lienzo, archivo, ancho):
        """ancho: el de la pantalla. Se preparan una vez a ese ancho (en otro hilo); al
        cambiar la ventana de tamaño solo se recolocan, centradas abajo."""
        with Image.open(archivo) as gif:
            self.pausa = gif.info.get("duration") or 100
            self.originales = [f.convert("RGBA") for f in ImageSequence.Iterator(gif)]
        self.lienzo = lienzo
        self.foto, self.listos, self.n = None, [], 0  # foto: la que se ve, solo su trozo
        self.destello = None  # cuándo empezó el fogonazo (si está en marcha)
        self.dibujo = lienzo.create_image(0, 0, anchor="s")  # centrado, abajo
        lienzo.bind("<Configure>", self._otro_tamano, add="+")
        self.ancho, self.empezado = ancho, False
        self.blanca, self.quedan = False, 0  # los espasmos en blanco (ver _espasmo)
        lienzo.after(round(random.uniform(*ESPASMOS["entre"]) * 1000), self._espasmo)
        lienzo.after(self.pausa, self._paso)

    def preparar(self):
        if not self.empezado:
            self.empezado = True
            threading.Thread(target=self._preparar, args=(self.ancho,), daemon=True).start()

    def _preparar(self, ancho):
        """En otro hilo: los fotogramas, ya a su tamaño (Tk, después, en el principal)."""
        original = self.originales[0]
        alto = max(2, round(original.height * ancho / original.width * self.GRANDE))
        lado = round(original.width * alto / original.height)
        # De transparente arriba a entera, suave al empezar
        tramo = max(1, round(alto * self.DESVANECE))
        rampa = Image.new("L", (1, alto), 255)
        rampa.putdata([round(255 * min(1, y / tramo) ** 1.6) for y in range(alto)])
        rampa = rampa.resize((lado, alto))
        for fotograma in self.originales:
            fotograma = fotograma.resize((lado, alto), Image.Resampling.LANCZOS)
            fotograma.putalpha(ImageChops.multiply(fotograma.getchannel("A"), rampa))
            self.listos.append(fotograma)

    def _otro_tamano(self, ev):
        self.lienzo.coords(self.dibujo, ev.width / 2, ev.height)
        self._pintar()

    def _pintar(self):
        """El fotograma que toca, recortado a lo que se ve: Tk mezcla la transparencia de
        toda la imagen, y con las llamas enteras (más anchas que la ventana) va muy lento."""
        if len(self.listos) < len(self.originales):
            return  # aún preparándose
        fotograma = self.listos[self.n % len(self.listos)]
        ancho = min(fotograma.width, max(1, self.lienzo.winfo_width()))
        x = (fotograma.width - ancho) // 2
        trozo = self._con_destello(fotograma.crop((x, 0, x + ancho, fotograma.height)))
        if self.foto is None or self.foto.width() != ancho:
            self.foto = ImageTk.PhotoImage(trozo, master=self.lienzo)
            self.lienzo.itemconfigure(self.dibujo, image=self.foto)
        else:
            self.foto.paste(trozo)
        self.lienzo.tag_raise(self.dibujo)  # por encima del fondo, que se repinta

    def esconder(self):
        """Fuera de la vista hasta el fogonazo (si no, se ve un momento el fotograma viejo)."""
        self.lienzo.itemconfigure(self.dibujo, state="hidden")

    def por_si_acaso(self):
        if self.lienzo.itemcget(self.dibujo, "state") == "hidden":
            self.fogonazo()

    def fogonazo(self):
        """Las llamas salen de golpe, en blanco, y vuelven enseguida a su color."""
        if len(self.listos) < len(self.originales):  # aún preparándose: en cuanto estén
            self.preparar()
            self.lienzo.after(50, self.fogonazo)
            return
        self.lienzo.itemconfigure(self.dibujo, state="normal")
        self.destello = time.monotonic()
        self.n += 1
        self._paso_destello()

    def _paso_destello(self):
        if self.destello is None:
            return
        self._pintar()
        if self.destello is not None:
            self.lienzo.after(25, self._paso_destello)

    def _con_destello(self, trozo):
        """El trozo como va el fogonazo: apareciendo en blanco y luego volviendo a su color."""
        if self.destello is None:
            if self.blanca:  # un espasmo: la misma silueta, toda blanca
                blanco = Image.new("RGBA", trozo.size, "#ffffff")
                blanco.putalpha(trozo.getchannel("A"))
                return blanco
            return trozo
        t = time.monotonic() - self.destello
        sube, baja = self.FOGONAZO
        if t >= sube + baja:
            self.destello = None
            return trozo
        if t < sube:  # suben desde abajo, suave, en blanco
            parte = t / sube
            blanco, visto = 1.0, 1 - (1 - parte) ** 3
        else:
            parte = (t - sube) / baja
            blanco, visto = (1 - parte) ** 2, 1.0  # se va deprisa al principio y suave al final
        rojo, verde, azul, alfa = trozo.split()
        lleno = Image.new("L", trozo.size, 255)
        rojo, verde, azul = (Image.blend(c, lleno, blanco) for c in (rojo, verde, azul))
        if visto < 1:  # de abajo arriba: lo de más arriba aún no ha salido (con borde suave)
            alto = trozo.height
            borde = max(1, round(alto * 0.25))
            corte = alto - alto * visto
            fila = Image.new("L", (1, alto))
            fila.putdata([max(0, min(255, round((y - corte) * 255 / borde))) for y in range(alto)])
            alfa = ImageChops.multiply(alfa, fila.resize(trozo.size))
        return Image.merge("RGBA", (rojo, verde, azul, alfa))

    def _espasmo(self):
        """De vez en cuando, una ráfaga de fogonazos blancos, como los del fuego de los botones
        y las tarjetas (ver ESPASMOS, en fuego.py)."""
        if self.blanca:
            self.blanca = False
            espera = ESPASMOS["seguido" if self.quedan else "entre"]
            self._pintar()
        elif (self.destello is not None or not self.lienzo.winfo_viewable()
              or getattr(self.lienzo, "quieto", False)
              or self.lienzo.itemcget(self.dibujo, "state") == "hidden"):
            self.quedan, espera = 0, ESPASMOS["entre"]  # ahora no: más tarde
        else:
            if not self.quedan:  # empieza una ráfaga
                self.quedan = random.randint(*ESPASMOS["cuantos"])
            self.quedan -= 1
            self.blanca, espera = True, ESPASMOS["dura"]
            self._pintar()
        self.lienzo.after(round(random.uniform(*espera) * 1000), self._espasmo)

    def _paso(self):
        if self.lienzo.winfo_viewable():
            self.preparar()  # si se ve antes de tiempo, ya
            if not getattr(self.lienzo, "quieto", False):
                self.n += 1
                self._pintar()
        self.lienzo.after(self.pausa, self._paso)


class Guia(tk.Frame):
    """Los títulos y las tarjetas, sobre FONDO_GUIA animado (si se puede; si no, liso). Se
    colocan a mano (ver _colocar), y al bajar con la rueda se mueven ellos: el fondo se
    queda quieto."""

    def __init__(self, padre, abrir):
        """abrir(carpeta): lo que se hace al pulsar una tarjeta."""
        super().__init__(padre, bg=FONDO)
        try:
            pantalla = pantalla_mayor(self)
            self.lienzo = Fondo(self, FONDO_GUIA, fijo=pantalla, bg=FONDO)
        except (TypeError, OSError):  # sin Pillow o sin el gif
            self.lienzo = tk.Canvas(self, bg=FONDO, bd=0, highlightthickness=0)
        self.lienzo.pack(fill="both", expand=True)
        try:
            self.llamas = Llamas(self.lienzo, LLAMAS, pantalla[0])
        except (NameError, OSError, ValueError):  # sin Pillow o sin el gif
            self.llamas = None
        self.barra = tk.Frame(self, bg=BORDE, width=5)  # por dónde va, si hay que bajar
        self.bajado = 0  # lo que se ha bajado con la rueda
        self.alto_escala = None  # si se da: el alto con el que se calcula la escala (ver _colocar)
        self.medidas = {}  # grupo -> (ancho de tarjeta, escala) con los que se midieron
        self.total = 0   # el alto de todo

        self.titulos = [self._titulo("INICIO", (FUENTE_TITULO, 24, "bold"), TEXTO, 16, 14)]
        # Todas seguidas, en una sola rejilla: son 15 (las de la columna de la suite) y llenan las
        # 5 filas sin dejar huecos; a las de abajo se llega con la rueda
        self.grupos = [self._grupo({**HERRAMIENTAS, **A_MANO}, abrir)]
        try:  # al pasar el ratón por una tarjeta, una línea de fuego encima
            self.fuego = LineaFuego(self.lienzo)
        except (NameError, OSError, ValueError):
            self.fuego = None
        for grupo in self.grupos:
            for tarjeta, ventana in grupo:
                tarjeta.al_iluminar = lambda si, v=ventana: self._fuego(v, si)
        idioma.al_cambiar(self._traducir)

        self.fase = None  # por dónde van las líneas de los dibujos
        if Image is not None:
            self.after(PASO, self._bajar_rayas)

        self._repintado = None
        self.lienzo.bind("<Configure>", lambda _e: (self._colocar(), self._repintar_luego()), add="+")
        for aviso, pasos in (("<Button-4>", -70), ("<Button-5>", 70)):
            self.bind_all(aviso, lambda ev, p=pasos: self._rueda(ev, p), add="+")
        self.bind_all("<MouseWheel>", lambda ev: self._rueda(ev, -70 if ev.delta > 0 else 70),
                      add="+")

    def _bajar_rayas(self):
        """Las líneas de VHS de los dibujos, todas a la vez. Se paran si no se ve o si el fondo está
        quieto (mientras se mueve un panel)."""
        try:
            fase = desplazamiento(RAYAS[0])
            if fase != self.fase and self.winfo_viewable() and not getattr(self.lienzo, "quieto", False):
                self.fase = fase
                for grupo in self.grupos:
                    for tarjeta, _ventana in grupo:
                        tarjeta.rayas(fase)
        finally:
            self.after(PASO, self._bajar_rayas)

    def preparar(self):
        """Deja listos el fondo y las llamas (por detrás, en otro hilo). Se llama cuando no
        estorba: con la animación de arranque ya acabada."""
        if hasattr(self.lienzo, "preparar"):
            self.lienzo.preparar()
        if self.llamas is not None:
            self.llamas.preparar()

    def _titulo(self, texto, letra, color, arriba, abajo):
        """Un texto del lienzo, con su hueco por arriba y por abajo."""
        dibujo = self.lienzo.create_text(0, 0, text=idioma.t(texto), font=letra, fill=color,
                                         anchor="nw")
        return {"dibujo": dibujo, "texto": texto, "arriba": arriba, "abajo": abajo, "letra": letra}

    def _traducir(self):
        for titulo in self.titulos:
            self.lienzo.itemconfigure(titulo["dibujo"], text=idioma.t(titulo["texto"]))
        self._medir_otra_vez()
        # Y con el texto ya asentado (glitchea al cambiar): puede ocupar más o menos líneas
        self.after(idioma.PASOS_REVUELTO * idioma.PAUSA_REVUELTO + 150, self._medir_otra_vez)

    def _medir_otra_vez(self):
        self.medidas.clear()
        self._colocar()

    def _grupo(self, herramientas, abrir):
        tarjetas = [Tarjeta(self.lienzo, carpeta, datos, lambda c=carpeta: abrir(c))
                    for carpeta, datos in herramientas.items()]
        return [(tarjeta, self.lienzo.create_window(0, 0, window=tarjeta, anchor="nw"))
                for tarjeta in tarjetas]

    def _colocar(self):
        """Pone cada cosa en su sitio: las tarjetas, en tantas columnas como quepan."""
        ancho, visto = self.lienzo.winfo_width(), self.lienzo.winfo_height()
        if ancho < 100 or visto < 100:
            return  # aún no se ve (o es diminuta): ya se colocará cuando tenga su tamaño
        # La escala, con el alto de la ventana: el cajón del Baúl sube encima y no la cambia
        # (rehacerla entera al abrirlo daba un tirón)
        alto = self.alto_escala() if self.alto_escala else visto
        e = max(ESCALA_MINIMA, ancho / REFERENCIA[0])  # por el ancho: las 3 llenan la fila
        e = round(e, 2)  # sin rehacerlo todo por cada píxel al estirar
        margen, separacion = round(MARGEN * e), round(SEPARACION * e)
        entre_filas = round(SEPARACION_FILAS * e)
        util = ancho - 2 * margen
        # Las columnas, siempre las que caben al tamaño de referencia: crece, no se recoloca
        util_ref = REFERENCIA[0] - 2 * MARGEN
        y = 0
        partes = [self.titulos[0], self.grupos[0]]
        for parte in partes:
            if isinstance(parte, int):  # un hueco
                y += round(parte * e)
                continue
            if isinstance(parte, dict):  # un título
                y += round(parte["arriba"] * e)
                familia, tam, *resto = parte["letra"]
                self.lienzo.itemconfigure(parte["dibujo"], font=(
                    familia, -round(tam * self.winfo_fpixels("1p") * e), *resto))
                derecha = idioma.actual == "ar"  # se lee desde ahí
                self.lienzo.itemconfigure(parte["dibujo"], anchor="ne" if derecha else "nw")
                self.lienzo.coords(parte["dibujo"], ancho - margen if derecha else margen,
                                   y - self.bajado)
                caja = self.lienzo.bbox(parte["dibujo"])
                y += (caja[3] - caja[1] if caja else 0) + round(parte["abajo"] * e)
                continue
            n = COLUMNAS  # siempre 3 por fila: todo crece o encoge con la ventana
            lado = (util - (n - 1) * separacion) // n
            filas = [parte[i:i + n] for i in range(0, len(parte), n)]
            anchos = {ventana: lado for _tarjeta, ventana in parte}
            if self.medidas.get(id(parte)) != (lado, e):  # solo si ha cambiado: medir cuesta
                for tarjeta, ventana in parte:
                    tarjeta.escalar(e)
                    tarjeta.ancho(anchos[ventana])
                self.update_idletasks()  # que cada tarjeta sepa ya lo que mide a ese ancho
                self.medidas[id(parte)] = (lado, e)
            for trozo in filas:
                alto = max(tarjeta.winfo_reqheight() for tarjeta, _v in trozo)
                x = margen
                for _tarjeta, ventana in trozo:
                    self.lienzo.coords(ventana, x, y - self.bajado)
                    self.lienzo.itemconfigure(ventana, width=anchos[ventana], height=alto)
                    x += anchos[ventana] + separacion
                y += alto + entre_filas
            y -= entre_filas
        self.total = y + margen
        if self.bajado > max(0, self.total - visto):  # al agrandar la ventana
            self.bajado = max(0, self.total - visto)
            self._colocar()
            return
        if self.total > visto:
            self.barra.place(relx=1, x=-8, rely=self.bajado / self.total,
                             relheight=visto / self.total)
        else:
            self.barra.place_forget()

    def _fuego(self, ventana, encendida):
        if self.fuego is None:
            return

        def caja():
            x, y = self.lienzo.coords(ventana)
            return x, y, x + int(self.lienzo.itemcget(ventana, "width"))
        self.fuego.ver(ventana, caja, encendida)

    def _repintar_luego(self):
        """En Wayland, al cambiar de tamaño, Tk se deja trozos sin pintar: cuando lleva un
        momento quieto, se vuelve a pintar."""
        if self._repintado is not None:
            self.after_cancel(self._repintado)
        self._repintado = self.after(120, self._repintar)

    def _repintar(self):
        self._repintado = None
        repintar_textos(self.lienzo)

    def _rueda(self, ev, pasos):
        if self.winfo_ismapped() and str(ev.widget).startswith(str(self)):
            nuevo = max(0, min(self.bajado + pasos, self.total - self.lienzo.winfo_height()))
            if nuevo != self.bajado:
                self.bajado = nuevo
                self._colocar()
