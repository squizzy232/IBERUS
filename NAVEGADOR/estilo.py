"""Colores, fuentes y piezas de interfaz que usan las demás ventanas.

Misma estética que MUTUALS: fondo casi negro con toques de morado neón.
"""
import ctypes
import os
import time
import tkinter as tk
from pathlib import Path

# ---------- Paleta ----------
FONDO = "#0c0a14"        # fondo de la ventana y del tablón
SUPERFICIE = "#15111f"   # paneles, tarjetas
COLUMNA = "#100d19"      # columna izquierda de una herramienta: algo más oscura que el menú de la suite
SUPERFICIE2 = "#1d1729"  # campos, botones normales
BORDE = "#2d2440"
PUNTOS = "#2a2140"       # puntitos de la cuadrícula del tablón
TEXTO = "#f1edff"
GRIS = "#8f87a8"
ACENTO = "#8b3dff"       # botones principales, selección
ACENTO_HOVER = "#a160ff"
FUENTE = "Noto Sans"

# Colores para dibujar, conexiones y notas. El primero es el de por defecto:
# rojo, como el hilo de los tablones de detective.
COLORES = ["#ff4d6d", "#ffd166", "#06d6a0", "#4cc9f0", "#c084fc", "#f1edff"]
TEXTO_NOTA = "#1a1426"   # texto oscuro sobre las notas de colores


def _cargar_fuente(archivo, familia):
    """Deja usar una fuente de la carpeta de la suite sin instalarla en el sistema (solo
    para este programa; antes de crear la ventana). Si no se puede, la de siempre."""
    try:
        fontconfig = ctypes.CDLL("libfontconfig.so.1")
        if fontconfig.FcConfigAppFontAddFile(None, os.fsencode(archivo)):
            return familia
    except (OSError, AttributeError):
        pass
    return FUENTE


# La letra de los títulos (Tomorrow SemiBold: en Tk hay que pedirla en "bold")
FUENTE_TITULO = _cargar_fuente(Path(__file__).resolve().parent.parent / "SUITE" / "fuentes"
                               / "Tomorrow-SemiBold.ttf", "Tomorrow")


PASOS_FUNDIDO = 8  # de 15 ms cada uno


def mezclar(a, b, cuanto):
    """El color entre a y b ("#rrggbb"): cuanto 0 es a y 1 es b."""
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - cuanto) + int(b[i:i + 2], 16) * cuanto):02x}"
                         for i in (1, 3, 5))


class Boton(tk.Label):
    """Botón plano con efecto al pasar el ratón.

    activo=True lo pinta en morado (para marcar la herramienta elegida).
    """
    MORADO, MORADO_ENCIMA = ACENTO, ACENTO_HOVER  # marcado, y con el ratón encima

    def __init__(self, padre, texto, comando, principal=False, **kw):
        self.principal = principal
        self.marcado = False
        self.habilitado = True
        self._fundido = None  # el cambio de color que está en marcha
        super().__init__(padre, text=texto, fg=TEXTO, cursor="hand2",
                         font=(FUENTE, 10, "bold" if principal else "normal"),
                         padx=kw.pop("padx", 14), pady=kw.pop("pady", 7), **kw)
        self.comando = comando
        self._pintar()
        self.bind("<Enter>", lambda _e: self._pintar(encima=True, suave=True))
        self.bind("<Leave>", lambda _e: self._pintar(suave=True))
        self.bind("<Button-1>", lambda _e: self.habilitado and self.comando())

    def _pintar(self, encima=False, suave=False):
        if self.principal or self.marcado:
            color = self.MORADO_ENCIMA if encima and self.habilitado else self.MORADO
        else:
            color = BORDE if encima and self.habilitado else SUPERFICIE2
        if suave:
            self._fundir(color)
        else:
            self._parar_fundido()
            super().configure(bg=color)
        super().configure(fg=TEXTO if self.habilitado else GRIS,
                          cursor="hand2" if self.habilitado else "arrow")

    def _fundir(self, color, paso=1):
        """Cambia el fondo poco a poco (unos 120 ms) hasta color."""
        self._parar_fundido()
        if paso == 1:
            self._desde = str(tk.Label.cget(self, "bg"))
            if self._desde == color:
                return
        tk.Label.configure(self, bg=mezclar(self._desde, color, paso / PASOS_FUNDIDO))
        if paso < PASOS_FUNDIDO:
            self._fundido = self.after(15, self._fundir, color, paso + 1)

    def _parar_fundido(self):
        if self._fundido is not None:
            self.after_cancel(self._fundido)
            self._fundido = None

    def destroy(self):
        self._parar_fundido()
        super().destroy()

    def marcar(self, marcado):
        """Lo deja pintado en morado (herramienta elegida) o normal."""
        self.marcado = marcado
        self._pintar()

    def habilitar(self, habilitado):
        self.habilitado = habilitado
        self._pintar()


