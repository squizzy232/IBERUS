"""Una línea de fuego encima del borde de arriba de algo (un botón, una tarjeta), que se
enciende poco a poco al pasar el ratón y se apaga al irse. Encendida, a espasmos y a
ratos, la llama se pone blanca entera unos fotogramas (ver ESPASMOS). Al encenderse suena un
zumbido de aparato viejo (ver sonido.py). Son las llamas del gif de
LLAMAS, en una tira fina, desvaneciéndose hacia arriba, sobre un Canvas."""
import random
import time
from pathlib import Path

from PIL import Image, ImageChops, ImageSequence, ImageTk

import sonido

LLAMAS = Path(__file__).resolve().parent / "GIF de ChatGPT 20 dic 2026, 22_45_55.gif"
ALTO = 24          # lo que suben, en píxeles
ENCENDER = 0.001   # segundos en encenderse (de golpe)...
APAGAR = 0.2       # ...y en apagarse
NIVELES = 5        # de casi apagada a entera
PAUSA = 30         # milisegundos entre paso y paso
# Los espasmos van en ráfagas: de uno a "cuantos" seguidos, casi pegados ("seguido"), y
# luego un buen rato sin nada ("entre"). En segundos, al azar entre esos dos; "dura" es
# lo que está blanca la llama cada vez
ESPASMOS = {"entre": (1.8, 4.5), "cuantos": (1, 4), "seguido": (0.05, 0.12), "dura": (0.04, 0.12)}

_tiras = {}  # alto -> (fotogramas de la tira, ms por fotograma): se lee una vez


def _tira(alto):
    """Las llamas del gif, de ese alto, con la parte de arriba desvanecida."""
    if alto not in _tiras:
        with Image.open(LLAMAS) as gif:
            pausa = gif.info.get("duration") or 100
            originales = [f.convert("RGBA") for f in ImageSequence.Iterator(gif)]
        ancho = round(originales[0].width * alto / originales[0].height)
        rampa = Image.new("L", (1, alto))
        rampa.putdata([round(255 * min(1, y / (alto * 0.6)) ** 1.5) for y in range(alto)])
        rampa = rampa.resize((ancho, alto))
        tira = []
        for fotograma in originales:
            fotograma = fotograma.resize((ancho, alto), Image.Resampling.LANCZOS)
            fotograma.putalpha(ImageChops.multiply(fotograma.getchannel("A"), rampa))
            tira.append(fotograma)
        _tiras[alto] = tira, pausa
    return _tiras[alto]


class LineaFuego:
    def __init__(self, lienzo, alto=ALTO):
        self.lienzo, self.alto = lienzo, alto
        self.tira, self.pausa = _tira(alto)
        self.fotos = {}     # (ancho, nivel, fotograma) -> PhotoImage
        self.activas = {}   # clave -> {"caja": función, "luz", "destino", "dibujo"}
        self.pendiente = None

    def ver(self, clave, caja, encendida):
        """Enciende o apaga la línea de clave. caja(): (x1, y_del_borde, x2) en el lienzo,
        que se pregunta en cada paso (por si se mueve)."""
        activa = self.activas.get(clave)
        if encendida and (activa is None or not activa["destino"]):
            sonido.radio(self.lienzo)
        if activa is None:
            if not encendida:
                return
            activa = self.activas[clave] = {
                "caja": caja, "luz": 0.0, "blanca": False, "cambia": 0.0,
                "dibujo": self.lienzo.create_image(0, 0, anchor="sw", state="disabled")}
        activa["destino"], activa["caja"] = (1 if encendida else 0), caja
        if self.pendiente is None:
            self.antes = time.monotonic()
            self._paso()

    def apagar_todo(self):
        for clave in list(self.activas):
            self._quitar(clave)

    def _quitar(self, clave):
        self.lienzo.delete(self.activas.pop(clave)["dibujo"])

    def _foto(self, ancho, nivel, n):
        clave = (ancho, nivel, n)
        if clave not in self.fotos:
            if len(self.fotos) > 400:
                self.fotos.clear()
            fotograma = self.tira[n]
            # Tan ancha como haga falta, repitiendo la tira; y con su brillo
            linea = Image.new("RGBA", (ancho, self.alto))
            for x in range(0, ancho, fotograma.width):
                linea.paste(fotograma, (x, 0))
            if nivel == "blanca":  # la misma silueta, toda blanca
                opaco = linea.getchannel("A")
                linea = Image.new("RGBA", linea.size, (255, 255, 255, 255))
            else:
                opaco = linea.getchannel("A").point(lambda v: v * nivel // NIVELES)
            linea.putalpha(opaco)
            self.fotos[clave] = ImageTk.PhotoImage(linea, master=self.lienzo)
        return self.fotos[clave]

    def _paso(self):
        self.pendiente = None
        ahora = time.monotonic()
        avance, self.antes = min(ahora - self.antes, 0.05), ahora
        n = int(ahora * 1000 / self.pausa) % len(self.tira)
        for clave, activa in list(self.activas.items()):
            if activa["destino"] > activa["luz"]:
                activa["luz"] = min(1, activa["luz"] + avance / ENCENDER)
            elif activa["destino"] < activa["luz"]:
                activa["luz"] = max(0, activa["luz"] - avance / APAGAR)
            if activa["luz"] == 0 and activa["destino"] == 0:
                self._quitar(clave)
                continue
            try:
                x1, y, x2 = activa["caja"]()
            except Exception:  # lo que tenía debajo ya no está
                self._quitar(clave)
                continue
            nivel = max(1, round(activa["luz"] ** 1.5 * NIVELES))
            # Encendida del todo, a espasmos: blanca un momento, y otra vez cuando toque
            if activa["luz"] < 1:
                activa["blanca"], activa["quedan"] = False, 0
                activa["cambia"] = ahora + random.uniform(*ESPASMOS["entre"]) / 2  # el primero, antes
            elif ahora >= activa["cambia"]:
                activa["blanca"] = not activa["blanca"]
                if activa["blanca"]:
                    if not activa.get("quedan"):  # empieza una ráfaga
                        activa["quedan"] = random.randint(*ESPASMOS["cuantos"])
                    activa["quedan"] -= 1
                    espera = ESPASMOS["dura"]
                elif activa["quedan"]:
                    espera = ESPASMOS["seguido"]  # el siguiente de la ráfaga, casi pegado
                else:
                    espera = ESPASMOS["entre"]
                activa["cambia"] = ahora + random.uniform(*espera)
            ancho = max(1, round(x2 - x1))
            self.lienzo.coords(activa["dibujo"], x1, y + 1)
            self.lienzo.itemconfigure(activa["dibujo"], image=self._foto(
                ancho, "blanca" if activa["blanca"] else nivel, n))
            self.lienzo.tag_raise(activa["dibujo"])
        if self.activas:
            self.pendiente = self.lienzo.after(PAUSA, self._paso)
