"""Interfaz gráfica (tkinter) para sacar los mutuals de Instagram y de X.

A la izquierda está la lista de perfiles guardados (basedatos.py). Con
"＋ Añadir perfil" se abre una ventana para meter los .har y crear uno.
Cada perfil es una persona, con una pestaña por red. Al elegirlo en la lista se enseñan
sus mutuals de la red que se ve; con doble clic (o clic derecho) se edita.

La lógica de leer los HAR está en Funciones.py. Aquí solo va la parte
visual, así luego se puede cambiar por una web.

Uso: python interfaz.py
"""
import ctypes
import json
import os
import time
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import idioma  # lo primero: así todo lo que se crea después sale traducido
import basedatos
import Funciones as logica
import al_tablon
from idioma import t

# Arrastrar archivos: si no está tkinterdnd2, la ventana funciona igual sin ello
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    VentanaBase = TkinterDnD.Tk
except ImportError:
    DND_FILES, VentanaBase = None, tk.Tk

# ---------- Paleta (morado neón, a juego con el logo) ----------
FONDO = "#0c0a14"        # fondo de la ventana
SUPERFICIE = "#15111f"   # tarjetas y paneles
COLUMNA = "#100d19"      # columna izquierda de una herramienta: algo más oscura que el menú de la suite
SUPERFICIE2 = "#1d1729"  # filas alternas, campos
HOVER = "#2a2045"        # fila de la tabla bajo el ratón
ELEGIDA = "#3b2370"      # fila marcada con su casilla (para mandarla al tablón)
BORDE = "#2d2440"
TEXTO = "#f1edff"
GRIS = "#8f87a8"
ACENTO = "#8b3dff"        # botones principales, selección
ACENTO_HOVER = "#a160ff"
AVISO = "#ffb454"         # avisos de riesgo
# Tonos de morado para las tarjetas y el dibujo de los mutuals (oscuro -> lila -> índigo)
DEGRADADO = ["#4c1d95", "#7c3aed", "#a855f7", "#c084fc", "#818cf8"]
FUENTE = "Noto Sans"

# Las redes de un perfil, en el orden de las pestañas (su clave es la de la base de datos).
# Para añadir otra: aquí y en lo que va por red de este archivo (EN_LA_SUITE...),
# y cómo se leen sus listas, en Funciones.py
REDES = {"ig": "Instagram", "x": "X"}
ANCHO_PERFILES = 180   # la columna de los perfiles
PERFILES_DURA = 0.28   # segundos que tarda en subir o bajar
SIN_RED = {"ig": "Este perfil aún no tiene Instagram", "x": "Este perfil aún no tiene X"}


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


def _rectangulo_redondo(c, x1, y1, x2, y2, r, **kw):
    puntos = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
              x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(puntos, smooth=True, **kw)


def _pintar_zona(z, activa):
    """Dibuja el recuadro discontinuo de "suelta aquí tus .har"."""
    z.delete("all")
    w, h = z.winfo_width(), z.winfo_height()
    color = ACENTO if activa else BORDE
    relleno = "#1a1230" if activa else FONDO
    _rectangulo_redondo(z, 2, 2, w - 2, h - 2, 14, outline=color,
                        fill=relleno, dash=(6, 4), width=2)
    z.create_text(w / 2, h / 2 - 22, text="⇩", fill=ACENTO if activa else GRIS,
                  font=(FUENTE, 18))
    z.create_text(w / 2, h / 2 + 6, text=t("Suelta aquí tus archivos .har"),
                  fill=TEXTO, font=(FUENTE, 12, "bold"))
    z.create_text(w / 2, h / 2 + 28, text=t("o haz clic para elegirlos"),
                  fill=GRIS, font=(FUENTE, 9))


def _hars_soltados(widget, evento):
    """Rutas .har de lo que se ha arrastrado (las demás se ignoran)."""
    # splitlist separa bien rutas con espacios (vienen entre {llaves})
    rutas = [Path(r) for r in widget.tk.splitlist(evento.data)]
    return [r for r in rutas if r.suffix.lower() == ".har" and r.is_file()]


def _poner_estados(marco, estados):
    """En marco, una línea por lista con cómo está: {lista: estado} (ver Funciones), o None."""
    for w in marco.winfo_children():
        w.destroy()
    for lista, estado in (estados or {}).items():
        tk.Label(marco, text=logica.texto_estado(lista, estado), bg=FONDO, anchor="w", font=(FUENTE, 10),
                 fg={"completa": TEXTO, "incompleta": AVISO}.get(estado["estado"], GRIS)).pack(fill="x")
    if any(e["estado"] == "incompleta" for e in (estados or {}).values()):
        tk.Label(marco, text="Puede haber mutuals que no salgan.", bg=FONDO, fg=AVISO, anchor="w",
                 font=(FUENTE, 10)).pack(fill="x")
    if not marco.winfo_children():
        marco.configure(height=1)  # vacío no se encoge solo


def _campo(padre, variable, **kw):
    """Campo de texto oscuro con borde que se ilumina al escribir."""
    return tk.Entry(padre, textvariable=variable, bg=SUPERFICIE2, fg=TEXTO,
                    insertbackground=TEXTO, relief="flat", font=(FUENTE, 10),
                    highlightthickness=1, highlightbackground=BORDE,
                    highlightcolor=ACENTO, **kw)


PASOS_FUNDIDO = 8  # de 15 ms cada uno


def mezclar(a, b, cuanto):
    """El color entre a y b ("#rrggbb"): cuanto 0 es a y 1 es b."""
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - cuanto) + int(b[i:i + 2], 16) * cuanto):02x}"
                         for i in (1, 3, 5))


class Boton(tk.Label):
    """Botón plano con efecto al pasar el ratón (más bonito que tk.Button)."""

    def __init__(self, padre, texto, comando, principal=False, **kw):
        self._fundido = None  # el cambio de color que está en marcha
        self.normal = ACENTO if principal else SUPERFICIE2
        self.hover = ACENTO_HOVER if principal else BORDE
        super().__init__(padre, text=texto, bg=self.normal, fg=TEXTO, cursor="hand2",
                         font=(FUENTE, 10, "bold" if principal else "normal"),
                         padx=14, pady=7, **kw)
        self.comando = comando
        self.activo = True
        self.bind("<Enter>", lambda _e: self.activo and self._fundir(self.hover))
        self.bind("<Leave>", lambda _e: self._fundir(self.normal))
        self.bind("<Button-1>", lambda _e: self.activo and self.comando())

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

    def configure(self, cnf=None, **kw):
        if "bg" in kw:
            self._parar_fundido()
        # Permite usar state="disabled"/"normal" como en un botón normal
        if "state" in kw:
            self.activo = kw.pop("state") != "disabled"
            kw["fg"] = TEXTO if self.activo else GRIS
            kw["cursor"] = "hand2" if self.activo else "arrow"
        return super().configure(cnf, **kw)

    config = configure

    def cget(self, clave):
        if clave == "state":
            return "normal" if self.activo else "disabled"
        return super().cget(clave)


