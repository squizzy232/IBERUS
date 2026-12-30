"""Idiomas: traduce todo lo que se ve y lo cambia al momento, sin reiniciar.

Cómo funciona:
- En el código los textos se siguen escribiendo en español, como siempre.
- traducciones.py (al lado de este archivo) tiene cada texto en inglés,
  francés y alemán. Un {} en un texto es un hueco (un nombre, una fecha...);
  {n} es un hueco que solo puede ser un número.
- Al importar este archivo se enganchan los widgets de tkinter: cualquier
  text=..., título de ventana, cabecera de tabla, opción de menú o mensaje
  (messagebox, filedialog) sale ya traducido. Además se apunta el texto en
  español para volver a traducirlo si cambias de idioma.
- Lo que no pasa por un widget (dibujos del lienzo, informes .txt) usa t().
- El árabe hay que dárselo a Tk ya unido y en orden (ver arabe.py): t() da el texto normal
  y pintar() el que se enseña. Los widgets, el lienzo, las tablas y los menús lo hacen solos.
  La interfaz no cambia de lado; solo los textos de varias líneas, que se pegan a la derecha.
- El idioma elegido se guarda en SUITE/ajustes.db: lo leen la suite y todas
  las herramientas al arrancar.

Este archivo es igual en todos los proyectos: si lo cambias, cópialo a los demás.
"""
import re
import runpy
import sqlite3
import tkinter as tk
from contextlib import closing
from pathlib import Path
from tkinter import commondialog, ttk
from tkinter import font as tkfont

import arabe

IDIOMAS = {"es": "Español", "en": "English", "fr": "Français", "de": "Deutsch", "ru": "Русский",
           "ar": "العربية"}
_COLUMNA = {"en": 0, "fr": 1, "de": 2, "ru": 3, "ar": 4}  # posición de cada idioma en traducciones.py
AJUSTES = Path(__file__).resolve().parent.parent / "SUITE" / "ajustes.db"


# ---------- Idioma guardado ----------
def leer_guardado():
    """Idioma guardado en ajustes.db (español si no hay nada)."""
    try:
        with closing(sqlite3.connect(AJUSTES.as_uri() + "?mode=ro", uri=True)) as bd:
            fila = bd.execute("SELECT valor FROM ajustes WHERE clave = 'idioma'").fetchone()
    except sqlite3.Error:
        return "es"  # aún no existe la base de datos
    return fila[0] if fila and fila[0] in IDIOMAS else "es"


def guardar(codigo):
    with closing(sqlite3.connect(AJUSTES)) as bd:
        bd.execute("CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL)")
        bd.execute("INSERT OR REPLACE INTO ajustes (clave, valor) VALUES ('idioma', ?)", (codigo,))
        bd.commit()


actual = leer_guardado()


# ---------- Traducir ----------
def _cargar_catalogo():
    ruta = Path(__file__).with_name("traducciones.py")
    datos = runpy.run_path(str(ruta)) if ruta.exists() else {}
    ruso = datos.get("TEXTOS_RU", {})  # aparte; lo que falte, en inglés
    arabes = datos.get("TEXTOS_AR", {})
    textos = {es: (*tr[:3], ruso.get(es, tr[0]), arabes.get(es, tr[0])) for es, tr in datos.get("TEXTOS", {}).items()}
    exactos, plantillas = {}, []
    for espanol, traducido in textos.items():
        if "{}" not in espanol and "{n}" not in espanol:
            exactos[espanol] = traducido
            continue
        patron = ""
        for trozo in re.split(r"(\{n?\})", espanol):
            if trozo == "{}":
                patron += "(.+?)"
            elif trozo == "{n}":
                patron += r"(\d[\d.,]*)"
            else:
                patron += re.escape(trozo)
        literal = len(re.sub(r"\{n?\}", "", espanol))
        plantillas.append((literal, re.compile(patron, re.DOTALL), traducido))
    plantillas.sort(key=lambda p: -p[0])  # primero las más concretas
    return exactos, [(p, tr) for _l, p, tr in plantillas]


