"""Ver una base de datos importada: buscador por columnas, filas y "Al tablón".

Se puede abrir en una ventana (Visor) o en una columna a la derecha del
tablón (PanelBase). Las filas se cargan de 200 en 200 (las siguientes, al
bajar hasta el final), así una base con millones de filas se abre al momento. "Al tablón" convierte las filas
elegidas en personas.

Funciona también sola, sin el tablón:
    python visor_bases.py archivo.csv     (la importa y la abre)
    python visor_bases.py <id de la base>
"""
import idioma  # lo primero: así todo lo que se crea después sale traducido
import sys
import tkinter as tk
from tkinter import messagebox, ttk

import bases_de_datos
from bases_de_datos import numero
from estilo import ACENTO, BORDE, FONDO, FUENTE, GRIS, SUPERFICIE, SUPERFICIE2, TEXTO, Boton, campo

POR_TANDA = 200


class Buscador(tk.Frame):
    """Lo de dentro del visor: elegir tabla y columna, buscar, ver filas y "Al tablón".

    Lo usan la ventana (Visor) y el panel lateral del tablón (PanelBase).
    al_tablon(columnas, [filas]) se llama al pulsar "Al tablón" y devuelve cuántas
    personas ha creado; sin al_tablon, el botón no sale.
    estrecho=True lo coloca todo en columna, para el panel lateral.
    """

    def __init__(self, padre, bases, base, al_tablon=None, estrecho=False, fondo=FONDO):
        super().__init__(padre, bg=fondo)
        self.bases = bases
        self.base = base
        self.tabla = base["tablas"][0]
        self.al_tablon = al_tablon
        self.estrecho = estrecho
        self.fondo = fondo
        self.ultima = 0          # número de la última fila cargada (para cargar más)
        self.hay_mas = False     # si quedan filas por cargar al bajar hasta el final
        self.filas = {}          # fila de la vista -> sus valores
        self._espera = None
        _estilos(self)
        self._construir()
        self._rellenar_selector()
        idioma.al_cambiar(self._rellenar_selector)  # "Todas las columnas" en el idioma nuevo
        self.recargar()

    def _construir(self):
        fondo, estrecho = self.fondo, self.estrecho
        arriba = tk.Frame(self, bg=fondo)
        arriba.pack(fill="x", pady=(0, 10))
        colocar = {"fill": "x", "pady": (0, 6)} if estrecho else {"side": "left", "padx": (0, 10)}

        if len(self.base["tablas"]) > 1:  # un .db o un .sql pueden tener varias
            self.selector_tabla = ttk.Combobox(arriba, state="readonly", width=18,
                                               values=[t["nombre"] for t in self.base["tablas"]])
            self.selector_tabla.current(0)
            self.selector_tabla.pack(ipady=4, **colocar)
            self.selector_tabla.bind("<<ComboboxSelected>>", lambda _e: self._cambiar_tabla())

        # En qué columna buscar: "Todas las columnas" o una de la base
        self.selector = ttk.Combobox(arriba, state="readonly", width=22)
        self.selector.pack(ipady=4, **colocar)
        self.selector.bind("<<ComboboxSelected>>", lambda _e: self.recargar())

        self.buscar = tk.StringVar()
        entrada = campo(arriba, self.buscar)
        entrada.pack(fill="x", expand=True, ipady=6, **({} if estrecho else {"side": "left"}))
        entrada.focus_set()
        ayuda = tk.Label(entrada, text="  Buscar…", bg=SUPERFICIE2, fg=GRIS,
                         font=(FUENTE, 10), cursor="xterm")
        ayuda.place(x=2, rely=0.5, anchor="w")
        ayuda.bind("<Button-1>", lambda _e: entrada.focus_set())
        self.buscar.trace_add("write", lambda *_: (
            ayuda.place_forget() if self.buscar.get() else ayuda.place(x=2, rely=0.5, anchor="w"),
            self._buscar_en_un_momento()))
        entrada.bind("<Return>", lambda _e: self.recargar())
        self.lbl_total = tk.Label(arriba, bg=fondo, fg=GRIS, font=(FUENTE, 9), anchor="w")
        self.lbl_total.pack(**({"fill": "x", "pady": (6, 0)} if estrecho
                               else {"side": "left", "padx": (12, 0)}))

        # Abajo: llevar al tablón (antes que la tabla, para que no la tape)
        abajo = tk.Frame(self, bg=fondo)
        abajo.pack(side="bottom", fill="x", pady=(10, 0))
        if self.al_tablon:
            Boton(abajo, "Al tablón", self.llevar_al_tablon, principal=True).pack(side="right")
            self.lbl_aviso = tk.Label(self if estrecho else abajo, bg=fondo, fg=GRIS,
                                      font=(FUENTE, 9), justify="left", anchor="w",
                                      wraplength=360 if estrecho else 0,
                                      text="Elige filas (Ctrl o Mayús para varias) y llévalas "
                                           "al tablón como personas")
            if estrecho:
                self.lbl_aviso.pack(side="bottom", fill="x", pady=(8, 0))
            else:
                self.lbl_aviso.pack(side="right", padx=12)

        # Resultados, con barras para moverse en los dos sentidos
        marco = tk.Frame(self, bg=SUPERFICIE, highlightthickness=1, highlightbackground=BORDE)
        marco.pack(fill="both", expand=True)
        self.vista = ttk.Treeview(marco, show="headings", selectmode="extended",
                                  style="Base.Treeview")
        vertical = ttk.Scrollbar(marco, orient="vertical", command=self.vista.yview)
        horizontal = ttk.Scrollbar(marco, orient="horizontal", command=self.vista.xview)
        self.vista.configure(yscrollcommand=lambda a, b: self._al_desplazar(vertical, a, b),
                             xscrollcommand=horizontal.set)
        vertical.pack(side="right", fill="y")
        horizontal.pack(side="bottom", fill="x")
        self.vista.pack(fill="both", expand=True)
        if self.al_tablon:
            self.vista.bind("<Double-1>", lambda _e: self.llevar_al_tablon())

    def _al_desplazar(self, barra, primero, ultimo):
        """Al llegar abajo del todo, carga las siguientes filas."""
        barra.set(primero, ultimo)
        if self.hay_mas and float(ultimo) >= 0.98:
            self.hay_mas = False  # que no se cargue dos veces mientras tanto
            self.after_idle(self.cargar_mas)

    def _rellenar_selector(self):
        """Pone en el selector "Todas las columnas" y los nombres de las columnas."""
        elegida = max(self.selector.current(), 0)
        self.selector.configure(values=[idioma.pintar(idioma.t("Todas las columnas")), *self.tabla["columnas"]])
        self.selector.current(min(elegida, len(self.tabla["columnas"])))

    @property
    def columna(self):
        """Posición de la columna elegida (0, 1, 2...) o None si es "Todas"."""
        elegida = self.selector.current()
        return elegida - 1 if elegida > 0 else None

    # ---------- Cargar filas ----------
    def _cambiar_tabla(self):
        self.tabla = self.base["tablas"][self.selector_tabla.current()]
        self.selector.current(0)
        self._rellenar_selector()
        self.recargar()

    def _buscar_en_un_momento(self):
        """Busca cuando dejas de escribir (no con cada letra)."""
        if self._espera:
            self.after_cancel(self._espera)
        self._espera = self.after(350, self._buscar_ya)

    def _buscar_ya(self):
        self._espera = None
        self.recargar()

    def recargar(self):
        """Vacía la tabla y carga las primeras filas (con lo que haya en el buscador)."""
        if self._espera:  # si quedaba una búsqueda pendiente, ya no hace falta
            self.after_cancel(self._espera)
            self._espera = None
        columnas, columna = self.tabla["columnas"], self.columna
        self.vista.delete(*self.vista.get_children())
        claves = [str(i) for i in range(len(columnas))]
        # La columna en la que se busca, la primera: así se ve sin moverse a los lados
        orden = claves if columna is None else [str(columna)] + [c for c in claves if c != str(columna)]
        self.vista.configure(columns=claves, displaycolumns=orden)
        for i, nombre in enumerate(columnas):
            # Directo a Tk: los nombres de columna son datos y no se traducen
            self.vista.tk.call(self.vista._w, "heading", str(i), "-text", nombre, "-anchor", "w")
            ancho = 140 if self.estrecho else 160
            if i == columna:  # la de la búsqueda, más ancha
                ancho = 240
            self.vista.column(str(i), width=ancho, minwidth=60, stretch=False, anchor="w")
        self.filas.clear()
        self.ultima = 0
        total = self.bases.contar(self.tabla["id"], self.buscar.get(), columna)
        if total > bases_de_datos.MAX_CONTAR:
            texto = f"Más de {numero(bases_de_datos.MAX_CONTAR)} filas"
        elif self.buscar.get().strip() and not total:
            texto = "Ninguna fila coincide"
        else:
            texto = f"{numero(total)} filas"
        self.lbl_total.configure(text=texto)
        self.cargar_mas()

    def cargar_mas(self):
        filas = self.bases.filas(self.tabla["id"], self.buscar.get(), self.columna,
                                 self.ultima, POR_TANDA)
        ancho = len(self.tabla["columnas"])
        for n, valores in filas:
            valores = (valores + [""] * ancho)[:ancho]
            fila = self.vista.insert("", "end", values=[v.replace("\n", " ") for v in valores])
            self.filas[fila] = valores
            self.ultima = n
        self.hay_mas = len(filas) == POR_TANDA

    # ---------- Al tablón ----------
    def llevar_al_tablon(self):
        elegidas = [self.filas[f] for f in self.vista.selection() if f in self.filas]
        if not elegidas:
            self.lbl_aviso.configure(text="Primero elige alguna fila", fg=ACENTO)
            return
        if len(elegidas) > 50 and not messagebox.askyesno(
                "Muchas filas", f"¿Llevar {numero(len(elegidas))} filas al tablón?",
                parent=self.winfo_toplevel()):
            return
        hechas = self.al_tablon(self.tabla["columnas"], elegidas)
        if hechas:
            self.lbl_aviso.configure(text=f"✔ {hechas} al tablón", fg=TEXTO)
        else:
            self.lbl_aviso.configure(text="El escritorio de esta base ya no está abierto", fg=ACENTO)


