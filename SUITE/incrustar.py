"""Arranca una herramienta (DATOS, MUTUALS...) metida dentro de la ventana de la suite.

Tk deja que una ventana se dibuje dentro de otra con la opción use=<id>.
Aquí se le añade esa opción a tkinter.Tk antes de arrancar el programa,
así la herramienta funciona tal cual, sin cambiarle nada.

El teclado: un clic en una herramienta que no lo tiene lo pide a la fuerza (ver
_reclamar_teclado). Pedido con educación no siempre llega: si el teclado ha estado
fuera de la suite (en otra ventana del escritorio), las notas del Tablón se abrían
pero no se podía escribir en ellas. Y aun así, al volver a la suite, el escritorio se lo
da a la ventana de la suite, a veces después del clic: ver _vigilar_teclado.

La suite le manda avisos por la entrada estándar (una línea JSON cada uno):
- Archivos soltados encima: la suite los recibe y aquí se le dan al widget
  que hay debajo del ratón, como si se hubieran soltado en él.
- Órdenes: el nombre de una de las que tenga la herramienta en su diccionario ordenes
  (enseñar una red, sacar mutuals...), y si hace falta, sus datos (se le pasan).
- Cambio de idioma: se le pasa al idioma.py de la herramienta.

Uso (lo llama suite.py): python incrustar.py <id del hueco> <ruta a interfaz.py>
"""
import ctypes
import json
import os
import queue
import runpy
import sys
import threading
import tkinter
from pathlib import Path

import seleccion

hueco, programa = sys.argv[1], Path(sys.argv[2]).resolve()

_original = tkinter.Tk.__init__


soltadas = queue.Queue()


def _tk_incrustado(self, *args, **kw):
    kw.setdefault("use", hueco)
    _original(self, *args, **kw)
    seleccion.instalar(self)  # marcar texto arrastrando
    self.after(100, _repartir, self)
    self.after(100, _vigilar_teclado, self)
    self.after(60, _avisar_lista)  # cuando la ventana ya está hecha y pintada
    # "all": después de lo que haga la herramienta con el clic (como poner el foco)
    self.bind_all("<ButtonPress-1>", _reclamar_teclado, add="+")
    self.bind_all("<ButtonPress-3>", _reclamar_teclado, add="+")


def _avisar_lista():
    """Le dice a la suite que la herramienta ya se ve, para que quite la pantalla de carga."""
    try:
        os.write(int(os.environ["IBERUS_AVISOS"]), b'{"lista": true}\n')
    except (KeyError, ValueError, OSError):
        pass


def _reclamar_teclado(evento):
    """Un clic en esta herramienta y el teclado de verdad no está en ella: se lo lleva.

    Tk, metido dentro de la suite, pide el teclado con educación, y eso falla cuando el
    teclado ha estado fuera de la suite: la suite no hace caso de la petición, o la
    herramienta cree que ya lo tiene y ni lo pide. Por eso se mira dónde está de verdad
    (en X) y, si no está aquí, se coge a la fuerza (ver _coger_teclado). Se le da al que la herramienta quería
    (focus_lastfor: por ejemplo, la nota que se acaba de abrir para escribir) o, si no,
    a lo que se ha pulsado.
    """
    global _era_mio
    try:
        _era_mio = True
        raiz = evento.widget.winfo_toplevel()
        if _teclado_en(raiz):
            return  # ya lo tiene: pedirlo otra vez lo haría ir y volver
        quien = evento.widget.focus_lastfor() or evento.widget
        if isinstance(raiz, tkinter.Tk):
            quien.focus_set()
            _coger_teclado(raiz)
        else:  # una ventana suelta, que no está metida en la suite
            quien.focus_force()
    except (OSError, ValueError, tkinter.TclError, AttributeError, KeyError):
        pass  # un trozo de Tk que tkinter no conoce (el de un menú, por ejemplo)


_x11 = []  # [biblioteca, pantalla] de Xlib, la primera vez que hace falta
_sin_enterarse = 0  # cuántas veces seguidas Tk no sabía que tiene el teclado
_era_mio = False  # si esta herramienta es la última de la suite que ha tenido el teclado


def _xlib():
    """(biblioteca, pantalla) de Xlib; la pantalla es None si no hay X11."""
    if not _x11:
        x11 = ctypes.CDLL("libX11.so.6")
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XGetInputFocus.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong),
                                       ctypes.POINTER(ctypes.c_int)]
        _x11.extend([x11, x11.XOpenDisplay(None)])
    return _x11


def _donde_esta_el_teclado():
    """La ventana de X que lo tiene (su id), o None si no se puede saber."""
    x11, pantalla = _xlib()
    if not pantalla:
        return None
    ventana, _vuelta = ctypes.c_ulong(), ctypes.c_int()
    x11.XGetInputFocus(pantalla, ctypes.byref(ventana), ctypes.byref(_vuelta))
    return ventana.value


def _es_de(raiz, ventana):
    try:
        raiz.tk.call("winfo", "pathname", "-displayof", raiz, ventana)
        return True
    except tkinter.TclError:
        return False


def _teclado_en(raiz):
    """¿Tiene el teclado de verdad (en X) alguna ventana de esta herramienta?
    Si no se puede saber (sin X11), se dice que no: así se pide."""
    try:
        ventana = _donde_esta_el_teclado()
    except OSError:
        return False
    return ventana is not None and _es_de(raiz, ventana)


# Preguntar por una ventana que se acaba de cerrar es un error de X, y sin esto cierra el programa
_callado = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)(lambda _pantalla, _error: 0)


