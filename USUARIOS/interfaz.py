"""RASTREAR (la carpeta se llama USUARIOS): en qué webs existe un nombre de usuario o está registrado un correo.

Uso: python interfaz.py
"""
import bisect
import json
import os
import queue
import re
import sys
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk
from urllib.parse import urlsplit

import idioma  # antes de crear ninguna ventana: así todo sale traducido
import al_tablon
import busqueda
import guardadas
from estilo import (ACENTO, BORDE, COLORES, FONDO, FUENTE, FUENTE_TITULO, GRIS, SUPERFICIE,
                    SUPERFICIE2, TEXTO, Boton, campo, menu, mostrar_menu)
from idioma import t

CORREO = re.compile(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,63}")
CATEGORIAS = {
    "adult": "Adultos", "community": "Comunidades", "creative": "Arte y diseño",
    "creator": "Creadores", "crm": "Empresas", "dating": "Citas", "dev": "Programación",
    "donation": "Donaciones", "email": "Correo", "entertainment": "Ocio", "finance": "Finanzas",
    "fitness": "Fitness", "gaming": "Videojuegos", "hosting": "Alojamiento web", "jobs": "Empleo",
    "learning": "Aprendizaje", "music": "Música", "news": "Noticias", "other": "Otras",
    "political": "Política", "shopping": "Compras", "social": "Redes sociales",
    "sports": "Deportes", "travel": "Viajes", "women_health": "Salud femenina"}
ESTADOS = {"si": ("SÍ", COLORES[2]), "no": ("NO", GRIS), "nose": ("NO SE SABE", COLORES[1])}


# Las que se abren en el panel de Redes sociales (los nombres, los de REDES/navegador.py)
REDES = {"instagram.com": "instagram", "x.com": "twitter", "twitter.com": "twitter",
         "linkedin.com": "linkedin", "youtube.com": "youtube"}


def avisar_suite(aviso):
    """Le cuenta algo a la suite. Devuelve si se ha podido (suelto, sin ella, no)."""
    try:
        os.write(int(os.environ["IBERUS_AVISOS"]), (json.dumps(aviso) + "\n").encode())
        return True
    except (KeyError, ValueError, OSError):
        return False


def abrir_en_la_suite(url):
    """En el panel lateral: en su red si es de una de ellas y, si no, en el Navegador. Devuelve
    si se ha podido (suelto, sin la suite, no)."""
    partes = urlsplit(url)
    sitio = ".".join((partes.hostname or "").lower().split(".")[-2:])
    red = REDES.get(sitio) if partes.scheme == "https" else None
    return avisar_suite({"abrir": "REDES" if red else "NAVEGADOR", "orden": "ir",
                         "datos": {"red": red, "url": url} if red else {"url": url}})


