"""Seleccionar texto arrastrando con el botón izquierdo, en la suite y en sus herramientas, y
copiarlo con Ctrl+C o con el clic derecho. El clic derecho en un nombre de usuario o un correo lo
copia sin tener que marcarlo (ver nombres). Tk solo lo deja en los campos de escribir: aquí se
añade a los textos sueltos (Label), a las celdas de las tablas (Treeview) y a los textos de los
Canvas.

En los Label y las tablas se pone encima, justo en el mismo sitio, un Text igual con lo mismo
escrito, y es en él donde se marca. Se quita al pulsar en otra parte o si el texto cambia.

Los botones y lo que ya se arrastra (una nota del Tablón, una ficha del Baúl) siguen como estaban:
no se toca nada que tenga su propio clic, salvo que diga seleccionable = True.

La suite llama a instalar(su ventana), e incrustar.py, a la de cada herramienta.
"""
import re
import sys
import tkinter as tk
import unicodedata
from tkinter import ttk

MARCA, LETRA = "#d9c2ff", "#120a24"  # el fondo y la letra de lo marcado
MINIMO = 4      # píxeles que hay que arrastrar: menos es un clic
VIGILAR = 200   # milisegundos entre una mirada y otra a si el texto de debajo ha cambiado
COPIAR = {"es": "Copiar", "en": "Copy", "fr": "Copier", "de": "Kopieren", "ru": "Копировать", "ar": "نسخ"}
PEGAR = {"es": "Pegar", "en": "Paste", "fr": "Coller", "de": "Einfügen", "ru": "Вставить", "ar": "لصق"}
# Un correo, un @usuario, o de quién es una lista que ha mandado RASTREAR ("ana aparece en:")
NOMBRE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+|(?<![\w.])@(\w(?:[\w.-]*\w)?)|^(\S+)(?= (?:aparece en|appears on|"
                    r"apparaît sur |kommt vor auf|есть на сайтах|موجود في):$)", re.M)
MAXIMO = 3      # si hay más nombres y no se ha pulsado justo en uno, no se ofrece ninguno
CLICS = {"<Button-1>", "<ButtonPress-1>", "<ButtonRelease-1>", "<B1-Motion>"}


def partir(texto, ancho, medir):
    """Las líneas como las parte un Label con ese wraplength: [(línea, si la corta él), ...]."""
    lineas = []
    for parrafo in texto.split("\n"):
        while ancho > 0 and medir(parrafo) > ancho:
            n = len(parrafo)
            while n > 1 and medir(parrafo[:n].rstrip()) > ancho:
                n -= 1
            espacio = parrafo.rfind(" ", 0, n + 1)
            corte = espacio if espacio > 0 else n
            lineas.append((parrafo[:corte].rstrip(), espacio > 0))
            parrafo = parrafo[corte:].lstrip() if espacio > 0 else parrafo[corte:]
        lineas.append((parrafo, None))
    return lineas


def nombres(texto, sitio=None):
    """Los usuarios (sin @) y los correos que hay en texto, sin repetir. sitio: en qué letra se ha
    pulsado; si es la de uno, solo ese."""
    vistos = []
    for m in NOMBRE.finditer(texto):
        if texto[m.end():m.end() + 1] == "…":
            continue  # está cortado
        nombre = m[1] or m[2] or m[0]
        if sitio is not None and m.start() <= sitio < m.end():
            return [nombre]
        if nombre not in vistos:
            vistos.append(nombre)
    return vistos


def _sin_pintar(linea):
    """El árabe se enseña dado la vuelta y con otras letras (ver arabe.py): al copiarlo, normal."""
    if any("\ufb50" <= c <= "\ufefc" for c in linea):
        import arabe  # aquí y no arriba: que cada herramienta cargue el suyo
        return unicodedata.normalize("NFKC", arabe._ordenar(linea))
    return linea


class _Letra:
    """Medir con la letra tal cual: tkfont.Font la pasa a puntos y, si estaba en píxeles, cambia."""

    def __init__(self, widget, cual):
        self.tk, self.cual = widget.tk, cual

    def medir(self, texto):
        return int(self.tk.call("font", "measure", self.cual, texto))

    def alto(self):
        return int(self.tk.call("font", "metrics", self.cual, "-linespace"))


class Seleccion:
    def __init__(self, raiz):
        self.raiz = raiz
        self.desde = None    # (widget, x, y) de donde se ha pulsado
        self.hoja = None     # el Text de encima, y con qué comprobar que lo de debajo no cambia
        self.igual = self.cortes = self.foco = None
        self.lienzo = None   # el Canvas con algo marcado
        self.menu = None     # el de Copiar y Pegar
        self.campo = None    # el campo sobre el que está abierto ese menú
        for clase in ("Label", "Canvas"):
            for suceso, funcion in (("<ButtonPress-1>", self._pulsar), ("<B1-Motion>", self._mover),
                                    ("<ButtonRelease-1>", self._soltar)):
                raiz.bind_class(clase, suceso, funcion, add="+")
        raiz.bind_class("Canvas", "<Control-c>", self._copiar_lienzo, add="+")
        for clase in ("Label", "Canvas", "Text", "Entry", "TEntry", "TCombobox", "Treeview"):
            raiz.bind_class(clase, "<ButtonRelease-3>", self._menu, add="+")
        # En las tablas, antes que ella: si se ha arrastrado, soltar no cuenta como un clic
        raiz.bind_class("SeleccionTabla", "<ButtonPress-1>", self._pulsar)
        raiz.bind_class("SeleccionTabla", "<B1-Motion>", self._mover)
        raiz.bind_class("SeleccionTabla", "<ButtonRelease-1>", self._soltar)
        raiz.bind_class("Treeview", "<Map>", self._preparar_tabla, add="+")
        raiz.bind_all("<ButtonPress-1>", self._otro_clic, add="+")

    # ---------- El ratón ----------
    @staticmethod
    def _preparar_tabla(ev):
        try:
            if "SeleccionTabla" not in ev.widget.bindtags():
                ev.widget.bindtags(("SeleccionTabla", *ev.widget.bindtags()))
        except (AttributeError, tk.TclError):
            pass

    @staticmethod
    def _se_puede(widget):
        if not isinstance(widget, tk.Misc):
            return False  # un trozo de Tk que tkinter no conoce
        if getattr(widget, "seleccionable", False):
            return True
        suyos = set(widget.bind())
        return not suyos & ({"<B1-Motion>"} if isinstance(widget, ttk.Treeview) else CLICS)

    def _pulsar(self, ev):
        self.desde = (ev.widget, ev.x, ev.y) if self._se_puede(ev.widget) else None

    def _otro_clic(self, ev):
        if ev.widget is not self.hoja:
            self.quitar()

    def _mover(self, ev):
        if self.desde is None or ev.widget is not self.desde[0]:
            return None
        widget, x, y = self.desde
        if self.hoja is None and self.lienzo is None:
            if abs(ev.x - x) < MINIMO and abs(ev.y - y) < MINIMO:
                return None
            poner = (self._en_tabla if isinstance(widget, ttk.Treeview) else
                     self._en_lienzo if isinstance(widget, tk.Canvas) else self._en_texto)
            if not poner(widget, x, y):
                self.desde = None
                return None
        if self.lienzo is not None:
            try:
                widget.select_to(self.marcado, f"@{round(widget.canvasx(ev.x))},{round(widget.canvasy(ev.y))}")
            except tk.TclError:
                pass
            return "break"
        self._marcar(ev.x - self.sitio[0], ev.y - self.sitio[1])
        return "break"

    def _soltar(self, ev):
        arrastrado = self.desde is not None and (self.hoja is not None or self.lienzo is not None)
        self.desde = None
        if not arrastrado:
            return None
        (self.hoja or self.lienzo).focus_force()  # para que llegue el Ctrl+C
        return "break"

    def _menu(self, ev):
        """Clic derecho donde hay algo marcado: "Copiar"; si no, en un usuario o un correo, copiarlo. En los campos de escribir, también
        "Pegar", si no tienen su propio menú."""
        w, hoja = ev.widget, self.hoja
        if isinstance(w, tk.Label) and isinstance(w.master, (tk.Entry, tk.Text)) and w is not hoja:
            w = w.master  # el "Buscar…" que se pone encima de un campo vacío
        pegar = None
        if hoja is not None and w in (hoja, hoja.master):
            copiar = self._copiar if hoja.tag_ranges("sel") else None
        elif w is self.lienzo and w is not None:
            copiar = self._copiar_lienzo
        elif isinstance(w, (tk.Text, tk.Entry)) and not {"<Button-3>", "<ButtonRelease-3>"} & set(w.bind()):
            marcado = w.tag_ranges("sel") if isinstance(w, tk.Text) else w.selection_present()
            copiar = (lambda: w.event_generate("<<Copy>>")) if marcado else None
            if str(w.cget("state")) == "normal":
                pegar = lambda: self._pegar(w)  # noqa: E731
                w.focus_set()
                if not marcado and w is ev.widget:  # se pega donde se ha pulsado
                    if isinstance(w, tk.Text):
                        w.mark_set("insert", f"@{ev.x},{ev.y}")
                    else:
                        w.icursor(f"@{ev.x}")
        else:
            copiar = None
        sueltos = self._nombres_en(w, ev) if copiar is None else []
        if copiar is None and pegar is None and not sueltos:
            return
        idioma = getattr(sys.modules.get("idioma"), "actual", "es")
        if self.menu is not None:
            self.menu.destroy()
        m = self.menu = tk.Menu(self.raiz, tearoff=False, bg="#16121f", fg="#f1edff", bd=0, relief="flat",
                                activebackground="#8b3dff", activeforeground="#f1edff", font=("Noto Sans", 10))
        if copiar is not None:
            m.add_command(label=COPIAR.get(idioma, "Copiar"), command=copiar)
        self.opciones(m, sueltos)
        if pegar is not None:
            m.add_command(label=PEGAR.get(idioma, "Pegar"), command=pegar)
            self.campo = w  # le quita el teclado un momento: lo mira DATOS/lienzo.py
            m.bind("<Unmap>", lambda _e: self.raiz.after_idle(setattr, self, "campo", None))
        m.tk_popup(ev.x_root, ev.y_root)

    @staticmethod
    def _nombres_en(w, ev):
        """Lo que se puede copiar de donde se ha pulsado, sin nada marcado. En una tabla, su celda.
        w.copiable: qué copiar, o True si todo lo que pone es un usuario o un correo aunque no lo parezca."""
        if {"<Button-3>", "<ButtonRelease-3>"} & set(w.bind()):
            return []  # tiene su propio menú
        copiable = getattr(w, "copiable", None)
        if isinstance(copiable, str):
            return [copiable]
        if isinstance(w, ttk.Treeview):
            fila, columna = w.identify_row(ev.y), w.identify_column(ev.x)
            if not fila or w.identify_region(ev.x, ev.y) != "cell" or columna == "#0":
                return []
            texto = _sin_pintar(str(w.set(fila, columna))).strip()
            return [texto] if any(c.isalnum() for c in texto) else []
        if isinstance(w, tk.Text):
            linea, letra = w.index(f"@{ev.x},{ev.y}").split(".")
            todos = nombres(w.get(f"{linea}.0", f"{linea}.end"), int(letra))
        elif isinstance(w, tk.Entry):
            texto = w.get().strip()
            if str(w.cget("show")):
                return []  # una contraseña
            todos = [texto.removeprefix("@")] if copiable and texto else nombres(texto)
        elif isinstance(w, tk.Label):
            todos = nombres(str(w.tk.call(w._w, "cget", "-text")))
        else:
            return []
        return todos if len(todos) <= MAXIMO else []

    def opciones(self, m, cuales):
        """Añade al menú m una opción para copiar cada uno."""
        copiar = COPIAR.get(getattr(sys.modules.get("idioma"), "actual", "es"), "Copiar")
        for nombre in cuales:
            corto = nombre if len(nombre) <= 40 else nombre[:39] + "…"
            m.add_command(label=f"{copiar} {corto}", command=lambda n=nombre: self._al_portapapeles(n))

    def _al_portapapeles(self, texto):
        self.raiz.clipboard_clear()
        self.raiz.clipboard_append(texto)

    @staticmethod
    def _pegar(campo):
        """Como Ctrl+V, pero lo marcado se cambia por lo pegado (en Linux, Tk lo deja)."""
        try:
            campo.clipboard_get()
        except tk.TclError:
            return  # no hay texto copiado
        if campo.tag_ranges("sel") if isinstance(campo, tk.Text) else campo.selection_present():
            campo.delete("sel.first", "sel.last")
        campo.event_generate("<<Paste>>")

    # ---------- Label y tablas: un Text encima ----------
    def _poner(self, widget, lineas, x, y, ancho, alto, fuente, letra, fondo, lado, pulsado, igual):
        self.cortes = [corte for _l, corte in lineas]
        self.igual, self.sitio = igual, (x, y)
        self.foco = self.raiz.focus_get()
        h = self.hoja = tk.Text(widget, bd=0, highlightthickness=0, padx=0, pady=0, wrap="none", font=fuente.cual,
                                fg=letra, bg=fondo, selectbackground=MARCA, selectforeground=LETRA,
                                inactiveselectbackground=MARCA, insertwidth=0, cursor="xterm")
        h.tag_configure("lado", justify=lado)
        h.insert("1.0", "\n".join(linea for linea, _c in lineas), "lado")
        h.tag_raise("sel")
        h.configure(state="disabled")
        h.bind("<<Copy>>", self._copiar)
        h.bind("<Control-c>", self._copiar)
        h.place(x=x, y=y, width=ancho, height=alto, bordermode="outside")
        h.update_idletasks()
        self.ancla = h.index(f"@{pulsado[0] - x},{pulsado[1] - y}")
        self._vigilar(h)
        return True

    def _en_texto(self, widget, x, y):
        pedir = lambda opcion: widget.tk.call(widget._w, "cget", "-" + opcion)  # noqa: E731  (sin traducir)
        texto = str(pedir("text"))
        if not texto.strip() or str(pedir("image")) or str(pedir("bitmap")):
            return False
        fuente = _Letra(widget, pedir("font"))
        medir = fuente.medir
        lineas = partir(texto, widget.winfo_pixels(pedir("wraplength")), medir)
        ancho, alto = max(medir(linea) for linea, _c in lineas), fuente.alto() * len(lineas)
        borde = widget.winfo_pixels(pedir("bd")) + widget.winfo_pixels(pedir("highlightthickness"))
        mx, my = borde + widget.winfo_pixels(pedir("padx")), borde + widget.winfo_pixels(pedir("pady"))
        lado, w, h = str(pedir("anchor")), widget.winfo_width(), widget.winfo_height()
        px = mx if "w" in lado else w - mx - ancho if lado in ("e", "ne", "se") else (w - ancho) // 2
        py = my if lado in ("n", "ne", "nw") else h - my - alto if lado in ("s", "se", "sw") else (h - alto) // 2
        return self._poner(widget, lineas, px, py, ancho + 1, alto, fuente, str(pedir("fg")), str(pedir("bg")),
                           str(pedir("justify")), (x, y),
                           lambda: str(pedir("text")) == texto and widget.winfo_width() == w)

    def _en_tabla(self, tabla, x, y):
        fila = tabla.identify_row(y)
        if tabla.identify_region(x, y) != "cell" or not fila:
            return False
        # Por dónde está cada celda: identify_column se queda en la de antes junto al borde
        for n in range(len(tabla["columns"]) + 1):
            columna = f"#{n}"
            try:
                caja = tabla.bbox(fila, columna)
            except tk.TclError:
                continue  # una columna que no se enseña
            if caja and caja[0] <= x < caja[0] + caja[2]:
                break
        else:
            return False
        texto = str(tabla.set(fila, columna) if n else tabla.item(fila, "text"))
        if not any(c.isalnum() for c in texto):
            return False  # vacía, o solo una casilla
        estilo, nombre = ttk.Style(tabla), str(tabla.cget("style")) or "Treeview"
        fuente = _Letra(tabla, estilo.lookup(nombre, "font") or "TkDefaultFont")
        letra, fondo = estilo.lookup(nombre, "foreground"), estilo.lookup(nombre, "fieldbackground")
        for etiqueta in tabla.item(fila, "tags"):
            fondo = str(tabla.tag_configure(etiqueta, "background") or "") or fondo
            letra = str(tabla.tag_configure(etiqueta, "foreground") or "") or letra
        if fila in tabla.selection():
            fondo = estilo.lookup(nombre, "background", ("selected",)) or fondo
            letra = estilo.lookup(nombre, "foreground", ("selected",)) or letra
        alto = fuente.alto()
        ancho = min(caja[2], tabla.winfo_width() - caja[0]) - 4
        lado = str(tabla.column(columna, "anchor"))
        lado = "right" if "e" in lado and lado != "center" else "center" if lado == "center" else "left"
        texto = texto.replace("\n", " ")
        return self._poner(tabla, [(texto, None)], caja[0] + 4, caja[1] + (caja[3] - alto) // 2, ancho, alto,
                           fuente, letra or "#ffffff", fondo or "#000000", lado, (x, y),
                           lambda: tabla.exists(fila) and tabla.bbox(fila, columna) == caja)

    def _marcar(self, x, y):
        h = self.hoja
        hasta = h.index(f"@{x},{y}")
        try:  # pasada la mitad de la última letra, también ella
            caja = h.bbox(hasta)
            if caja and x > caja[0] + caja[2] / 2:
                hasta = h.index(f"{hasta}+1c")
        except tk.TclError:
            pass
        if h.compare(hasta, ">", "end-1c"):
            hasta = h.index("end-1c")
        uno, otro = sorted((self.ancla, hasta), key=lambda i: tuple(map(int, i.split("."))))
        h.tag_remove("sel", "1.0", "end")
        h.tag_add("sel", uno, otro)
        if isinstance(h.master, ttk.Treeview):
            h.see(hasta)  # en una celda puede haber más de lo que cabe

    def _copiar(self, _ev=None):
        h = self.hoja
        if h is None or not h.tag_ranges("sel"):
            return "break"
        (l1, c1), (l2, c2) = (tuple(map(int, h.index(i).split("."))) for i in ("sel.first", "sel.last"))
        salida = ""
        for n in range(l1, l2 + 1):
            linea = h.get(f"{n}.{c1 if n == l1 else 0}", f"{n}.{c2}" if n == l2 else f"{n}.end")
            corte = self.cortes[n - 1]  # donde lo ha partido el ancho no hay un salto de verdad
            salida += _sin_pintar(linea) + ("" if n == l2 else "\n" if corte is None else " " if corte else "")
        h.clipboard_clear()
        h.clipboard_append(salida)
        return "break"

    def _vigilar(self, hoja):
        if self.hoja is not hoja:
            return
        try:
            igual = hoja.winfo_exists() and self.igual()
        except tk.TclError:
            igual = False
        if igual:
            self.raiz.after(VIGILAR, self._vigilar, hoja)
        else:
            self.quitar()

    # ---------- Los textos de un Canvas: Tk ya sabe marcarlos ----------
    def _en_lienzo(self, lienzo, x, y):
        cx, cy = lienzo.canvasx(x), lienzo.canvasy(y)
        encima = [i for i in lienzo.find_overlapping(cx, cy, cx, cy) if lienzo.itemcget(i, "state") != "hidden"]
        if not encima or lienzo.type(encima[-1]) != "text":
            return False
        texto = encima[-1]
        if any(set(lienzo.tag_bind(e) or ()) & CLICS for e in (texto, *lienzo.gettags(texto))):
            return False  # es un botón dibujado
        lienzo.configure(selectbackground=MARCA, selectforeground=LETRA, selectborderwidth=0)
        lienzo.select_from(texto, f"@{round(cx)},{round(cy)}")
        self.lienzo, self.marcado = lienzo, texto
        return True

    def _copiar_lienzo(self, ev=None):
        if self.lienzo is None or (ev is not None and ev.widget is not self.lienzo) or not self.lienzo.select_item():
            return
        c = self.lienzo
        texto = str(c.tk.call(c._w, "itemcget", self.marcado, "-text"))
        marcado = texto[c.index(self.marcado, "sel.first"):c.index(self.marcado, "sel.last") + 1]
        c.clipboard_clear()
        c.clipboard_append("\n".join(map(_sin_pintar, marcado.split("\n"))))

    def quitar(self):
        """Lo marcado deja de estarlo, y el teclado vuelve a donde estaba."""
        hoja, self.hoja = self.hoja, None
        lienzo, self.lienzo = self.lienzo, None
        try:
            if lienzo is not None:
                lienzo.select_clear()
            if hoja is not None:
                tenia = hoja.focus_get() is hoja
                hoja.destroy()
                if tenia and self.foco is not None and self.foco.winfo_exists():
                    self.foco.focus_set()
        except (tk.TclError, KeyError):
            pass


def instalar(raiz):
    raiz.seleccion = Seleccion(raiz)