_exactos, _plantillas = _cargar_catalogo()


def t(texto):
    """El texto en el idioma actual (si no está en traducciones.py, tal cual)."""
    if actual == "es" or not isinstance(texto, str) or not texto:
        return texto
    columna = _COLUMNA[actual]
    if texto in _exactos:
        return _exactos[texto][columna]
    for patron, traducido in _plantillas:
        m = patron.fullmatch(texto)
        if m:
            return traducido[columna].format(*(t(hueco) for hueco in m.groups()))
    return texto


def pintar(texto, ancho=0, medir=None):
    """Un texto ya traducido, como hay que dárselo a Tk (solo cambia en árabe)."""
    return arabe.pintar(texto, ancho, medir) if actual == "ar" else texto


_inversos = {}


def _a_espanol(valor, anterior=None):
    """Si un texto ya viene traducido (por ejemplo, leído con cget), su original."""
    if anterior is not None and valor == t(anterior):
        return anterior
    if actual == "es":
        return valor
    if actual not in _inversos:
        columna = _COLUMNA[actual]
        _inversos[actual] = {tr[columna]: es for es, tr in _exactos.items()}
    return _inversos[actual].get(valor, valor)


# ---------- Enganche con tkinter ----------
_textos = {}     # ruta del widget -> texto en español
_cabeceras = {}  # (ruta de la tabla, columna) -> texto en español
_titulos = {}    # ruta de la ventana -> título en español
_avisos = []     # funciones a llamar después de cambiar de idioma
_pintados = {}   # ruta del widget -> lo que se le ha dado a Tk, si no es el texto tal cual (árabe)
_de_lado = {}    # ruta del widget -> cómo estaba antes de pegarlo a la derecha (árabe)
_tk = None       # el intérprete de Tcl, para retraducir
_raiz = None     # la ventana principal (para los pasos del glitch de los textos)


def _apuntar(widget):
    global _tk, _raiz
    if _tk is None:
        _tk = widget.tk
        _idioma_de_tk()
    if _raiz is None:
        try:
            _raiz = widget._root()
        except AttributeError:
            pass


_DE_TK = {"&OK": "موافق", "&Cancel": "إلغاء", "&Yes": "نعم", "&No": "لا", "&Open": "فتح",
          "&Save": "حفظ", "&Retry": "إعادة المحاولة", "&Abort": "إيقاف", "&Ignore": "تجاهل",
          "File &name:": "اسم الملف:", "Files of &type:": "نوع الملفات:", "&Directory:": "المجلد:"}


def _idioma_de_tk():
    """Los botones de los diálogos propios de Tk (Aceptar, Abrir...)."""
    try:
        if actual == "ar":  # Tk no lo trae
            for ingles, arabe_ in _DE_TK.items():
                _tk.call("namespace", "eval", "::tk", ("::msgcat::mcset", "ar", ingles, pintar(arabe_)))
        _tk.eval(f"::msgcat::mclocale {actual}; ::msgcat::mcload [file join $::tk_library msgs]")
    except tk.TclError:
        pass


_crear = tk.BaseWidget.__init__


def _crear_traducido(self, master, widgetName, cnf={}, kw={}, extra=()):
    todo = dict(cnf or {})
    todo.update(kw or {})
    texto = todo.get("text")
    if isinstance(texto, str) and texto:
        todo["text"] = t(texto)
    _crear(self, master, widgetName, todo, {}, extra)
    if isinstance(texto, str) and texto:
        _textos[self._w] = texto
        _apuntar(self)
        if actual == "ar":
            _poner_arabe(self._w)


# ---------- Árabe: lo que se le da a Tk ----------
def _opcion(ruta, opcion):
    try:
        return str(_tk.call(ruta, "cget", "-" + opcion))
    except tk.TclError:
        return ""  # ese widget no la tiene


