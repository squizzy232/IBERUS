"""Lo que las herramientas están haciendo por detrás: una búsqueda, sacar mutuals, una descarga...

Todas siguen trabajando aunque no se vean. Lo cuentan por su canal (ver _lanzar, en suite.py):
- {"tarea": "la que sea", "parte": 0.4}: por dónde va, de 0 a 1 (None: no se sabe).
- {"tarea": "la que sea", "fin": true, "hecho": "Búsqueda terminada"}: ya está. Sin "hecho", se
  ha parado a mano y no hay nada que decir.

En su botón de la columna sale una rayita que se va llenando. Si al acabar no se está viendo,
queda un punto en el botón hasta que se abre, y sale un aviso abajo que lleva a ella.
"""
import tkinter as tk

from estilo import FUENTE, SUPERFICIE, TEXTO

NEON = "#ff5fd2"
ALTO = 2             # de la rayita
TROZO = 0.3          # lo que ocupa cuando no se sabe por dónde va: va y viene
PAUSA = 40           # milisegundos entre un paso y otro
DURA_AVISO = 7000


class Tareas:
    def __init__(self, suite, boton, se_ve, abrir):
        """boton(carpeta): el suyo de la columna (o None); se_ve(carpeta): si se está viendo;
        abrir(carpeta): enseñarla."""
        self.suite, self.boton, self.se_ve, self.abrir = suite, boton, se_ve, abrir
        self.partes = {}     # (carpeta, tarea) -> por dónde va
        self.rayas, self.puntos = {}, {}   # carpeta -> lo que tiene puesto en su botón
        self.aviso = self.reloj = None
        self.paso = 0

    def contar(self, carpeta, mensaje):
        """Lo que dice una herramienta (ver arriba)."""
        clave = carpeta, str(mensaje["tarea"])
        if not mensaje.get("fin"):
            self.partes[clave] = mensaje.get("parte")
        else:
            self.partes.pop(clave, None)
            if mensaje.get("hecho"):
                self.hecho(carpeta, mensaje["hecho"])
        self._pintar(carpeta)

    def hecho(self, carpeta, texto):
        if self.se_ve(carpeta):
            return
        boton = self.boton(carpeta)
        if boton is not None and carpeta not in self.puntos:
            self.puntos[carpeta] = tk.Frame(boton, bg=NEON, width=6, height=6, cursor="hand2")
        self._pintar(carpeta)
        self._quitar_aviso()
        self.aviso = tk.Label(self.suite, text=texto, bg=SUPERFICIE, fg=TEXTO, font=(FUENTE, 10), padx=16,
                              pady=9, cursor="hand2", highlightthickness=1, highlightbackground=NEON, highlightcolor=NEON)
        self.aviso.carpeta = carpeta
        self.aviso.bind("<ButtonRelease-1>", lambda _e: (self._quitar_aviso(), self.abrir(carpeta)))
        self.aviso.place(relx=0.5, rely=1, y=-22, anchor="s")
        self.aviso.lift()
        self.aviso.after(DURA_AVISO, self._quitar_aviso, self.aviso)

    def vistas(self):
        """Ha cambiado lo que se ve: fuera los puntos de lo que ya se está viendo."""
        for carpeta in [c for c in self.puntos if self.se_ve(c)]:
            self.puntos.pop(carpeta).destroy()
        if self.aviso is not None and self.se_ve(self.aviso.carpeta):
            self._quitar_aviso()

    def olvidar(self, carpeta):
        """Se ha cerrado: lo que estuviera haciendo ya no sigue."""
        for clave in [c for c in self.partes if c[0] == carpeta]:
            del self.partes[clave]
        self._pintar(carpeta)

    def repintar(self):
        """La columna ha aparecido o se ha escondido."""
        for carpeta in {c for c, _t in self.partes} | set(self.rayas) | set(self.puntos):
            self._pintar(carpeta)

    # ---------- En su botón ----------
    def _pintar(self, carpeta):
        boton = self.boton(carpeta)
        if boton is None:
            return
        a_la_vista = boton.visto == 1  # si no, la columna está apareciendo o escondida
        punto = self.puntos.get(carpeta)
        if punto is not None:
            if a_la_vista:
                punto.place(relx=1, rely=0.5, x=-12, anchor="center")
            else:
                punto.place_forget()
        partes = [p for (c, _t), p in self.partes.items() if c == carpeta]
        raya = self.rayas.get(carpeta)
        if not partes:
            if raya is not None:
                self.rayas.pop(carpeta).destroy()
            return
        if raya is None:
            raya = self.rayas[carpeta] = tk.Frame(boton, bg=NEON, height=ALTO)
        if not a_la_vista:
            raya.place_forget()
        elif None in partes:
            vuelta = self.paso % 100 / 50
            sitio = (vuelta if vuelta <= 1 else 2 - vuelta) * (1 - TROZO)
            raya.place(relx=sitio, rely=1, anchor="sw", relwidth=TROZO, height=ALTO)
            if self.reloj is None:
                self.reloj = self.suite.after(PAUSA, self._mover)
        else:  # varias a la vez: la media
            raya.place(relx=0, rely=1, anchor="sw", relwidth=max(0.02, sum(partes) / len(partes)), height=ALTO)

    def _mover(self):
        self.reloj = None
        self.paso += 1
        for carpeta in {c for (c, _t), p in self.partes.items() if p is None}:
            self._pintar(carpeta)

    def _quitar_aviso(self, cual=None):
        if self.aviso is not None and cual in (None, self.aviso):
            self.aviso.destroy()
            self.aviso = None
