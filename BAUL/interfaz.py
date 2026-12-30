"""BAÚL: todos los archivos de la suite a mano, para arrastrarlos a donde quieras.

En la suite es un cajón: una franja abajo que se abre y se cierra con el botón
"BAÚL" y se queda abierta encima de cualquier herramienta. Por eso es bajo y
ancho: arriba los filtros, debajo los archivos en fila (la rueda los pasa de lado).

El baúl manda (ver baul.py): lo que pones en el Tablón entra solo en él, y ahí se
queda aunque lo borres del Tablón; lo que borras del baúl se borra de todo. También
guarda lo que sueltas dentro (desde el explorador de archivos, por ejemplo).
Cada cosa se puede agarrar y soltar en el chat de la IA. Doble clic: abrirla.
Clic derecho: abrirla o borrarla. Se pone al día solo.

Las notas del tablón salen como un pósit que se lee en la propia tarjeta: con
poco texto, letra grande; cuanto más texto, más pequeña (ver letra_que_cabe).
Doble clic: se abre en grande (ver Lector).

Dentro de la suite, el arrastre lo hace el baúl mismo (una etiqueta sigue al
ratón) y al soltar le dice a la suite dónde, por su canal de avisos (ver
SUITE/suite.py): la suite se lo da al panel de la IA. Así no depende del
arrastrar y soltar de X entre programas, que dentro de la suite no llega al chat.
Suelto, fuera de la suite, usa ese arrastre normal (tkinterdnd2), que vale para
soltar en cualquier programa.

Uso: python interfaz.py
"""
import json
import time
import traceback
import os
import sys
import tkinter as tk
import tkinter.font
from importlib.util import find_spec
from pathlib import Path

import idioma  # antes de crear ninguna ventana: así todo sale traducido
import baul
from estilo import (ACENTO, BORDE, COLORES, FONDO, FUENTE, FUENTE_TITULO, GRIS, SUPERFICIE,
                    SUPERFICIE2, TEXTO, TEXTO_NOTA)
from estilo import Boton, campo, menu, mostrar_menu, repintar_textos
from tkinter import messagebox

try:
    from PIL import Image, ImageOps, ImageTk
except ImportError:  # sin Pillow las imágenes salen como icono
    Image = None

# Arrastrar: sin tkinterdnd2 se ve todo igual, pero no se puede agarrar nada
try:
    from tkinterdnd2 import COPY, DND_FILES, TkinterDnD
    VentanaBase = TkinterDnD.Tk
except ImportError:
    DND_FILES, VentanaBase = None, tk.Tk

AQUI = Path(__file__).resolve().parent
ANCHO_TARJETA, ALTO_MINIATURA = 140, 86
UMBRAL = 6  # píxeles que hay que mover el ratón con el botón pulsado para que sea arrastrar
SEPARACION = 12
NOMBRES = {"todo": "Todo", "imagen": "Imágenes", "base": "Bases de datos", "pdf": "PDF",
           "texto": "Textos", "nota": "Notas", "otro": "Otros"}
COLOR_NOTA = COLORES[1]   # amarillo pósit, como en el tablón
ALTO_NOMBRE = 38          # lo que ocupa el nombre de una tarjeta (las notas lo usan para el texto)
# Color del icono de los que no son imágenes
COLOR_ICONO = {"base": ACENTO, "pdf": COLORES[0], "texto": COLORES[3], "otro": GRIS,
               "imagen": GRIS}


# ---------- Letra que cabe ----------
class _Letra:
    """Una letra de px píxeles y lo que mide un texto con ella.

    Tk tarda en medir (casi 2 ms cada vez): se mide cada carácter una vez y luego se
    suma. Sale casi igual que medir el texto entero (sin los ajustes finos entre letras).
    """
    _todas = {}

    def __init__(self, px):
        self.fuente = tkinter.font.Font(family=FUENTE, size=-px)
        self.linea = self.fuente.metrics("linespace")  # alto de una línea
        self.anchos = {}

    @classmethod
    def de(cls, px):
        if px not in cls._todas:
            cls._todas[px] = cls(px)
        return cls._todas[px]

    def medir(self, texto):
        anchos = self.anchos
        for c in texto:
            if c not in anchos:
                anchos[c] = self.fuente.measure(c)
        return sum(anchos[c] for c in texto)