def _para_tk(ruta, texto):
    """El texto que hay que ponerle a ese widget: en árabe, partido ya a su ancho."""
    if actual != "ar" or not arabe.tiene(texto):
        return texto
    ancho = _opcion(ruta, "wraplength")
    ancho = round(float(ancho)) if re.fullmatch(r"[\d.]+", ancho) else 0
    letra = _opcion(ruta, "font") or "TkDefaultFont"
    return pintar(texto, ancho, lambda linea: int(_tk.call("font", "measure", letra, linea)))


def _poner_arabe(ruta):
    """Vuelve a poner el texto del widget, ya como toca en árabe."""
    texto = t(_textos[ruta])
    pintado = _para_tk(ruta, texto)
    if pintado != texto:
        _pintados[ruta] = pintado
        _tk.call(ruta, "configure", "-text", pintado)
    else:
        _pintados.pop(ruta, None)
    if ruta not in _de_lado and _raiz is not None and _opcion(ruta, "wraplength") not in ("", "0"):
        _raiz.after_idle(_poner_lado, ruta)  # aún no está colocado


def al_lado(widget):
    """Marca un texto de una línea para que, en árabe, también vaya pegado a la derecha."""
    _con_lado.add(widget._w)
    if actual == "ar" and _raiz is not None:
        _raiz.after_idle(_poner_lado, widget._w)


_con_lado = set()


def _poner_lado(ruta):
    """En árabe, los textos de varias líneas alineados a la izquierda pasan a la derecha de su
    sitio (y al dejar el árabe, vuelven)."""
    try:
        if actual != "ar":
            antes = _de_lado.pop(ruta, None)
            if antes is not None:
                _tk.call(ruta, "configure", *antes[0])
                if antes[1]:
                    _tk.call("pack", "configure", ruta, "-anchor", antes[1])
            return
        if ruta in _de_lado or not _tk.getboolean(_tk.call("winfo", "exists", ruta)):
            return
        if ruta not in _con_lado and (_opcion(ruta, "justify") != "left"
                                      or not arabe.tiene(t(_textos.get(ruta, "")))):
            return  # los centrados, centrados; y los nombres de archivo y demás, en su sitio
        opciones = [x for o in ("justify", "anchor") if _opcion(ruta, o)
                    for x in ("-" + o, _opcion(ruta, o))]
        ancla = ""
        if str(_tk.call("winfo", "manager", ruta)) == "pack":
            info = _tk.splitlist(_tk.call("pack", "info", ruta))
            info = dict(zip(map(str, info[::2]), map(str, info[1::2])))
            ancla = info["-anchor"] if info["-side"] in ("top", "bottom") and "w" in info["-anchor"] else ""
        _de_lado[ruta] = (opciones, ancla)
        for opcion in opciones[::2]:
            _tk.call(ruta, "configure", opcion, "right" if opcion == "-justify" else "e")
        if ancla:
            _tk.call("pack", "configure", ruta, "-anchor", ancla.replace("w", "e"))
    except tk.TclError:
        pass  # se ha cerrado mientras


_configurar = tk.Misc._configure


def _configurar_traducido(self, cmd, cnf, kw):
    if actual == "ar" and isinstance(cmd, tuple) and cmd[0] == "itemconfigure" and kw and (
            isinstance(kw.get("text"), str)):  # un texto de un lienzo
        kw = {**kw, "text": pintar(kw["text"])}
    if cmd != "configure" or not (cnf is None or isinstance(cnf, dict)):
        return _configurar(self, cmd, cnf, kw)
    todo = dict(cnf or {})
    todo.update(kw or {})
    if "text" not in todo:
        salida = _configurar(self, cmd, cnf, kw)
        if actual == "ar" and self._w in _textos and ("wraplength" in todo or "font" in todo):
            _poner_arabe(self._w)  # cambia por dónde se parten las líneas
        return salida
    if isinstance(todo["text"], str) and todo["text"]:
        if todo["text"] != _pintados.get(self._w):  # (si lo es, es el mismo de antes)
            _textos[self._w] = _a_espanol(todo["text"], _textos.get(self._w))
        todo["text"] = t(_textos[self._w])
        _apuntar(self)
        salida = _configurar(self, cmd, todo, None)
        if actual == "ar":
            _poner_arabe(self._w)
        return salida
    _textos.pop(self._w, None)  # un número o nada: no hay que traducirlo
    _pintados.pop(self._w, None)
    return _configurar(self, cmd, todo, None)


