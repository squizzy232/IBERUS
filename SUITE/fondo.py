"""Un gif de fondo que llena su hueco, con textos encima (la pantalla de inicio).

Tk no cambia de tamaño las imágenes y el gif entero en memoria ocuparía cientos de MB.
Por eso los fotogramas se guardan comprimidos (JPEG) y al animar se descomprime solo el
que toca. Hay dos juegos:
- Los originales, a su tamaño: se ajustan al que toca sobre la marcha. Así no se para nunca,
  ni al arrancar ni mientras se cambia el tamaño de la ventana.
- Los ya ajustados, que gastan menos: los hace un hilo cuando el tamaño lleva un rato quieto.
Si no se está viendo, no gasta nada.

El fondo está fijo a la esquina de arriba a la izquierda, siempre al mismo tamaño: al cambiar
el de la ventana se ve más o menos trozo por la derecha y por abajo. Solo crece si la ventana
es más grande que él, para que no quede hueco.
"""
import io
import re
import subprocess
import threading
import time
from functools import lru_cache
import tkinter as tk
import zipfile

from lineas import rayar

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageSequence, ImageTk

ALTO_NORMAL = 1000       # lo que mide de alto el fondo (el de la ventana al abrirla)
ESPERA_TAMANO = 700      # milisegundos sin cambios de tamaño antes de hacer los ajustados
TAMANOS_GUARDADOS = 3    # los últimos (abrir y cerrar el baúl o el panel no lo repite todo)


def _ajustar(fotograma, tamano):
    return fotograma if fotograma.size == tamano else fotograma.resize(tamano, Image.BILINEAR)


def _comprimir(fotograma):
    salida = io.BytesIO()
    fotograma.save(salida, "JPEG", quality=88)
    return salida.getvalue()


def _descomprimir(datos):
    with Image.open(io.BytesIO(datos)) as fotograma:
        fotograma.load()
        return fotograma


@lru_cache(maxsize=16)
def _abrir(archivo):
    with Image.open(archivo) as imagen:
        return imagen.convert("RGBA")


def encoger(padre, archivo, ancho):
    """Una imagen con transparencia, a ese ancho y en proporción (Tk no sabe)."""
    imagen = _abrir(archivo)
    alto = max(1, round(imagen.height * ancho / imagen.width))
    return ImageTk.PhotoImage(imagen.resize((ancho, alto), Image.LANCZOS), master=padre)


ARO_BORDE = 28   # lo que sobresale el resplandor del aro, por cada lado
ARO_METIDO = 1   # lo que se mete la línea de luz por detrás del borde del recuadro
ARO_PASOS = 10   # niveles entre apagado y encendido
# Capas del aro, de fuera adentro: (color, desenfoque, fuerza)
ARO_CAPAS = (("#B829D6", 9, 7), ("#C433E0", 5, 4.5), ("#D646F0", 2.4, 2.6), ("#E06CFA", 0.9, 1.5))