class Fila(tk.Frame):
    """Botones uno detrás de otro, que pasan a la línea siguiente cuando no caben."""
    HUECO = 6

    def __init__(self, padre):
        super().__init__(padre, bg=FONDO, height=1)
        self.bind("<Configure>", lambda _e: self.colocar())

    def colocar(self):
        x = y = alto = 0
        for b in self.winfo_children():
            ancho = b.winfo_reqwidth()
            if x and x + ancho > self.winfo_width():
                x, y = 0, y + alto + self.HUECO
            b.place(x=x, y=y)
            x, alto = x + ancho + self.HUECO, b.winfo_reqheight()
        if self.winfo_reqheight() != max(1, y + alto):
            self.configure(height=max(1, y + alto))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Rastrear")
        self.geometry("1100x760")
        self.minsize(860, 600)
        self.configure(bg=FONDO)
        self._estilos()
        raiz = tk.Frame(self, bg=FONDO, padx=22, pady=16)
        raiz.pack(fill="both", expand=True)
        titulo = tk.Frame(raiz, bg=FONDO)
        titulo.pack(fill="x")
        tk.Label(titulo, text="RASTREAR", bg=FONDO, fg=TEXTO,
                 font=(FUENTE_TITULO, 24, "bold")).pack(side="left")
        self.btn_guardadas = Boton(titulo, "Ver búsquedas", self.ver_guardadas)
        self.btn_guardadas.pack(side="right")
        self.hay_guardadas()
        modos = tk.Frame(raiz, bg=FONDO)
        modos.pack(fill="x", pady=(12, 8))
        self.btn_modo, self.pestanas = {}, {}
        for modo, texto in (("usuario", "Nombre de usuario"), ("correo", "Correo electrónico")):
            b = self.btn_modo[modo] = Boton(modos, texto, lambda m=modo: self.elegir_modo(m))
            b.pack(side="left", padx=(0, 6))
            self.pestanas[modo] = Pestana(raiz, modo, b)
        self.elegir_modo("usuario")
        self.ordenes = {"rastrear": self.rastrear}  # lo que puede pedir la suite (ver incrustar.py)

    def rastrear(self, datos):
        """Deja escrito el usuario que manda MUTUALS y todas las categorías encendidas. No busca."""
        self.elegir_modo("usuario")
        self.pestanas["usuario"].preparar(datos["usuario"])

    def hay_guardadas(self):
        """Sin ninguna guardada, el botón de verlas se queda apagado."""
        try:
            hay = bool(guardadas.lista())
        except Exception as error:  # estropeado: que lo demás funcione
            print(f"Sin búsquedas guardadas: {error!r}", file=sys.stderr, flush=True)
            hay = False
        self.btn_guardadas.habilitar(hay)

    def ver_guardadas(self):
        DialogoGuardadas(self)

    def abrir_guardada(self, modo, objetivo):
        """Pone los resultados guardados en su pestaña."""
        pestana = self.pestanas[modo]
        if pestana.busqueda:
            messagebox.showwarning("Ver búsquedas", "Espera a que termine la búsqueda o párala", parent=self)
            return
        try:
            resultados = guardadas.resultados(modo, objetivo)
        except Exception as error:
            messagebox.showerror("Ver búsquedas", str(error), parent=self)
            return
        self.elegir_modo(modo)
        pestana.poner(objetivo, resultados)

    def eliminar_guardada(self, modo, objetivo):
        """La quita de las guardadas. Si es la que se ve, sigue ahí y se puede volver a guardar."""
        guardadas.eliminar(modo, objetivo)
        pestana = self.pestanas[modo]
        if pestana.objetivo.lower() == objetivo.lower():
            pestana.guardado = False
            pestana._poner_botones()
        self.hay_guardadas()

    def elegir_modo(self, modo):
        """Enseña esa pestaña. La otra se queda como estaba, y si está buscando, sigue."""
        self.modo = modo
        for m, pestana in self.pestanas.items():
            self.btn_modo[m].marcar(m == modo)
            if m != modo:
                pestana.pack_forget()
        self.pestanas[modo].pack(fill="both", expand=True)
        self.pestanas[modo].entrada.focus_set()

    # ---------- Aspecto ----------
    def _estilos(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Treeview", background=SUPERFICIE, fieldbackground=SUPERFICIE, foreground=TEXTO,
                    rowheight=30, borderwidth=0, font=(FUENTE, 10))
        s.map("Treeview", background=[("selected", ACENTO)], foreground=[("selected", "white")])
        s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        s.configure("Treeview.Heading", background=SUPERFICIE2, foreground=GRIS, borderwidth=0,
                    relief="flat", font=(FUENTE, 8, "bold"), padding=(8, 6))
        s.map("Treeview.Heading", background=[("active", SUPERFICIE2)])
        s.configure("Vertical.TScrollbar", background=BORDE, troughcolor=SUPERFICIE, borderwidth=0,
                    arrowsize=9, relief="flat", gripcount=0, bordercolor=SUPERFICIE,
                    lightcolor=BORDE, darkcolor=BORDE)
        s.map("Vertical.TScrollbar", background=[("disabled", SUPERFICIE), ("active", GRIS)],
              lightcolor=[("disabled", SUPERFICIE)], darkcolor=[("disabled", SUPERFICIE)])
        s.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"children": [
            ("Vertical.Scrollbar.thumb", {"expand": 1, "sticky": "nswe"})], "sticky": "ns"})])
        s.configure("TCombobox", fieldbackground=SUPERFICIE2, background=SUPERFICIE2, foreground=TEXTO,
                    arrowcolor=GRIS, bordercolor=BORDE, lightcolor=SUPERFICIE2, darkcolor=SUPERFICIE2,
                    padding=5)
        s.map("TCombobox", fieldbackground=[("readonly", SUPERFICIE2)], foreground=[("readonly", TEXTO)],
              selectbackground=[("readonly", SUPERFICIE2)], selectforeground=[("readonly", TEXTO)])
        self.option_add("*TCombobox*Listbox.background", SUPERFICIE2)
        self.option_add("*TCombobox*Listbox.foreground", TEXTO)
        self.option_add("*TCombobox*Listbox.selectBackground", ACENTO)
        self.option_add("*TCombobox*Listbox.font", (FUENTE, 10))