_cget = tk.Misc.cget


def _cget_normal(self, key):
    """El texto traducido, no el que se le ha dado a Tk en árabe."""
    valor = _cget(self, key)
    if key == "text" and valor and valor == _pintados.get(self._w):
        return t(_textos[self._w])
    return valor


_crear_pieza = tk.Canvas._create


def _crear_pieza_pintada(self, itemType, args, kw):
    if actual == "ar" and isinstance(kw.get("text"), str):
        kw = {**kw, "text": pintar(kw["text"])}
    return _crear_pieza(self, itemType, args, kw)


_meter_fila = ttk.Treeview.insert


def _meter_fila_pintada(self, parent, index, iid=None, **kw):
    if actual == "ar" and isinstance(kw.get("values"), (tuple, list)):
        kw["values"] = tuple(pintar(v) for v in kw["values"])
    return _meter_fila(self, parent, index, iid, **kw)


_medir = tkfont.Font.measure


def _medir_pintado(self, text, displayof=None):
    return _medir(self, pintar(text), displayof)


_titulo = tk.Wm.wm_title


def _titulo_traducido(self, string=None):
    if string is None:
        return _titulo(self)
    _titulos[self._w] = _a_espanol(string, _titulos.get(self._w))
    _apuntar(self)
    return _titulo(self, t(_titulos[self._w]))


_cabecera = ttk.Treeview.heading


def _cabecera_traducida(self, column, option=None, **kw):
    if isinstance(kw.get("text"), str):
        _cabeceras[(self._w, column)] = kw["text"]
        kw["text"] = pintar(t(kw["text"]))
        _apuntar(self)
    return _cabecera(self, column, option, **kw)


_anadir_menu = tk.Menu.add


def _anadir_menu_traducido(self, itemType, cnf={}, **kw):
    todo = dict(cnf or {})
    todo.update(kw)
    for clave in ("label", "accelerator"):
        if isinstance(todo.get(clave), str):
            todo[clave] = pintar(t(todo[clave]))
    return _anadir_menu(self, itemType, todo)


def _de_dialogo(clave, texto):
    if clave == "title" or actual != "ar" or _tk is None:  # el título lo pinta el escritorio
        return texto
    letra = "TkCaptionFont" if clave == "message" else "TkDefaultFont"
    ancho = int(_tk.call("winfo", "pixels", ".", "3i"))  # lo que mide el texto en los de Tk
    return pintar(texto, ancho, lambda linea: int(_tk.call("font", "measure", letra, linea)))


_dialogo = commondialog.Dialog.show


def _dialogo_traducido(self, **options):
    for opciones in (self.options, options):
        for clave in ("title", "message", "detail"):
            if isinstance(opciones.get(clave), str):
                opciones[clave] = _de_dialogo(clave, t(opciones[clave]))
        if opciones.get("filetypes"):
            opciones["filetypes"] = [(pintar(t(nombre)), *resto) for nombre, *resto in opciones["filetypes"]]
    return _dialogo(self, **options)


tk.BaseWidget.__init__ = _crear_traducido
tk.Misc._configure = _configurar_traducido
tk.Misc.cget = _cget_normal
tk.Canvas._create = _crear_pieza_pintada
tkfont.Font.measure = _medir_pintado
ttk.Treeview.insert = _meter_fila_pintada
tk.Wm.wm_title = tk.Wm.title = _titulo_traducido
ttk.Treeview.heading = _cabecera_traducida
tk.Menu.add = _anadir_menu_traducido
commondialog.Dialog.show = _dialogo_traducido