@lru_cache(maxsize=8)
def aro_neon(padre, ancho, alto):
    """Un aro de neón, de un rosa amoratado, para un recuadro de ese tamaño: las imágenes de
    cada nivel, de casi apagado a encendido. Solo brilla hacia fuera. Se calcula una vez por
    tamaño."""
    total = (ancho + 2 * ARO_BORDE, alto + 2 * ARO_BORDE)
    linea = Image.new("L", total)
    dentro = ARO_BORDE + ARO_METIDO
    ImageDraw.Draw(linea).rectangle((dentro, dentro, total[0] - dentro - 1, total[1] - dentro - 1),
                                    outline=255, width=2)
    aro = Image.new("RGBA", total, "#B829D6")
    aro.putalpha(0)
    for color, desenfoque, fuerza in ARO_CAPAS:
        capa = Image.new("RGBA", total, color)
        capa.putalpha(linea.filter(ImageFilter.GaussianBlur(desenfoque))
                      .point(lambda v, f=fuerza: min(255, round(v * f))))
        aro.alpha_composite(capa)
    opacidad = aro.getchannel("A")
    # Dentro del recuadro, nada: solo se ve lo que sale de detrás de él
    opacidad.paste(0, (ARO_BORDE, ARO_BORDE, ARO_BORDE + ancho, ARO_BORDE + alto))
    niveles = []
    for nivel in range(1, ARO_PASOS + 1):
        aro.putalpha(opacidad.point(lambda v, n=nivel: v * n // ARO_PASOS))
        niveles.append(ImageTk.PhotoImage(aro, master=padre))
    return niveles


LOGO_BOLA = (100, 84, 71.5)  # la del logo de la columna, en su lienzo: centro (x, y) y radio


def aro_logo(padre, tamano, franja):
    """El brillo del logo de la columna al pasar el ratón: alrededor de toda su silueta (la
    bola y la franja del nombre, que es (x1, y1, y2, x2)) y solo hacia fuera. Como aro_neon:
    las imágenes de cada nivel, de casi apagado a encendido."""
    veces = 4  # se dibuja más grande y se reduce: bordes suaves
    silueta = Image.new("L", [n * veces for n in tamano])
    x, y, radio = LOGO_BOLA
    x1, y1, y2, x2 = franja
    dibujo = ImageDraw.Draw(silueta)
    dibujo.ellipse([n * veces for n in (x - radio, y - radio, x + radio, y + radio)], fill=255)
    dibujo.rectangle([n * veces for n in (x1, y1, x2, y2)], fill=255)
    silueta = silueta.resize(tamano, Image.LANCZOS)
    brillo = Image.new("RGBA", tamano, "#B829D6")
    brillo.putalpha(0)
    for color, desenfoque, fuerza in (("#C433E0", 7, 1.5), ("#D646F0", 3.5, 1.5), ("#F09CFF", 1.2, 1.4)):
        capa = Image.new("RGBA", tamano, color)
        capa.putalpha(silueta.filter(ImageFilter.GaussianBlur(desenfoque))
                      .point(lambda v, f=fuerza: min(255, round(v * f))))
        brillo.alpha_composite(capa)
    opacidad = ImageChops.multiply(brillo.getchannel("A"), ImageChops.invert(silueta))
    # Hasta el borde del lienzo tiene que haberse apagado, o se vería cortado
    ancho, alto = tamano
    fuera = Image.new("L", tamano)
    ImageDraw.Draw(fuera).rectangle((4, 4, ancho - 5, alto - 5), fill=255)
    opacidad = ImageChops.multiply(opacidad, fuera.filter(ImageFilter.GaussianBlur(2)))
    niveles = []
    for nivel in range(1, ARO_PASOS + 1):
        brillo.putalpha(opacidad.point(lambda v, n=nivel: v * n // ARO_PASOS))
        niveles.append(ImageTk.PhotoImage(brillo, master=padre))
    return niveles


class LogoGrande:
    """El logo animado de la columna de la suite, tres veces más grande, sobre un Fondo.

    Los fotogramas están en un zip (WebP con transparencia), hechos con el mismo vídeo, el
    mismo letrero y las mismas medidas. cual() dice qué fotograma toca y medidas(), la
    escala, el margen a los bordes (los mismos de los carteles, ver Cartel en suite.py) y los
    píxeles tapados por la izquierda.
    """
    BRILLO = 60   # píxeles a cada lado de las llamas que solo son el brillo de las letras
    BRILLO_BOLA = 30  # ...y por arriba y por abajo, los del aro de neón de la bola

    def __init__(self, lienzo, archivo, cual, medidas):
        with zipfile.ZipFile(archivo) as z:
            self.fotogramas = [z.read(nombre) for nombre in sorted(z.namelist())]
        if not self.fotogramas:
            raise ValueError("logo vacío")
        self.lienzo, self.cual, self.medidas = lienzo, cual, medidas
        self.foto = self.logo = None
        self.escala = None  # la de la foto que se ve
        self.efecto = None  # si lo hay, lo que se le hace a cada fotograma (ver Tirones)
        self.dibujo = lienzo.create_image(0, 0, anchor="nw")

    def pintar(self, gira=False):
        """El fotograma que toca, a su tamaño y en su sitio. gira: aunque el fondo esté quieto."""
        if self.logo is None or gira or not self.lienzo.quieto:  # quieto: solo cambia de tamaño
            self.logo = _descomprimir(self.fotogramas[self.cual() % len(self.fotogramas)])
        logo = self.logo
        self.escala = self.medidas()[0]
        if self.escala != 1:
            logo = logo.resize((max(1, round(logo.width * self.escala)),
                                max(1, round(logo.height * self.escala))), Image.BILINEAR)
        if self.efecto is not None:
            logo = self.efecto(logo)
        escala, margen, _tapado = self.medidas()
        logo = rayar(logo, margen - round(self.BRILLO_BOLA * escala))  # las líneas de VHS
        if self.foto is None or (self.foto.width(), self.foto.height()) != logo.size:
            self.foto = ImageTk.PhotoImage(logo, master=self.lienzo)
            self.lienzo.itemconfigure(self.dibujo, image=self.foto)
        else:
            self.foto.paste(logo)
        self._mover()

    def colocar(self):
        """Solo lo mueve, que cuesta mucho menos (salvo que tenga que cambiar de tamaño)."""
        if self.foto is None or self.medidas()[0] != self.escala:
            self.pintar()
        else:
            self._mover()

    def donde(self):
        """El ancho de la imagen que se ve y su esquina, en el lienzo."""
        if self.foto is None:
            self.pintar()
        return (self.foto.width(), *self.lienzo.coords(self.dibujo))

    def _mover(self):
        escala, margen, tapado = self.medidas()
        self.lienzo.coords(self.dibujo, tapado + margen - round(self.BRILLO * escala),
                           margen - round(self.BRILLO_BOLA * escala))


def pantalla_mayor(widget):
    """(ancho, alto) del monitor más grande, o del escritorio entero si no se sabe."""
    try:
        salida = subprocess.run(["xrandr", "--listmonitors"], capture_output=True, text=True,
                                timeout=2).stdout
        medidas = [(int(a), int(b)) for a, b in re.findall(r" (\d+)/\d+x(\d+)/", salida)]
        if medidas:
            return max(medidas, key=lambda m: m[0] * m[1])
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return widget.winfo_screenwidth(), widget.winfo_screenheight()


class Fondo(tk.Canvas):
    def __init__(self, padre, archivo, fijo=None, **kw):
        """fijo: (ancho, alto) que tiene que cubrir siempre, sin cambiar de escala al cambiar
        la ventana de tamaño: se prepara una vez y solo se ve más o menos trozo. Así no hay
        espera ni bordes al estirarla. Sin él, se ajusta a la ventana (como en el inicio)."""
        super().__init__(padre, bd=0, highlightthickness=0, **kw)
        self.fijo = fijo
        with Image.open(archivo) as gif:  # si no es una imagen, que falle ya
            self.pausa = gif.info.get("duration") or 60
            self.medidas = gif.size
            self.originales = [_comprimir(gif.convert("RGB"))]  # los demás, el hilo
        self.completo = False   # ¿están ya todos los originales?
        self.ajustados = {}     # tamaño -> fotogramas ya a ese tamaño (los pone otro hilo)
        self.tamano = None      # el del fondo que se está viendo
        self.foto = None
        self.encima = None      # función a la que llamar en cada fotograma (ver LogoGrande)
        self.quieto = False     # sin cambiar de fotograma (mientras se desliza algo: va más fino)
        self.n = 0              # el fotograma que se ve
        self.dibujo = self.create_image(0, 0, anchor="nw")
        self._cambio = self._repintado = None
        self.bind("<Configure>", self._al_cambiar_de_tamano)
        self.archivo, self.preparado = archivo, False
        if fijo is None:
            self.preparar()
        else:  # se prepara con preparar(): mientras, que no le quite tiempo a nada
            ancho, alto = self.medidas
            escala = max(fijo[0] / ancho, fijo[1] / alto)
            self.tamano = (round(ancho * escala), round(alto * escala))
        self.after(self.pausa, self._paso)

    def preparar(self):
        """Lee los fotogramas (en otro hilo) y, si es fijo, los deja ya a su tamaño."""
        if self.preparado:
            return
        self.preparado = True
        threading.Thread(target=self._leer, args=(self.archivo,), daemon=True).start()
        if self.fijo is not None:
            self._cambio = self.after(50, self._hacer_ajustados)

    def _leer(self, archivo):
        """En un hilo aparte: los originales. Va más rápido de lo que se enseñan, así que
        se puede empezar a animar sin esperar a que acabe."""
        with Image.open(archivo) as gif:
            for i, fotograma in enumerate(ImageSequence.Iterator(gif)):
                if i:
                    self.originales.append(_comprimir(fotograma.convert("RGB")))
        self.completo = True

    # ---------- Tamaño ----------
    def _al_cambiar_de_tamano(self, ev):
        if self.fijo is not None:  # la escala no cambia: se ve otro trozo, ya
            if self.foto is not None and ev.width <= self.foto.width() and (
                    ev.height <= self.foto.height()):
                return  # más pequeño: lo pintado vale (se ve menos); rehacerlo daba un tirón
            if self._repintado is None:
                self._repintado = self.after_idle(self._repintar)
            return
        ancho, alto = self.medidas
        escala = max(ALTO_NORMAL / alto, ev.width / ancho, ev.height / alto)
        tamano = (round(ancho * escala), round(alto * escala))
        if tamano == self.tamano:
            if self.encima is not None:
                self.encima()  # el fondo no cambia, pero lo de encima puede que sí
            return
        self.tamano = tamano
        if self._repintado is None:  # uno por tanda: al arrastrar llegan muchísimos avisos
            self._repintado = self.after_idle(self._repintar)
        if self._cambio is not None:
            self.after_cancel(self._cambio)
        self._cambio = self.after(ESPERA_TAMANO, self._hacer_ajustados)

    def _repintar(self):
        self._repintado = None
        self._pintar()

    def _hacer_ajustados(self):
        self._cambio = None
        if not self.completo:
            self._cambio = self.after(ESPERA_TAMANO, self._hacer_ajustados)
        elif self.tamano in self.ajustados:  # el último usado, al final
            self.ajustados[self.tamano] = self.ajustados.pop(self.tamano)
        else:
            threading.Thread(target=self._ajustar_todos, args=(self.tamano,), daemon=True).start()

    def _ajustar_todos(self, tamano):
        """En un hilo aparte: todos los fotogramas a ese tamaño."""
        fotogramas = []
        for datos in self.originales:
            if tamano != self.tamano:
                return  # ya es de otro tamaño
            fotogramas.append(_comprimir(_ajustar(_descomprimir(datos), tamano)))
            time.sleep(0.005)  # sin acaparar: que la animación no lo note
        self.ajustados[tamano] = fotogramas

    def desplazar(self, x, y):
        """Corre el fondo: a la derecha lo empuja el panel lateral y hacia arriba, el cajón
        del baúl. Lo que se sale no se ve, y el hueco que deja queda debajo de ellos."""
        self.coords(self.dibujo, x, y)

    # ---------- Animación ----------
    def _pintar(self):
        ajustados = self.ajustados.get(self.tamano)
        if ajustados:
            fotograma = _descomprimir(ajustados[self.n])
        elif self.fijo is not None:  # aún sin preparar: solo el trozo que se ve, y rápido
            visto = self._visto()
            original = _descomprimir(self.originales[self.n])
            escala = original.width / self.tamano[0]
            fotograma = original.resize(visto, Image.BILINEAR,
                                        box=(0, 0, visto[0] * escala, visto[1] * escala))
        else:
            fotograma = _ajustar(_descomprimir(self.originales[self.n]), self.tamano)
        if self.fijo is not None and ajustados:  # solo lo que se ve: pintar menos va más rápido
            fotograma = fotograma.crop((0, 0, *self._visto()))
        if self.foto is None or (self.foto.width(), self.foto.height()) != fotograma.size:
            self.foto = ImageTk.PhotoImage(fotograma, master=self)
            self.itemconfigure(self.dibujo, image=self.foto)
        else:
            self.foto.paste(fotograma)
        if self.encima is not None:
            self.encima()

    def _visto(self):
        """Lo que se pinta del fondo fijo: lo que se ve (sin pasar de lo que mide) o, si ya
        se pintó más, eso (al encoger, no hace falta rehacerlo)."""
        ancho = min(self.tamano[0], max(self.winfo_width(), self.foto.width() if self.foto else 1))
        alto = min(self.tamano[1], max(self.winfo_height(), self.foto.height() if self.foto else 1))
        return max(1, ancho), max(1, alto)

    def _paso(self):
        if self.quieto:
            self.after(20, self._paso)
            return
        if self.winfo_viewable():
            self.preparar()  # si se ve antes de tiempo, ya
        if self.tamano is None or not self.winfo_viewable():
            self.after(150, self._paso)
            return
        while len(self.ajustados) > TAMANOS_GUARDADOS:
            del self.ajustados[next(iter(self.ajustados))]
        inicio = time.monotonic()
        if self.n + 1 < len(self.originales):
            self.n += 1
        elif self.completo:
            self.n = 0
        self._pintar()
        tardado = (time.monotonic() - inicio) * 1000
        self.after(max(5, round(self.pausa - tardado)), self._paso)
