"""KERMINAL dentro de la suite: arranca kerminal.py (el de su proyecto, con su propio
arreglo para pegar textos largos sin congelarse) con cuatro cosas distintas, porque va metido en el panel lateral:
- Su título dice KERMINAL (el suyo dice TERMINAL).
- No pregunta si añadirlo al menú de aplicaciones (eso es para cuando va suelto).
- Si la suite lo cierra (le manda SIGTERM), cierra antes su terminal, como al cerrar su
  ventana, para no dejar nada en marcha por detrás.
- Lo que se suelta encima (desde el Baúl, por ejemplo) deja escrita su ruta, sin pulsar Intro.

Uso: python interfaz.py (lo arranca la suite; suelto, mejor python kerminal.py)
"""
import os
import shlex
import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kerminal  # noqa: E402

_abierta = []  # la ventana de KERMINAL, cuando ya está
_iniciar = kerminal.App.__init__


def _iniciar_en_la_suite(self, raiz):
    _abierta.append(self)
    _iniciar(self, raiz)
    self.titulo.configure(text="KERMINAL")  # con K, en todos los idiomas
    # SUITE/incrustar.py llama a esta orden con los datos de tkinterdnd2: las rutas, las octavas
    raiz.tk.call("bind", raiz._w, "<<Drop>>",
                 raiz.register(lambda *datos: _soltar(self.terminal, raiz.tk.splitlist(datos[7]))))


def _soltar(terminal, rutas):
    """Escribe las rutas donde está el cursor, entre comillas si hacen falta. Una con caracteres
    de control en el nombre, no: podría ejecutar algo."""
    texto = " ".join(shlex.quote(ruta) for ruta in rutas if ruta.isprintable())
    if not terminal.sesion or not texto:
        return
    texto += " "
    if (2004 << 5) in terminal.sesion.pantalla.mode:  # como al pegar (ver Terminal._pegar)
        texto = f"\x1b[200~{texto}\x1b[201~"
    terminal.sesion.escribir(texto)
    terminal.texto.focus_set()
    terminal.texto.yview_moveto(1.0)


kerminal.App.__init__ = _iniciar_en_la_suite
# Sus ajustes, siempre sin la pregunta del menú de aplicaciones
kerminal.cargar_ajustes = (lambda cargar: lambda: {**cargar(), "ofrecer_acceso": False})(
    kerminal.cargar_ajustes)


def _cerrar(_senal, _marco):
    """La suite se cierra: la terminal también (y lo que tenga en marcha)."""
    for app in _abierta:
        try:
            app.terminal.cerrar()
        except Exception:
            pass
    os._exit(0)


signal.signal(signal.SIGTERM, _cerrar)

if __name__ == "__main__":
    kerminal.main()
