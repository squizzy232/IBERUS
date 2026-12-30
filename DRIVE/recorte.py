"""Elegir un recuadro de una captura del mapa dibujándolo con el ratón.

Se pone encima del mapa con la captura congelada y oscurecida; dentro del
recuadro se ve con su color. Al soltar salen los botones de lo que se puede
hacer con él. Arrastrar otra vez lo vuelve a dibujar; Esc o el clic derecho cancelan.
"""
import tkinter as tk

from estilo import ACENTO, ACENTO_HOVER, FONDO, FUENTE, SUPERFICIE, TEXTO, Boton

MINIMO = 8  # un recuadro más pequeño que esto (en píxeles) es un clic sin querer
# Cómo se ve el recuadro (en píxeles)
GROSOR = 3           # el borde morado
GROSOR_ESQUINA = 5   # las esquinas blancas
LARGO_ESQUINA = 22
RELLENO_MEDIDA = 6   # margen del texto dentro de la etiqueta de la medida


class Recorte(tk.Canvas):
    def __init__(self, padre, foto, oscura, acciones, al_cancelar):
        """foto: tk.PhotoImage con la captura; oscura: la misma, oscurecida (o None).
        acciones: [(texto, funcion, principal), ...]; funcion(caja, boton) recibe
                  el recuadro (x1, y1, x2, y2) en píxeles de la foto y el botón pulsado.
        """
        super().__init__(padre, bg=FONDO, highlightthickness=0, cursor="crosshair")
        self.foto, self.oscura = foto, oscura  # guardadas aquí: si no, Python las borra
        self.acciones, self.al_cancelar = acciones, al_cancelar
        self.inicio = self.caja = None
        self.create_image(0, 0, image=oscura or foto, anchor="nw")
        # El trozo de dentro del recuadro, con su color: se copia de foto al moverse
        self.claro = tk.PhotoImage(master=self)
        self.trozo = self.create_image(0, 0, image=self.claro, anchor="nw", state="hidden")
        # El recuadro: todo con la etiqueta "caja" para enseñarlo y esconderlo de una vez
        # Borde y esquinas con rectángulos rellenos: ocupan justo los píxeles que se les
        # dice (una línea gruesa de Tk se centra y redondea distinto en cada lado)
        self.bordes = [self.create_rectangle(0, 0, 0, 0, fill=ACENTO_HOVER, width=0, tags="caja")
                       for _ in range(4)]
        self.esquinas = [self.create_rectangle(0, 0, 0, 0, fill=TEXTO, width=0, tags="caja")
                         for _ in range(8)]
        self.fondo_medida = self.create_rectangle(0, 0, 0, 0, fill=ACENTO, width=0, tags="caja")
        self.medida = self.create_text(0, 0, anchor="nw", fill=TEXTO, font=(FUENTE, 9, "bold"),
                                       tags="caja")
        self.itemconfigure("caja", state="hidden")

        self.ayuda = tk.Label(self, text="Arrastra para elegir el recuadro  ·  Esc para cancelar",
                              bg=SUPERFICIE, fg=TEXTO, font=(FUENTE, 10), padx=14, pady=7)
        self.ayuda.place(relx=0.5, y=14, anchor="n")
        self.botones = tk.Frame(self, bg=SUPERFICIE, padx=8, pady=8)
        for texto, funcion, principal in acciones:
            boton = Boton(self.botones, texto, None, principal=principal)
            boton.comando = lambda f=funcion, b=boton: f(self.caja, b)
            boton.pack(side="left", padx=4)
        Boton(self.botones, "Cancelar", al_cancelar).pack(side="left", padx=4)

        self.bind("<ButtonPress-1>", self._empezar)
        self.bind("<B1-Motion>", self._mover)
        self.bind("<ButtonRelease-1>", self._soltar)
        self.bind("<Escape>", lambda _e: al_cancelar())
        for pieza in (self, self.botones, *self.botones.winfo_children()):
            pieza.bind("<Button-3>", lambda _e: al_cancelar())

    def _dentro(self, x, y):
        """El punto, sin salirse de la foto."""
        return (min(max(x, 0), self.foto.width()), min(max(y, 0), self.foto.height()))

    def _empezar(self, ev):
        self.inicio = self._dentro(ev.x, ev.y)
        self.caja = None
        self.botones.place_forget()
        self.ayuda.place_forget()

    def _mover(self, ev):
        if self.inicio is None:
            return
        (x1, y1), (x2, y2) = self.inicio, self._dentro(ev.x, ev.y)
        caja = (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
        self.caja = caja
        if caja[2] > caja[0] and caja[3] > caja[1]:
            self.claro.blank()
            # -shrink: claro queda justo del tamaño del recuadro
            self.tk.call(self.claro, "copy", self.foto, "-from", *caja, "-to", 0, 0, "-shrink")
            self.coords(self.trozo, caja[0], caja[1])
            self.itemconfigure(self.trozo, state="normal")
        self.itemconfigure("caja", state="normal")  # antes de pintarla: bbox no mide lo escondido
        self._pintar_caja(caja)

    def _pintar_caja(self, caja):
        """Borde, esquinas y medida alrededor del recuadro, todo por fuera: no tapan
        nada de lo que se va a recortar."""
        x1, y1, x2, y2 = caja
        g, c = GROSOR, GROSOR_ESQUINA
        for borde, trozo in zip(self.bordes, ((x1 - g, y1 - g, x2 + g, y1), (x1 - g, y2, x2 + g, y2 + g),
                                              (x1 - g, y1, x1, y2), (x2, y1, x2 + g, y2))):
            self.coords(borde, *trozo)
        # Cada esquina, una L de dos trozos que tapa el borde y sobresale un poco
        largo = min(LARGO_ESQUINA, (x2 - x1) // 2 + c, (y2 - y1) // 2 + c)
        trozos = []
        for x, y, dx, dy in ((x1 - c, y1 - c, 1, 1), (x2 + c, y1 - c, -1, 1),
                             (x1 - c, y2 + c, 1, -1), (x2 + c, y2 + c, -1, -1)):
            trozos += [(x, y, x + dx * largo, y + dy * c),   # la raya de lado
                       (x, y, x + dx * c, y + dy * largo)]   # la de arriba abajo
        for esquina, (ax, ay, bx, by) in zip(self.esquinas, trozos):
            self.coords(esquina, min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))
        # La medida, en una etiqueta encima del recuadro (o dentro, si no cabe arriba)
        self.itemconfigure(self.medida, text=f"{x2 - x1} × {y2 - y1}")
        izq, arr, der, abj = self.bbox(self.medida)
        ancho, alto = der - izq + 2 * RELLENO_MEDIDA, abj - arr + RELLENO_MEDIDA
        separacion = GROSOR_ESQUINA + 4
        if y1 - separacion - alto >= 0:
            x, y = max(x1 - GROSOR_ESQUINA, 0), y1 - separacion - alto
        else:  # pegado arriba: dentro, apartado de la esquina
            x, y = x1 + separacion, y1 + separacion
        self.coords(self.fondo_medida, x, y, x + ancho, y + alto)
        self.coords(self.medida, x + RELLENO_MEDIDA, y + RELLENO_MEDIDA / 2)

    def _soltar(self, ev):
        self._mover(ev)
        self.inicio = None
        x1, y1, x2, y2 = self.caja or (0, 0, 0, 0)
        if x2 - x1 < MINIMO or y2 - y1 < MINIMO:  # un clic: a empezar
            self.caja = None
            self.itemconfigure(self.trozo, state="hidden")
            self.itemconfigure("caja", state="hidden")
            self.ayuda.place(relx=0.5, y=14, anchor="n")
            return
        self.botones.place(relx=0.5, rely=1.0, y=-18, anchor="s")
