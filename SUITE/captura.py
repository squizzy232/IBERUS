"""Sacar una captura de la suite: de todo lo que se ve en su ventana, también de lo que hay
dentro de las herramientas (que son otros programas) y de las webs.

La ventana se queda congelada y se elige el recuadro con el ratón (ver recorte.py). Luego
se guarda en el ordenador o se manda al Tablón (ver al_tablon.py).
"""
import ctypes as C
import tempfile
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

from PIL import Image, ImageTk

import al_tablon
import portapapeles
from estilo import FUENTE, SUPERFICIE, TEXTO, menu, mostrar_menu, pedir_texto
from recorte import Recorte

OSCURO = 0.41        # lo que queda de brillo fuera del recuadro
DURA_AVISO = 4000    # milisegundos


class _XImage(C.Structure):  # el principio: lo demás no hace falta
    _fields_ = [("width", C.c_int), ("height", C.c_int), ("xoffset", C.c_int), ("format", C.c_int),
                ("data", C.c_void_p), ("byte_order", C.c_int), ("bitmap_unit", C.c_int),
                ("bitmap_bit_order", C.c_int), ("bitmap_pad", C.c_int), ("depth", C.c_int),
                ("bytes_per_line", C.c_int), ("bits_per_pixel", C.c_int)]


_Fallo = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p)


def foto(ventana):
    """Lo que se ve ahora en esa ventana de Tk, con todo lo que tiene dentro (OSError si no se
    puede). Se le pide a X: cada herramienta se dibuja en su propio programa."""
    x11 = C.CDLL("libX11.so.6")
    x11.XOpenDisplay.restype = C.c_void_p
    x11.XGetImage.restype = C.POINTER(_XImage)
    x11.XGetImage.argtypes = [C.c_void_p, C.c_ulong] + [C.c_int] * 2 + [C.c_uint] * 2 + [C.c_ulong, C.c_int]
    x11.XSetErrorHandler.restype = C.c_void_p
    x11.XSetErrorHandler.argtypes = [C.c_void_p]
    for nombre in ("XFree", "XCloseDisplay"):
        getattr(x11, nombre).argtypes = [C.c_void_p]
    x11.XDisplayWidth.argtypes = x11.XDisplayHeight.argtypes = [C.c_void_p, C.c_int]
    pantalla = x11.XOpenDisplay(None)
    if not pantalla:
        raise OSError("sin X11")
    ancho, alto = ventana.winfo_width(), ventana.winfo_height()
    x, y = ventana.winfo_rootx(), ventana.winfo_rooty()
    # X no da lo que se sale del escritorio: eso se queda en negro
    x1, y1 = max(0, -x), max(0, -y)
    x2 = min(ancho, x11.XDisplayWidth(pantalla, 0) - x)
    y2 = min(alto, x11.XDisplayHeight(pantalla, 0) - y)
    callado = _Fallo(lambda _d, _e: 0)  # si algo falla, que no cierre el programa
    antes = x11.XSetErrorHandler(callado)
    try:
        if x2 <= x1 or y2 <= y1:
            raise OSError("fuera de la pantalla")
        cogida = x11.XGetImage(pantalla, ventana.winfo_id(), x1, y1, x2 - x1, y2 - y1,
                               C.c_ulong(-1).value, 2)  # 2: ZPixmap
        if not cogida:
            raise OSError("X no ha dado la imagen")
        datos = cogida.contents
        try:
            if datos.bits_per_pixel != 32:
                raise OSError("formato desconocido")
            trozo = Image.frombytes("RGB", (datos.width, datos.height),
                                    C.string_at(datos.data, datos.bytes_per_line * datos.height),
                                    "raw", "BGRX", datos.bytes_per_line)
        finally:
            x11.XFree(datos.data)
            x11.XFree(cogida)
    finally:
        x11.XSetErrorHandler(antes)
        x11.XCloseDisplay(pantalla)
    entera = Image.new("RGB", (ancho, alto))
    entera.paste(trozo, (x1, y1))
    return entera


