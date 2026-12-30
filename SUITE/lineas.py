"""Líneas de barrido de VHS: rayas horizontales oscuras que van bajando sin parar.

Van alineadas con la pantalla y todas a la vez (ver desplazamiento): las del logo, las de
los botones y las de la animación de arranque bajan juntas, sin saltos al pasar de una a
otra.

- rayar(imagen, y0): una imagen con las rayas (se oscurece su color, no su transparencia).
- rayar_en(imagen, fase): igual, con las rayas en un sitio fijo.
- Rayas: rayas encima de unos dibujos de un Canvas (los botones), que se mueven solas.
"""
import time

from PIL import Image, ImageChops, ImageTk

PERIODO = 4        # píxeles de una raya a la siguiente
GROSOR = 2         # píxeles oscuros de cada una
OSCURO = 0.68      # lo que queda de brillo en ellas
VELOCIDAD = 24     # píxeles por segundo que bajan
PASO = 1000 // VELOCIDAD  # milisegundos entre un movimiento y otro (ver Rayas)

_mascaras = {}


def desplazamiento(periodo=PERIODO):
    """Cuánto han bajado ahora (lo mismo para todas las que van a esa distancia)."""
    return int(time.monotonic() * VELOCIDAD) % periodo


def _mascara(ancho, alto, fase, periodo=PERIODO, grosor=GROSOR):
    """Una imagen L: 255 donde no hay raya y OSCURO donde sí, empezando en esa fase."""
    clave = (ancho, alto, fase, periodo, grosor)
    if clave not in _mascaras:
        if len(_mascaras) > 64:
            _mascaras.clear()
        fila = Image.new("L", (1, alto))
        fila.putdata([round(255 * OSCURO) if (y - fase) % periodo < grosor else 255
                      for y in range(alto)])
        _mascaras[clave] = fila.resize((ancho, alto))
    return _mascaras[clave]


def rayar(imagen, y0=0):
    """La imagen (RGBA, o BGRA con la transparencia multiplicada: da igual) con las rayas.
    y0: la fila de la pantalla (o del lienzo) donde empieza, para que casen con las demás."""
    return rayar_en(imagen, (desplazamiento() - round(y0)) % PERIODO)


def rayar_en(imagen, fase, periodo=PERIODO, grosor=GROSOR):
    """La imagen con las rayas empezando en esa fila (de 0 a periodo - 1)."""
    mascara = _mascara(*imagen.size, fase, periodo, grosor)
    canales = list(imagen.split())
    for i in range(3):
        canales[i] = ImageChops.multiply(canales[i], mascara)
    return Image.merge(imagen.mode, canales)


class Rayas:
    """Rayas encima de unos dibujos de un Canvas, que bajan solas. Cada objetivo es
    (caja, manda) o (caja, manda, silueta): caja, el dibujo que marca dónde (y de qué tamaño)
    van; manda, el que dice si se ven (si está escondido, ellas también); silueta(), si se
    da, una imagen L del tamaño de la caja: las rayas, solo donde no es 0 (lo que se ve del
    dibujo, sin su fondo)."""

    def __init__(self, lienzo, objetivos, se_puede=lambda: True, periodo=PERIODO, grosor=GROSOR):
        """periodo y grosor: los de sus rayas (por si las quieres más juntas que las demás)."""
        self.lienzo, self.objetivos, self.se_puede = lienzo, objetivos, se_puede
        self.periodo, self.grosor = periodo, grosor
        self.dibujos = [lienzo.create_image(0, 0, anchor="nw", state="hidden")
                        for _ in objetivos]
        self.fotos = {}  # (ancho, alto, fase) -> PhotoImage
        self.puestas = {}  # dibujo -> la que lleva: que no desaparezca al vaciar fotos
        self.quitadas = {}  # caja -> desde cuándo no lleva rayas (ver quitar)
        lienzo.after(PASO, self._paso)

    def _foto(self, ancho, alto, fase):
        clave = (ancho, alto, fase)
        if clave not in self.fotos:
            if len(self.fotos) > 240:
                self.fotos.clear()
            negro = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
            negro.putalpha(ImageChops.invert(_mascara(ancho, alto, fase, self.periodo, self.grosor)))
            self.fotos[clave] = ImageTk.PhotoImage(negro, master=self.lienzo)
        return self.fotos[clave]

    def _con_silueta(self, dibujo, ancho, alto, fase, silueta):
        """Las rayas solo sobre la silueta (cambia con cada fotograma: no se guardan)."""
        rayas = ImageChops.invert(_mascara(ancho, alto, fase, self.periodo, self.grosor))
        if silueta is not None and silueta.size == (ancho, alto):
            rayas = ImageChops.multiply(rayas, silueta)
        negro = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
        negro.putalpha(rayas)
        foto = getattr(self, "fotos_silueta", {}).get(dibujo)
        if foto is None or (foto.width(), foto.height()) != (ancho, alto):
            foto = ImageTk.PhotoImage(negro, master=self.lienzo)
            self.fotos_silueta = {**getattr(self, "fotos_silueta", {}), dibujo: foto}
        else:
            foto.paste(negro)
        return foto

    def _paso(self):
        try:
            if self.lienzo.winfo_viewable() and self.se_puede():
                self.poner()
        finally:
            self.lienzo.after(PASO, self._paso)

    def quitar(self, caja, dentro_de=0.0):
        """Quita las rayas de esa caja dentro de esos segundos (hasta que vuelvan: poner_de_nuevo)."""
        self.quitadas[caja] = time.monotonic() + dentro_de

    def poner_de_nuevo(self, caja):
        self.quitadas.pop(caja, None)

    def esconder(self):
        """Ya, sin esperar al siguiente paso (que no llega si lo de debajo se ha escondido y
        se_puede dice que no). Vuelven solas cuando se pueda."""
        for dibujo in self.dibujos:
            self.lienzo.itemconfigure(dibujo, state="hidden")

    def poner(self):
        ahora = time.monotonic()
        for dibujo, (caja, manda, *silueta) in zip(self.dibujos, self.objetivos):
            esquinas = self.lienzo.bbox(caja)
            quitada = self.quitadas.get(caja, ahora + 1) <= ahora
            if not esquinas or quitada or self.lienzo.itemcget(manda, "state") == "hidden":
                self.lienzo.itemconfigure(dibujo, state="hidden")
                continue
            x1, y1, x2, y2 = esquinas
            fase = (desplazamiento() - y1) % self.periodo
            self.lienzo.coords(dibujo, x1, y1)
            if silueta:
                foto = self._con_silueta(dibujo, x2 - x1, y2 - y1, fase, silueta[0]())
            else:
                foto = self._foto(x2 - x1, y2 - y1, fase)
            self.lienzo.itemconfigure(dibujo, image=foto, state="disabled")
            self.puestas[dibujo] = foto  # después: la de antes, hasta ahora, estaba a la vista
            self.lienzo.tag_raise(dibujo)
