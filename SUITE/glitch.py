"""La primera pantalla, apareciendo como una cinta de VHS vieja que coge la señal.

Primero solo hay ruido; luego entra el fondo, desgarrado y con los colores corridos, y sobre
él va encajando cada cosa a trompicones, hasta que la imagen se queda quieta. Es todo menos
el logo, que ya estaba en su sitio y no se toca.

Se trabaja a media resolución (es rápido, y un VHS no tenía más) salvo al final, para que al
dejar paso a la pantalla de verdad no se note el cambio.
"""
import random
import threading
import time
import tkinter as tk

from PIL import Image, ImageChops, ImageTk

import sonido

DURA = 1.25            # segundos
POR_SEGUNDO = 30       # como la cinta: más fino no parecería un vídeo
ENTRA_FONDO = 0.13     # cuándo aparece el fondo...
ENTRAN = (0.4, 0.8)    # ...y entre cuándo y cuándo, lo demás, de uno en uno
TIEMBLA = 0.22         # lo que tarda cada cosa en quedarse quieta
# Después, de vez en cuando, falla un momento el logo o uno de los botones (ver Tirones)
CADA = (3.5, 8.0)      # segundos entre un fallo y otro, al azar
FALLO = (0.18, 0.4)    # lo que dura
TOCA_LOGO = 0.35       # de cada fallo, la probabilidad de que sea el logo
# Lo fuerte que es: (píxeles que se van las franjas, píxeles que se corren los colores)
FUERZA_LOGO = (25, 8)
FUERZA_BOTON = (15, 4)
FUERZA_COLUMNA = (9, 3)  # el de la columna, tres veces más pequeño: en proporción, lo mismo
PARPADEO = 0.2         # en cada fotograma de un fallo, la probabilidad de que salga en blanco
REPITE = 0.2           # ...y la de que vuelva a fallar enseguida
NITIDO = 0.95          # desde aquí, a toda la resolución


class _Foto:
    """Una imagen de Tk de la que solo se sabe el nombre, para leerla con Pillow."""

    def __init__(self, tk_, nombre):
        self.tk, self.nombre = tk_, nombre

    def __str__(self):
        return self.nombre

    def width(self):
        return self.tk.getint(self.tk.call("image", "width", self.nombre))

    def height(self):
        return self.tk.getint(self.tk.call("image", "height", self.nombre))


def _leer(lienzo, pieza):
    """La imagen de una pieza y su esquina."""
    if lienzo.type(pieza) == "rectangle":
        x1, y1, x2, y2 = (round(n) for n in lienzo.coords(pieza))
        return Image.new("RGBA", (max(1, x2 - x1), max(1, y2 - y1)), "#000000"), x1, y1
    nombre = lienzo.itemcget(pieza, "image")
    if not nombre:
        return None, 0, 0
    foto = _Foto(lienzo.tk, nombre)
    imagen = ImageTk.getimage(foto)
    x, y = lienzo.coords(pieza)
    anclaje = lienzo.itemcget(pieza, "anchor")
    if anclaje in ("center", "w"):
        y -= imagen.height // 2
    if anclaje in ("center", "n"):
        x -= imagen.width // 2
    return imagen, round(x), round(y)