def _estilos(widget):
    s = ttk.Style(widget)
    s.configure("Base.Treeview", background=SUPERFICIE, fieldbackground=SUPERFICIE,
                foreground=TEXTO, rowheight=26, borderwidth=0, font=(FUENTE, 9))
    s.map("Base.Treeview", background=[("selected", ACENTO)], foreground=[("selected", TEXTO)])
    s.layout("Base.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    s.configure("Base.Treeview.Heading", background=SUPERFICIE2, foreground=GRIS,
                borderwidth=0, font=(FUENTE, 8, "bold"))
    s.map("Base.Treeview.Heading", background=[("active", BORDE)])
    s.configure("TCombobox", fieldbackground=SUPERFICIE2, background=SUPERFICIE2,
                foreground=TEXTO, arrowcolor=TEXTO, bordercolor=BORDE, lightcolor=SUPERFICIE2,
                darkcolor=SUPERFICIE2, padding=(8, 2))
    s.map("TCombobox", fieldbackground=[("readonly", SUPERFICIE2)],
          foreground=[("readonly", TEXTO)], background=[("active", BORDE), ("readonly", SUPERFICIE2)],
          bordercolor=[("focus", ACENTO)], lightcolor=[("focus", SUPERFICIE2)],
          selectbackground=[("readonly", SUPERFICIE2)], selectforeground=[("readonly", TEXTO)])
    for barra in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        s.configure(barra, background=SUPERFICIE2, troughcolor=SUPERFICIE, bordercolor=SUPERFICIE,
                    lightcolor=SUPERFICIE2, darkcolor=SUPERFICIE2, arrowcolor=GRIS)
        s.map(barra, background=[("active", BORDE)])
    # La lista que se despliega del selector
    widget.option_add("*TCombobox*Listbox.background", SUPERFICIE2)
    widget.option_add("*TCombobox*Listbox.foreground", TEXTO)
    widget.option_add("*TCombobox*Listbox.selectBackground", ACENTO)
    widget.option_add("*TCombobox*Listbox.font", (FUENTE, 10))