class Captura:
    def __init__(self, suite):
        self.suite = suite
        self.recorte = self.aviso = None  # la ventana congelada mientras se elige el recuadro
        suite.bind("<Configure>", self._otro_tamano, add="+")

    def empezar(self):
        """Congela la ventana y deja elegir el recuadro."""
        if self.recorte is not None:
            return
        self._quitar_aviso()
        self.suite.update_idletasks()
        try:
            self.imagen = foto(self.suite)
        except (OSError, AttributeError):
            self._decir("No se pudo sacar la captura")
            return
        clara = ImageTk.PhotoImage(self.imagen, master=self.suite)
        oscura = ImageTk.PhotoImage(self.imagen.point(lambda v: round(v * OSCURO)), master=self.suite)
        self.recorte = Recorte(self.suite, clara, oscura,
                               [("Copiar", self._copiar, True),
                                ("Guardar en el ordenador", self._guardar, True),
                                ("Mandar al Tablón", self._elegir_escritorio, True),
                                ("Mandar al Baúl", self._al_baul, True)],
                               al_cancelar=self.acabar)
        self.recorte.place(x=0, y=0, relwidth=1, relheight=1)
        tk.Misc.lift(self.recorte)  # por encima de todo, también de las herramientas
        self.recorte.focus_force()  # para que llegue el Esc

    def _otro_tamano(self, ev):
        if (self.recorte is not None and ev.widget is self.suite
                and (ev.width, ev.height) != self.imagen.size):
            self.acabar()  # la foto ya no encaja con la ventana

    def acabar(self):
        if self.recorte is not None:
            self.recorte.destroy()
            self.recorte = None

    @staticmethod
    def _nombre():
        return f"iberus_{datetime.now():%Y-%m-%d_%H-%M-%S}.png"

    def _copiar(self, caja, _boton):
        """Copia el recuadro, para pegarlo con Ctrl+V donde sea."""
        try:
            with tempfile.TemporaryDirectory() as carpeta:
                ruta = Path(carpeta) / self._nombre()
                self.imagen.crop(caja).save(ruta, "PNG")
                portapapeles.copiar_imagen(ruta)
        except OSError as error:
            messagebox.showerror("No se pudo copiar", str(error), parent=self.suite)
            return
        self.acabar()
        self._decir("Captura copiada")

    def _guardar(self, caja, _boton):
        destino = filedialog.asksaveasfilename(
            parent=self.suite, title="Guardar captura", defaultextension=".png",
            initialfile=self._nombre(), filetypes=[("Imagen PNG", "*.png")])
        if not destino:
            return  # sigue con el recuadro, por si quiere otra cosa
        try:
            self.imagen.crop(caja).save(destino, "PNG")
        except OSError as error:
            messagebox.showerror("No se pudo guardar", str(error), parent=self.suite)
            return
        self.acabar()
        self._decir(f"Captura guardada en {destino}")

    def _elegir_escritorio(self, caja, boton):
        """Menú con los escritorios del Tablón (y uno nuevo) para mandar el recuadro."""
        try:
            escritorios = al_tablon.escritorios()
        except Exception as error:  # no está, o no se puede abrir su base de datos
            messagebox.showerror("No se pudo abrir el tablón", str(error), parent=self.suite)
            return
        m = menu(self.suite)
        for tablon_id, nombre in escritorios:
            # Con espacios delante: el nombre es tuyo y no se debe traducir
            m.add_command(label=f"   {nombre}",
                          command=lambda i=tablon_id, n=nombre: self._al_tablon(caja, i, n))
        if escritorios:
            m.add_separator()
        m.add_command(label="＋ Nuevo escritorio", command=lambda: self._al_tablon_nuevo(caja))
        m.update_idletasks()
        mostrar_menu(m, boton.winfo_rootx(), boton.winfo_rooty() - m.winfo_reqheight())

    def _al_tablon_nuevo(self, caja):
        nombre = pedir_texto(self.suite, "Nombre del escritorio nuevo", "Capturas")
        if nombre:
            self._al_tablon(caja, None, nombre)

    def _al_tablon(self, caja, tablon_id, nombre):
        """Manda el recuadro al escritorio tablon_id (None: uno nuevo llamado nombre)."""
        try:
            with tempfile.TemporaryDirectory() as carpeta:  # el tablón se queda con su copia
                ruta = Path(carpeta) / self._nombre()
                self.imagen.crop(caja).save(ruta, "PNG")
                al_tablon.anadir_imagen(ruta, caja[2] - caja[0], caja[3] - caja[1],
                                        tablon_id, nombre_nuevo=nombre)
        except Exception as error:  # disco lleno, base de datos bloqueada...
            messagebox.showerror("No se pudo mandar al tablón", str(error), parent=self.suite)
            return
        self.acabar()
        self._decir(f"Captura mandada al tablón: {nombre}")

    def _al_baul(self, caja, _boton):
        """Guarda el recuadro en el Baúl (se queda con su propia copia)."""
        try:
            import importlib.util
            ruta_baul = Path(__file__).resolve().parent.parent / "BAUL" / "baul.py"
            spec = importlib.util.spec_from_file_location("baul_de_la_captura", ruta_baul)
            baul = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(baul)
            with tempfile.TemporaryDirectory() as carpeta:
                ruta = Path(carpeta) / self._nombre()
                self.imagen.crop(caja).save(ruta, "PNG")
                baul.meter([ruta])
        except Exception as error:  # no está el Baúl, disco lleno...
            messagebox.showerror("No se pudo mandar al Baúl", str(error), parent=self.suite)
            return
        self.acabar()
        self._decir("Captura guardada en el Baúl")

    # ---------- Un mensaje abajo, que se borra solo ----------
    def _decir(self, texto):
        self._quitar_aviso()
        self.aviso = tk.Label(self.suite, text=texto, bg=SUPERFICIE, fg=TEXTO, font=(FUENTE, 10),
                              padx=16, pady=9)
        self.aviso.place(relx=0.5, rely=1, y=-22, anchor="s")
        self.aviso.lift()
        self.aviso.after(DURA_AVISO, self._quitar_aviso, self.aviso)

    def _quitar_aviso(self, cual=None):
        if self.aviso is not None and cual in (None, self.aviso):
            self.aviso.destroy()
            self.aviso = None
