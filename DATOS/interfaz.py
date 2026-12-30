"""DATOS: tablón de investigación.

Varios escritorios (a la izquierda). En cada uno sueltas imágenes y
archivos, los mueves, los conectas con flechas y dibujas encima.

Uso: python interfaz.py
"""
import os
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import idioma  # lo primero: así todo lo que se crea después sale traducido
import archivos
import basedatos
import guardar_y_cargar
from estilo import (ACENTO, BORDE, COLUMNA, COLORES, FONDO, FUENTE, FUENTE_TITULO, GRIS, SUPERFICIE,
                    TEXTO, Boton, menu, mostrar_menu, pedir_texto, repintar_textos)
import lienzo
from lienzo import Lienzo
from visor_bases import PanelBase

# Arrastrar archivos desde fuera: si no está tkinterdnd2, todo lo demás funciona
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    VentanaBase = TkinterDnD.Tk
except ImportError:
    DND_FILES, VentanaBase = None, tk.Tk

ANIMACION = 0.18  # segundos que tarda en salir o irse el panel de la derecha

ANCHO_ESCRITORIOS = 180  # la columna de los escritorios
ESCRITORIOS_DURA = 0.28  # segundos que tarda en bajar o subir


class App(VentanaBase):
    def __init__(self):
        super().__init__()
        self.title("DATOS · Tablón de investigación")
        self.geometry("1280x800")
        self.minsize(900, 600)
        self.configure(bg=FONDO)

        self.bd = basedatos.BaseDatos()
        archivos.limpiar(self.bd.archivos_usados())  # copias que ya nadie usa

        self._estilos()
        self._construir()
        self._activar_arrastrar()
        idioma.al_cambiar(lambda: self.lienzo.redibujar())  # textos pintados en el tablón
        self._abrir_primero()

        self.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.bind_all("<Control-s>", lambda _e: self.guardar_tablon())
        if lienzo.Image is None:
            self.after(300, lambda: messagebox.showwarning(
                "Falta Pillow",
                "Sin Pillow las imágenes salen como archivos.\n"
                "Instálalo con: pip install -r requirements.txt"))
        # Si otra herramienta (Mutuals) añade algo al tablón, se enseña solo
        self._version_bd = self._version_externa()
        self.after(1000, self._vigilar_cambios)
        # Arreglo de los bloques negros al maximizar en Wayland
        self._espera_repintado = None
        self.bind("<Configure>", self._al_redimensionar, add="+")

    # ---------- Aspecto ----------
    def _estilos(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Tablones.Treeview", background=COLUMNA, fieldbackground=COLUMNA,
                    foreground=TEXTO, rowheight=32, borderwidth=0, font=(FUENTE, 10))
        s.map("Tablones.Treeview", background=[("selected", ACENTO)],
              foreground=[("selected", "white")])
        s.layout("Tablones.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    def _construir(self):
        """El tablón ocupa toda la ventana. Arriba, el título y la barra. La columna de los
        escritorios va por encima del tablón (sin moverlo): plegada abajo, solo se ve su
        título, ESCRITORIOS, que es el botón; al pulsarlo se despliega hacia arriba, y el
        título y la barra se apartan para dejarle sitio."""
        derecha = tk.Frame(self, bg=FONDO)
        derecha.place(x=0, y=0, relwidth=1, relheight=1)
        self.cabecera = tk.Frame(derecha, bg=FONDO)
        self.cabecera.pack(fill="x")
        # Mismo tamaño y sitio que el título de Mutuals: no salta al cambiar en la suite
        tk.Label(self.cabecera, text="TABLÓN", bg=FONDO, fg=TEXTO, font=(FUENTE_TITULO, 24, "bold"),
                 anchor="w").pack(fill="x", padx=22, pady=(16, 12))
        self._construir_barra(self.cabecera)
        self._construir_lateral()
        self.escritorios = 0.0  # cuánto está desplegada la columna: de 0 (plegada abajo) a 1
        self._escritorios_pendiente = None
        self.bind("<Configure>", lambda _e: self._poner_escritorios(), add="+")
        # El tablón y, a su derecha, el panel de una base de datos (si hay uno abierto)
        self.zona = tk.Frame(derecha, bg=FONDO)
        self.zona.pack(fill="both", expand=True)
        self.panel = None
        self.lienzo = Lienzo(self.zona, self.bd, al_cambiar=self.actualizar_barra)
        self.lienzo.pack(side="left", fill="both", expand=True)
        self.lienzo.abrir_panel = self.abrir_panel_base
        self.lienzo.al_cambiar_tablon = self.cerrar_panel_base

    def _construir_lateral(self):
        lat = self.columna = tk.Frame(self, bg=COLUMNA, width=ANCHO_ESCRITORIOS, padx=12, pady=12)
        lat.pack_propagate(False)
        # Su título es el botón que la despliega y la pliega
        self.btn_escritorios = Boton(lat, "ESCRITORIOS", self.alternar_escritorios, padx=8, pady=6)
        self.btn_escritorios.configure(font=(FUENTE_TITULO, 9, "bold"), anchor="w")
        self.btn_escritorios.pack(fill="x")
        Boton(lat, "＋  Nuevo escritorio", self.nuevo_tablon,
              principal=True).pack(fill="x", pady=(8, 12))

        Boton(lat, "Cargar desde archivo…", self.cargar_tablon).pack(
            side="bottom", fill="x", pady=(6, 0))
        Boton(lat, "Guardar en archivo…", self.guardar_tablon).pack(
            side="bottom", fill="x", pady=(6, 0))

        abajo = tk.Frame(lat, bg=COLUMNA)
        abajo.pack(side="bottom", fill="x")
        # padx pequeño: con la columna estrecha, si no, "Borrar" no cabe
        Boton(abajo, "Renombrar", self.renombrar_tablon, padx=4).pack(side="left", fill="x",
                                                                      expand=True)
        Boton(abajo, "Borrar", self.borrar_tablon, padx=4).pack(side="left", fill="x", expand=True,
                                                                padx=(6, 0))

        self.lista = ttk.Treeview(lat, columns=("nombre",), show="", selectmode="browse",
                                  style="Tablones.Treeview")
        self.lista.pack(fill="both", expand=True, pady=(0, 12))
        self.lista.bind("<<TreeviewSelect>>", lambda _e: self._tablon_elegido())
        self.lista.bind("<Double-1>", lambda _e: self.renombrar_tablon())
        self.lista.bind("<ButtonRelease-3>", self._menu_tablon)

    # ---------- La columna de los escritorios ----------
    def alternar_escritorios(self):
        """Despliega la columna hacia arriba (el título y la barra se apartan) o la pliega."""
        desde, hasta = self.escritorios, 0.0 if self.escritorios > 0.5 else 1.0
        if self._escritorios_pendiente is not None:
            self.after_cancel(self._escritorios_pendiente)
        empieza = time.monotonic()

        def paso():
            parte = min(1, (time.monotonic() - empieza) / ESCRITORIOS_DURA)
            suave = parte * parte * (3 - 2 * parte)
            self.escritorios = desde + (hasta - desde) * suave
            self._poner_escritorios()
            self._escritorios_pendiente = self.after(12, paso) if parte < 1 else None
        paso()

    def _poner_escritorios(self):
        """Coloca la columna: plegada, abajo, asomando solo su título; desplegada, de arriba
        abajo. Lo de arriba (el título y la barra) se aparta lo que ella ocupa."""
        visto = self.escritorios
        alto = max(1, self.winfo_height())
        asoma = self.btn_escritorios.winfo_reqheight() + 2 * 12  # el título, con su margen
        arriba = round((alto - asoma) * (1 - visto))
        self.columna.place(x=0, y=arriba, width=ANCHO_ESCRITORIOS, height=alto - arriba)
        self.columna.lift()
        self.cabecera.pack_configure(padx=(round(ANCHO_ESCRITORIOS * visto), 0))

    def _construir_barra(self, padre):
        barra = tk.Frame(padre, bg=SUPERFICIE, padx=10, pady=8)
        barra.pack(fill="x")

        # Herramientas
        self.botones = {}
        # (Conectar no tiene botón: lo son la flecha y la línea, más a la derecha)
        for herramienta, texto in (("mover", "Mover"), ("nota", "Nota"), ("persona", "Identidad"),
                                   ("dibujar", "Dibujar"), ("goma", "Goma")):
            b = Boton(barra, texto, lambda h=herramienta: self.lienzo.usar(h), padx=12, pady=6)
            b.pack(side="left", padx=(0, 4))
            self.botones[herramienta] = b

        self._separador(barra)

        # El color: solo el que se usa; al pulsarlo, un desplegable con todos
        self.muestra = tk.Canvas(barra, width=40, height=26, bg=SUPERFICIE, highlightthickness=0,
                                 cursor="hand2")
        self.muestra.pack(side="left", padx=1)
        self.muestra.bind("<Button-1>", lambda _e: self._menu_colores())

        self._separador(barra)

        # Flecha o línea: con uno marcado, clic en un elemento y luego en otro los une
        self.btn_flecha = Boton(barra, "→ Flecha", lambda: self.unir_con("flecha"),
                                padx=10, pady=6)
        self.btn_flecha.pack(side="left", padx=(0, 4))
        self.btn_linea = Boton(barra, "— Línea", lambda: self.unir_con("linea"),
                               padx=10, pady=6)
        self.btn_linea.pack(side="left")

        # A la derecha: limpiar, encuadrar, zoom, deshacer y rehacer
        self.btn_limpiar = Boton(barra, "Limpiar", self.limpiar_tablon, principal=True, padx=10, pady=6)
        self.btn_limpiar.pack(side="right", padx=(4, 0))
        Boton(barra, "Encuadrar", lambda: self.lienzo.ajustar_vista(),
              padx=10, pady=6).pack(side="right")
        self.lbl_zoom = tk.Label(barra, bg=SUPERFICIE, fg=GRIS, font=(FUENTE, 9), width=6)
        self.lbl_zoom.pack(side="right", padx=6)
        self.btn_rehacer = Boton(barra, "↷", lambda: self.lienzo.rehacer(), padx=10, pady=4)
        self.btn_rehacer.pack(side="right", padx=(4, 0))
        self.btn_deshacer = Boton(barra, "↶", lambda: self.lienzo.deshacer(), padx=10, pady=4)
        self.btn_deshacer.pack(side="right")

    def _separador(self, barra):
        tk.Frame(barra, bg=BORDE, width=1).pack(side="left", fill="y", padx=10)

    def unir_con(self, estilo):
        """Flecha o línea: cambia la conexión seleccionada (si hay una) y deja la herramienta
        de unir puesta. Si ya lo estaba con ese estilo, se quita (vuelve a Mover)."""
        lz = self.lienzo
        if lz.herramienta == "conectar" and lz.estilo == estilo:
            lz.usar("mover")
            return
        lz.poner_estilo(estilo)
        lz.usar("conectar")

    def _menu_colores(self):
        """Debajo del color, todos los que se pueden elegir (cada uno, con su color)."""
        lz = self.lienzo
        m = menu(self)
        for color in COLORES:
            marca = "  ✓" if color == lz.color else "    "
            m.add_command(label=f"  ⬤{marca}", foreground=color, activeforeground=color,
                          font=(FUENTE, 16), command=lambda c=color: lz.poner_color(c))
        mostrar_menu(m, self.muestra.winfo_rootx(),
                     self.muestra.winfo_rooty() + self.muestra.winfo_height())

    def actualizar_barra(self):
        """Pone la barra de arriba al día con lo que pasa en el tablón."""
        lz = self.lienzo
        for herramienta, boton in self.botones.items():
            boton.marcar(herramienta == lz.herramienta)
        m = self.muestra
        m.delete("all")
        m.create_oval(2, 2, 24, 24, outline=TEXTO, width=2)  # el anillo de siempre
        m.create_oval(6, 6, 20, 20, fill=lz.color, outline="")
        m.create_polygon(29, 11, 37, 11, 33, 16, fill=GRIS, outline="")  # ▾: se despliega
        uniendo = lz.herramienta == "conectar"
        self.btn_flecha.marcar(uniendo and lz.estilo == "flecha")
        self.btn_linea.marcar(uniendo and lz.estilo == "linea")
        self.btn_limpiar.habilitar(bool(lz.elementos or lz.trazos))
        self.btn_deshacer.habilitar(bool(lz.pasos_atras))
        self.btn_rehacer.habilitar(bool(lz.pasos_adelante))
        self.lbl_zoom.configure(text=f"{lz.zoom * 100:.0f} %")

    # ---------- Escritorios ----------
    def refrescar_tablones(self, elegir=None):
        """Vuelve a leer la lista de escritorios. Si se da elegir (un id), lo abre."""
        self.lista.delete(*self.lista.get_children())
        for t in self.bd.tablones():
            self.lista.insert("", "end", iid=str(t["id"]), values=(t["nombre"],))
        if elegir is not None:
            self.lista.selection_set(str(elegir))
            self.lista.see(str(elegir))
            if self.lienzo.tablon_id != elegir:
                self.lienzo.cargar(elegir)

    def _abrir_primero(self):
        """Abre el primer escritorio de la lista, o deja el tablón vacío si no hay."""
        tablones = self.bd.tablones()
        if tablones:
            self.refrescar_tablones(elegir=tablones[0]["id"])
        else:
            self.lienzo.vaciar()
            self.refrescar_tablones()

    def _tablon_elegido(self):
        sel = self.lista.selection()
        if sel and int(sel[0]) != self.lienzo.tablon_id:
            self.lienzo.cargar(int(sel[0]))

    def _nombre_libre(self):
        """"Escritorio N" con el primer número que no esté usado."""
        usados = {t["nombre"] for t in self.bd.tablones()}
        n = 1
        while idioma.t(f"Escritorio {n}") in usados:
            n += 1
        return idioma.t(f"Escritorio {n}")

    def nuevo_tablon(self):
        self.refrescar_tablones(elegir=self.bd.crear_tablon(self._nombre_libre()))

    def renombrar_tablon(self):
        tablon_id = self.lienzo.tablon_id
        if tablon_id is None:
            return
        actual = next(t["nombre"] for t in self.bd.tablones() if t["id"] == tablon_id)
        nombre = pedir_texto(self, "Nombre del escritorio", actual)
        if nombre:
            self.bd.renombrar_tablon(tablon_id, nombre)
            self.refrescar_tablones(elegir=tablon_id)

    def borrar_tablon(self):
        tablon_id = self.lienzo.tablon_id
        if tablon_id is None:
            return
        nombre = next(t["nombre"] for t in self.bd.tablones() if t["id"] == tablon_id)
        if not messagebox.askyesno("Borrar escritorio",
                                   f"¿Borrar \"{nombre}\" con todo lo que tiene?"):
            return
        lienzo.al_baul(self.bd)  # todo lo que tiene, al Baúl antes de borrarlo
        self.bd.borrar_tablon(tablon_id)
        self.lienzo.tablon_id = None  # ya no existe: que no intente guardar su vista
        self._abrir_primero()

    def limpiar_tablon(self):
        """Vacía el escritorio abierto (con deshacer vuelve)."""
        if messagebox.askyesno("Limpiar", "¿Estás seguro?", parent=self):
            self.lienzo.limpiar()

    def guardar_tablon(self):
        """Guarda el escritorio abierto en un archivo .escritorio que elige el usuario."""
        tablon_id = self.lienzo.tablon_id
        if tablon_id is None:
            return
        nombre = next(t["nombre"] for t in self.bd.tablones() if t["id"] == tablon_id)
        destino = filedialog.asksaveasfilename(
            parent=self, title="Guardar escritorio", initialfile=f"{nombre}.escritorio",
            defaultextension=".escritorio",
            filetypes=[("Escritorio", "*.escritorio"), ("Todos", "*")])
        if not destino:
            return
        self.lienzo.terminar_edicion()  # que entre la nota que se esté escribiendo
        self.lienzo.guardar_vista()
        try:
            ruta = guardar_y_cargar.guardar_escritorio(self.bd, tablon_id, destino)
        except OSError as error:
            messagebox.showerror("No se pudo guardar", str(error))
            return
        messagebox.showinfo("Guardado", f"\"{nombre}\" guardado en:\n{ruta}")

    def cargar_tablon(self):
        """Carga un archivo .escritorio como escritorio nuevo y lo abre."""
        origen = filedialog.askopenfilename(
            parent=self, title="Cargar escritorio",
            filetypes=[("Escritorio", "*.escritorio"), ("Todos", "*")])
        if not origen:
            return
        try:
            tablon_id = guardar_y_cargar.cargar_escritorio(self.bd, origen)
        except (OSError, ValueError) as error:
            messagebox.showerror("No se pudo cargar", str(error))
            return
        self.refrescar_tablones(elegir=tablon_id)

    def _menu_tablon(self, ev):
        fila = self.lista.identify_row(ev.y)
        if not fila:
            return
        self.lista.selection_set(fila)
        self._tablon_elegido()
        m = menu(self)
        m.add_command(label="Renombrar", command=self.renombrar_tablon)
        m.add_command(label="Guardar en archivo…", command=self.guardar_tablon)
        m.add_command(label="Borrar", command=self.borrar_tablon)
        mostrar_menu(m, ev.x_root, ev.y_root)

    # ---------- Cambios hechos desde fuera ----------
    def _version_externa(self):
        """Número que SQLite cambia cuando OTRA conexión escribe en la base de datos."""
        return self.bd.con.execute("PRAGMA data_version").fetchone()[0]

    def _vigilar_cambios(self):
        lz = self.lienzo
        version = self._version_externa()
        # Si estás escribiendo una nota o arrastrando algo, se espera a que termines
        if version != self._version_bd and lz.editor is None and lz.arrastre is None:
            self._version_bd = version
            # Otro programa ha cambiado el tablón (el Baúl ha borrado algo, por ejemplo):
            # deshacer volvería a una foto de antes de ese cambio y lo desharía también
            # (lo borrado en el Baúl volvería a salir). Mejor empezar de cero.
            lz.pasos_atras.clear()
            lz.pasos_adelante.clear()
            self.refrescar_tablones(elegir=lz.tablon_id)  # por si hay un escritorio nuevo
            if lz.tablon_id is None:
                self._abrir_primero()
            else:
                lz._recargar()
        self.after(1000, self._vigilar_cambios)

    # ---------- Panel de una base de datos ----------
    def abrir_panel_base(self, base_id, al_tablon):
        """Abre (o cambia) la columna de la derecha con el buscador de una base."""
        cambio = self.panel is not None  # ya hay uno abierto: se cambia sin más
        self._quitar_panel_base()
        panel = self.panel = PanelBase(self.zona, self.lienzo.bases, base_id, al_tablon,
                                       al_cerrar=self.cerrar_panel_base)
        if cambio:
            self._encajar_panel(panel)
        else:
            self._deslizar_panel(panel, 0, -panel.ANCHO, self._encajar_panel)
        return panel

    def cerrar_panel_base(self):
        if self.panel is not None:
            panel, self.panel = self.panel, None
            x = int(panel.place_info()["x"]) if panel.winfo_manager() == "place" else -panel.ANCHO
            panel.pack_forget()
            self._deslizar_panel(panel, x, 0, PanelBase.destroy)

    def _quitar_panel_base(self):
        """Sin animación, y también el que se estuviera yendo."""
        for w in self.zona.winfo_children():
            if isinstance(w, PanelBase):
                w.destroy()
        self.panel = None

    def _encajar_panel(self, panel):
        panel.pack(side="right", fill="y", before=self.lienzo)

    def _deslizar_panel(self, panel, desde, hasta, al_acabar):
        """Lo mueve por encima del tablón, desde su borde derecho; el tablón solo cambia de
        tamaño una vez, al acabar de abrirse o al empezar a cerrarse."""
        llevo, antes = 0, time.monotonic()
        panel.place(relx=1, x=desde, y=0, width=panel.ANCHO, relheight=1)
        panel.lift()

        def paso():
            nonlocal llevo, antes
            if not panel.winfo_exists() or (hasta and panel is not self.panel):
                return  # lo han quitado, o cerrado mientras se abría
            ahora = time.monotonic()
            # Como mucho 20 ms de una vez: si el tablón tarda en pintarse, no da un salto
            llevo, antes = llevo + min(ahora - antes, 0.02), ahora
            parte = min(1, llevo / ANIMACION)
            panel.place_configure(x=round(hasta + (desde - hasta) * (1 - parte) ** 3))
            if parte < 1:
                self.after(12, paso)
            else:
                al_acabar(panel)
        paso()

    # ---------- Soltar archivos ----------
    def _activar_arrastrar(self):
        if DND_FILES is None:
            return
        self.lienzo.drop_target_register(DND_FILES)
        self.lienzo.dnd_bind("<<DropEnter>>", self._entra_arrastre)
        self.lienzo.dnd_bind("<<DropLeave>>", self._sale_arrastre)
        self.lienzo.dnd_bind("<<Drop>>", self._soltar)

    def _entra_arrastre(self, ev):
        """Marco morado alrededor del tablón mientras arrastras algo encima."""
        lz = self.lienzo
        lz.delete("soltando")
        lz.create_rectangle(3, 3, lz.winfo_width() - 3, lz.winfo_height() - 3, outline=ACENTO,
                            width=3, dash=(10, 6), tags="soltando")
        return ev.action

    def _sale_arrastre(self, ev):
        self.lienzo.delete("soltando")
        return ev.action

    def _soltar(self, ev):
        lz = self.lienzo
        lz.delete("soltando")
        rutas = lz.tk.splitlist(ev.data)  # separa bien rutas con espacios
        x, y = ev.x_root - lz.winfo_rootx(), ev.y_root - lz.winfo_rooty()
        lz.anadir_archivos(rutas, x, y)
        lz.focus_set()
        return ev.action

    # ---------- Ventana ----------
    def _al_redimensionar(self, evento):
        if evento.widget is not self:
            return
        if self._espera_repintado:
            self.after_cancel(self._espera_repintado)
        self._espera_repintado = self.after(80, repintar_textos, self)

    def cerrar(self):
        self.lienzo.terminar_edicion()
        self.lienzo.guardar_vista()
        self.lienzo.bases.cerrar()
        self.bd.cerrar()
        self.destroy()


def usar_entorno_del_proyecto():
    """Si falta alguna librería, vuelve a arrancar con el Python del .venv del proyecto.

    Así da igual con qué Python lo abras (por ejemplo, el botón ▶ de VS Code):
    si existe la carpeta .venv, se usa la suya, que tiene Pillow y tkinterdnd2.
    """
    if lienzo.Image is not None and DND_FILES is not None:
        return  # ya está todo
    carpeta = Path(__file__).resolve().with_name(".venv")
    python = carpeta / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    # sys.prefix es la carpeta del entorno con el que se está ejecutando
    if python.exists() and Path(sys.prefix).resolve() != carpeta.resolve():
        os.execv(python, [str(python), str(Path(__file__).resolve()), *sys.argv[1:]])


if __name__ == "__main__":
    usar_entorno_del_proyecto()
    App().mainloop()