class App(VentanaBase):
    def __init__(self):
        super().__init__()
        self.title("Mutuals de Instagram")
        self.geometry("1000x780")
        self.minsize(860, 620)
        self.configure(bg=FONDO)

        self.bd = basedatos.BaseDatos()
        self.perfil_id = None      # perfil que se está viendo
        self.perfil_nombre = ""
        self.mutuals = []          # resultado
        self.viendo = "mutuals"    # la lista de la tabla: seguidores, seguidos o mutuals
        self.lista_vista = []      # sus usuarios, por orden alfabético
        self.ultimo = None         # último mutual clicado (para Ctrl+C)
        self.seguidores = set()
        self.seguidos = set()
        self.estados = None        # cómo está cada lista de lo que se ve (ver _estados)

        # Lo que puede pedir la suite (ver SUITE/incrustar.py): un perfil nuevo con las listas
        # que ha sacado REDES del perfil que se veía
        self.ordenes = {"nuevo_perfil": self._perfil_desde_redes}

        self._estilos()
        self._construir()
        self._activar_arrastrar()
        self.refrescar_perfiles()

        # Arreglo de los "píxeles negros" al maximizar (ver _al_redimensionar)
        self._espera_redibujo = None
        self.bind("<Configure>", self._al_redimensionar)

    # ---------- Aspecto ----------
    def _estilos(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=FONDO, foreground=TEXTO, font=(FUENTE, 10))
        s.configure("Treeview", background=SUPERFICIE, fieldbackground=SUPERFICIE,
                    foreground=TEXTO, rowheight=34, borderwidth=0, font=(FUENTE, 10))
        s.configure("Treeview.Heading", background=SUPERFICIE, foreground=GRIS,
                    borderwidth=0, relief="flat", font=(FUENTE, 9, "bold"), padding=(8, 8))
        s.map("Treeview.Heading", background=[("active", SUPERFICIE)])
        s.map("Treeview", background=[("selected", ACENTO)], foreground=[("selected", "white")])
        s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # sin borde
        # Lista de perfiles: igual que la tabla pero con filas más bajas
        s.configure("Perfiles.Treeview", rowheight=30, background=COLUMNA,
                    fieldbackground=COLUMNA)
        s.layout("Perfiles.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        # Barra de scroll fina y oscura
        s.configure("Vertical.TScrollbar", background=BORDE, troughcolor=SUPERFICIE,
                    borderwidth=0, arrowsize=9, relief="flat", gripcount=0,
                    bordercolor=SUPERFICIE, lightcolor="#3a3a4c", darkcolor="#3a3a4c")
        s.map("Vertical.TScrollbar", background=[("active", GRIS), ("!active", "#3a3a4c")])
        s.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"children": [
            ("Vertical.Scrollbar.thumb", {"expand": 1, "sticky": "nswe"})], "sticky": "ns"})])
        # Desplegable oscuro
        s.configure("TCombobox", fieldbackground=SUPERFICIE2, background=SUPERFICIE2,
                    foreground=TEXTO, arrowcolor=GRIS, bordercolor=BORDE,
                    lightcolor=SUPERFICIE2, darkcolor=SUPERFICIE2, padding=5)
        s.map("TCombobox", fieldbackground=[("readonly", SUPERFICIE2)],
              foreground=[("readonly", TEXTO)], selectbackground=[("readonly", SUPERFICIE2)],
              selectforeground=[("readonly", TEXTO)])
        self.option_add("*TCombobox*Listbox.background", SUPERFICIE2)
        self.option_add("*TCombobox*Listbox.foreground", TEXTO)
        self.option_add("*TCombobox*Listbox.selectBackground", ACENTO)
        self.option_add("*TCombobox*Listbox.font", (FUENTE, 10))

    # ---------- Widgets ----------
    def _construir(self):
        cuerpo = tk.Frame(self, bg=FONDO)
        cuerpo.pack(fill="both", expand=True)

        raiz = self.raiz = tk.Frame(cuerpo, bg=FONDO, padx=22, pady=16)
        raiz.pack(side="left", fill="both", expand=True)
        # La columna de los perfiles va por encima: plegada abajo, solo se ve su título
        # (PERFILES), que es el botón; al pulsarlo sube, y lo demás se aparta a la derecha
        self._construir_lateral(self)
        self.perfiles_visto = 0.0  # de 0 (plegada abajo) a 1 (desplegada)
        self._perfiles_pendiente = None
        self.bind("<Configure>", lambda _e: self._poner_perfiles(), add="+")

        # Cabecera
        cab = tk.Frame(raiz, bg=FONDO)
        cab.pack(fill="x")
        textos = tk.Frame(cab, bg=FONDO)
        textos.pack(side="left")
        tk.Label(textos, text="MUTUALS", bg=FONDO, fg=TEXTO,
                 font=(FUENTE_TITULO, 24, "bold")).pack(anchor="w")
        # El perfil que se ve y, debajo, su usuario en la red elegida
        self.lbl_perfil = tk.Label(textos, text="", bg=FONDO, fg=TEXTO, font=(FUENTE, 15, "bold"))
        self.lbl_perfil.pack(anchor="w")
        fila = tk.Frame(textos, bg=FONDO)
        fila.pack(anchor="w", pady=(2, 0))
        self.btn_cuenta = Boton(fila, "", self.abrir_cuenta)  # solo si se sabe (ver _rotular_perfil)
        self.btn_cuenta.configure(padx=10, pady=3)
        self.btn_cuenta.bind("<ButtonRelease-3>", self._menu_cuenta)
        # Guarda su sitio cuando no está, para que lo de debajo no salte
        tk.Frame(fila, bg=FONDO, width=1, height=self.btn_cuenta.winfo_reqheight()).pack(side="left")
        self.btn_rastrear = None
        if "IBERUS_AVISOS" in os.environ:  # dentro de la suite: lo busca su herramienta RASTREAR
            fila = tk.Frame(textos, bg=FONDO)
            fila.pack(anchor="w", pady=(4, 0))
            self.btn_rastrear = Boton(fila, "Rastrear usuario", self.rastrear, principal=True)
            self.btn_rastrear.configure(padx=10, pady=3)
            tk.Frame(fila, bg=FONDO, width=1, height=self.btn_rastrear.winfo_reqheight()).pack(side="left")
        if "IBERUS_AVISOS" in os.environ:  # dentro de la suite: su panel de redes
            self.btn_red_social = Boton(cab, "Abrir red social", self.abrir_red_social)
            self.btn_red_social.pack(side="right", anchor="n", pady=(4, 0))

        # Pestañas, una por red: se ve lo de esa red del perfil elegido
        barra = tk.Frame(raiz, bg=FONDO)
        barra.pack(fill="x", pady=(10, 0))
        self.pestanas = {}
        for red, texto in REDES.items():
            b = Boton(barra, texto, lambda r=red: self.elegir_red(r))
            b.pack(side="left", padx=(0, 6))
            self.pestanas[red] = b
        tk.Frame(raiz, bg=BORDE, height=1).pack(fill="x", pady=(8, 0))
        self.red = None

        # Tarjetas con los totales, que son también los botones para ver cada lista
        self.tarjetas = {}
        tarjetas = tk.Frame(raiz, bg=FONDO)
        tarjetas.pack(fill="x", pady=16)
        for col in range(3):
            tarjetas.columnconfigure(col, weight=1, uniform="t")
        self.n_seguidores = self._tarjeta(tarjetas, 0, "seguidores", "SEGUIDORES")
        self.n_seguidos = self._tarjeta(tarjetas, 1, "seguidos", "SEGUIDOS")
        self.n_mutuals = self._tarjeta(tarjetas, 2, "mutuals", "MUTUALS")
        self._pintar_tarjetas()

        # Cómo está cada lista de lo que se ve: completa, incompleta o sin comprobar
        self.fila_estados = tk.Frame(raiz, bg=FONDO)
        self.fila_estados.pack(fill="x")

        # Buscador
        busq = tk.Frame(raiz, bg=FONDO)
        busq.pack(fill="x", pady=(0, 8))
        self.filtro = tk.StringVar()
        self.filtro.trace_add("write", lambda *_: self.mostrar())
        buscador = _campo(busq, self.filtro)
        buscador.pack(side="left", fill="x", expand=True, ipady=7)
        ayuda = tk.Label(buscador, text="  Buscar usuario…", bg=SUPERFICIE2, fg=GRIS,
                         font=(FUENTE, 10), cursor="xterm")
        ayuda.place(x=2, rely=0.5, anchor="w")
        ayuda.bind("<Button-1>", lambda _e: buscador.focus_set())
        # El texto de ayuda desaparece en cuanto escribes algo
        self.filtro.trace_add("write", lambda *_: ayuda.place_forget() if self.filtro.get()
                              else ayuda.place(x=2, rely=0.5, anchor="w"))
        self.lbl_resultados = tk.Label(busq, text="", bg=FONDO, fg=GRIS, font=(FUENTE, 9))
        self.lbl_resultados.pack(side="left", padx=(10, 0))

        # Abajo
        abajo = tk.Frame(raiz, bg=FONDO)
        abajo.pack(side="bottom", fill="x", pady=(12, 0))
        Boton(abajo, "Guardar en el escritorio", self.guardar, principal=True).pack(side="right")
        self.btn_panel = None  # solo si está el tablón; se activa al marcar a alguien
        if al_tablon.disponible():
            self.btn_panel = Boton(abajo, "Añadir al panel", self.anadir_al_panel)
            self.btn_panel.pack(side="right", padx=(0, 8))

        # Tabla
        marco = tk.Frame(raiz, bg=SUPERFICIE, highlightthickness=1, highlightbackground=BORDE)
        marco.pack(fill="both", expand=True)
        # selectmode="none": al hacer clic no se marca la fila
        self.tabla = ttk.Treeview(marco, columns=("elegir", "usuario"), show="headings",
                                  selectmode="none", cursor="hand2")
        # Casillas para elegir usuarios (la de la cabecera marca todos los que se ven)
        self.tabla.heading("elegir", text="☐", anchor="center", command=self._elegir_todos)
        self.tabla.column("elegir", width=44, minwidth=44, stretch=False, anchor="center")
        self.tabla.heading("usuario", text="USUARIO", anchor="w")
        self.tabla.column("usuario", anchor="w")
        self.tabla.tag_configure("par", background=SUPERFICIE)
        self.tabla.tag_configure("impar", background=SUPERFICIE2)
        self.tabla.tag_configure("hover", background=HOVER)
        self.tabla.tag_configure("elegida", background=ELEGIDA)
        self.elegidos = set()  # usuarios marcados con su casilla
        barra = ttk.Scrollbar(marco, orient="vertical", command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=barra.set)
        self.tabla.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=4)
        barra.pack(side="right", fill="y", padx=4, pady=6)

        self.fila_hover = None  # fila iluminada ahora mismo
        self.fila_pulsada = None  # fila donde se pulsó el ratón (para el clic)
        self.tabla.bind("<Motion>", self._hover)
        self.tabla.bind("<Leave>", lambda _e: self._iluminar(None))
        self.tabla.bind("<ButtonPress-1>", self._pulsar)
        self.tabla.bind("<ButtonRelease-1>", self.abrir_perfil)
        self.tabla.bind("<Control-c>", self.copiar_url)
        # Al soltar y no al pulsar: si no, el soltar puede caer encima del menú recién abierto
        self.tabla.bind("<ButtonRelease-3>", self._menu_usuario)

        self._construir_vacio(marco)

        self.elegir_red("ig")
        self._limpiar_perfil()

    def _construir_lateral(self, padre):
        """Columna de la izquierda con la lista de perfiles guardados."""
        lat = self.columna = tk.Frame(padre, bg=COLUMNA, width=ANCHO_PERFILES, padx=12, pady=12)
        lat.pack_propagate(False)  # que no cambie de ancho según lo que tenga dentro

        # Su título es el botón que la despliega y la pliega
        self.btn_perfiles = Boton(lat, "PERFILES", self.alternar_perfiles)
        self.btn_perfiles.configure(font=(FUENTE_TITULO, 9, "bold"), anchor="w", padx=8, pady=6)
        self.btn_perfiles.pack(fill="x")  # sin margen debajo: plegada, se lo quitaría de alto al botón
        # Abajo del todo, añadir; encima, editar y borrar (se empaqueta de abajo arriba)
        Boton(lat, "＋  Añadir perfil", self.nuevo_perfil,
              principal=True).pack(side="bottom", fill="x", pady=(6, 0))
        self.btn_borrar = Boton(lat, "Borrar perfil", self.borrar_perfil)
        self.btn_borrar.pack(side="bottom", fill="x", pady=(6, 0))
        self.btn_editar = Boton(lat, "Editar perfil", self.editar_perfil)
        self.btn_editar.pack(side="bottom", fill="x", pady=(6, 0))
        self.btn_tablon = None  # el perfil, como identidad: solo si está el tablón
        if al_tablon.disponible():
            self.btn_tablon = Boton(lat, "Llevar al Tablón", self.perfil_al_tablon)
            self.btn_tablon.pack(side="bottom", fill="x", pady=(12, 0))

        caja = tk.Frame(lat, bg=COLUMNA)
        caja.pack(fill="both", expand=True, pady=(10, 0))
        # show="" -> sin cabeceras: solo las filas "@nombre   nº mutuals"
        self.lista = ttk.Treeview(caja, columns=("nombre", "n"), show="",
                                  selectmode="browse", style="Perfiles.Treeview")
        self.lista.column("nombre", width=100, anchor="w")
        self.lista.column("n", width=50, anchor="e", stretch=False)
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<<TreeviewSelect>>", lambda _e: self._perfil_elegido())
        self.lista.bind("<Double-Button-1>", self._doble_clic)
        self.lista.bind("<ButtonRelease-3>", self._menu_perfil)
        self.lbl_vacio = tk.Label(caja, text="Aún no tienes perfiles.\nCrea el primero con\n\"＋ Añadir perfil\".",
                                  bg=COLUMNA, fg=GRIS, font=(FUENTE, 9), justify="center")

    def alternar_perfiles(self):
        """Despliega la columna hacia arriba (lo demás se aparta a la derecha) o la pliega."""
        desde, hasta = self.perfiles_visto, 0.0 if self.perfiles_visto > 0.5 else 1.0
        if self._perfiles_pendiente is not None:
            self.after_cancel(self._perfiles_pendiente)
        empieza = time.monotonic()

        def paso():
            parte = min(1, (time.monotonic() - empieza) / PERFILES_DURA)
            suave = parte * parte * (3 - 2 * parte)
            self.perfiles_visto = desde + (hasta - desde) * suave
            self._poner_perfiles()
            self._perfiles_pendiente = self.after(12, paso) if parte < 1 else None
        paso()

    def _poner_perfiles(self):
        """Plegada, abajo, asomando solo su título; desplegada, de arriba abajo. Lo de la
        derecha se aparta lo que ella ocupa."""
        visto = self.perfiles_visto
        alto = max(1, self.winfo_height())
        asoma = self.btn_perfiles.winfo_reqheight() + 2 * 12
        arriba = round((alto - asoma) * (1 - visto))
        self.columna.place(x=0, y=arriba, width=ANCHO_PERFILES, height=alto - arriba)
        self.columna.lift()
        self.raiz.pack_configure(padx=(22 + round(ANCHO_PERFILES * visto), 22))

    def _tarjeta(self, padre, col, lista, titulo):
        f = tk.Frame(padre, bg=SUPERFICIE, highlightthickness=1)
        f.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 0))
        tk.Frame(f, bg=ACENTO, height=3).pack(fill="x")
        dentro = tk.Frame(f, bg=SUPERFICIE, padx=14, pady=10)
        dentro.pack(fill="both")
        rotulo = tk.Label(dentro, text=titulo, bg=SUPERFICIE, fg=GRIS, font=(FUENTE, 8, "bold"))
        rotulo.pack(anchor="w")
        valor = tk.Label(dentro, text="–", bg=SUPERFICIE, fg=TEXTO,
                         font=(FUENTE, 26, "bold"))
        valor.pack(anchor="w")
        self.tarjetas[lista] = f, dentro, rotulo, valor
        for pieza in (f, *f.winfo_children(), rotulo, valor):
            pieza.configure(cursor="hand2")
            pieza.bind("<Button-1>", lambda _e: self.ver_lista(lista))
        f.bind("<Enter>", lambda _e: self._pintar_tarjetas(lista))
        f.bind("<Leave>", lambda e: getattr(e, "detail", "") != "NotifyInferior" and self._pintar_tarjetas())
        return valor

    def _pintar_tarjetas(self, raton=None):
        """La de la lista que se ve, encendida; y algo más clara la que tiene el ratón encima."""
        for lista, (f, dentro, rotulo, valor) in self.tarjetas.items():
            elegida = lista == self.viendo
            fondo = ELEGIDA if elegida else BORDE if lista == raton else SUPERFICIE
            for pieza in (f, dentro, rotulo, valor):
                pieza.configure(bg=fondo)
            borde = ACENTO if elegida else fondo
            f.configure(highlightbackground=borde, highlightcolor=borde)
            rotulo.configure(fg=TEXTO if elegida else GRIS)

    def ver_lista(self, lista):
        """Enseña en la tabla los seguidores, los seguidos o los mutuals."""
        if lista == self.viendo:
            return
        self.viendo, self.ultimo = lista, None
        self.elegidos.clear()  # los marcados eran de la otra lista
        self._pintar_tarjetas(lista)
        self._poner_lista()

    def _poner_lista(self):
        """Prepara los usuarios de la lista elegida y los enseña, desde el principio."""
        usuarios = getattr(self, self.viendo)
        self.lista_vista = usuarios if self.viendo == "mutuals" else sorted(usuarios, key=str.lower)
        self.mostrar()
        self.tabla.yview_moveto(0)

    # ---------- Dibujos ----------
    def _al_redimensionar(self, evento):
        """Repinta los textos cuando la ventana cambia de tamaño.

        En Wayland, al maximizar, tkinter mueve los textos de sitio pero no
        los vuelve a pintar y quedan bloques negros. Se espera a que termine
        de cambiar de tamaño (80 ms sin cambios) y se repintan todos.
        """
        if evento.widget is not self:
            return  # este evento salta también por cada widget de dentro
        if self._espera_redibujo:
            self.after_cancel(self._espera_redibujo)
        self._espera_redibujo = self.after(80, self._repintar, self)

    def _repintar(self, widget):
        """Fuerza que todos los textos (Label) de dentro de widget se repinten."""
        for hijo in widget.winfo_children():
            if isinstance(hijo, tk.Label):
                hijo.configure(text=hijo.cget("text"))  # volver a poner su texto lo repinta
            self._repintar(hijo)


    # ---------- Pestañas (redes) ----------
    # Cada pestaña -> cómo se llama esa red en el panel REDES SOCIALES de la suite (ver SITIOS
    # en REDES/navegador.py). Al añadir una pestaña, apuntarla también aquí
    EN_LA_SUITE = {"ig": "instagram", "x": "twitter"}

    def abrir_red_social(self):
        """Le pide a la suite que enseñe, en el panel lateral, la red de la pestaña que se ve."""
        aviso = {"abrir": "REDES", "orden": self.EN_LA_SUITE.get(self.red)}
        try:
            os.write(int(os.environ["IBERUS_AVISOS"]), (json.dumps(aviso) + "\n").encode())
        except (KeyError, ValueError, OSError):
            pass

    def elegir_red(self, red):
        """Enseña la pestaña de esa red ("ig" o "x"), con lo que tenga de ella el perfil."""
        if red == self.red:
            return
        self.red = red
        for otra, b in self.pestanas.items():  # la elegida, en morado
            b.normal, b.hover = (ACENTO, ACENTO_HOVER) if otra == red else (SUPERFICIE2, BORDE)
            b.configure(bg=b.normal)
        if self.perfil_id is not None:
            self.mostrar_perfil(self.perfil_id)
        else:
            self._rotular_perfil()

    # ---------- Perfiles ----------
    def refrescar_perfiles(self, elegir=None):
        """Vuelve a leer la lista de perfiles. Si se da elegir (un id), lo abre."""
        self.lista.delete(*self.lista.get_children())
        perfiles = self.bd.listar()
        for perfil_id, nombre, _fecha, n_mutuals in perfiles:
            # iid = id del perfil, así al elegir una fila sabemos cuál es
            self.lista.insert("", "end", iid=str(perfil_id), values=(nombre, n_mutuals))
        if perfiles:
            self.lbl_vacio.place_forget()
        else:
            self.lbl_vacio.place(relx=0.5, rely=0.25, anchor="center")
        if elegir is not None:
            self.lista.selection_set(str(elegir))
            self.lista.see(str(elegir))
            self.mostrar_perfil(elegir)

    def _perfil_elegido(self):
        sel = self.lista.selection()
        if sel and int(sel[0]) != self.perfil_id:
            self.mostrar_perfil(int(sel[0]))

    def mostrar_perfil(self, perfil_id):
        """Carga un perfil de la base de datos y enseña sus mutuals de la red que se ve."""
        datos = self.bd.cargar(perfil_id, self.red)
        if datos is None:
            return
        nombre, fecha, seguidores, seguidos = datos
        self.perfil_id, self.perfil_nombre = perfil_id, nombre
        self.cuentas = self.bd.cuentas(perfil_id)
        self._rotular_perfil()
        self.btn_editar.configure(state="normal")
        if self.btn_tablon is not None:
            self.btn_tablon.configure(state="normal")
        self.btn_borrar.configure(state="normal")
        self.filtro.set("")
        if fecha is None:
            self._vaciar()  # de esta red aún no tiene nada
        else:
            self._estados(self.bd.estados(perfil_id, self.red))
            self.resultado(seguidores, seguidos)

    def _limpiar_perfil(self):
        """Deja la parte derecha vacía (ningún perfil elegido)."""
        self.perfil_id, self.perfil_nombre, self.cuentas = None, "", {}
        self._rotular_perfil()
        self.btn_editar.configure(state="disabled")
        if self.btn_tablon is not None:
            self.btn_tablon.configure(state="disabled")
        self.btn_borrar.configure(state="disabled")
        self._vaciar()

    def _rotular_perfil(self):
        """Debajo del título: el nombre del perfil y su @usuario en la red que se ve."""
        self.lbl_perfil.configure(text=self.perfil_nombre or "")
        usuario = self.cuentas.get(self.red) if self.perfil_id is not None else None
        if usuario:
            self.btn_cuenta.configure(text=f"@{usuario}")
        for b in filter(None, (self.btn_cuenta, self.btn_rastrear)):
            b.pack(side="left") if usuario else b.pack_forget()

    def abrir_cuenta(self):
        """El perfil de esa persona en la red que se ve."""
        usuario = self.cuentas.get(self.red)
        if usuario:
            self.abrir_en_redes(f"{logica.BASES[self.red]}{usuario}/")

    def rastrear(self):
        """Su usuario, ya escrito en RASTREAR (sin empezar a buscar)."""
        usuario = self.cuentas.get(self.red)
        if usuario:
            self._avisar_suite({"abrir": "USUARIOS", "orden": "rastrear", "datos": {"usuario": usuario}})

    def _menu_cuenta(self, evento):
        """Clic derecho en el usuario del perfil: abrirlo o copiar su nombre."""
        m = self._menu_de(self.cuentas.get(self.red))
        m.tk_popup(evento.x_root, evento.y_root)
        return m

    def _menu_de(self, usuario):
        m = tk.Menu(self, tearoff=False, bg=SUPERFICIE, fg=TEXTO, bd=0, relief="flat",
                    activebackground=ACENTO, activeforeground=TEXTO, font=(FUENTE, 10))
        m.add_command(label="Abrir en Redes sociales",
                      command=lambda: self.abrir_en_redes(f"{logica.BASES[self.red]}{usuario}/"))
        m.add_command(label="Copiar nombre de usuario", command=lambda: self._copiar_texto(usuario))
        return m

    def _copiar_texto(self, texto):
        self.clipboard_clear()
        self.clipboard_append(texto)

    def cuenta(self):
        """Cómo se llama el perfil en la red que se ve (si no se sabe, el nombre del perfil)."""
        return self.cuentas.get(self.red) or self.perfil_nombre

    def _estados(self, estados):
        self.estados = estados  # {lista: estado} de lo que se ve, o None
        _poner_estados(self.fila_estados, estados)
        self.fila_estados.pack_configure(pady=(0, 10) if estados else 0)

    def _vaciar(self):
        self._estados(None)
        self.seguidores, self.seguidos, self.mutuals = set(), set(), []
        self.ultimo = None
        self.elegidos.clear()
        for tarjeta in (self.n_seguidores, self.n_seguidos, self.n_mutuals):
            tarjeta.configure(text="–")
        self._poner_lista()

    def nuevo_perfil(self, rutas=()):
        DialogoPerfil(self, rutas=rutas)

    def _perfil_desde_redes(self, datos):
        """La ventana de perfil nuevo con los .har que ha sacado REDES, su nombre y su cuenta
        de Instagram ya puestos (y en el sitio que diga la suite, si lo dice)."""
        dialogo = DialogoPerfil(self, rutas=datos.get("rutas", ()), centro=datos.get("centro"),
                                red=datos.get("red", "ig"))
        usuario = datos.get("usuario", "")
        if usuario and not self.bd.existe(usuario):
            dialogo.nombre.set(usuario)
        dialogo.usuarios[datos.get("red", "ig")].set(usuario)

    def editar_perfil(self):
        """Su ventana, con una pestaña por red, abierta por la que se está viendo."""
        if self.perfil_id is not None:
            DialogoPerfil(self, perfil_id=self.perfil_id)

    def _perfil_en(self, evento):
        """Elige el perfil que hay bajo el ratón. Devuelve si hay alguno."""
        fila = self.lista.identify_row(evento.y)
        if fila:
            self.lista.selection_set(fila)
            self._perfil_elegido()
        return bool(fila)

    def _doble_clic(self, evento):
        if self._perfil_en(evento):
            self.editar_perfil()

    def _menu_perfil(self, evento):
        if not self._perfil_en(evento):
            return None
        m = tk.Menu(self, tearoff=False, bg=SUPERFICIE, fg=TEXTO, bd=0, relief="flat",
                    activebackground=ACENTO, activeforeground=TEXTO, font=(FUENTE, 10))
        if self.btn_tablon is not None:
            m.add_command(label="Llevar al Tablón", command=self.perfil_al_tablon)
        m.add_command(label="Editar perfil", command=self.editar_perfil)
        m.add_command(label="Borrar perfil", command=self.borrar_perfil)
        m.tk_popup(evento.x_root, evento.y_root)
        return m

    def perfil_al_tablon(self):
        """Lleva el perfil elegido al tablón, como una identidad."""
        if self.perfil_id is not None:
            DialogoTablon(self, perfil=(self.perfil_nombre, dict(self.cuentas), {
                red: self.bd.estados(self.perfil_id, red) for red in REDES}))

    def borrar_perfil(self):
        if self.perfil_id is None:
            return
        if not messagebox.askyesno(
                "Borrar perfil",
                f"¿Borrar {self.perfil_nombre} y todo lo guardado de él?\n"
                "No se puede deshacer."):
            return
        self.bd.borrar(self.perfil_id)
        self._limpiar_perfil()
        self.refrescar_perfiles()

    # ---------- Acciones ----------
    def _activar_arrastrar(self):
        """Soltar .har en la ventana abre "Añadir perfil" con ellos ya puestos."""
        if DND_FILES is None:
            return
        self.drop_target_register(DND_FILES)
        self.dnd_bind("<<Drop>>", self._soltar)

    def _soltar(self, evento):
        hars = _hars_soltados(self, evento)
        if not hars:
            messagebox.showwarning("Eso no es un .har",
                                   "Arrastra archivos .har (capturas de la pestaña Red).")
            return
        self.nuevo_perfil(hars)

    def resultado(self, seguidores, seguidos):
        """Calcula los mutuals y los enseña en la ventana."""
        self.seguidores, self.seguidos = seguidores, seguidos
        self.ultimo = None
        self.elegidos.clear()  # otro perfil: no queda nadie marcado
        self.n_seguidores.configure(text=len(self.seguidores))
        self.n_seguidos.configure(text=len(self.seguidos))

        if not self.seguidores or not self.seguidos:
            self.mutuals = []
            self.n_mutuals.configure(text="–")
            self._poner_lista()
            messagebox.showwarning(
                "Falta una lista",
                "Una de las dos listas está vacía.\n"
                "Si usas .har: abre Seguidores y Seguidos y baja hasta el final "
                "antes de guardarlo.")
            return

        self.mutuals = sorted(self.seguidores & self.seguidos, key=str.lower)
        self.n_mutuals.configure(text=len(self.mutuals))
        self._poner_lista()

    def mostrar(self):
        """Rellena la tabla con los de la lista elegida que coinciden con el buscador."""
        self.tabla.delete(*self.tabla.get_children())
        self.fila_hover = self.fila_pulsada = None
        texto = self.filtro.get().lower().lstrip("@")
        filas = 0
        for nombre in self.lista_vista:
            if texto in nombre.lower():
                # iid = nombre sin @, así luego se saca su enlace
                self.tabla.insert("", "end", iid=nombre, values=(self._casilla(nombre), f"@{nombre}"),
                                  tags=(self._etiqueta(nombre, filas),))
                filas += 1
        self._casilla_cabecera()
        if texto and self.lista_vista:
            self.lbl_resultados.configure(text=f"{filas} de {len(self.lista_vista)}")
        else:
            self.lbl_resultados.configure(text="")

        # Tabla vacía: mensaje en el centro según el motivo
        if filas:
            self.vacio.place_forget()
            return
        if texto and self.lista_vista:
            titulo, sub = "Sin resultados", f"Nadie coincide con \"{texto}\""
        elif self.seguidores and self.seguidos:
            titulo, sub = "Sin mutuals", "Nadie de esta cuenta se sigue mutuamente"
        elif self.perfil_id is not None:
            titulo, sub = SIN_RED[self.red], "Edita el perfil para añadir sus listas"
        else:
            titulo, sub = "Aquí saldrán los mutuals", "Elige un perfil de la izquierda"
        self.lbl_vacio_titulo.configure(text=titulo)
        self.lbl_vacio_sub.configure(text=sub)
        if titulo in SIN_RED.values():
            self.btn_vacio.pack(pady=(12, 0))
        else:
            self.btn_vacio.pack_forget()
        self.vacio.place(relx=0.5, rely=0.45, anchor="center")

    def _construir_vacio(self, padre):
        """Mensaje que tapa la tabla cuando no hay nada que enseñar."""
        self.vacio = tk.Frame(padre, bg=SUPERFICIE)
        self.lbl_vacio_titulo = tk.Label(self.vacio, bg=SUPERFICIE, fg=TEXTO,
                                         font=(FUENTE, 12, "bold"))
        self.lbl_vacio_titulo.pack(pady=(0, 2))
        self.lbl_vacio_sub = tk.Label(self.vacio, bg=SUPERFICIE, fg=GRIS, font=(FUENTE, 9))
        self.lbl_vacio_sub.pack()
        self.btn_vacio = Boton(self.vacio, "Editar perfil", self.editar_perfil)

    def _color_fila(self, posicion):
        """Tag de fondo de una fila: alterna entre dos tonos."""
        return "par" if posicion % 2 == 0 else "impar"

    def _hover(self, evento):
        # Solo se ilumina si el ratón está sobre una fila (no en la cabecera)
        if self.tabla.identify_region(evento.x, evento.y) == "cell":
            self._iluminar(self.tabla.identify_row(evento.y) or None)
        else:
            self._iluminar(None)

    def _iluminar(self, fila):
        """Ilumina fila (o ninguna si es None) y apaga la anterior."""
        if fila == self.fila_hover:
            return
        if self.fila_hover and self.tabla.exists(self.fila_hover):
            # La anterior vuelve a su color normal
            posicion = self.tabla.index(self.fila_hover)
            self.tabla.item(self.fila_hover, tags=(self._etiqueta(self.fila_hover, posicion),))
        if fila and fila not in self.elegidos:  # las marcadas no cambian de color
            self.tabla.item(fila, tags=("hover",))
        self.fila_hover = fila

    def _fila_en(self, evento):
        """Nombre de la fila bajo el ratón, o None si está en la cabecera o vacío."""
        if self.tabla.identify_region(evento.x, evento.y) != "cell":
            return None
        return self.tabla.identify_row(evento.y) or None  # su iid es el nombre

    def _pulsar(self, evento):
        self.fila_pulsada = self._fila_en(evento)

    def abrir_perfil(self, evento):
        """Abre en el navegador el perfil del nombre clicado, en su red.

        Solo cuenta si se pulsó y se soltó en la misma fila. Así no se abre
        nada cuando se suelta el ratón aquí tras pulsar en otra ventana
        (por ejemplo, el botón "Crear perfil", que cierra su ventana al pulsar).
        """
        nombre = self._fila_en(evento)
        pulsada, self.fila_pulsada = self.fila_pulsada, None
        if nombre and nombre == pulsada:
            self.ultimo = nombre
            if self.tabla.identify_column(evento.x) == "#1":  # la casilla: marcar, no abrir
                self.elegir(nombre)
            else:
                self.abrir_en_redes(f"{logica.BASES[self.red]}{nombre}/")

    def abrir_en_redes(self, url):
        """En la suite: en el panel lateral, en la pestaña de su red (X o Instagram). Suelto,
        en el navegador de siempre."""
        aviso = {"abrir": "REDES", "orden": "ir", "datos": {"red": self.EN_LA_SUITE[self.red], "url": url}}
        if not self._avisar_suite(aviso):
            webbrowser.open(url)

    @staticmethod
    def _avisar_suite(aviso):
        """Le pide algo a la suite. Devuelve si se ha podido (suelto, sin ella, no)."""
        try:
            os.write(int(os.environ["IBERUS_AVISOS"]), (json.dumps(aviso) + "\n").encode())
            return True
        except (KeyError, ValueError, OSError):
            return False

    # ---------- Elegir usuarios (casillas) ----------
    def _casilla(self, nombre):
        return "☑" if nombre in self.elegidos else "☐"

    def _etiqueta(self, nombre, posicion):
        """Color de fondo de una fila: marcada, o alternando entre dos tonos."""
        return "elegida" if nombre in self.elegidos else self._color_fila(posicion)

    def _pintar_fila(self, nombre):
        if self.tabla.exists(nombre):
            posicion = self.tabla.index(nombre)
            self.tabla.item(nombre, values=(self._casilla(nombre), f"@{nombre}"),
                            tags=(self._etiqueta(nombre, posicion),))
        if nombre == self.fila_hover:
            self.fila_hover = None

    def _casilla_cabecera(self):
        filas = self.tabla.get_children()
        todas = bool(filas) and all(f in self.elegidos for f in filas)
        self.tabla.heading("elegir", text="☑" if todas else "☐")
        self._boton_panel()

    def _boton_panel(self):
        """"Añadir al panel", solo con alguien marcado (y diciendo cuántos)."""
        if self.btn_panel is None:
            return
        n = len(self._marcados())
        self.btn_panel.configure(text=f"Añadir al panel ({n})" if n else "Añadir al panel",
                                 state="normal" if n else "disabled")

    def _marcados(self):
        """Los usuarios marcados, en el orden de la lista."""
        return [n for n in self.lista_vista if n in self.elegidos]

    def elegir(self, nombre):
        """Marca o desmarca un usuario."""
        self.elegidos.symmetric_difference_update({nombre})
        self._pintar_fila(nombre)
        self._casilla_cabecera()

    def seleccionar_todo(self):
        """Marca a todos los de la lista que se ven (los que coinciden con el buscador)."""
        self.elegidos.update(self.tabla.get_children())
        for f in self.tabla.get_children():
            self._pintar_fila(f)
        self._casilla_cabecera()

    def quitar_seleccion(self):
        """Desmarca a todos (también a los que ahora no se ven por el buscador)."""
        marcados, self.elegidos = self.elegidos, set()
        for nombre in marcados:
            self._pintar_fila(nombre)
        self._casilla_cabecera()

    def _menu_usuario(self, evento):
        """Clic derecho en un usuario de la lista: abrirlo, copiar su nombre, seleccionar todo
        (o quitar la selección)."""
        usuario = self._fila_en(evento)
        if usuario is None:
            return None  # en la cabecera o donde no hay nadie: nada
        m = self._menu_de(usuario)
        m.add_separator()
        m.add_command(label="Seleccionar todo", command=self.seleccionar_todo)
        if self.elegidos:
            m.add_command(label="Quitar la selección", command=self.quitar_seleccion)
        m.tk_popup(evento.x_root, evento.y_root)
        return m

    def _elegir_todos(self):
        """La casilla de la cabecera: marca todos los que se ven (o los desmarca si ya lo están)."""
        filas = self.tabla.get_children()
        if all(f in self.elegidos for f in filas):
            self.elegidos.difference_update(filas)
        else:
            self.elegidos.update(filas)
        for f in filas:
            self._pintar_fila(f)
        self._casilla_cabecera()

    def anadir_al_panel(self):
        """Manda al tablón los usuarios marcados. Sin nadie marcado, no se puede (el botón
        está apagado; y si se llega aquí igual, se dice cómo marcar)."""
        marcados = self._marcados()
        if not marcados:
            messagebox.showinfo("Nada que añadir",
                                "Marca primero a quién añadir: su casilla, o clic derecho "
                                "→ Seleccionar todo.")
            return
        DialogoTablon(self, marcados)

    def copiar_url(self, _evento=None):
        """Copia el enlace del último nombre clicado."""
        if self.ultimo:
            self.clipboard_clear()
            self.clipboard_append(f"{logica.BASES[self.red]}{self.ultimo}/")

    def guardar(self):
        if not self.lista_vista:
            messagebox.showinfo("Nada que guardar", "Primero elige un perfil.")
            return
        fecha = datetime.now()
        ancho = max(len(n) for n in self.lista_vista) + 1
        lineas = [
            t(f"{self.viendo.upper()} DE {'INSTAGRAM' if self.red == 'ig' else 'X'}"),
            t(f"Generado el {fecha:%d/%m/%Y a las %H:%M}"),
        ]
        if self.perfil_nombre:
            lineas.append(t(f"Perfil: @{self.cuenta()}"))
        lineas += [
            "=" * 34,
            t(f"Seguidores: {len(self.seguidores)}"),
            t(f"Seguidos:   {len(self.seguidos)}"),
            t(f"Mutuals:    {len(self.mutuals)}"),
            "=" * 34,
            "",
        ]
        for i, nombre in enumerate(self.lista_vista, 1):
            usuario = f"@{nombre}"
            lineas.append(f"{i:>3}. {usuario:<{ancho}}  {logica.BASES[self.red]}{nombre}/")

        salida = logica.archivo_salida(fecha, self.viendo)
        salida.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        messagebox.showinfo("Guardado", f"Guardado en:\n{salida}")