# ---------- Cambiar de idioma ----------
def al_cambiar(funcion):
    """Apunta una función para llamarla cada vez que cambie el idioma."""
    _avisos.append(funcion)
    return funcion


# Al cambiar de idioma, los textos glitchean: unos fotogramas con letras cambiadas por
# símbolos, que se van asentando en el texto nuevo (ver _revolver)
REVUELTO = "#%&@$*/\\<>[]{}=+?!░▒▓▌▐■"
PASOS_REVUELTO = 11     # fotogramas
PAUSA_REVUELTO = 45     # milisegundos entre uno y otro


def _revolver(cambios, paso=0):
    """cambios: [(ruta del widget, texto de antes, texto nuevo)]. En cada fotograma, cada
    letra es ya la nueva o un símbolo al azar (más nuevas cuanto más avanza); al final, el
    texto nuevo tal cual."""
    import random
    hecho = paso / PASOS_REVUELTO
    for ruta, antes, nuevo in cambios:
        if paso >= PASOS_REVUELTO:
            texto = nuevo
            if ruta in _pintados and ruta in _textos:  # puede haber cambiado de ancho mientras
                try:
                    texto = _pintados[ruta] = _para_tk(ruta, t(_textos[ruta]))
                except tk.TclError:
                    continue
        else:
            texto = "".join(
                c if c.isspace() or random.random() < hecho
                else random.choice(REVUELTO) if random.random() < 0.75
                else (antes[i] if i < len(antes) else c)
                for i, c in enumerate(nuevo))
        try:
            _tk.call(ruta, "configure", "-text", texto)
        except tk.TclError:
            pass  # se ha cerrado mientras
    if paso < PASOS_REVUELTO and cambios:
        if _raiz is None:  # sin ventana a la que pedírselo: el texto nuevo, ya
            _revolver(cambios, PASOS_REVUELTO)
        else:
            _raiz.after(PAUSA_REVUELTO, lambda: _revolver(cambios, paso + 1))


def cambiar(codigo, guardar_en_bd=True):
    """Pone otro idioma y vuelve a traducir todo lo que hay en pantalla."""
    global actual
    if codigo not in IDIOMAS:
        return
    actual = codigo
    if guardar_en_bd:
        guardar(codigo)
    if _tk is None:
        return
    _idioma_de_tk()
    existe = lambda ruta: _tk.getboolean(_tk.call("winfo", "exists", ruta))  # noqa: E731
    cambios = []
    for ruta, texto in list(_textos.items()):
        if existe(ruta):
            nuevo = _para_tk(ruta, t(texto))
            if nuevo != t(texto):
                _pintados[ruta] = nuevo
            else:
                _pintados.pop(ruta, None)
            cambios.append((ruta, str(_tk.call(ruta, "cget", "-text")), nuevo))
            if ruta in _de_lado or ruta in _con_lado or _opcion(ruta, "wraplength") not in ("", "0"):
                _poner_lado(ruta)
        else:
            del _textos[ruta]  # ya no existe ese widget
            for apuntes in (_pintados, _de_lado):
                apuntes.pop(ruta, None)
            _con_lado.discard(ruta)
    _revolver(cambios)
    for (ruta, columna), texto in list(_cabeceras.items()):
        if existe(ruta):
            _tk.call(ruta, "heading", columna, "-text", pintar(t(texto)))
        else:
            del _cabeceras[(ruta, columna)]
    for ruta, titulo in list(_titulos.items()):
        if existe(ruta):
            _tk.call("wm", "title", ruta, t(titulo))
        else:
            del _titulos[ruta]
    for funcion in list(_avisos):
        try:
            funcion()
        except tk.TclError:
            _avisos.remove(funcion)  # era de una ventana que ya se cerró