class PantallaCarga(tk.Frame):
    """La pantalla de carga de la suite, para llenar el hueco de una web mientras llega:
    negra, con la bola morada girando y CARGANDO debajo. Deja de girar a los SEGUNDOS."""
    LADO = 180       # de cada fotograma de SUITE/carga.png, que los tiene en fila
    PAUSA = 33       # milisegundos entre uno y otro
    SEGUNDOS = 30    # para entonces ya la tapa la web: que no gaste por detrás

    def __init__(self, padre):
        super().__init__(padre, bg="#000000")
        self.bola = tk.Label(self, bg="#000000", bd=0)
        self.bola.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(self, text="CARGANDO", bg="#000000", fg=GRIS,
                 font=(FUENTE_TITULO, 10, "bold")).place(relx=0.5, rely=0.5, y=self.LADO // 2 + 24,
                                                         anchor="center")
        self.fotos, self.inicio = [], time.monotonic()
        try:
            hoja = tk.PhotoImage(master=self, file=str(
                Path(__file__).resolve().parent.parent / "SUITE" / "carga.png"))
        except tk.TclError:
            return  # sin la imagen, solo el texto
        for x in range(0, hoja.width(), self.LADO):
            foto = tk.PhotoImage(master=self, width=self.LADO, height=self.LADO)
            self.tk.call(foto, "copy", hoja, "-from", x, 0, x + self.LADO, self.LADO)
            self.fotos.append(foto)
        self._girar()

    def _girar(self):
        if not self.winfo_exists():
            return
        ahora = time.monotonic()
        self.bola.configure(image=self.fotos[int(ahora * 1000 / self.PAUSA) % len(self.fotos)])
        if ahora - self.inicio < self.SEGUNDOS:
            self.after(self.PAUSA, self._girar)


def _en_pantalla(widget):
    """Dónde está widget en la pantalla. Se le pregunta a X: metida en la suite, Tk no se
    entera de que la ventana de fuera se ha movido."""
    try:
        x11 = ctypes.CDLL("libX11.so.6")
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XDefaultRootWindow.argtypes, x11.XDefaultRootWindow.restype = [ctypes.c_void_p], ctypes.c_ulong
        x11.XTranslateCoordinates.argtypes = ([ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong]
                                              + [ctypes.c_int] * 2 + [ctypes.c_void_p] * 3)
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
        pantalla = x11.XOpenDisplay(None)
        if pantalla:
            x, y, hija = ctypes.c_int(), ctypes.c_int(), ctypes.c_ulong()
            bien = x11.XTranslateCoordinates(pantalla, widget.winfo_id(), x11.XDefaultRootWindow(pantalla),
                                             0, 0, ctypes.byref(x), ctypes.byref(y), ctypes.byref(hija))
            x11.XCloseDisplay(pantalla)
            if bien:
                return x.value, y.value
    except (OSError, AttributeError):
        pass
    return widget.winfo_rootx(), widget.winfo_rooty()


class Telon:
    """Funde a negro lo que hay en widget, hace el cambio sin que se vea y vuelve desde negro,
    como el de la suite (ver Telon en SUITE/suite.py): una ventana negra aparte, justo encima,
    que el escritorio hace transparente."""
    IDA, VUELTA, BOLA = 0.14, 0.22, 0.1  # segundos: irse a negro, volver, y volver a la carga
    activo = True  # False: los cambios, de golpe (para las pruebas)

    def __init__(self, widget):
        self.widget = widget
        self.negro = 0.0
        self.cambios = []      # lo que hay que hacer cuando esté todo negro
        self.pendiente = None
        self.carga = None      # la pantalla de carga, mientras se desvanece con el telón
        self.ventana = tk.Toplevel(widget, bg="#000000", use="")
        self.ventana.withdraw()
        self.ventana.overrideredirect(True)

    def fundir(self, cambio, cargando=lambda: False):
        """cargando(): si lo que queda a la vista es una PantallaCarga, que ya es negra."""
        if not self.activo or not self.widget.winfo_viewable():
            cambio()
            return
        self.cambios.append(cambio)
        if len(self.cambios) > 1:
            return  # ya se está yendo a negro: se hará todo a la vez
        self._mostrar(self.negro)

        def cambiar():
            cambios, self.cambios = self.cambios, []
            for cambio in cambios:
                cambio()
            self.widget.update_idletasks()
            self._animar(0.0, self.BOLA if cargando() else self.VUELTA, self._quitar)
        self._animar(1.0, self.IDA, cambiar)

    def destapar(self, cambio):
        """De la pantalla de carga a lo que había detrás, sin volver a oscurecer: se desvanece
        ella. cambio() pone a la vista lo de detrás, ya tapado."""
        if not self.activo or not self.widget.winfo_viewable() or self.cambios:
            cambio()
            return
        self._parar()
        self._quitar_carga()
        self.carga = PantallaCarga(self.ventana)
        self.carga.place(x=0, y=0, relwidth=1, relheight=1)
        self._mostrar(1.0)

        def seguir():
            cambio()
            self.pendiente = self.widget.after(60, lambda: self._animar(0.0, self.VUELTA, self._quitar))
        self.pendiente = self.widget.after(50, seguir)  # con el telón ya en pantalla

    def _mostrar(self, negro):
        x, y = _en_pantalla(self.widget)
        self.ventana.geometry(f"{self.widget.winfo_width()}x{self.widget.winfo_height()}+{x}+{y}")
        self._poner(negro)
        self.ventana.deiconify()
        self.ventana.lift()

    def _poner(self, negro):
        self.negro = negro
        self.ventana.attributes("-alpha", negro)

    def _animar(self, hasta, dura, al_acabar):
        self._parar()
        desde, llevo, antes = self.negro, 0.0, time.monotonic()

        def paso():
            nonlocal llevo, antes
            self.pendiente = None
            ahora = time.monotonic()
            llevo, antes = llevo + min(ahora - antes, 0.02), ahora  # si se retrasa, no salta
            parte = min(1, llevo / dura)
            self._poner(hasta + (desde - hasta) * (1 - parte) ** 3)
            if parte < 1:
                self.pendiente = self.widget.after(12, paso)
            else:
                al_acabar()
        paso()

    def _parar(self):
        if self.pendiente is not None:
            self.widget.after_cancel(self.pendiente)
            self.pendiente = None

    def _quitar(self):
        self.ventana.withdraw()
        self._quitar_carga()

    def _quitar_carga(self):
        if self.carga is not None:
            self.carga.destroy()
            self.carga = None