def _detalle(base):
    """"CSV  ·  1.000 filas" o "SQL  ·  3 tablas"."""
    if len(base["tablas"]) > 1:
        return f"{base['formato'].upper()}  ·  {len(base['tablas'])} tablas"
    return f"{base['formato'].upper()}  ·  {numero(base['tablas'][0]['filas'])} filas"


class Visor(tk.Toplevel):
    """Ventana con una base de datos: su nombre arriba y el buscador."""

    def __init__(self, padre, bases, base_id, al_tablon=None):
        super().__init__(padre)
        base = bases.base(base_id)
        self.title(base["nombre"])
        self.configure(bg=FONDO)
        self.geometry("1100x700")
        self.minsize(700, 420)
        raiz = tk.Frame(self, bg=FONDO, padx=22, pady=16)
        raiz.pack(fill="both", expand=True)
        tk.Label(raiz, text=base["nombre"], bg=FONDO, fg=TEXTO, anchor="w",
                 font=(FUENTE, 18, "bold")).pack(fill="x")
        tk.Label(raiz, text=_detalle(base), bg=FONDO, fg=GRIS, anchor="w",
                 font=(FUENTE, 9)).pack(fill="x", pady=(0, 12))
        self.buscador = Buscador(raiz, bases, base, al_tablon)
        self.buscador.pack(fill="both", expand=True)