def envolver(texto, medir, ancho, partidas=None):
    """Parte el texto en líneas que caben en ancho (las palabras muy largas, a trozos).
    medir(texto) dice lo que mide un texto. Las palabras partidas se apuntan en partidas."""
    lineas = []
    for parrafo in texto.splitlines() or [""]:
        actual = ""
        for palabra in parrafo.split(" "):
            prueba = f"{actual} {palabra}" if actual else palabra
            if medir(prueba) <= ancho:
                actual = prueba
                continue
            if actual:
                lineas.append(actual)
            while len(palabra) > 1 and medir(palabra) > ancho:
                if partidas is not None:
                    partidas.append(palabra)
                corte = len(palabra) - 1
                while corte > 1 and medir(palabra[:corte]) > ancho:
                    corte -= 1
                lineas.append(palabra[:corte])
                palabra = palabra[corte:]
            actual = palabra
        lineas.append(actual)
    return lineas


def letra_que_cabe(texto, ancho, alto, maximo, minimo):
    """La letra más grande (entre maximo y minimo píxeles) con la que el texto cabe entero.

    Devuelve (fuente, líneas, cabe). Si no cabe ni con la más pequeña, da las líneas
    que caben con ella y la última acaba en "…" (cabe=False).
    """
    texto = texto.strip()

    def probar(px, partir=False):
        letra, partidas = _Letra.de(px), []
        lineas = envolver(texto, letra.medir, ancho, partidas)
        cabe = len(lineas) * letra.linea <= alto and (partir or not partidas)
        return letra, lineas, cabe

    # Cuanto más grande la letra, menos cabe: se busca partiendo por la mitad. Primero
    # sin partir palabras ("Sospecho-so" queda feo: mejor letra más pequeña); si ni así,
    # partiéndolas
    mejor = None
    for partir in (False, True):
        abajo, arriba = minimo, maximo
        while abajo <= arriba:
            medio = (abajo + arriba) // 2
            prueba = probar(medio, partir)
            if prueba[2]:
                mejor, abajo = prueba, medio + 1
            else:
                arriba = medio - 1
        if mejor is not None:
            break
    if mejor is not None:
        letra, lineas, _cabe = mejor
        return letra.fuente, lineas, True
    letra, lineas, _cabe = probar(minimo, partir=True)
    lineas = lineas[:max(1, alto // letra.linea)]
    ultima = lineas[-1].rstrip()
    while ultima and letra.medir(ultima + "…") > ancho:
        ultima = ultima[:-1]
    lineas[-1] = ultima + "…"
    return letra.fuente, lineas, False


class App(VentanaBase):
    def __init__(self):
        super().__init__()
        self.title("Baúl")
        self.geometry("1100x236")
        self.minsize(600, 200)
        self.configure(bg=FONDO)
        self.archivos = []         # lo que hay en el baúl (ver baul.todos)
        self.filtro = "todo"
        self.escritorio = None     # el id del escritorio del tablón donde buscar (None: todos)
        self.nombre_escritorio = ""
        self.miniaturas = {}       # archivo -> PhotoImage (Tk borra las que no se guardan)
        self.firma = None          # para saber cuándo ha cambiado el tablón
        self.tarjetas = []

        self.mensaje = None        # el aviso que se ve ahora (ver _decir)
        self.arrastre = None       # lo que se está arrastrando dentro de la suite
        self.suite = _canal_de_la_suite()
        baul.vaciar_arrastre()
        raiz = tk.Frame(self, bg=FONDO, padx=16, pady=10)
        raiz.pack(fill="both", expand=True)
        self._barra(raiz)
        self._zona(raiz)

        # La rueda pasa los archivos de lado
        self.bind_all("<Button-4>", lambda _e: self.lienzo.xview_scroll(-2, "units"))
        self.bind_all("<Button-5>", lambda _e: self.lienzo.xview_scroll(2, "units"))
        self.bind_all("<MouseWheel>",
                      lambda e: self.lienzo.xview_scroll(-2 if e.delta > 0 else 2, "units"))
        self._pintar()   # aunque esté vacío: el aviso y los filtros a cero
        self._vigilar()
        if DND_FILES:  # soltar archivos dentro (en la suite, se los pasa ella: ver incrustar.py)
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._recibir)

    # ---------- Meter archivos ----------
    def _recibir(self, ev):
        """Archivos soltados dentro del baúl: se guardan en él. Si no entra ninguno, dice
        por qué (antes no pasaba nada y parecía roto)."""
        rutas = [Path(r) for r in self.tk.splitlist(ev.data)]
        metidos = baul.meter(rutas)
        if metidos or any(r.is_file() for r in rutas):
            self._quitar_filtros()  # que se vea lo que se acaba de soltar
            self.releer()
        if not metidos:
            if any(r.is_file() for r in rutas):
                self._decir("Ya estaba en el baúl")
            elif any(r.is_dir() for r in rutas):
                self._decir("Las carpetas no se pueden guardar: suelta los archivos de dentro")
            else:
                self._decir("Eso no es un archivo: descárgalo primero y suéltalo aquí")
        return ev.action

    def _quitar_filtros(self):
        self.filtro = "todo"
        if self.buscar.get():
            self.buscar.set("")
        self.elegir_escritorio(None)

    def _decir(self, texto):
        """Un mensaje encima de las tarjetas, abajo, que se quita solo."""
        if self.mensaje is not None:
            self.mensaje.destroy()
        mensaje = self.mensaje = tk.Label(self, text=texto, bg=ACENTO, fg=TEXTO, padx=14, pady=6,
                                          font=(FUENTE, 10, "bold"))
        mensaje.place(relx=0.5, rely=1, y=40, anchor="s")
        self._deslizar_mensaje(mensaje, 40, -10)
        self.after(4000, self._deslizar_mensaje, mensaje, -10, 40)

    def _deslizar_mensaje(self, mensaje, desde, hasta, paso=1):
        """Lo sube al salir y lo baja al irse (y entonces lo quita)."""
        if mensaje is not self.mensaje or not mensaje.winfo_exists():
            return  # ya hay otro en su sitio
        queda = (1 - paso / 12) ** 3  # rápido al principio y frenando al llegar
        mensaje.place_configure(y=round(hasta + (desde - hasta) * queda))
        if paso < 12:
            self.after(15, self._deslizar_mensaje, mensaje, desde, hasta, paso + 1)
        elif hasta > 0:
            mensaje.destroy()
            self.mensaje = None

    def borrar(self, a):
        """Lo borra del baúl y de todo (también del Tablón), si se confirma."""
        if a["clase"] == "nota":
            titulo, pregunta = "Borrar nota", idioma.t(f"¿Borrar la nota «{a['nombre']}»?")
        else:
            titulo, pregunta = "Borrar", idioma.t(f"¿Borrar {a['nombre']}?")
        if a["escritorios"]:
            pregunta += "\n\n" + idioma.t("Se borra también del Tablón.")
        if messagebox.askyesno(titulo, pregunta, parent=self):
            baul.borrar(a)
            self.releer()

    def _menu(self, a, ev):
        m = menu(self)
        m.add_command(label="Leer" if a["clase"] == "nota" else "Abrir",
                      command=lambda: self.abrir(a))
        m.add_command(label="Borrar", command=lambda: self.borrar(a))
        mostrar_menu(m, ev.x_root, ev.y_root)

    # ---------- Filtros y búsqueda ----------
    def _barra(self, padre):
        barra = tk.Frame(padre, bg=FONDO)
        barra.pack(fill="x", pady=(0, 8))
        tk.Label(barra, text="BAÚL", bg=FONDO, fg=TEXTO,
                 font=(FUENTE_TITULO, 12, "bold")).pack(side="left", padx=(0, 14))
        self.botones = {}
        for clase in ("todo", *baul.CLASES):
            b = Boton(barra, NOMBRES[clase], lambda c=clase: self.filtrar(c), padx=8, pady=3)
            b.pack(side="left", padx=(0, 5))
            self.botones[clase] = b
        self.buscar = tk.StringVar()
        entrada = campo(barra, self.buscar, width=18)
        entrada.pack(side="right", ipady=3, padx=(6, 0))
        # A su izquierda, en qué escritorio buscar
        self.btn_escritorio = Boton(barra, "", self._menu_escritorios, padx=10, pady=3)
        self.btn_escritorio.pack(side="right", padx=(12, 0))
        self._rotular_escritorio()
        # "Buscar…" en gris dentro del campo, hasta que se escribe algo
        pista = tk.Label(entrada, text="Buscar…", bg=SUPERFICIE2, fg=GRIS, font=(FUENTE, 9),
                         cursor="xterm")
        pista.place(x=4, rely=0.5, anchor="w")
        pista.bind("<Button-1>", lambda _e: entrada.focus_set())

        def al_escribir(*_a):
            (pista.place_forget() if self.buscar.get() else
             pista.place(x=4, rely=0.5, anchor="w"))
            self._pintar()
        self.buscar.trace_add("write", al_escribir)
        # Una pista, solo si cabe entera (cortada a medias queda fea)
        self.pista = tk.Label(barra, text="", bg=FONDO, fg=GRIS, font=(FUENTE, 9), anchor="w")
        self.pista.pack(side="left", padx=(8, 0))
        barra.bind("<Configure>", lambda _e: self.after_idle(self._al_cambiar_de_ancho, barra))
        idioma.al_cambiar(lambda: self._ajustar_pista(barra))  # en otro idioma mide distinto

    def _al_cambiar_de_ancho(self, barra):
        self._ajustar_pista(barra)
        # En Wayland, al cambiar de tamaño, Tk no repinta algunos textos (el "Buscar…"
        # se quedaba en un bloque negro): se les vuelve a poner su texto
        repintar_textos(barra)

    def _ajustar_pista(self, barra):
        pista = "Suelta aquí archivos o arrástralos a la IA"
        fuente = tkinter.font.Font(font=self.pista.cget("font"))
        otros = sum(w.winfo_reqwidth() for w in barra.winfo_children() if w is not self.pista)
        # Lo que queda libre, quitando los márgenes de entre medias
        libre = barra.winfo_width() - otros - (14 + 5 * len(self.botones) + 12 + 8 + 10)
        texto = pista if fuente.measure(idioma.t(pista)) <= libre else ""
        if self.pista.cget("text") != idioma.t(texto):
            self.pista.configure(text=texto)

    def filtrar(self, clase):
        self.filtro = clase
        self._pintar()

    # ---------- En qué escritorio ----------
    # Salen solo las cosas que están ahora en ese escritorio. Lo que se borra de él se
    # queda en el baúl, pero sale solo en "Todos" (debajo pone "En el baúl")
    def _rotular_escritorio(self):
        nombre = self.nombre_escritorio if self.escritorio is not None else "Todos"
        if len(nombre) > 18:
            nombre = nombre[:17].rstrip() + "…"
        self.btn_escritorio.configure(text=f"🗂  {nombre}  ▾")
        self.btn_escritorio.marcar(self.escritorio is not None)

    def _menu_escritorios(self):
        """Lista para elegir escritorio (o todos), debajo del botón."""
        m = menu(self)
        for ident, nombre in [(None, ""), *baul.escritorios()]:
            marca = "✓   " if ident == self.escritorio else "      "
            m.add_command(label=marca + (nombre if ident is not None else idioma.t("Todos")),
                          command=lambda i=ident, n=nombre: self.elegir_escritorio(i, n))
        b = self.btn_escritorio
        mostrar_menu(m, b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())
        return m

    def elegir_escritorio(self, ident, nombre=""):
        """Buscar solo en ese escritorio (por su id; None: en todos)."""
        self.escritorio, self.nombre_escritorio = ident, nombre
        self._rotular_escritorio()
        self._pintar()

    def _visibles(self):
        texto = self.buscar.get().strip().lower()
        return [a for a in self.archivos
                if (self.filtro == "todo" or a["clase"] == self.filtro)
                and (self.escritorio is None or self.escritorio in a["id_escritorios"])
                and (not texto or texto in a["nombre"].lower()
                     or texto in a.get("texto", "").lower()
                     or any(texto in e.lower() for e in a["escritorios"]))]

    # ---------- Las tarjetas ----------
    def _zona(self, padre):
        """Una fila de tarjetas que se desplaza de lado con la rueda."""
        marco = tk.Frame(padre, bg=FONDO)
        marco.pack(fill="both", expand=True)
        self.lienzo = tk.Canvas(marco, bg=FONDO, highlightthickness=0, xscrollincrement=40)
        self.lienzo.pack(fill="both", expand=True)
        self.rejilla = tk.Frame(self.lienzo, bg=FONDO)
        self.lienzo.create_window(0, 0, window=self.rejilla, anchor="nw")
        self.rejilla.bind("<Configure>", lambda _e: self.lienzo.configure(
            scrollregion=self.lienzo.bbox("all")))
        self.vacio = tk.Frame(marco, bg=FONDO)

    def _pintar(self):
        """Vuelve a hacer las tarjetas (al cambiar el filtro, la búsqueda o el tablón)."""
        # Las cuentas, de lo que hay en el escritorio elegido (o en todo el baúl)
        aqui = [a for a in self.archivos
                if self.escritorio is None or self.escritorio in a["id_escritorios"]]
        for clase, b in self.botones.items():
            n = len(aqui) if clase == "todo" else sum(a["clase"] == clase for a in aqui)
            b.configure(text=f"{NOMBRES[clase]}  {n}")
            b.marcar(clase == self.filtro)
        for t in self.tarjetas:
            t.destroy()
        self.tarjetas = [self._tarjeta(a) for a in self._visibles()]
        for t in self.tarjetas:
            t.pack(side="left", anchor="n", padx=(0, SEPARACION))
        self._aviso_vacio()
        self.lienzo.xview_moveto(0)

    def _aviso_vacio(self):
        for w in self.vacio.winfo_children():
            w.destroy()
        if self.tarjetas:
            self.vacio.place_forget()
            return
        if self.archivos:
            titulo, detalle = "Nada por aquí", "Prueba con otro filtro o con otra búsqueda."
        else:
            titulo, detalle = ("El baúl está vacío",
                               "Suelta aquí archivos para guardarlos. Lo que pongas en el Tablón "
                               "también sale aquí.")
        tk.Label(self.vacio, text=titulo, bg=FONDO, fg=TEXTO, font=(FUENTE, 12, "bold")).pack()
        tk.Label(self.vacio, text=detalle, bg=FONDO, fg=GRIS, font=(FUENTE, 9)).pack(pady=(4, 0))
        self.vacio.place(relx=0.5, rely=0.45, anchor="center")

    def _tarjeta(self, a):
        # Sin width=: un marco con ancho fijo, al cambiarle el borde (al pasar el ratón),
        # vuelve a pedir ese ancho con alto 0 y se queda en una raya. El ancho ya lo da
        # la miniatura de dentro.
        t = tk.Frame(self.rejilla, bg=SUPERFICIE, padx=7, pady=7,
                     highlightthickness=1, highlightbackground=BORDE, cursor="hand2")
        es_nota = a["clase"] == "nota"
        # Una nota no lleva nombre debajo: su pósit usa ese sitio, para que se lea mejor
        alto = ALTO_MINIATURA + (ALTO_NOMBRE if es_nota else 0)
        dibujo = tk.Canvas(t, width=ANCHO_TARJETA - 16, height=alto, bg=SUPERFICIE2,
                           highlightthickness=0, cursor="hand2")
        dibujo.pack()
        if es_nota:
            self._dibujar_nota(dibujo, a, ANCHO_TARJETA - 16, alto)
        else:
            self._dibujar_miniatura(dibujo, a)
        nombre = tk.Label(t, text=a["nombre"], bg=SUPERFICIE, fg=TEXTO, font=(FUENTE, 9, "bold"),
                          wraplength=ANCHO_TARJETA - 16, justify="left", anchor="w", height=2,
                          cursor="hand2")
        if not es_nota:
            nombre.pack(fill="x", pady=(6, 0))
        # Dónde está, además de en el baúl: en qué escritorio del Tablón (si sigue allí)
        que = "Nota" if es_nota else baul.tamano_legible(a["tamano"])
        if not a["escritorios"]:
            donde = f"En el baúl · {que}"
        elif len(a["escritorios"]) == 1:
            donde = f"{a['escritorios'][0]} · {que}"
        else:
            donde = f"{len(a['escritorios'])} escritorios · {que}"
        detalle = tk.Label(t, text=donde, bg=SUPERFICIE, fg=GRIS, font=(FUENTE, 8), anchor="w",
                           cursor="hand2")
        detalle.pack(fill="x", pady=(6, 0) if es_nota else 0)
        for pieza in (t, dibujo, nombre, detalle):
            pieza.bind("<Enter>", lambda _e: t.configure(highlightbackground=ACENTO))
            pieza.bind("<Leave>", lambda _e: t.configure(highlightbackground=BORDE))
            pieza.bind("<Double-Button-1>", lambda _e: self.abrir(a))
            pieza.bind("<ButtonRelease-3>", lambda e: self._menu(a, e))
            if self.suite is not None:
                pieza.bind("<ButtonPress-1>", lambda e: self._apretar(a, e))
                pieza.bind("<B1-Motion>", self._mover)
                pieza.bind("<ButtonRelease-1>", self._soltar)
            elif DND_FILES:
                pieza.drag_source_register(1, DND_FILES)
                pieza.dnd_bind("<<DragInitCmd>>", lambda _e: self.agarrar(a))
        return t

    def _dibujar_nota(self, dibujo, a, ancho, alto, relleno=8):
        """El pósit con el texto, con la letra más grande que quepa."""
        dibujo.configure(bg=a["color"] or COLOR_NOTA)
        fuente, lineas, _cabe = letra_que_cabe(a["texto"], ancho - 2 * relleno,
                                               alto - 2 * relleno, maximo=22, minimo=8)
        dibujo.create_text(relleno, relleno, text="\n".join(lineas), anchor="nw", font=fuente,
                           fill=TEXTO_NOTA)

    def abrir(self, a):
        """Doble clic: una nota se lee aquí en grande; un archivo, con su programa."""
        if a["clase"] == "nota":
            return Lector(self, a)
        baul.abrir(a["ruta"])

    def _dibujar_miniatura(self, dibujo, a):
        ancho, alto = ANCHO_TARJETA - 16, ALTO_MINIATURA
        foto = self._miniatura(a) if a["clase"] == "imagen" else None
        if foto is not None:
            dibujo.create_image(ancho // 2, alto // 2, image=foto)
            return
        # Un documento con la esquina doblada y la extensión dentro
        x1, y1, x2, y2, doblez = ancho // 2 - 26, 16, ancho // 2 + 26, alto - 16, 14
        dibujo.create_polygon(x1, y1, x2 - doblez, y1, x2, y1 + doblez, x2, y2, x1, y2,
                              fill=COLOR_ICONO[a["clase"]], outline="")
        dibujo.create_polygon(x2 - doblez, y1, x2, y1 + doblez, x2 - doblez, y1 + doblez,
                              fill=SUPERFICIE, outline="")
        extension = Path(a["nombre"]).suffix[1:5].upper() or "?"
        dibujo.create_text((x1 + x2) // 2, (y1 + y2) // 2 + 6, text=extension, fill=TEXTO,
                           font=(FUENTE, 10, "bold"))

    def _miniatura(self, a):
        if Image is None:
            return None
        if a["archivo"] not in self.miniaturas:
            try:
                with Image.open(a["ruta"]) as imagen:
                    imagen = ImageOps.exif_transpose(imagen)  # fotos de móvil giradas
                    imagen.thumbnail((ANCHO_TARJETA - 16, ALTO_MINIATURA))
                    self.miniaturas[a["archivo"]] = ImageTk.PhotoImage(imagen)
            except (OSError, ValueError, Image.DecompressionBombError):
                self.miniaturas[a["archivo"]] = None
        return self.miniaturas[a["archivo"]]

    # ---------- Arrastrar ----------
    def agarrar(self, a):
        """Al empezar a arrastrar: qué se suelta (el archivo, con su nombre original)."""
        return COPY, DND_FILES, (str(baul.preparar(a)),)

    # ---------- Arrastrar dentro de la suite ----------
    def _apretar(self, a, ev):
        self.arrastre = {"archivo": a, "x": ev.x_root, "y": ev.y_root, "etiqueta": None}

    def _mover(self, ev):
        arr = self.arrastre
        if arr is None:
            return
        if arr["etiqueta"] is None:
            if abs(ev.x_root - arr["x"]) + abs(ev.y_root - arr["y"]) < UMBRAL:
                return  # un clic con pulso tembloroso no es arrastrar
            arr["etiqueta"] = self._etiqueta(arr["archivo"])
        arr["etiqueta"].geometry(f"+{ev.x_root + 14}+{ev.y_root + 12}")

    def _etiqueta(self, a):
        """La etiqueta con el nombre que va pegada al ratón mientras arrastras."""
        etiqueta = tk.Toplevel(self)
        etiqueta.overrideredirect(True)  # sin marco ni barra de título
        etiqueta.configure(bg=ACENTO)
        tk.Label(etiqueta, text=f"{'📝' if a['clase'] == 'nota' else '📄'}  {a['nombre']}", bg=SUPERFICIE2, fg=TEXTO,
                 font=(FUENTE, 9, "bold"), padx=10, pady=5).pack(padx=1, pady=1)
        self.configure(cursor="fleur")
        return etiqueta

    def _soltar(self, ev):
        arr, self.arrastre = self.arrastre, None
        if arr is None or arr["etiqueta"] is None:
            return  # era un clic
        arr["etiqueta"].destroy()
        self.configure(cursor="")
        x, y = ev.x_root, ev.y_root
        dentro = (self.winfo_rootx() <= x < self.winfo_rootx() + self.winfo_width()
                  and self.winfo_rooty() <= y < self.winfo_rooty() + self.winfo_height())
        if not dentro:  # soltado en el baúl mismo: nada
            self.avisar_a_la_suite({**baul.para_soltar(arr["archivo"]), "x": x, "y": y})

    def avisar_a_la_suite(self, aviso):
        try:
            self.suite.write(json.dumps(aviso) + "\n")
            self.suite.flush()
        except (OSError, ValueError):
            pass  # la suite se está cerrando

    # ---------- Ponerse al día ----------
    def _vigilar(self):
        """Cada poco, si el tablón ha guardado algo, se vuelve a leer el baúl. Si algo
        falla, se apunta en baul.log y se sigue: el baúl no puede quedarse parado."""
        try:
            if baul.firma() != self.firma:
                self.releer()
        except Exception:  # cualquier cosa: que se vea en el registro, y a la próxima
            _apuntar_fallo()
            self.firma = None
        finally:
            self.after(1500, self._vigilar)

    def releer(self):
        # La firma, ANTES de leer: si el tablón cambia mientras se lee (al borrar algo, el
        # tablón avisa al baúl justo entonces), la firma ya no coincidirá y se volverá a
        # leer a la próxima vuelta. Apuntada después, ese cambio se perdía y la vista se
        # quedaba vieja (algo borrado de un escritorio seguía saliendo en él).
        self.firma = baul.firma()
        archivos = baul.todos()  # se pone al día con el tablón (y puede guardar cosas)
        if archivos is None:  # el tablón no se ha podido leer: a la próxima vuelta
            self.firma = None
            return
        if self.escritorio is not None:
            actuales = dict(baul.escritorios())
            if self.escritorio not in actuales:
                self.elegir_escritorio(None)  # lo han borrado: todos
            elif actuales[self.escritorio] != self.nombre_escritorio:
                self.nombre_escritorio = actuales[self.escritorio]  # le han cambiado el nombre
                self._rotular_escritorio()
        if archivos != self.archivos:  # si nada ha cambiado, ni se repinta (ni se mueve)
            self.archivos = archivos
            self._pintar()


class Lector(tk.Toplevel):
    """Una nota en grande para leerla. Misma regla que en la tarjeta: con poco texto,
    letra grande; con mucho, más pequeña; y si ni así cabe, se baja con la rueda."""

    MAXIMO, MINIMO, RELLENO = 34, 13, 26

    def __init__(self, app, a):
        super().__init__(app)
        self.title("Nota")
        self.texto = a["texto"].strip()
        self.desplazable = False  # si ni con la letra más pequeña cabe (se baja con la rueda)
        color = a["color"] or COLOR_NOTA
        self.configure(bg=color)
        self.geometry(f"520x400+{app.winfo_rootx() + 60}+{max(0, app.winfo_rooty() - 420)}")
        self.minsize(260, 200)
        arriba = tk.Frame(self, bg=color, padx=14, pady=10)
        arriba.pack(fill="x")
        tk.Label(arriba, text=" · ".join(a["escritorios"]) or "En el baúl", bg=color, fg=TEXTO_NOTA,
                 font=(FUENTE, 9, "bold")).pack(side="left")
        Boton(arriba, "✕", self.destroy, padx=8, pady=2).pack(side="right")
        Boton(arriba, "Copiar texto", self.copiar, padx=10, pady=2).pack(side="right", padx=6)
        self.hoja = tk.Canvas(self, bg=color, highlightthickness=0)
        self.hoja.pack(fill="both", expand=True)
        self.hoja.bind("<Configure>", lambda _e: self._pintar())
        for rueda, paso in (("<Button-4>", -3), ("<Button-5>", 3)):
            self.hoja.bind(rueda, lambda _e, p=paso: self._bajar(p))
        self.hoja.bind("<MouseWheel>", lambda e: self._bajar(-3 if e.delta > 0 else 3))
        self.bind("<Escape>", lambda _e: self.destroy())
        self.focus_set()

    def _pintar(self):
        """Con la letra más grande que quepa; si ni con la más pequeña, entera y con rueda."""
        r = self.RELLENO
        ancho, alto = self.hoja.winfo_width() - 2 * r, self.hoja.winfo_height() - 2 * r
        if ancho < 20 or alto < 20:
            return
        fuente, lineas, cabe = letra_que_cabe(self.texto, ancho, alto, self.MAXIMO, self.MINIMO)
        if not cabe:
            lineas = envolver(self.texto, _Letra.de(self.MINIMO).medir, ancho)
        self.hoja.delete("all")
        self.hoja.create_text(r, r, text="\n".join(lineas), anchor="nw", font=fuente,
                              fill=TEXTO_NOTA, tags="texto")
        self.hoja.configure(scrollregion=(0, 0, ancho + 2 * r,
                                          len(lineas) * fuente.metrics("linespace") + 2 * r))
        self.letra, self.desplazable = fuente, not cabe

    def _bajar(self, pasos):
        if self.desplazable:
            self.hoja.yview_scroll(pasos, "units")
        return "break"  # que la rueda no mueva también la fila del baúl

    def copiar(self):
        self.clipboard_clear()
        self.clipboard_append(self.texto)


REGISTRO = AQUI / "baul.log"


def _apuntar_fallo():
    """El error de ahora, al final de baul.log (que no pase de unos 200 KB)."""
    try:
        if REGISTRO.exists() and REGISTRO.stat().st_size > 200_000:
            REGISTRO.unlink()
        with open(REGISTRO, "a", encoding="utf-8") as registro:
            registro.write(time.strftime("%Y-%m-%d %H:%M:%S ") + traceback.format_exc() + "\n")
    except OSError:
        pass


def _canal_de_la_suite():
    """Por donde se le avisa a la suite (None si no se está dentro de ella)."""
    numero = os.environ.get("IBERUS_AVISOS", "")
    try:
        return os.fdopen(int(numero), "w", encoding="utf-8")
    except (ValueError, OSError):
        return None


def usar_entorno_del_proyecto():
    """Si falta tkinterdnd2, vuelve a arrancar con el Python del .venv del proyecto."""
    if find_spec("tkinterdnd2") is not None:
        return
    carpeta = AQUI / ".venv"
    python = carpeta / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if python.exists() and Path(sys.prefix).resolve() != carpeta.resolve():
        os.execv(python, [str(python), str(AQUI / "interfaz.py"), *sys.argv[1:]])


if __name__ == "__main__":
    usar_entorno_del_proyecto()
    App().mainloop()