def campo(padre, variable, **kw):
    """Campo de texto oscuro con borde que se ilumina al escribir."""
    return tk.Entry(padre, textvariable=variable, bg=SUPERFICIE2, fg=TEXTO,
                    insertbackground=TEXTO, relief="flat", font=(FUENTE, 10),
                    highlightthickness=1, highlightbackground=BORDE,
                    highlightcolor=ACENTO, **kw)


def menu(padre):
    """Menú del clic derecho, con los colores del programa."""
    return tk.Menu(padre, tearoff=False, bg=SUPERFICIE, fg=TEXTO, bd=0,
                   activebackground=ACENTO, activeforeground=TEXTO,
                   font=(FUENTE, 10), relief="flat")


_menu_abierto = None  # el último menú abierto (solo puede haber uno)


def mostrar_menu(m, x, y):
    """Abre el menú m en (x, y) de la pantalla, cerrando antes el que hubiera."""
    global _menu_abierto
    if _menu_abierto is not None:
        try:
            _menu_abierto.unpost()
            _menu_abierto.destroy()
        except tk.TclError:
            pass  # ya estaba cerrado y borrado
    _menu_abierto = m
    m.tk_popup(x, y)


def pedir_texto(padre, titulo, inicial=""):
    """Ventanita para escribir un texto. Devuelve el texto o None si se cancela."""
    ventana = tk.Toplevel(padre)
    ventana.withdraw()  # escondida hasta saber dónde va: si no, el escritorio la pone a su aire
    ventana.title(titulo)
    ventana.configure(bg=FONDO)
    ventana.resizable(False, False)
    ventana.transient(padre)

    caja = tk.Frame(ventana, bg=FONDO, padx=20, pady=16)
    caja.pack()
    tk.Label(caja, text=titulo, bg=FONDO, fg=TEXTO,
             font=(FUENTE, 12, "bold")).pack(anchor="w", pady=(0, 8))
    valor = tk.StringVar(value=inicial)
    entrada = campo(caja, valor, width=36)
    entrada.pack(fill="x", ipady=6)
    entrada.select_range(0, "end")
    entrada.focus_set()

    resultado = []  # lista para poder cambiarla desde las funciones de dentro

    def aceptar(_e=None):
        resultado.append(valor.get().strip())
        ventana.destroy()

    botones = tk.Frame(caja, bg=FONDO)
    botones.pack(fill="x", pady=(14, 0))
    Boton(botones, "Aceptar", aceptar, principal=True).pack(side="right")
    Boton(botones, "Cancelar", ventana.destroy).pack(side="right", padx=6)
    entrada.bind("<Return>", aceptar)
    ventana.bind("<Escape>", lambda _e: ventana.destroy())

    # Centrada sobre la ventana principal (metida en la suite, se le pregunta a X dónde está)
    ventana.update_idletasks()
    px, py = _en_pantalla(padre)
    x = px + (padre.winfo_width() - ventana.winfo_reqwidth()) // 2
    y = py + (padre.winfo_height() - ventana.winfo_reqheight()) // 3
    ventana.geometry(f"+{max(x, 0)}+{max(y, 0)}")
    ventana.deiconify()
    entrada.focus_set()
    try:
        ventana.grab_set()  # no deja tocar la ventana de atrás mientras está abierta
    except tk.TclError:
        pass
    ventana.wait_window()  # espera a que se cierre
    return resultado[0] if resultado else None


def repintar_textos(widget):
    """Fuerza que todos los textos (Label) de dentro de widget se repinten.

    En Wayland, al maximizar, tkinter mueve los textos pero no los vuelve a
    pintar y quedan bloques negros. Volver a poner su texto los repinta.
    """
    for hijo in widget.winfo_children():
        if isinstance(hijo, tk.Label):
            hijo.configure(text=hijo.cget("text"))
        repintar_textos(hijo)