def _de_dentro_afuera(ventana):
    """Los ids de esa ventana y de todas en las que está metida, sin la del escritorio."""
    x11, pantalla = _xlib()
    x11.XSetErrorHandler.restype = ctypes.c_void_p
    x11.XSetErrorHandler.argtypes = [ctypes.c_void_p]
    todas = []
    antes = x11.XSetErrorHandler(ctypes.cast(_callado, ctypes.c_void_p))
    try:
        while ventana:
            raiz, padre, hijas, cuantas = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_void_p(), ctypes.c_uint()
            if not x11.XQueryTree(ctypes.c_void_p(pantalla), ctypes.c_ulong(ventana), ctypes.byref(raiz),
                                  ctypes.byref(padre), ctypes.byref(hijas), ctypes.byref(cuantas)):
                break
            if hijas:
                x11.XFree(hijas)
            if ventana == raiz.value:
                break
            todas.append(ventana)
            ventana = padre.value
    finally:
        x11.XSetErrorHandler(antes)
    return todas


def _coger_teclado(raiz):
    """Se lo da X directamente a la ventana de la herramienta, sin pasar por la suite: con
    focus_force es la suite quien lo da, y si cree que ya lo ha dado no hace nada."""
    fuera = _de_dentro_afuera(raiz.winfo_id())
    suya = fuera[fuera.index(int(hueco, 0)) - 1]  # la que está justo dentro del hueco
    x11, pantalla = _xlib()
    pantalla = ctypes.c_void_p(pantalla)
    antes = x11.XSetErrorHandler(ctypes.cast(_callado, ctypes.c_void_p))  # si ahora no se ve, es un error
    try:
        # Primero al hueco: si ya lo tenía ella, sin moverlo no se enteraría
        for ventana in (int(hueco, 0), suya):
            x11.XSetInputFocus(pantalla, ctypes.c_ulong(ventana), 2, ctypes.c_ulong(0))  # 2: RevertToParent, 0: ahora
        x11.XSync(pantalla, 0)
    finally:
        x11.XSetErrorHandler(antes)


def _vigilar_teclado(raiz):
    """Cada poco: si el teclado lo tenía esta herramienta y ahora está en la propia ventana de
    la suite, donde no sirve para nada, vuelve aquí. Pasa al volver de otro programa: el
    escritorio se lo da a la ventana de la suite, y esta no siempre lo pasa."""
    global _era_mio, _sin_enterarse
    try:
        ventana = _donde_esta_el_teclado()
        if ventana is None:
            return  # sin X11 no hay nada que vigilar
        if _es_de(raiz, ventana):
            _era_mio = True
            # O lo tiene, pero Tk cree que no (al cerrarse una pregunta, por ejemplo) y no escribe
            _sin_enterarse = _sin_enterarse + 1 if not raiz.tk.call("focus") else 0
            if _sin_enterarse == 2:  # una vez suelta puede ser que esté llegando
                _coger_teclado(raiz)
        elif _era_mio and ventana > 1:  # 0 y 1: no lo tiene nadie
            fuera = _de_dentro_afuera(int(hueco, 0))
            if ventana in fuera:
                _coger_teclado(raiz)
            elif fuera and fuera[-1] in _de_dentro_afuera(ventana):
                _era_mio = False  # se lo ha llevado otra cosa de la suite
    except (OSError, ValueError, tkinter.TclError, KeyError):
        pass
    raiz.after(100, _vigilar_teclado, raiz)


def _leer_entrada():
    for linea in sys.stdin:
        try:
            soltadas.put(json.loads(linea))
        except ValueError:
            pass


def _repartir(raiz):
    """Cada poco, entrega lo que haya llegado de la suite."""
    while not soltadas.empty():
        aviso = soltadas.get()
        if "idioma" in aviso:
            modulo = sys.modules.get("idioma")
            if modulo is not None:
                modulo.cambiar(aviso["idioma"], guardar_en_bd=False)  # la suite ya lo guardó
        elif "orden" in aviso:
            orden = getattr(raiz, "ordenes", {}).get(aviso["orden"])
            if orden is not None:
                orden(aviso["datos"]) if "datos" in aviso else orden()
        elif "rutas" in aviso:
            _soltar_en(raiz, aviso)
    raiz.after(100, _repartir, raiz)


def _soltar_en(raiz, m):
    """Busca el widget bajo el ratón que acepte archivos y llama a su <<Drop>>."""
    try:
        w = raiz.winfo_containing(m["x"], m["y"]) or raiz
    except (KeyError, tkinter.TclError):
        w = raiz
    # Lo que no cabe en lo que da tkinterdnd2 (el texto de una nota y sus adjuntos): la
    # herramienta lo encuentra aquí, en su ventana principal, al recibir el <<Drop>>
    raiz.soltado_extra = {k: m[k] for k in ("texto", "adjuntos") if k in m}
    while w is not None:
        guion = str(raiz.tk.call("bind", w._w, "<<Drop>>")).strip()
        if guion:
            for orden in guion.splitlines():
                funcion = orden.lstrip("+").split()[0]
                # Los mismos datos que daría tkinterdnd2 (%A %a %b ... %W %X %Y)
                raiz.tk.call(funcion, "copy", "copy", 1, "", "", "", "", tuple(m["rutas"]),
                             "<<Drop>>", "", "", "", "DND_Files", "", "", w._w,
                             m["x"], m["y"])
            return
        w = w.master


threading.Thread(target=_leer_entrada, daemon=True).start()


tkinter.Tk.__init__ = _tk_incrustado

# Que el programa crea que lo han arrancado normal, desde su carpeta
sys.argv = [str(programa)]
sys.path.insert(0, str(programa.parent))
runpy.run_path(str(programa), run_name="__main__")