class Glitch:
    def __init__(self, lienzo, fondo, grupos, delante, al_cambiar):
        """fondo: el dibujo del fondo en el Canvas lienzo (o None); grupos: los demás, juntos
        los que aparecen a la vez; delante: el que no se toca, siempre por encima."""
        self.al_cambiar = al_cambiar  # al esconderlo todo y al enseñarlo
        self.lienzo, self.fondo, self.grupos, self.delante = lienzo, fondo, grupos, delante
        self.piezas = [pieza for grupo in grupos for pieza in grupo] + ([fondo] if fondo else [])
        self.estados = None    # los de las piezas, mientras están escondidas
        self.color = lienzo.cget("bg")
        self.dibujo = self.pendiente = None
        lienzo.bind("<Configure>", self._otro_tamano, add="+")

    def _otro_tamano(self, ev):
        if self.dibujo is not None and (ev.width, ev.height) != self.tamano:
            self.ensenar()  # ya no encajaría

    # ---------- Esconder y enseñar ----------
    def esconder(self):
        """Deja solo el logo, sobre negro."""
        self._parar()
        if self.estados is None:
            self.estados = {p: self.lienzo.itemcget(p, "state") for p in self.piezas}
        for pieza in self.piezas:
            self.lienzo.itemconfigure(pieza, state="hidden")
        self.lienzo.configure(bg="#000000")
        self.al_cambiar()

    def ensenar(self):
        """Lo deja todo a la vista, sin más."""
        self._parar()
        if self.estados is not None:
            for pieza, estado in self.estados.items():
                self.lienzo.itemconfigure(pieza, state=estado)
            self.estados = None
        self.lienzo.configure(bg=self.color)
        self.al_cambiar()

    def _parar(self):
        if self.pendiente is not None:
            self.lienzo.after_cancel(self.pendiente)
            self.pendiente = None
        if self.dibujo is not None:
            self.lienzo.delete(self.dibujo)
            self.dibujo = self.foto = self.escena = None

    # ---------- El efecto ----------
    def empezar(self):
        if self.estados is None:
            return  # no estaba escondido
        self._parar()
        self.tamano = max(2, self.lienzo.winfo_width()), max(2, self.lienzo.winfo_height())
        # Leer las imágenes es cosa de Tk; lo demás, en otro hilo, para que el logo no se pare
        fondo = _leer(self.lienzo, self.fondo) if self.fondo else (None, 0, 0)
        grupos = [[c for c in (_leer(self.lienzo, p) for p in grupo) if c[0] is not None] for grupo in self.grupos]
        escena = {}
        hilo = threading.Thread(target=self._preparar, args=(escena, fondo, grupos, self.tamano), daemon=True)
        hilo.start()
        self._esperar(hilo, escena)

    def _esperar(self, hilo, escena):
        self.pendiente = None
        if hilo.is_alive():
            self.pendiente = self.lienzo.after(8, self._esperar, hilo, escena)
            return
        if len(escena) < 2:  # algo ha fallado: sin efecto
            self.ensenar()
            return
        self.escena = escena
        self.azar = random.Random()
        n = max(1, len(self.grupos) - 1)
        self.entran = [ENTRAN[0] + (ENTRAN[1] - ENTRAN[0]) * i / n for i in range(len(self.grupos))]
        self.foto = ImageTk.PhotoImage("RGB", self.tamano, master=self.lienzo)
        self.foto.paste(Image.new("RGB", self.tamano))
        self.dibujo = self.lienzo.create_image(0, 0, image=self.foto, anchor="nw")
        self.lienzo.tag_raise(self.delante)
        self.empieza = time.monotonic()
        self._paso()

    @staticmethod
    def _preparar(escena, fondo, grupos, tamano):
        """Rellena escena: a media resolución (2) y entera (1)."""
        imagen, x, y = fondo
        fondo = Image.new("RGB", tamano)
        if imagen is not None:
            fondo.paste(imagen.convert("RGB"), (x, y))
        ruido = Image.effect_noise([n // 2 + 1 for n in tamano], 90)
        for escala in (2, 1):
            escena[escala] = Glitch._a_escala(escala, fondo, [g for g in grupos if g], ruido, tamano)

    @staticmethod
    def _a_escala(escala, fondo, grupos, ruido, tamano):
        """El fondo y cada grupo, reducidos, con su sitio."""
        ancho, alto = (max(1, n // escala) for n in tamano)
        sueltos = []
        for cajas in grupos:
            x1, y1 = min(c[1] for c in cajas), min(c[2] for c in cajas)
            x2 = max(c[1] + c[0].width for c in cajas)
            y2 = max(c[2] + c[0].height for c in cajas)
            junto = Image.new("RGBA", (x2 - x1, y2 - y1))
            for imagen, x, y in cajas:
                junto.alpha_composite(imagen.convert("RGBA"), (x - x1, y - y1))
            if escala > 1:
                junto = junto.resize((max(1, junto.width // escala), max(1, junto.height // escala)),
                                     Image.BILINEAR)
            sueltos.append((junto, x1 // escala, y1 // escala))
        ruido = ruido.resize((ancho, alto), Image.NEAREST)
        rayas = Image.new("L", (1, alto))
        rayas.putdata([255 if y % (4 // escala + 1) else 150 for y in range(alto)])
        return {"fondo": fondo.resize((ancho, alto), Image.BILINEAR) if escala > 1 else fondo,
                "grupos": sueltos, "ruido": Image.merge("RGB", [ruido] * 3),
                "rayas": Image.merge("RGB", [rayas.resize((ancho, alto))] * 3)}

    def _paso(self):
        self.pendiente = None
        ahora = time.monotonic()
        t = ahora - self.empieza
        if t >= DURA:
            self.ensenar()
            return
        self.foto.paste(self._cuadro(t))
        self.pendiente = self.lienzo.after(
            max(1, round((ahora + 1 / POR_SEGUNDO - time.monotonic()) * 1000)), self._paso)

    def _cuadro(self, t):
        azar = self.azar
        escena = self.escena[1 if t >= NITIDO else 2]
        ancho, alto = escena["fondo"].size
        # Cuánto falla la señal: mucho al principio, y un tirón cada vez que entra algo
        fuerza = max(0.0, 1 - t / DURA) ** 1.6
        for entra in self.entran:
            if 0 <= t - entra < TIEMBLA:
                fuerza = max(fuerza, 0.55 * (1 - (t - entra) / TIEMBLA))
        if t < ENTRA_FONDO:
            cuadro = Image.new("RGB", (ancho, alto))
        else:
            cuadro = escena["fondo"].copy()
            if t < ENTRA_FONDO + 0.3 and azar.random() < 0.45:  # la imagen rueda hacia arriba
                cuadro = ImageChops.offset(cuadro, 0, -azar.randrange(alto // 12, alto // 2))
        for (imagen, x, y), entra in zip(escena["grupos"], self.entran):
            falta = 1 - (t - entra) / TIEMBLA
            if t < entra or falta > 0 and azar.random() < 0.35 * falta:
                continue  # aún no ha entrado, o parpadea
            if falta > 0:
                x += round(azar.uniform(-1, 1) * ancho * 0.09 * falta)
                y += round(azar.uniform(-1, 1) * alto * 0.012 * falta)
            cuadro.paste(imagen, (x, y), imagen)
        return self._cinta(cuadro, escena, fuerza, t).resize(self.tamano, Image.BILINEAR)

    def _cinta(self, cuadro, escena, fuerza, t):
        azar = self.azar
        ancho, alto = cuadro.size
        # Franjas desgarradas hacia los lados
        for _ in range(round(14 * fuerza)):
            y, grueso = azar.randrange(alto), azar.randrange(2, max(3, round(alto * 0.07)))
            franja = cuadro.crop((0, y, ancho, min(alto, y + grueso)))
            cuadro.paste(ImageChops.offset(franja, round(azar.gauss(0, 0.05) * ancho * fuerza), 0), (0, y))
        # Los colores, corridos: el rojo a un lado y el azul al otro
        corrido = round(ancho * (0.012 * fuerza + 0.004 * fuerza * azar.random()))
        if corrido:
            rojo, verde, azul = cuadro.split()
            cuadro = Image.merge("RGB", (ImageChops.offset(rojo, corrido, 0), verde,
                                         ImageChops.offset(azul, -corrido, 0)))
        # Nieve por toda la imagen, y más en la franja que sube
        nieve = ImageChops.offset(escena["ruido"], azar.randrange(ancho), azar.randrange(alto))
        cantidad = 0.06 + 0.34 * fuerza if t > ENTRA_FONDO else 0.55
        cantidad *= min(1, (DURA - t) / 0.2)
        cuadro = ImageChops.add(cuadro, nieve.point(lambda v: max(0, round((v - 120) * cantidad * 1.6))))
        if fuerza > 0.12:
            y = round(alto * (1.1 - (t * 1.7) % 1.3))
            grueso = round(alto * 0.06)
            franja = (0, max(0, y), ancho, min(alto, y + grueso))
            if franja[3] > franja[1]:
                trozo = nieve.crop(franja).point(lambda v: 255 if v > 168 else round(v * 0.35 * fuerza))
                trozo = trozo.resize((ancho // 9 or 1, trozo.height)).resize(trozo.size)  # rayas a lo ancho
                cuadro.paste(ImageChops.add(ImageChops.offset(cuadro.crop(franja), round(ancho * 0.04), 0), trozo),
                             franja[:2])
        # Las líneas de la tele y el brillo, que baila
        cuadro = Image.blend(cuadro, ImageChops.multiply(cuadro, escena["rayas"]), min(1, fuerza * 1.5))
        brillo = 1 + azar.uniform(-0.25, 0.3) * fuerza
        return cuadro.point(lambda v: min(255, round(v * brillo)))


def _en_blanco(imagen, fondo=None):
    """La silueta de la imagen, toda blanca. Con transparencia, la silueta es lo que se ve;
    sin ella (fondo), lo que no es del color del fondo."""
    imagen = imagen.convert("RGBA")
    if fondo is None:
        opaco = imagen.getchannel("A")
    else:
        liso = Image.new("RGB", imagen.size, fondo)
        distinto = ImageChops.difference(imagen.convert("RGB"), liso).convert("L")
        opaco = distinto.point(lambda v: 255 if v > 45 else 0 if v < 25 else round((v - 25) * 255 / 20))
        blanco = Image.new("RGBA", imagen.size, (255, 255, 255, 255))
        return Image.composite(blanco, imagen, opaco)
    blanco = Image.new("RGBA", imagen.size, (255, 255, 255, 0))
    blanco.putalpha(opaco)
    return blanco


class Tirones:
    """Los fallos sueltos de la primera pantalla, cuando ya está quieta: cada pocos segundos, al
    logo o a uno de los botones se le descolocan unas franjas y se le corren los colores."""

    cada = CADA

    def __init__(self, lienzo, logo, grupos, se_puede):
        """logo: el LogoGrande; grupos: los dibujos de cada botón (sin su recuadro, que ni se
        mueve ni deja de atender al ratón); se_puede(): si la pantalla está a la vista y quieta."""
        self.lienzo, self.logo, self.grupos, self.se_puede = lienzo, logo, grupos, se_puede
        self.azar = random.Random()
        self.acaba = None      # cuándo termina el fallo que está en marcha
        self.escondidos = {}   # los dibujos del botón que falla -> su estado
        self.dibujo = self.foto = None
        self.pendiente = None
        self.sonando = None    # desde cuándo, si es un fallo de al pasar el ratón: va con el zumbido
        self.blancos = []      # los próximos fotogramas: en blanco (True) o no (ver al_pasar)
        self._esperar(self.azar.uniform(*self.cada))

    # Todos los botones a la vez (al cambiar de idioma): un glitch fuerte y un fogonazo; el
    # cambio, en el fogonazo, y al acabar ese, ya se ve lo nuevo
    TODOS = ("roto",) * 6  # solo glitch, sin fogonazos

    todos_en_marcha = False  # mientras, no empieza ningún otro fallo (se liarían las letras)

    def todos(self, cambio, en_medio=False, fotogramas=None, grupos=None):
        """Todos los botones fallan a la vez, y en el último fotograma, cambio(). en_medio: a la
        mitad, y lo que sigue fallando ya es lo nuevo (dura un poco más, para que se vea).
        fotogramas: otros que TODOS ("roto", "blanco" o "nada", que no se ve nada; si hay de
        estos, el cambio es en el primero). grupos(): cuáles fallan, si no son todos (se mira
        otra vez tras el cambio)."""
        if self.todos_en_marcha:  # ya está cambiando: el nuevo, en cuanto acabe
            self.lienzo.after(60, self.todos, cambio, en_medio, fotogramas, grupos)
            return
        self.todos_en_marcha = True
        self.parar()
        if self.pendiente is not None:
            self.lienzo.after_cancel(self.pendiente)
            self.pendiente = None
        copias = []
        fotogramas = fotogramas or (self.TODOS + ("roto", "roto") if en_medio else self.TODOS)
        cuando = len(fotogramas) // 2 if en_medio else len(fotogramas) - 1
        if "nada" in fotogramas:
            cuando = fotogramas.index("nada")

        def coger():
            for grupo in grupos() if grupos else self.grupos:
                self.dibujo, self.escondidos = None, {}
                self._coger(grupo)
                if self.dibujo is not None:
                    copias.append((self.imagen, self.foto, self.dibujo, self.escondidos))
            self.dibujo, self.foto, self.escondidos = None, None, {}

        def soltar():
            for _imagen, _foto, dibujo, escondidos in copias:
                self.lienzo.delete(dibujo)
                for pieza, estado in escondidos.items():
                    self.lienzo.itemconfigure(pieza, state=estado)
            copias.clear()
        coger()

        def paso(n):
            if n >= len(fotogramas):
                soltar()
                self.todos_en_marcha = False
                self._esperar(self.azar.uniform(*self.cada))
                return
            blanco = fotogramas[n] == "blanco"
            if n == cuando:
                if en_medio:
                    soltar()
                try:
                    cambio()
                except Exception as error:  # que acabe igual
                    print(f"Al cambiar: {error!r}", flush=True)
                if en_medio:  # lo que falla desde aquí, lo nuevo
                    coger()
            for imagen, foto, dibujo, _e in copias:
                self.lienzo.itemconfigure(dibujo, state="hidden" if fotogramas[n] == "nada" else "disabled")
                foto.paste(_en_blanco(imagen) if blanco else self._romper_fuerte(imagen))
                self.lienzo.tag_raise(dibujo)
            self.lienzo.after(45, paso, n + 1)
        paso(0)

    def _romper_fuerte(self, imagen):
        """Como _romper, pero más: franjas que se van lejos y los colores muy separados (y
        sin fogonazo suelto: el de cambiar de idioma va aparte)."""
        self.blancos = [False]
        return self._romper(imagen, FUERZA_BOTON[0] * 3.5, FUERZA_BOTON[1] * 3)

    def al_pasar(self, recuadro, suena=False):
        """suena: si a la vez suena el zumbido (ver sonido.py): entonces dura lo que él."""
        if self.todos_en_marcha:
            return
        self._al_pasar(recuadro, suena)

    def _con_el_zumbido(self):
        """El fallo que acaba de empezar lo provoca el zumbido: acaba y afloja con él."""
        if self.acaba is not None:
            self.sonando = time.monotonic()
            self.acaba = self.sonando + sonido.DURA

    def _fuerza(self):
        """Por cuánto se multiplica lo que se rompe: 1, si no va con el zumbido."""
        return 1 if self.sonando is None else 0.2 + 1.1 * sonido.fuerza(time.monotonic() - self.sonando)

    def _al_pasar(self, recuadro, suena):
        """El ratón entra en un botón: falla ya, con un par de fogonazos rápidos. Luego, lo
        de siempre."""
        cual = next((i for i, grupo in enumerate(self.grupos) if grupo and grupo[0] == recuadro), None)
        if cual is None or not self.se_puede():
            return
        self.parar()
        if self.pendiente is not None:
            self.lienzo.after_cancel(self.pendiente)
        self._empezar(cual)
        if suena:
            self._con_el_zumbido()
        self.blancos = [True, False, False, True]

    def _esperar(self, segundos):
        self.pendiente = self.lienzo.after(round(segundos * 1000), self._empezar)

    def _empezar(self, cual=None):
        if self.todos_en_marcha:  # el de cambiar de idioma manda; este, luego
            self._esperar(self.azar.uniform(*self.cada))
            return
        """cual: None, el que salga; -1, el logo; si no, ese botón."""
        self.pendiente = None
        if not self.se_puede():
            self._esperar(1)
            return
        if cual is None:
            cual = -1 if self.logo and self.azar.random() < TOCA_LOGO else self.azar.randrange(len(self.grupos))
        self.cual = cual
        self.acaba = time.monotonic() + self.azar.uniform(*FALLO)
        if cual >= 0:
            self._coger(self.grupos[cual])
        self._paso()

    def _coger(self, grupo):
        """Junta los dibujos del botón en una imagen, con aire para moverse, y los esconde."""
        cajas = [c for c in (_leer(self.lienzo, p) for p in grupo) if c[0] is not None]
        if not cajas:
            return
        aire = sum(FUERZA_BOTON)
        x, y = min(c[1] for c in cajas) - aire, min(c[2] for c in cajas)
        self.imagen = Image.new("RGBA", (max(c[1] + c[0].width for c in cajas) + aire - x,
                                         max(c[2] + c[0].height for c in cajas) - y))
        for imagen, x1, y1 in cajas:
            self.imagen.alpha_composite(imagen.convert("RGBA"), (x1 - x, y1 - y))
        self.foto = ImageTk.PhotoImage(self.imagen, master=self.lienzo)
        self.dibujo = self.lienzo.create_image(x, y, image=self.foto, anchor="nw", state="disabled")
        for pieza in grupo:
            if self.lienzo.type(pieza) == "rectangle":
                continue  # el recuadro, a la vista (es el que atiende al ratón): la copia lo tapa
            self.escondidos[pieza] = self.lienzo.itemcget(pieza, "state")
            self.lienzo.itemconfigure(pieza, state="hidden")

    def _paso(self):
        self.pendiente = None
        if not self.se_puede() or time.monotonic() >= self.acaba:
            cual, sonaba = self.cual, self.sonando is not None
            self.parar()
            if not sonaba and self.azar.random() < REPITE:
                self.lienzo.after_cancel(self.pendiente)
                self.pendiente = self.lienzo.after(self.azar.randrange(70, 200), self._empezar, cual)
            return
        if self.cual < 0:
            self.logo.efecto = lambda imagen: self._romper(
                imagen, FUERZA_LOGO[0] * self.logo.escala, FUERZA_LOGO[1])
            self.logo.pintar()
        elif self.dibujo is not None:
            self.foto.paste(self._cuadro())
        self.pendiente = self.lienzo.after(self.azar.randrange(35, 65), self._paso)

    def _cuadro(self):
        return self._romper(self.imagen, *(n * self._fuerza() for n in FUERZA_BOTON))

    def _romper(self, imagen, lejos, corrido, fondo=None):
        """La imagen con unas franjas movidas hasta lejos píxeles y los colores corridos. A
        veces (PARPADEO), toda la silueta en blanco, como las llamas: lo que no es fondo
        (fondo: el color del fondo, si la imagen no tiene transparencia)."""
        if self.blancos:  # los fogonazos de al pasar el ratón (ver al_pasar)
            if self.blancos.pop(0):
                return _en_blanco(imagen, fondo)
        elif self.azar.random() < PARPADEO * min(1, self._fuerza()):
            return _en_blanco(imagen, fondo)
        azar = self.azar
        ancho, alto = imagen.size
        rota = imagen.copy()
        for _ in range(azar.randrange(3, 8)):
            y, grueso = azar.randrange(alto), round(alto * azar.uniform(0.03, 0.16)) + 1
            franja = imagen.crop((0, y, ancho, min(alto, y + grueso)))
            rota.paste(ImageChops.offset(franja, round(azar.uniform(-lejos, lejos)), 0), (0, y))
        # Con la transparencia ya multiplicada, para que el color que asoma no arrastre negro
        corrido = max(1, round(corrido))
        corrido = azar.choice((-1, 1)) * azar.randrange(corrido // 2, corrido + 1)
        rojo, verde, azul, opaco = rota.convert("RGBa").split()
        rojo, opaco_r = (ImageChops.offset(c, corrido, 0) for c in (rojo, opaco))
        azul, opaco_a = (ImageChops.offset(c, -corrido, 0) for c in (azul, opaco))
        opaco = ImageChops.lighter(opaco, ImageChops.lighter(opaco_r, opaco_a))
        return Image.merge("RGBa", (rojo, verde, azul, opaco)).convert("RGBA")

    def parar(self):
        """Si algo está fallando, lo deja bien ya; y a esperar al siguiente."""
        if self.acaba is None:
            return
        self.acaba = self.sonando = None
        if self.pendiente is not None:
            self.lienzo.after_cancel(self.pendiente)
        if self.logo and self.logo.efecto is not None:
            self.logo.efecto = None
            self.logo.pintar()
        for pieza, estado in self.escondidos.items():
            self.lienzo.itemconfigure(pieza, state=estado)
        self.escondidos = {}
        self.blancos = []
        if self.dibujo is not None:
            self.lienzo.delete(self.dibujo)
            self.dibujo = self.foto = None
        self._esperar(self.azar.uniform(*self.cada))


class TironesColumna(Tirones):
    """Los mismos fallos, en el logo de la columna. Se dibuja encima de él, entero y con su
    fondo, en cada paso: así sigue girando, y el de debajo sigue atendiendo al ratón."""

    def __init__(self, lienzo, se_puede):
        super().__init__(lienzo, None, [()], se_puede)

    def al_pasar(self, _recuadro, suena=False):
        """El ratón entra en el logo: falla ya, con un par de fogonazos (sea cual sea el dibujo)."""
        if not self.se_puede():
            return
        self.parar()
        if self.pendiente is not None:
            self.lienzo.after_cancel(self.pendiente)
        self._empezar(0)
        if suena:
            self._con_el_zumbido()
        self.blancos = [True, False, False, True]

    def _coger(self, _grupo):
        self.tamano = int(self.lienzo.cget("width")), int(self.lienzo.cget("height"))
        self.foto = ImageTk.PhotoImage("RGB", self.tamano, master=self.lienzo)
        self.foto.paste(self._cuadro())
        self.dibujo = self.lienzo.create_image(0, 0, image=self.foto, anchor="nw", state="disabled")

    def _cuadro(self):
        """El logo como está ahora (con su aro, si tiene el ratón encima), roto."""
        entero = Image.new("RGBA", self.tamano, self.lienzo.cget("bg"))
        for pieza in self.lienzo.find_all():
            if (pieza == self.dibujo or self.lienzo.itemcget(pieza, "state") == "hidden"
                    or self.lienzo.type(pieza) not in ("image", "rectangle")):
                continue
            imagen, x, y = _leer(self.lienzo, pieza)
            if imagen is not None:
                imagen = imagen.convert("RGBA")
                entero.paste(imagen, (x, y), imagen)
        if self.dibujo is not None:
            self.lienzo.tag_raise(self.dibujo)
        return self._romper(entero, *(n * self._fuerza() for n in FUERZA_COLUMNA), fondo=self.lienzo.cget("bg")).convert("RGB")


class GlitchVentana:
    """La ventana entera fallando un momento (para cambiar de idioma por debajo): una foto
    suya encima, con un glitch ligero y dos fogonazos blancos rápidos. En el segundo se hace
    cambio(), y al acabar ese fogonazo se quita: ya se ve lo nuevo."""

    # Cada fotograma: "roto" o "blanco"; el cambio, en el último blanco
    PASOS = ("roto", "roto", "blanco", "roto", "blanco")
    PAUSA = 45        # milisegundos entre uno y otro

    def __init__(self, ventana, imagen, cambio, caja=None, pasos=None, hasta=None, limite=3.0):
        """hasta: si se da, después de los pasos sigue roto hasta que hasta() sea cierto (o
        pasen limite segundos)."""
        self.hasta, self.fin = hasta, time.monotonic() + limite
        """caja: (x, y) dentro de ventana, para tapar solo un trozo del tamaño de imagen;
        pasos: los fotogramas, si no son los de siempre (ver PASOS)."""
        self.ventana, self.cambio = ventana, cambio
        if pasos is not None:
            self.PASOS = pasos
        self.tamano = imagen.size
        self.pequena = imagen.convert("RGB").resize((max(1, imagen.width // 2),
                                                     max(1, imagen.height // 2)))
        self.azar = random.Random()
        self.lienzo = tk.Canvas(ventana, highlightthickness=0, bd=0, bg="#000000")
        if caja is None:
            self.lienzo.place(x=0, y=0, relwidth=1, relheight=1)
        else:
            self.lienzo.place(x=caja[0], y=caja[1], width=imagen.width, height=imagen.height)
        tk.Misc.lift(self.lienzo)  # por encima de todo, también de las herramientas
        self.foto = ImageTk.PhotoImage(imagen, master=ventana)
        self.lienzo.create_image(0, 0, image=self.foto, anchor="nw")
        self._paso(0)

    def _paso(self, n):
        if n >= len(self.PASOS):
            if self.hasta is None or self.hasta() or time.monotonic() > self.fin:
                self.lienzo.destroy()
                return
            self.foto.paste(self._roto().resize(self.tamano, Image.NEAREST))
            self.ventana.after(self.PAUSA, self._paso, n + 1)
            return
        if self.PASOS[n] == "blanco":
            if n == len(self.PASOS) - 1 and self.cambio is not None:  # el segundo: el cambio
                try:
                    self.cambio()
                except Exception as error:  # que el efecto acabe igual: si no, taparía la ventana
                    print(f"Al cambiar: {error!r}", flush=True)
                tk.Misc.lift(self.lienzo)
            self.foto.paste(Image.new("RGB", self.tamano, "#ffffff"))
        else:
            self.foto.paste(self._roto().resize(self.tamano, Image.NEAREST))
        self.ventana.after(self.PAUSA, self._paso, n + 1)

    def _roto(self):
        """Un glitch ligero: unas pocas franjas algo movidas y los colores un poco corridos."""
        azar = self.azar
        imagen = self.pequena
        ancho, alto = imagen.size
        rota = imagen.copy()
        for _ in range(azar.randrange(3, 7)):
            y, grueso = azar.randrange(alto), azar.randrange(2, max(3, alto // 25))
            franja = imagen.crop((0, y, ancho, min(alto, y + grueso)))
            rota.paste(ImageChops.offset(franja, round(azar.uniform(-0.03, 0.03) * ancho), 0), (0, y))
        corrido = max(1, round(ancho * 0.004))
        rojo, verde, azul = rota.split()
        return Image.merge("RGB", (ImageChops.offset(rojo, corrido, 0), verde,
                                   ImageChops.offset(azul, -corrido, 0)))