class DialogoPerfil(tk.Toplevel):
    """Ventana para crear un perfil, o editarlo (perfil_id): su nombre y, en una pestaña por
    red, cómo se llama en ella y sus .har. Se guarda todo junto."""

    USUARIO_EN = {"ig": "USUARIO EN INSTAGRAM", "x": "USUARIO EN X"}

    def __init__(self, app, perfil_id=None, rutas=(), centro=None, red=None):
        """centro: (x, y) de la pantalla donde ponerla; si no, en medio de la principal.
        red: las listas vienen de REDES, ya de esa red: sin elegir red ni soltar archivos, y
        con un botón para añadirlas a un perfil que ya existe."""
        super().__init__(app)
        self.de_redes = red
        self.centro = centro
        self.app = app
        self.perfil_id = perfil_id
        nombre, cuentas = "", {}
        self.guardadas = {}  # red -> (seguidores, seguidos) que ya tenía
        self.estados_guardados = {}  # red -> cómo estaban
        if perfil_id is not None:
            cuentas = app.bd.cuentas(perfil_id)
            for red in REDES:
                nombre, fecha, seguidores, seguidos = app.bd.cargar(perfil_id, red)
                if fecha is not None:
                    self.guardadas[red] = seguidores, seguidos
                    self.estados_guardados[red] = app.bd.estados(perfil_id, red)
        self.archivos = {red: {} for red in REDES}  # red -> {.har cargado: sus cuentas (ver Funciones)}
        self.elegida = {}  # red -> la cuenta que se ha elegido, si los .har son de varias
        self.red = None

        titulo = "Nuevo perfil" if perfil_id is None else "Editar perfil"
        self.title(titulo)
        self.configure(bg=FONDO)
        self.resizable(False, False)
        self.transient(app)  # siempre encima de la ventana principal

        raiz = tk.Frame(self, bg=FONDO, padx=22, pady=18)
        raiz.pack(fill="both", expand=True)
        tk.Label(raiz, text=titulo, bg=FONDO, fg=TEXTO,
                 font=(FUENTE, 15, "bold")).pack(anchor="w", pady=(0, 12))

        # Nombre
        tk.Label(raiz, text="NOMBRE DEL PERFIL", bg=FONDO, fg=GRIS,
                 font=(FUENTE, 8, "bold")).pack(anchor="w")
        self.nombre = tk.StringVar(value=nombre)
        self.nombre.trace_add("write", lambda *_: self._actualizar())
        campo = _campo(raiz, self.nombre)
        campo.pack(fill="x", pady=(4, 16), ipady=6)
        campo.focus_set()

        # Una pestaña por red (de REDES ya se sabe cuál es: sin pestañas)
        barra = tk.Frame(raiz, bg=FONDO)
        self.pestanas = {}
        for red, texto in REDES.items():
            self.pestanas[red] = Boton(barra, texto, lambda r=red: self.elegir_red(r))
            self.pestanas[red].pack(side="left", padx=(0, 6))
        if not self.de_redes:
            barra.pack(fill="x")
            tk.Frame(raiz, bg=BORDE, height=1).pack(fill="x", pady=(8, 12))

        self.lbl_usuario = tk.Label(raiz, bg=FONDO, fg=GRIS, font=(FUENTE, 8, "bold"))
        self.lbl_usuario.pack(anchor="w")
        fila = tk.Frame(raiz, bg=FONDO)
        fila.pack(fill="x", pady=(4, 14))
        tk.Label(fila, text="@", bg=FONDO, fg=GRIS,
                 font=(FUENTE, 11, "bold")).pack(side="left")
        self.usuarios = {red: tk.StringVar(value=cuentas.get(red, "")) for red in REDES}
        for variable in self.usuarios.values():  # al escribirlo puede saberse de qué cuenta es
            variable.trace_add("write", lambda *_: self._actualizar())
        self.campo_usuario = _campo(fila, self.usuarios["ig"])
        self.campo_usuario.copiable = True  # con el clic derecho, sin marcarlo (ver SUITE/seleccion.py)
        self.campo_usuario.pack(side="left", fill="x", expand=True, padx=(4, 0), ipady=6)

        # Zona para soltar archivos (solo al añadir un perfil a mano)
        self.zona = tk.Canvas(raiz, height=108, highlightthickness=0, bg=FONDO, cursor="hand2")
        if not self.de_redes:
            self.zona.pack(fill="x")
        self.zona_activa = False
        self.zona.bind("<Configure>", lambda _e: _pintar_zona(self.zona, self.zona_activa))
        idioma.al_cambiar(lambda: _pintar_zona(self.zona, self.zona_activa))
        self.zona.bind("<Button-1>", lambda _e: self.elegir())
        self.zona.bind("<Enter>", lambda _e: self._resaltar_zona(True))
        self.zona.bind("<Leave>", lambda _e: self._resaltar_zona(False))

        fila = tk.Frame(raiz, bg=FONDO)
        if not self.de_redes:
            fila.pack(fill="x", pady=(6, 0))
        self.lbl_archivos = tk.Label(fila, bg=FONDO, fg=GRIS, font=(FUENTE, 9),
                                     anchor="w", wraplength=380, justify="left")
        self.lbl_archivos.pack(side="left", fill="x", expand=True)
        Boton(fila, "Quitar", self.quitar).pack(side="right")

        # Si los .har son de varias cuentas, de cuál es el perfil (solo sale entonces)
        self.fila_cuentas = tk.Frame(raiz, bg=FONDO)

        self.lbl_resumen = tk.Label(raiz, bg=FONDO, fg=TEXTO, font=(FUENTE, 10), anchor="w",
                                    justify="left", wraplength=440)
        self.lbl_resumen.pack(fill="x", pady=(10, 0))
        self.fila_estados = tk.Frame(raiz, bg=FONDO)  # cómo está cada lista (ver _poner_estados)
        self.fila_estados.pack(fill="x")

        botones = tk.Frame(raiz, bg=FONDO)
        botones.pack(fill="x", pady=(18, 0))
        self.btn_crear = Boton(botones, "Crear perfil" if perfil_id is None else "Guardar",
                               self.crear, principal=True)
        self.btn_crear.pack(side="right")
        Boton(botones, "Cancelar", self.destroy).pack(side="right", padx=6)
        if self.de_redes:
            Boton(botones, "Añadir a perfil ya existente", self.a_perfil_existente).pack(side="left")

        if DND_FILES is not None and not self.de_redes:
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._soltar)
            self.dnd_bind("<<DropEnter>>", lambda e: (self._resaltar_zona(True), e.action)[1])
            self.dnd_bind("<<DropLeave>>", lambda e: (self._resaltar_zona(False), e.action)[1])
        self.bind("<Escape>", lambda _e: self.destroy())

        self.elegir_red(self.de_redes or app.red)
        self.anadir(rutas)
        self._centrar()
        self._modal()

    def _centrar(self):
        """Coloca la ventana en medio de la principal (o donde diga centro)."""
        self.update_idletasks()
        if self.centro is not None:
            x, y = self.centro
            self.geometry(f"+{max(0, x - self.winfo_reqwidth() // 2)}+{max(0, y - self.winfo_reqheight() // 3)}")
            return
        x = self.app.winfo_rootx() + (self.app.winfo_width() - self.winfo_reqwidth()) // 2
        y = self.app.winfo_rooty() + (self.app.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def _modal(self, intentos=20):
        """Bloquea la ventana principal mientras esta está abierta."""
        try:
            self.grab_set()
        except tk.TclError:
            # Aún no se ve en pantalla: se vuelve a intentar en un momento
            if intentos:
                self.after(50, self._modal, intentos - 1)

    def _resaltar_zona(self, activa):
        self.zona_activa = activa
        _pintar_zona(self.zona, activa)

    def elegir(self):
        rutas = filedialog.askopenfilenames(
            parent=self,
            title="Elige los .har",
            initialdir=Path.home() / "Descargas",
            filetypes=[("Capturas HAR", "*.har"), ("Todos", "*")])
        self.anadir(rutas)

    def _soltar(self, evento):
        self._resaltar_zona(False)
        hars = _hars_soltados(self, evento)
        if not hars:
            messagebox.showwarning("Eso no es un .har",
                                   "Arrastra archivos .har (capturas de la pestaña Red).",
                                   parent=self)
            return
        self.anadir(hars)

    def elegir_red(self, red):
        """Enseña la pestaña de esa red. Lo que haya en las otras se queda como está."""
        self.red = red
        for otra, b in self.pestanas.items():
            b.normal, b.hover = (ACENTO, ACENTO_HOVER) if otra == red else (SUPERFICIE2, BORDE)
            b.configure(bg=b.normal)
        self.lbl_usuario.configure(text=self.USUARIO_EN[red])
        self.campo_usuario.configure(textvariable=self.usuarios[red])
        self._actualizar()

    @property
    def rutas(self):
        """Los .har cargados en la pestaña que se ve."""
        return list(self.archivos[self.red])

    def listas(self, red):
        """(seguidores, seguidos) de los .har cargados de esa red, todos juntos; vacías si son de
        varias cuentas y aún no se sabe de cuál es este perfil."""
        cuentas = self.cuentas(red)
        cuenta = self._cual(red, cuentas)
        if cuenta is None:
            return set(), set()
        return cuentas[cuenta]["seguidores"], cuentas[cuenta]["seguidos"]

    def estados(self, red):
        """{lista: su estado} de los .har cargados de esa red (o, sin ninguno, de lo que ya tenía
        guardado); None si no están las dos listas."""
        if not self.archivos[red]:
            return self.estados_guardados.get(red)
        cuentas = self.cuentas(red)
        cuenta = self._cual(red, cuentas)
        return cuentas[cuenta]["estados"] if cuenta is not None and all(self.listas(red)) else None

    def cuentas(self, red):
        """Las cuentas que hay en los .har cargados de esa red (ver Funciones.juntar)."""
        return logica.juntar(self.archivos[red].values())

    def _cual(self, red, cuentas):
        """De cuál es el perfil: la única que hay, la elegida o la del usuario que se ha escrito."""
        if len(cuentas) == 1:
            return next(iter(cuentas))
        if self.elegida.get(red) in cuentas:
            return self.elegida[red]
        usuario = basedatos.limpiar(self.usuarios[red].get()).lower()
        return next((c for c, d in cuentas.items() if usuario and usuario == d["nombre"]), None)

    def elegir_cuenta(self, cuenta):
        self.elegida[self.red] = cuenta
        nombre = self.cuentas(self.red)[cuenta]["nombre"]
        if nombre:
            self.usuarios[self.red].set(nombre)
        self._actualizar()

    def _poner_cuentas(self, cuentas, cual):
        """Un botón por cuenta, para elegir, si hay más de una."""
        for w in self.fila_cuentas.winfo_children():
            w.destroy()
        if len(cuentas) < 2:
            self.fila_cuentas.pack_forget()
            return
        tk.Label(self.fila_cuentas, text="Hay listas de varias cuentas y no se mezclan. ¿De cuál es este perfil?",
                 bg=FONDO, fg=AVISO, font=(FUENTE, 10), anchor="w", justify="left",
                 wraplength=440).pack(fill="x", pady=(0, 4))
        for cuenta, datos in cuentas.items():
            Boton(self.fila_cuentas, f"{logica.rotulo(cuenta, datos)}  ·  {len(datos['seguidores'])} seguidores · "
                  f"{len(datos['seguidos'])} seguidos", lambda c=cuenta: self.elegir_cuenta(c),
                  principal=cuenta == cual).pack(fill="x", pady=2)
        self.fila_cuentas.pack(fill="x", pady=(10, 0), before=self.lbl_resumen)

    def anadir(self, rutas):
        """Añade .har a los ya cargados (se van sumando). Cada uno va a la pestaña de la red
        de la que tenga listas, aunque se suelte en otra."""
        leidas = {}
        try:
            for ruta in map(Path, rutas):
                leidas[ruta] = logica.extraer_cuentas(ruta)
        except (ValueError, KeyError, TypeError, AttributeError, OSError) as e:
            messagebox.showerror("No es un HAR válido",
                                 f"No he podido leer los archivos:\n{e}\n\n"
                                 "Vuelve a guardarlo desde las DevTools "
                                 "(Red → Guardar todo como HAR).", parent=self)
            return
        destinos = set()
        for ruta, por_red in leidas.items():
            suyas = [red for red, cuentas in por_red.items() if cuentas] or [self.red]
            for red in suyas:
                self.archivos[red][ruta] = por_red[red]
            destinos.update(suyas)
        if destinos and self.red not in destinos:
            self.elegir_red(next(red for red in REDES if red in destinos))
        self._actualizar()

    def quitar(self):
        self.archivos[self.red] = {}
        self.elegida.pop(self.red, None)
        self._actualizar()

    def _actualizar(self):
        """Pone al día los textos y activa "Crear" solo si está todo listo."""
        if self.red is None:
            return  # aún se está construyendo
        rutas = self.rutas
        self.lbl_archivos.configure(text="   ".join(r.name for r in rutas), fg=TEXTO)

        cuentas = self.cuentas(self.red)
        cual = self._cual(self.red, cuentas)
        self._poner_cuentas(cuentas, cual)
        seguidores, seguidos = self.listas(self.red)
        cuantos = lambda a, b: (f"{len(a)} seguidores · {len(b)} seguidos"  # noqa: E731
                                f" · {len(a & b)} mutuals")
        if not rutas:
            guardada = self.guardadas.get(self.red)
            self.lbl_resumen.configure(
                text=f"Guardado: {cuantos(*guardada)}" if guardada else "", fg=GRIS)
        elif cuentas and cual is None:
            self.lbl_resumen.configure(text="")  # primero, elegir la cuenta
        elif seguidores and seguidos:
            self.lbl_resumen.configure(text=cuantos(seguidores, seguidos), fg=TEXTO)
        elif seguidores or seguidos:
            falta = "Seguidos" if seguidores else "Seguidores"
            self.lbl_resumen.configure(text=f"Falta el .har de {falta}", fg=AVISO)
        else:
            self.lbl_resumen.configure(
                text="No encuentro listas en estos archivos. ¿Bajaste hasta el final?",
                fg=AVISO)

        _poner_estados(self.fila_estados, self.estados(self.red))

        # En cada pestaña, cómo va: sin una de las listas (!), o con las dos y la peor de ellas:
        # incompleta (⚠), sin comprobar (?) o completas (✔)
        completas, a_medias = set(), set()
        for red, texto in REDES.items():
            if self.archivos[red]:
                (completas if all(self.listas(red)) else a_medias).add(red)
            marca = "  !" if red in a_medias else self._marca(self.estados(red))
            self.pestanas[red].configure(text=texto + marca)
        # Al crearlo hace falta al menos una red; editando, puede ser solo el nombre
        listo = (basedatos.limpiar(self.nombre.get()) and not a_medias
                 and (completas or self.perfil_id is not None))
        self.btn_crear.configure(state="normal" if listo else "disabled")

    @staticmethod
    def _marca(estados):
        cuales = {e["estado"] for e in (estados or {}).values()}
        return next((m for e, m in (("incompleta", "  ⚠"), ("sin_comprobar", "  ?"), ("completa", "  ✔"))
                     if e in cuales), "")

    def a_perfil_existente(self):
        """Elegir uno de los perfiles que ya hay y guardar en él estas listas."""
        perfiles = [(i, n) for i, n, _f, _m in self.app.bd.listar()]
        if not perfiles:
            messagebox.showinfo("Aún no tienes perfiles", "Crea uno con «Crear perfil».", parent=self)
            return
        ElegirPerfil(self, perfiles, self._guardar_en)

    def _guardar_en(self, perfil_id):
        red = self.red
        nombre = next(n for i, n, _f, _m in self.app.bd.listar() if i == perfil_id)  # el suyo, tal cual
        cuentas = dict(self.app.bd.cuentas(perfil_id))
        usuario = basedatos.limpiar(self.usuarios[red].get())
        if usuario:
            cuentas[red] = usuario
        self.app.bd.guardar_perfil(perfil_id, nombre, cuentas, {red: self.listas(red)},
                                   {red: self.estados(red)})
        self.destroy()
        if self.app.red != red:
            self.app.elegir_red(red)
        self.app.refrescar_perfiles(elegir=perfil_id)

    def crear(self):
        nombre = basedatos.limpiar(self.nombre.get())
        otro, perfil_id = self.app.bd.buscar(nombre), self.perfil_id
        if otro is not None and otro != perfil_id:
            if perfil_id is not None:
                messagebox.showwarning("Ese perfil ya existe",
                                       f"Ya tienes otro perfil llamado {nombre}.", parent=self)
                return
            if not messagebox.askyesno(
                    "Ese perfil ya existe",
                    f"Ya tienes un perfil llamado {nombre}.\n"
                    "¿Quieres añadirle estas listas?", parent=self):
                return
            perfil_id = otro
        listas = {red: self.listas(red) for red in REDES if self.archivos[red]}
        antes = self.app.bd.cuentas(perfil_id) if perfil_id is not None else {}
        cuentas = {}
        for red in REDES:
            usuario = basedatos.limpiar(self.usuarios[red].get())
            # Sin decirlo, se supone que se llama como el perfil (si puede ser un usuario)
            if not usuario and red in listas and red not in antes and " " not in nombre:
                usuario = nombre
            if usuario or self.perfil_id is not None:  # vacío, editando: lo ha borrado
                cuentas[red] = usuario
        perfil_id = self.app.bd.guardar_perfil(perfil_id, nombre, cuentas, listas,
                                               {red: self.estados(red) for red in listas})
        self.destroy()
        # Se queda a la vista una de las redes que se acaban de añadir
        if listas and self.app.red not in listas:
            self.app.elegir_red(self.red if self.red in listas else next(iter(listas)))
        self.app.refrescar_perfiles(elegir=perfil_id)


class ElegirPerfil(tk.Toplevel):
    """La lista de los perfiles que ya hay: al elegir uno, al_elegir(su id)."""

    def __init__(self, padre, perfiles, al_elegir):
        super().__init__(padre)
        self.al_elegir = al_elegir
        self.title("Añadir a perfil ya existente")
        self.configure(bg=FONDO)
        self.resizable(False, False)
        self.transient(padre)
        raiz = tk.Frame(self, bg=FONDO, padx=22, pady=18)
        raiz.pack(fill="both", expand=True)
        tk.Label(raiz, text="Añadir a perfil ya existente", bg=FONDO, fg=TEXTO,
                 font=(FUENTE, 15, "bold")).pack(anchor="w", pady=(0, 12))
        self.lista = tk.Listbox(raiz, bg=SUPERFICIE, fg=TEXTO, selectbackground=ACENTO,
                                selectforeground=TEXTO, highlightthickness=0, bd=0,
                                font=(FUENTE, 11), height=min(12, len(perfiles)), width=32,
                                activestyle="none")
        self.ids = []
        for perfil_id, nombre in perfiles:
            self.lista.insert("end", f"  {nombre}")
            self.ids.append(perfil_id)
        self.lista.pack(fill="both", expand=True)
        self.lista.selection_set(0)
        self.lista.bind("<Double-Button-1>", lambda _e: self.aceptar())
        botones = tk.Frame(raiz, bg=FONDO)
        botones.pack(fill="x", pady=(16, 0))
        Boton(botones, "Añadir", self.aceptar, principal=True).pack(side="right")
        Boton(botones, "Cancelar", self.destroy).pack(side="right", padx=6)
        self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<Return>", lambda _e: self.aceptar())
        self.update_idletasks()
        x = padre.winfo_rootx() + (padre.winfo_width() - self.winfo_reqwidth()) // 2
        y = padre.winfo_rooty() + 40
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.lista.focus_set()
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def aceptar(self):
        elegido = self.lista.curselection()
        if elegido:
            perfil_id = self.ids[elegido[0]]
            self.destroy()
            self.al_elegir(perfil_id)


class DialogoTablon(tk.Toplevel):
    """Elegir cómo mandar los usuarios al tablón (nota o personas) y a qué escritorio. Con un
    perfil, (nombre, cuentas, estados), va él como identidad: se eligen su nombre y el escritorio."""

    def __init__(self, app, usuarios=(), perfil=None):
        super().__init__(app)
        self.app = app
        self.usuarios, self.perfil = usuarios, perfil
        titulo = "Llevar al Tablón" if perfil else "Añadir al panel"
        self.title(titulo)
        self.configure(bg=FONDO)
        self.resizable(False, False)
        self.transient(app)

        raiz = tk.Frame(self, bg=FONDO, padx=22, pady=18)
        raiz.pack(fill="both", expand=True)
        tk.Label(raiz, text=titulo, bg=FONDO, fg=TEXTO,
                 font=(FUENTE, 15, "bold")).pack(anchor="w")
        tk.Label(raiz, text=perfil[0] if perfil else f"{len(usuarios)} usuarios marcados", bg=FONDO, fg=GRIS,
                 font=(FUENTE, 9)).pack(anchor="w", pady=(2, 16))

        self.como = tk.StringVar(value="personas")
        if perfil:
            self._elegir_nombre(raiz)
        else:
            self._elegir_como(raiz)

        # Dónde: un escritorio del tablón o uno nuevo
        tk.Label(raiz, text="ESCRITORIO DEL TABLÓN", bg=FONDO, fg=GRIS,
                 font=(FUENTE, 8, "bold")).pack(anchor="w")
        try:
            self.escritorios = al_tablon.escritorios()
        except Exception as error:  # la base de datos del tablón no se puede abrir
            self.escritorios = []
            messagebox.showerror("No se pudo abrir el tablón", str(error), parent=self)
        self.destino = ttk.Combobox(raiz, state="readonly", width=36,
                                    values=[n for _i, n in self.escritorios] + [idioma.pintar(t("＋ Nuevo escritorio"))])
        self.destino.current(0)
        self.destino.pack(fill="x", pady=(4, 0), ipady=4)
        if perfil:
            self._nombre_de_escritorio(raiz)

        botones = tk.Frame(raiz, bg=FONDO)
        botones.pack(fill="x", pady=(20, 0))
        Boton(botones, "Añadir", self.anadir, principal=True).pack(side="right")
        Boton(botones, "Cancelar", self.destroy).pack(side="right", padx=6)
        self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<Return>", lambda _e: self.anadir())

        self.update_idletasks()
        x = app.winfo_rootx() + (app.winfo_width() - self.winfo_reqwidth()) // 2
        y = app.winfo_rooty() + (app.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.after(50, self._modal)

    def _elegir_nombre(self, raiz):
        tk.Label(raiz, text="NOMBRE DE LA IDENTIDAD", bg=FONDO, fg=GRIS,
                 font=(FUENTE, 8, "bold")).pack(anchor="w")
        self.nombre = tk.StringVar(value=self.perfil[0])
        entrada = _campo(raiz, self.nombre)
        entrada.pack(fill="x", pady=(4, 16), ipady=6)
        entrada.select_range(0, "end")
        entrada.icursor("end")
        self.after(80, entrada.focus_force)  # con el nombre marcado: al escribir se cambia

    def _elegir_como(self, raiz):
        # Cómo: dos botones que se quedan marcados
        tk.Label(raiz, text="CÓMO", bg=FONDO, fg=GRIS, font=(FUENTE, 8, "bold")).pack(anchor="w")
        opciones = tk.Frame(raiz, bg=FONDO)
        opciones.pack(fill="x", pady=(4, 16))
        for valor, texto in (("nota", "📝  Una nota con la lista"),
                             ("personas", "👤  Una persona por usuario")):
            tk.Radiobutton(opciones, text=texto, variable=self.como, value=valor,
                           indicatoron=False, bg=SUPERFICIE2, fg=TEXTO, selectcolor=ACENTO,
                           activebackground=BORDE, activeforeground=TEXTO, relief="flat", bd=0,
                           font=(FUENTE, 10), padx=14, pady=10, cursor="hand2",
                           highlightthickness=0).pack(side="left", fill="x", expand=True,
                                                      padx=(0, 8 if valor == "nota" else 0))

    def _nombre_de_escritorio(self, raiz):
        """Con "Nuevo escritorio" elegido, un campo con su nombre: el que le pondría el tablón."""
        usados, n = {nombre for _i, nombre in self.escritorios}, 1
        while t(f"Escritorio {n}") in usados:
            n += 1
        self.nombre_nuevo = tk.StringVar(value=t(f"Escritorio {n}"))
        caja = tk.Frame(raiz, bg=FONDO)
        tk.Label(caja, text="NOMBRE DEL ESCRITORIO", bg=FONDO, fg=GRIS,
                 font=(FUENTE, 8, "bold")).pack(anchor="w")
        _campo(caja, self.nombre_nuevo).pack(fill="x", pady=(4, 0), ipady=6)

        def ver(_ev=None):
            if self.destino.current() >= len(self.escritorios):
                caja.pack(fill="x", pady=(16, 0), after=self.destino)
            else:
                caja.pack_forget()
        self.destino.bind("<<ComboboxSelected>>", ver)
        ver()

    def _modal(self):
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def _anadir_perfil(self):
        elegido, (nombre, cuentas, estados) = self.destino.current(), self.perfil
        nombre = self.nombre.get().strip() or nombre
        escritorio = self.nombre_nuevo.get().strip() or t("Escritorio")
        nuevo = elegido >= len(self.escritorios)
        try:
            al_tablon.anadir_perfil(
                nombre, cuentas, None if nuevo else self.escritorios[elegido][0], escritorio,
                {red: [t(logica.texto_estado(*uno)) for uno in suyos.items()]
                 for red, suyos in estados.items() if suyos})
        except Exception as error:
            messagebox.showerror("No se pudo añadir", str(error), parent=self)
            return
        self.destroy()
        destino = escritorio if nuevo else self.escritorios[elegido][1]
        messagebox.showinfo("Añadido al tablón", f"Identidad añadida a «{destino}»")

    def anadir(self):
        if self.perfil:
            return self._anadir_perfil()
        como, n = self.como.get(), len(self.usuarios)
        if como == "personas" and n > 60 and not messagebox.askyesno(
                "Muchas personas", f"¿Poner {n} personas en el tablón?", parent=self):
            return
        elegido = self.destino.current()
        nuevo = elegido >= len(self.escritorios)
        perfil = self.app.cuenta()
        rotulo, cada_uno = {"mutuals": ("Mutuals de @{}", "Mutual de @{}"),
                            "seguidores": ("Seguidores de @{}", "Seguidor de @{}"),
                            "seguidos": ("Seguidos por @{}", "Seguido por @{}")}[self.app.viendo]
        rotulo, cada_uno = (t(x.format(perfil)) if perfil else "" for x in (rotulo, cada_uno))
        nombre = rotulo or "Mutuals"
        # Con ellos va cómo está la lista de la que salen: los mutuals, de las dos. En la nota,
        # siempre; en cada persona, solo si no está completa
        estados = {lista: estado for lista, estado in (self.app.estados or {}).items()
                   if self.app.viendo in (lista, "mutuals")}
        lineas = [t(logica.texto_estado(*uno)) for uno in estados.items()
                  if como == "nota" or uno[1]["estado"] != "completa"]
        try:
            al_tablon.anadir(
                self.usuarios, como,
                tablon_id=None if nuevo else self.escritorios[elegido][0],
                nombre_nuevo=nombre,
                cabecera="\n".join(filter(None, [rotulo, *lineas])),
                detalle="\n".join(filter(None, [cada_uno, *lineas])))
        except Exception as error:
            messagebox.showerror("No se pudo añadir", str(error), parent=self)
            return
        destino = nombre if nuevo else self.escritorios[elegido][1]
        self.destroy()
        hecho = (f"Nota con {n} usuarios añadida a «{destino}»" if como == "nota"
                 else f"{n} personas añadidas a «{destino}»")
        messagebox.showinfo("Añadido al tablón", hecho)


if __name__ == "__main__":
    App().mainloop()