class Pestana(tk.Frame):
    """Una búsqueda entera (de "usuario" o de "correo"): su campo, sus categorías y sus
    resultados. No comparte nada con la otra."""

    def __init__(self, padre, modo, boton):
        """boton: el que la enseña. En él se ve por dónde va la búsqueda aunque se mire la otra."""
        super().__init__(padre, bg=FONDO)
        self.raya = tk.Frame(boton, bg="#ff5fd2")
        self.parada, self.contado = False, None  # si se ha pulsado Parar; y lo último que sabe la suite
        self.modo, self.visto = modo, "si"
        self.busqueda = None
        self.objetivo = ""       # de quién son los resultados que se ven
        self.total = self.hechas = 0
        self.resultados = []     # los diccionarios de busqueda.py
        self.guardado = False    # si los que se ven ya están guardados
        self.filas, self._orden = {}, []  # fila de la tabla -> resultado; y sus claves ordenadas
        self.categorias = busqueda.categorias(modo)
        self.elegidas = set(self.categorias)  # empieza con todas
        self._construir_busqueda(self)
        self._construir_pie(self)  # antes que la tabla: así no desaparece si falta sitio
        self._construir_tabla(self)
        self.ver("si")
        self.texto.trace_add("write", lambda *_: self._poner_botones())  # Limpiar también quita lo escrito
        idioma.al_cambiar(self._otro_idioma)

    def _construir_busqueda(self, raiz):
        linea = tk.Frame(raiz, bg=FONDO)
        linea.pack(fill="x")
        self.btn_buscar = Boton(linea, "Buscar", self.buscar_o_parar, principal=True, padx=26)
        self.btn_buscar.pack(side="right", padx=(8, 0))
        self.texto = tk.StringVar()
        self.entrada = campo(linea, self.texto)
        self.entrada.configure(font=(FUENTE, 13))
        self.entrada.copiable = True  # con el clic derecho, sin marcarlo (ver SUITE/seleccion.py)
        self.entrada.pack(side="left", fill="x", expand=True, ipady=6)
        self.entrada.bind("<Return>", lambda _e: self.busqueda or self.buscar_o_parar())

        self.fila = Fila(raiz)
        self.fila.pack(fill="x", pady=(10, 0))
        self.btn_todas = Boton(self.fila, "Todas", self.alternar_todas, padx=10, pady=4)
        self.btn_categoria = {}
        for c, n in sorted(self.categorias.items(), key=lambda par: -par[1]):
            self.btn_categoria[c] = Boton(self.fila, f"{CATEGORIAS.get(c, c.capitalize())}  {n}",
                                          lambda c=c: self.alternar(c), padx=10, pady=4)
        self._marcar_categorias()

        # Por dónde va: una rayita que se llena
        self.barra = tk.Frame(raiz, bg=SUPERFICIE2, height=3)
        self.barra.pack(fill="x", pady=(12, 0))
        self.lleno = tk.Frame(self.barra, bg=ACENTO)

        filtros = tk.Frame(raiz, bg=FONDO)
        filtros.pack(fill="x", pady=(10, 8))
        self.btn_ver = {}
        for estado in ESTADOS:
            b = self.btn_ver[estado] = Boton(filtros, "", lambda e=estado: self.ver(e))
            b.pack(side="left", padx=(0, 6))
        self.cuenta = tk.Label(filtros, bg=FONDO, fg=GRIS, font=(FUENTE, 10))
        self.cuenta.pack(side="right")

    def _construir_tabla(self, raiz):
        caja = tk.Frame(raiz, bg=SUPERFICIE)
        caja.pack(fill="both", expand=True)
        self.tabla = ttk.Treeview(caja, columns=("web", "categoria", "url", "datos"), show="headings",
                                  selectmode="extended")
        for columna, texto, ancho in (("web", "WEB", 170), ("categoria", "CATEGORÍA", 160),
                                      ("url", "ENLACE", 330), ("datos", "DATOS", 280)):
            self.tabla.heading(columna, text=texto, anchor="w")
            self.tabla.column(columna, width=ancho, minwidth=80, anchor="w",
                              stretch=columna in ("url", "datos"))
        barra = ttk.Scrollbar(caja, command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.tabla.pack(side="left", fill="both", expand=True)
        self.tabla.bind("<<TreeviewSelect>>", lambda _e: self._poner_botones())
        self.tabla.bind("<Double-1>", lambda e: self.tabla.identify_row(e.y) and self.abrir())
        self.tabla.bind("<Button-3>", self._menu)
        self.tabla.bind("<Control-a>", lambda _e: self.tabla.selection_set(self.tabla.get_children()))

    def _construir_pie(self, raiz):
        pie = tk.Frame(raiz, bg=FONDO)
        pie.pack(side="bottom", fill="x", pady=(12, 0))
        self.btn_limpiar = Boton(pie, "Limpiar resultados", self.limpiar)
        self.btn_limpiar.pack(side="left")
        self.btn_guardar = Boton(pie, "Guardar resultados", self.guardar)
        self.btn_guardar.pack(side="right", padx=(6, 0))
        self.btn_tablon = Boton(pie, "Llevar al Tablón", self.llevar, principal=True)
        self.btn_tablon.pack(side="right")
        self.btn_copiar = Boton(pie, "Copiar enlaces", self.copiar)
        self.btn_copiar.pack(side="right", padx=6)
        self.btn_abrir = Boton(pie, "Abrir", self.abrir)
        self.btn_abrir.pack(side="right")

    # ---------- Qué se busca ----------
    def alternar(self, categoria):
        if not self.busqueda:
            self.elegidas ^= {categoria}
            self._marcar_categorias()

    def alternar_todas(self):
        if not self.busqueda:
            todas = set(self.categorias)
            self.elegidas = set() if self.elegidas == todas else todas
            self._marcar_categorias()

    def preparar(self, objetivo):
        """Lo escribe, con todas las categorías. Buscar se lo deja a quien lo mira."""
        self.texto.set(objetivo)
        self.entrada.icursor("end")
        self.elegidas = set(self.categorias)
        self._marcar_categorias()

    def _marcar_categorias(self):
        elegidas = self.elegidas
        for c, b in self.btn_categoria.items():
            b.marcar(c in elegidas)
        self.btn_todas.marcar(elegidas == set(self.categorias))

    # ---------- Buscar ----------
    def buscar_o_parar(self):
        if self.busqueda:
            self.btn_buscar.habilitar(False)
            self.parada = True
            self.busqueda.parar()
            return
        objetivo = self.texto.get().strip()
        es_correo = CORREO.fullmatch(objetivo)
        if self.modo == "correo":
            if not es_correo:
                messagebox.showwarning("Correo electrónico", "Escribe un correo válido", parent=self)
                return
        elif es_correo:
            messagebox.showwarning("Nombre de usuario", "Escribe un nombre de usuario, no un correo", parent=self)
            return
        else:
            objetivo = objetivo.removeprefix("@")
            if not re.fullmatch(r"[^\s/?#@\\]{1,64}", objetivo):
                messagebox.showwarning("Nombre de usuario", "Escribe un nombre de usuario sin espacios",
                                       parent=self)
                return
        if not self.elegidas:
            messagebox.showwarning("Categorías", "Elige al menos una categoría", parent=self)
            return
        self.objetivo, self.resultados = objetivo, []
        self.total = self.hechas = 0
        self.parada = self.guardado = False
        self.busqueda = busqueda.Busqueda(self.modo, objetivo, self.elegidas)
        self.btn_buscar.configure(text="Parar")
        self._rellenar()
        self._progreso()
        self._leer()

    def _leer(self):
        """Recoge lo que haya dejado la búsqueda en su cola."""
        fin = fallo = False
        for _ in range(300):
            try:
                que, valor = self.busqueda.cola.get_nowait()
            except queue.Empty:
                break
            if que == "total":
                self.total = valor
            elif que == "resultado":
                self.hechas += 1
                if valor:
                    self.resultados.append(valor)
                    if valor["estado"] == self.visto:
                        self._insertar(valor)
            elif que == "error":
                fallo = True
                messagebox.showerror("No se pudo buscar", valor, parent=self)
            elif que == "fin":
                fin = True
        if fin:
            self.busqueda = None
            self.btn_buscar.configure(text="Buscar")
            self.btn_buscar.habilitar(True)
            self.contado, aviso = None, {"tarea": self.modo, "fin": True}
            if not self.parada and not fallo:
                encontradas = sum(r["estado"] == "si" for r in self.resultados)
                aviso["hecho"] = f"Búsqueda de {self.objetivo} terminada ({encontradas})"
            avisar_suite(aviso)
        self._progreso()
        if not fin:
            self.after(80, self._leer)

    def _progreso(self):
        self.cuenta.configure(text=f"{self.hechas} / {self.total}" if self.total else
                              "Preparando" if self.busqueda else "")
        parte = self.hechas / self.total if self.total and self.busqueda else 0
        self.lleno.place(x=0, y=0, relwidth=parte, relheight=1) if parte else self.lleno.place_forget()
        self.raya.place(relx=0, rely=1, anchor="sw", relwidth=parte, height=2) if parte else self.raya.place_forget()
        if self.busqueda and round(parte, 2) != self.contado:
            self.contado = round(parte, 2)
            avisar_suite({"tarea": self.modo, "parte": self.contado})
        for estado, b in self.btn_ver.items():
            n = sum(r["estado"] == estado for r in self.resultados)
            b.configure(text=f"{ESTADOS[estado][0]}  {n}")
        self._poner_botones()

    # ---------- La tabla ----------
    def ver(self, estado):
        self.visto = estado
        for e, b in self.btn_ver.items():
            b.marcar(e == estado)
        self._rellenar()
        self._progreso()

    def _rellenar(self):
        self.tabla.delete(*self.tabla.get_children())
        self.filas, self._orden = {}, []
        for r in sorted(self.resultados, key=self._clave):
            if r["estado"] == self.visto:
                self._insertar(r)

    @staticmethod
    def _clave(r):
        return r["web"].lower(), r["categoria"]

    def _insertar(self, r):
        sitio = bisect.bisect(self._orden, self._clave(r))
        self._orden.insert(sitio, self._clave(r))
        fila = self.tabla.insert("", sitio, tags=(r["estado"],), values=(
            r["web"], idioma.pintar(t(CATEGORIAS.get(r["categoria"], r["categoria"].capitalize()))),
            r["url"], r["datos"]))
        self.filas[fila] = r
        self.tabla.tag_configure(r["estado"], foreground=TEXTO if r["estado"] == "si" else GRIS)

    def _marcadas(self):
        """Los resultados marcados en la tabla; si no hay ninguno, todos los que se ven."""
        return [self.filas[f] for f in self.tabla.selection() or self.tabla.get_children()]

    def _poner_botones(self):
        self.btn_abrir.habilitar(bool(self.tabla.selection()))
        self.btn_copiar.habilitar(bool(self.filas))
        self.btn_tablon.habilitar(self.visto == "si" and bool(self.filas))
        self.btn_limpiar.habilitar(bool(self.resultados or self.texto.get()) and not self.busqueda)
        self.btn_guardar.configure(text="Guardado" if self.guardado else "Guardar resultados")
        self.btn_guardar.habilitar(bool(self.resultados) and not self.busqueda and not self.guardado)

    def _otro_idioma(self):
        self._rellenar()
        self._progreso()
        self.fila.colocar()
        # Los textos glitchean al cambiar: cuando se asientan, cada botón ya mide lo suyo
        self.after(idioma.PASOS_REVUELTO * idioma.PAUSA_REVUELTO + 150, self.fila.colocar)

    def _menu(self, evento):
        fila = self.tabla.identify_row(evento.y)
        if not fila:
            return
        if fila not in self.tabla.selection():
            self.tabla.selection_set(fila)
        m = menu(self)
        m.add_command(label="Abrir", command=self.abrir)
        m.add_command(label="Copiar correo" if self.modo == "correo" else "Copiar nombre de usuario",
                      command=lambda: self._copiar_texto(self.objetivo))
        m.add_command(label="Copiar enlaces", command=self.copiar)
        if self.visto == "si":
            m.add_command(label="Llevar al Tablón", command=self.llevar)
        mostrar_menu(m, evento.x_root, evento.y_root)

    # ---------- Qué se hace con lo encontrado ----------
    def abrir(self):
        """Una, dentro de la suite. Varias a la vez, en el navegador de siempre: el de la suite
        no tiene pestañas y solo se vería la última."""
        urls = [r["url"] for r in map(self.filas.get, self.tabla.selection()) if r["url"]]
        if len(urls) > 10 and not messagebox.askyesno("Abrir", f"¿Abrir {len(urls)} webs?", parent=self):
            return
        if len(urls) == 1 and abrir_en_la_suite(urls[0]):
            return
        for url in urls:
            webbrowser.open(url)

    def copiar(self):
        self._copiar_texto("\n".join(r["url"] or r["web"] for r in self._marcadas()))

    def _copiar_texto(self, texto):
        self.clipboard_clear()
        self.clipboard_append(texto)

    def guardar(self):
        """Con el nombre del usuario o el correo buscado. Si ya hay unos suyos, pregunta si los cambia."""
        try:
            ya = guardadas.existe(self.modo, self.objetivo)
            pregunta = (f"Ya hay resultados guardados de {self.objetivo}. ¿Quieres sobrescribirlos?" if ya
                        else "¿Estás seguro?")
            if not messagebox.askyesno("Guardar resultados", pregunta, parent=self):
                return
            guardadas.guardar(self.modo, self.objetivo, self.resultados)
        except Exception as error:
            messagebox.showerror("No se pudo guardar", str(error), parent=self)
            return
        self.guardado = True
        self._poner_botones()
        self.winfo_toplevel().hay_guardadas()

    def limpiar(self):
        """Quita lo escrito y sus resultados, en todos los filtros. Los guardados siguen guardados."""
        self.texto.set("")
        self.objetivo, self.resultados, self.guardado = "", [], False
        self.total = self.hechas = 0
        self.ver("si")
        self.entrada.focus_set()

    def poner(self, objetivo, resultados):
        """Enseña unos resultados guardados, como si se acabara de buscar."""
        self.texto.set(objetivo)
        self.entrada.icursor("end")
        self.objetivo, self.resultados, self.guardado = objetivo, resultados, True
        self.total = self.hechas = len(resultados)
        self.ver("si")

    def llevar(self):
        """De cada web, solo su nombre: al Tablón no van enlaces."""
        webs = list(dict.fromkeys(r["web"] for r in self._marcadas()))
        DialogoTablon(self.winfo_toplevel(), self.objetivo, webs)


class DialogoGuardadas(tk.Toplevel):
    """La lista de lo guardado, solo los nombres: al pulsar uno se ven sus resultados.
    Con el clic derecho se elimina."""
    FILAS = 12  # las que se ven sin bajar

    def __init__(self, app):
        super().__init__(app)
        self.withdraw()
        self.app = app
        self.title("Ver búsquedas")
        self.configure(bg=FONDO)
        self.resizable(False, False)
        self.transient(app)
        caja = tk.Frame(self, bg=FONDO, padx=14, pady=14)
        caja.pack(fill="both", expand=True)
        hay = guardadas.lista()
        self.lista = ttk.Treeview(caja, show="tree", selectmode="browse", height=min(len(hay), self.FILAS))
        self.lista.column("#0", width=320)
        self.guardadas = {self.lista.insert("", "end", text=objetivo): (modo, objetivo) for modo, objetivo in hay}
        if len(hay) > self.FILAS:
            barra = ttk.Scrollbar(caja, command=self.lista.yview)
            self.lista.configure(yscrollcommand=barra.set)
            barra.pack(side="right", fill="y")
        self.lista.pack(side="left", fill="both", expand=True)
        self.lista.bind("<Motion>", self._encima)
        # Solo si también se pulsó aquí: soltar el clic que cierra el menú no elige nada
        self.pulsada = ""
        self.lista.bind("<ButtonPress-1>", self._pulsar)
        self.lista.bind("<ButtonRelease-1>", self._soltar)
        self.lista.bind("<Button-3>", self._menu)
        self.lista.bind("<Return>", lambda _e: self.elegir(self.lista.focus()))
        self.bind("<Escape>", lambda _e: self.destroy())
        self.update_idletasks()
        x = app.winfo_rootx() + (app.winfo_width() - self.winfo_reqwidth()) // 2
        y = app.winfo_rooty() + (app.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.deiconify()
        self._espera = self.after(50, self._modal)

    def destroy(self):
        self.after_cancel(self._espera)
        super().destroy()

    def _modal(self):
        try:
            self.grab_set()
            self.lista.focus_force()
        except tk.TclError:
            pass

    def _pulsar(self, evento):
        self.pulsada = self.lista.identify_row(evento.y)

    def _soltar(self, evento):
        fila, self.pulsada = self.pulsada, ""
        if fila and fila == self.lista.identify_row(evento.y):
            self.elegir(fila)

    def _menu(self, evento):
        fila = self.lista.identify_row(evento.y)
        if fila:
            self.lista.selection_set(fila)
            m = menu(self)
            m.add_command(label="Eliminar", command=lambda: self.eliminar(fila))
            mostrar_menu(m, evento.x_root, evento.y_root)

    def eliminar(self, fila):
        if not messagebox.askyesno("Eliminar", "¿Estás seguro?", parent=self):
            return
        try:
            self.app.eliminar_guardada(*self.guardadas[fila])
        except Exception as error:
            messagebox.showerror("Eliminar", str(error), parent=self)
            return
        del self.guardadas[fila]
        self.lista.delete(fila)
        if not self.guardadas:
            self.destroy()
            return
        self.lista.configure(height=min(len(self.guardadas), self.FILAS))

    def _encima(self, evento):
        fila = self.lista.identify_row(evento.y)
        if fila and fila not in self.lista.selection():
            self.lista.selection_set(fila)
            self.lista.focus(fila)

    def elegir(self, fila):
        if fila in self.guardadas:
            self.destroy()
            self.app.abrir_guardada(*self.guardadas[fila])


class DialogoTablon(tk.Toplevel):
    """Elegir el nombre de la identidad y a qué escritorio del Tablón va."""

    def __init__(self, app, objetivo, webs):
        super().__init__(app)
        self.withdraw()
        self.objetivo, self.webs = objetivo, webs
        self.title("Llevar al Tablón")
        self.configure(bg=FONDO)
        self.resizable(False, False)
        self.transient(app)
        raiz = tk.Frame(self, bg=FONDO, padx=22, pady=18)
        raiz.pack(fill="both", expand=True)
        tk.Label(raiz, text="Llevar al Tablón", bg=FONDO, fg=TEXTO,
                 font=(FUENTE, 15, "bold")).pack(anchor="w")
        de_quien = tk.Label(raiz, text=f"{objetivo}  ·  {len(webs)}", bg=FONDO, fg=GRIS, font=(FUENTE, 9))
        de_quien.copiable = objetivo
        de_quien.pack(anchor="w", pady=(2, 16))
        tk.Label(raiz, text="NOMBRE DE LA IDENTIDAD", bg=FONDO, fg=GRIS,
                 font=(FUENTE, 8, "bold")).pack(anchor="w")
        self.nombre = tk.StringVar(value=objetivo)
        entrada = campo(raiz, self.nombre)
        entrada.pack(fill="x", pady=(4, 16), ipady=6)
        entrada.select_range(0, "end")
        entrada.icursor("end")
        self.after(80, entrada.focus_force)  # con el nombre marcado: al escribir se cambia
        tk.Label(raiz, text="ESCRITORIO DEL TABLÓN", bg=FONDO, fg=GRIS,
                 font=(FUENTE, 8, "bold")).pack(anchor="w")
        try:
            self.escritorios = al_tablon.escritorios()
        except Exception as error:
            self.escritorios = []
            messagebox.showerror("No se pudo abrir el tablón", str(error), parent=app)
        self.destino = ttk.Combobox(raiz, state="readonly", width=36, values=[
            n for _i, n in self.escritorios] + [idioma.pintar(t("＋ Nuevo escritorio"))])
        self.destino.current(0)
        self.destino.pack(fill="x", pady=(4, 0), ipady=4)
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
        self.deiconify()
        self.after(50, self._modal)

    def _nombre_de_escritorio(self, raiz):
        """Con "Nuevo escritorio" elegido, un campo con su nombre: el que le pondría el tablón."""
        usados, n = {nombre for _i, nombre in self.escritorios}, 1
        while t(f"Escritorio {n}") in usados:
            n += 1
        self.nombre_nuevo = tk.StringVar(value=t(f"Escritorio {n}"))
        caja = tk.Frame(raiz, bg=FONDO)
        tk.Label(caja, text="NOMBRE DEL ESCRITORIO", bg=FONDO, fg=GRIS,
                 font=(FUENTE, 8, "bold")).pack(anchor="w")
        campo(caja, self.nombre_nuevo).pack(fill="x", pady=(4, 0), ipady=6)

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

    def anadir(self):
        elegido = self.destino.current()
        nuevo = elegido >= len(self.escritorios)
        nombre = self.nombre.get().strip() or self.objetivo
        escritorio = self.nombre_nuevo.get().strip() or t("Escritorio")
        try:
            al_tablon.anadir_identidad(self.objetivo, self.webs,
                                       None if nuevo else self.escritorios[elegido][0], nombre, escritorio,
                                       t(f"{self.objetivo} aparece en:"))
        except Exception as error:
            messagebox.showerror("No se pudo añadir", str(error), parent=self)
            return
        self.destroy()
        destino = escritorio if nuevo else self.escritorios[elegido][1]
        messagebox.showinfo("Añadido al tablón", f"Identidad añadida a «{destino}»")


def usar_entorno_del_proyecto():
    """Si falta user-scanner, vuelve a arrancar con el Python del .venv del proyecto."""
    carpeta = Path(__file__).resolve().with_name(".venv")
    python = carpeta / "bin" / "python"
    if python.exists() and Path(sys.prefix).resolve() != carpeta.resolve():
        os.execv(python, [str(python), str(Path(__file__).resolve()), *sys.argv[1:]])


if __name__ == "__main__":
    usar_entorno_del_proyecto()
    App().mainloop()
    os._exit(0)  # sin esperar a las webs que aún estuvieran contestando