class PanelBase(tk.Frame):
    """Columna a la derecha del tablón con el buscador de una base de datos."""

    ANCHO = 420

    def __init__(self, padre, bases, base_id, al_tablon=None, al_cerrar=None):
        super().__init__(padre, bg=SUPERFICIE, width=self.ANCHO, padx=16, pady=14,
                         highlightthickness=1, highlightbackground=BORDE)
        self.pack_propagate(False)  # siempre el mismo ancho
        base = bases.base(base_id)
        self.base_id = base_id
        cabecera = tk.Frame(self, bg=SUPERFICIE)
        cabecera.pack(fill="x")
        Boton(cabecera, "✕", al_cerrar or self.destroy, padx=8, pady=2).pack(side="right",
                                                                             anchor="n")
        tk.Label(cabecera, text=base["nombre"], bg=SUPERFICIE, fg=TEXTO, anchor="w",
                 justify="left", wraplength=self.ANCHO - 90,
                 font=(FUENTE, 13, "bold")).pack(fill="x")
        tk.Label(self, text=_detalle(base), bg=SUPERFICIE, fg=GRIS, anchor="w",
                 font=(FUENTE, 9)).pack(fill="x", pady=(2, 12))
        self.buscador = Buscador(self, bases, base, al_tablon, estrecho=True, fondo=SUPERFICIE)
        self.buscador.pack(fill="both", expand=True)


def texto_persona(columnas, valores):
    """Texto de la tarjeta de persona: el nombre arriba y los demás datos debajo."""
    datos = {c: v.strip() for c, v in zip(columnas, valores) if v and v.strip()}
    clave = _columna_nombre(list(datos))
    if clave:
        nombre = datos.pop(clave)
        apellido = next((c for c in datos if _parecido(c, APELLIDOS)), None)
        if apellido and _parecido(clave, ("nombre", "first", "name", "nom", "vorname")):
            nombre += " " + datos.pop(apellido)
    else:
        nombre = ""
    lineas = [nombre] + [f"{c}: {v[:200]}" for c, v in datos.items()]
    return "\n".join(lineas)


# De más a menos claro: lo primero que se encuentre es el nombre de la persona
NOMBRES = ("nombre completo", "full_name", "fullname", "full name", "nombre", "first_name",
           "firstname", "name", "nom", "vorname", "username", "usuario", "user", "login",
           "nick", "email", "correo", "mail")
APELLIDOS = ("apellido", "surname", "last_name", "lastname", "nachname", "nom de famille")


def _parecido(columna, palabras):
    columna = columna.lower()
    return any(p in columna for p in palabras)


def _columna_nombre(columnas):
    for palabra in NOMBRES:
        for c in columnas:
            if palabra in c.lower() and not _parecido(c, APELLIDOS):
                return c
    return None


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__.split("Funciona también sola, sin el tablón:")[1])
        sys.exit()
    bases = bases_de_datos.Bases()
    if sys.argv[1].isdigit():
        base_id = int(sys.argv[1])
    else:
        print("Importando…")
        base_id = bases.por_origen(sys.argv[1]) or bases.importar(sys.argv[1])
    raiz = tk.Tk()
    raiz.withdraw()
    ventana = Visor(raiz, bases, base_id)
    ventana.protocol("WM_DELETE_WINDOW", raiz.destroy)
    raiz.mainloop()
