"""METADATOS: lo que esconde una foto (fecha, móvil, GPS...).

A la izquierda, las fotos que has abierto. A la derecha, sus datos.
Suelta fotos en la ventana o ábrelas con "＋ Abrir foto".

Uso: python interfaz.py
"""
import os
import sys
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageOps, ImageTk, UnidentifiedImageError

import idioma  # antes de crear ninguna ventana: así todo sale traducido
import metadatos
from estilo import (ACENTO, BORDE, COLUMNA, FONDO, FUENTE, FUENTE_TITULO, GRIS, SUPERFICIE,
                    SUPERFICIE2, TEXTO, Boton)
from idioma import t

# Arrastrar archivos desde fuera: si no está tkinterdnd2, todo lo demás funciona
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    VentanaBase = TkinterDnD.Tk
except ImportError:
    DND_FILES, VentanaBase = None, tk.Tk

AVISO = "#ffb454"
LADO_MINIATURA = 260
ANCHO_FOTOS = 180      # la columna de las fotos
FOTOS_DURA = 0.28      # segundos que tarda en subir o bajar
MAXIMO_VISOR = 4000   # la foto, como mucho, a este lado (para el zoom)
ZOOM_MAXIMO = 12      # veces sobre lo que ocupa entera
ZOOM_PASO = 1.25      # cada vuelta de la rueda


class VisorFoto(tk.Canvas):
    """La foto en su cuadro: entera al principio; con la rueda se acerca o se aleja hacia
    donde está el ratón, y si está acercada se arrastra para moverse. Doble clic: entera."""

    def __init__(self, padre, imagen):
        super().__init__(padre, bg=SUPERFICIE, highlightthickness=0, bd=0, cursor="fleur")
        self.imagen = imagen
        self.zoom = 1.0          # sobre "entera"
        self.centro = (imagen.width / 2, imagen.height / 2)  # en píxeles de la foto
        self.agarre = None
        self.foto = None
        self.dibujo = self.create_image(0, 0, anchor="nw")
        self.bind("<Configure>", lambda _e: self._pintar())
        self.bind("<Button-4>", lambda e: self._rueda(e, 1))
        self.bind("<Button-5>", lambda e: self._rueda(e, -1))
        self.bind("<MouseWheel>", lambda e: self._rueda(e, 1 if e.delta > 0 else -1))
        self.bind("<ButtonPress-1>", self._agarrar)
        self.bind("<B1-Motion>", self._arrastrar)
        self.bind("<Double-Button-1>", lambda _e: self._entera())

    def _escala(self):
        """Píxeles de pantalla por píxel de la foto."""
        ancho, alto = max(1, self.winfo_width()), max(1, self.winfo_height())
        return min(ancho / self.imagen.width, alto / self.imagen.height) * self.zoom

    def _sujetar(self):
        """Que no se salga: si la foto cabe, centrada; si no, sin enseñar fuera de ella."""
        escala = self._escala()
        medio_x, medio_y = self.winfo_width() / escala / 2, self.winfo_height() / escala / 2
        cx, cy = self.centro
        ancho, alto = self.imagen.size
        cx = ancho / 2 if medio_x * 2 >= ancho else min(max(cx, medio_x), ancho - medio_x)
        cy = alto / 2 if medio_y * 2 >= alto else min(max(cy, medio_y), alto - medio_y)
        self.centro = (cx, cy)

    def _pintar(self):
        ancho, alto = self.winfo_width(), self.winfo_height()
        if ancho < 2 or alto < 2:
            return
        self._sujetar()
        escala = self._escala()
        cx, cy = self.centro
        # El trozo de la foto que se ve, y dónde va en el cuadro
        x1, y1 = max(0, cx - ancho / escala / 2), max(0, cy - alto / escala / 2)
        x2 = min(self.imagen.width, cx + ancho / escala / 2)
        y2 = min(self.imagen.height, cy + alto / escala / 2)
        destino = (max(1, round((x2 - x1) * escala)), max(1, round((y2 - y1) * escala)))
        trozo = self.imagen.resize(destino, Image.LANCZOS if escala < 1 else Image.NEAREST
                                   if escala > 3 else Image.BILINEAR, box=(x1, y1, x2, y2))
        self.foto = ImageTk.PhotoImage(trozo, master=self)
        self.itemconfigure(self.dibujo, image=self.foto)
        self.coords(self.dibujo, round(ancho / 2 - (cx - x1) * escala),
                    round(alto / 2 - (cy - y1) * escala))

    def _rueda(self, evento, sentido):
        antes = self._escala()
        zoom = min(ZOOM_MAXIMO, max(1.0, self.zoom * (ZOOM_PASO if sentido > 0 else 1 / ZOOM_PASO)))
        if zoom == self.zoom:
            return
        # El punto de la foto bajo el ratón se queda bajo el ratón
        cx, cy = self.centro
        dx, dy = evento.x - self.winfo_width() / 2, evento.y - self.winfo_height() / 2
        px, py = cx + dx / antes, cy + dy / antes
        self.zoom = zoom
        despues = self._escala()
        self.centro = (px - dx / despues, py - dy / despues)
        self._pintar()

    def _agarrar(self, evento):
        self.agarre = (evento.x, evento.y, *self.centro)

    def _arrastrar(self, evento):
        if self.agarre is None or self.zoom == 1.0:
            return
        x, y, cx, cy = self.agarre
        escala = self._escala()
        self.centro = (cx - (evento.x - x) / escala, cy - (evento.y - y) / escala)
        self._pintar()

    def _entera(self):
        self.zoom = 1.0
        self._pintar()
_EXTENSIONES = "*.jpg *.jpeg *.png *.tif *.tiff *.webp *.heic *.heif *.bmp *.gif"
TIPOS = [("Imágenes", f"{_EXTENSIONES} {_EXTENSIONES.upper()}"),  # el iPhone las llama .HEIC
         ("Todos", "*")]


class App(VentanaBase):
    def __init__(self):
        super().__init__()
        self.title("Metadatos")
        self.geometry("1100x760")
        self.minsize(860, 600)
        self.configure(bg=FONDO)
        self.fotos = {}  # id de la fila en la lista -> datos de metadatos.leer()

        self._estilos()
        raiz = self.raiz = tk.Frame(self, bg=FONDO, padx=22, pady=16)
        raiz.pack(side="left", fill="both", expand=True)
        # La columna de las fotos va por encima: plegada abajo, solo se ve su título (FOTOS),
        # que es el botón; al pulsarlo sube, y lo demás se aparta a la derecha
        self._construir_lateral()
        self.fotos_visto, self._fotos_pendiente = 0.0, None
        self.bind("<Configure>", lambda _e: self._poner_fotos(), add="+")
        tk.Label(raiz, text="METADATOS", bg=FONDO, fg=TEXTO,
                 font=(FUENTE_TITULO, 24, "bold")).pack(anchor="w")
        self.contenido = tk.Frame(raiz, bg=FONDO)
        self.contenido.pack(fill="both", expand=True, pady=(12, 0))
        self._pantalla_vacia()

        # Al cambiar de idioma se vuelve a enseñar la foto (la tabla no se traduce sola)
        idioma.al_cambiar(self._foto_elegida)

        if DND_FILES:
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._soltar)

    # ---------- Aspecto ----------
    def _estilos(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Fotos.Treeview", background=COLUMNA, fieldbackground=COLUMNA,
                    foreground=TEXTO, rowheight=30, borderwidth=0, font=(FUENTE, 10))
        s.map("Fotos.Treeview", background=[("selected", ACENTO)],
              foreground=[("selected", "white")])
        s.layout("Fotos.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        s.configure("Datos.Treeview", background=SUPERFICIE, fieldbackground=SUPERFICIE,
                    foreground=TEXTO, rowheight=26, borderwidth=0, font=(FUENTE, 9))
        s.map("Datos.Treeview", background=[("selected", SUPERFICIE2)])
        s.layout("Datos.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # sin borde
        s.configure("Datos.Treeview.Heading", background=SUPERFICIE2, foreground=GRIS,
                    borderwidth=0, font=(FUENTE, 8, "bold"))
        s.map("Datos.Treeview.Heading", background=[("active", BORDE)])
        s.configure("Vertical.TScrollbar", background=SUPERFICIE2, troughcolor=SUPERFICIE,
                    bordercolor=SUPERFICIE, arrowcolor=GRIS, lightcolor=SUPERFICIE2,
                    darkcolor=SUPERFICIE2)

    def _construir_lateral(self):
        lat = self.columna = tk.Frame(self, bg=COLUMNA, width=ANCHO_FOTOS, padx=12, pady=12)
        lat.pack_propagate(False)  # que no cambie de ancho según lo que tenga dentro
        # Su título es el botón que la despliega y la pliega
        self.btn_fotos = Boton(lat, "FOTOS", self.alternar_fotos, padx=8, pady=6)
        self.btn_fotos.configure(font=(FUENTE_TITULO, 9, "bold"), anchor="w")
        self.btn_fotos.pack(fill="x", pady=(0, 10))
        # Abajo del todo, abrir; encima, quitar (se empaqueta de abajo arriba)
        Boton(lat, "＋  Abrir foto", self.abrir_fotos, principal=True).pack(
            side="bottom", fill="x", pady=(6, 0))
        self.btn_quitar = Boton(lat, "Quitar de la lista", self.quitar_foto)
        self.btn_quitar.pack(side="bottom", fill="x", pady=(12, 0))
        self.btn_quitar.habilitar(False)
        self.lista = ttk.Treeview(lat, columns=("nombre",), show="", selectmode="browse",
                                  style="Fotos.Treeview")
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<<TreeviewSelect>>", lambda _e: self._foto_elegida())

    def alternar_fotos(self):
        """Despliega la columna hacia arriba (lo demás se aparta a la derecha) o la pliega."""
        desde, hasta = self.fotos_visto, 0.0 if self.fotos_visto > 0.5 else 1.0
        if self._fotos_pendiente is not None:
            self.after_cancel(self._fotos_pendiente)
        empieza = time.monotonic()

        def paso():
            parte = min(1, (time.monotonic() - empieza) / FOTOS_DURA)
            suave = parte * parte * (3 - 2 * parte)
            self.fotos_visto = desde + (hasta - desde) * suave
            self._poner_fotos()
            self._fotos_pendiente = self.after(12, paso) if parte < 1 else None
        paso()

    def _poner_fotos(self):
        """Plegada, abajo y del ancho de su título; desplegada, de arriba abajo y entera. Lo
        de la derecha se aparta lo que ella ocupa."""
        visto = self.fotos_visto
        alto = max(1, self.winfo_height())
        asoma = self.btn_fotos.winfo_reqheight() + 2 * 12
        arriba = round((alto - asoma) * (1 - visto))
        justo = min(ANCHO_FOTOS, self.btn_fotos.winfo_reqwidth() + 2 * 12)
        ancho = round(justo + (ANCHO_FOTOS - justo) * visto)
        self.columna.place(x=0, y=arriba, width=ancho, height=alto - arriba)
        self.columna.lift()
        self.raiz.pack_configure(padx=(22 + round(ANCHO_FOTOS * visto), 22))

    # ---------- Abrir fotos ----------
    def abrir_fotos(self):
        rutas = filedialog.askopenfilenames(parent=self, title="Abrir fotos", filetypes=TIPOS)
        self.anadir(rutas)

    def _soltar(self, ev):
        self.anadir(self.tk.splitlist(ev.data))  # splitlist: rutas con espacios bien
        return ev.action

    def anadir(self, rutas):
        """Lee las fotos, las pone en la lista y enseña la última."""
        fallidas, ultima = [], None
        for ruta in rutas:
            try:
                datos = metadatos.leer(ruta)
            except (OSError, UnidentifiedImageError, ValueError):
                fallidas.append(Path(ruta).name)
                continue
            ultima = self.lista.insert("", "end", values=(datos["archivo"]["nombre"],))
            self.fotos[ultima] = datos
        if ultima:
            self.lista.selection_set(ultima)
            self.lista.see(ultima)
        if fallidas:
            messagebox.showwarning("No se pudieron leer",
                                   "No son imágenes o están dañadas:\n" + "\n".join(fallidas))

    def quitar_foto(self):
        sel = self.lista.selection()
        if not sel:
            return
        siguiente = self.lista.next(sel[0]) or self.lista.prev(sel[0])
        self.lista.delete(sel[0])
        del self.fotos[sel[0]]
        if siguiente:
            self.lista.selection_set(siguiente)
        else:
            self._pantalla_vacia()

    def _foto_elegida(self):
        sel = self.lista.selection()
        self.btn_quitar.habilitar(bool(sel))
        if sel:
            self._ficha(self.fotos[sel[0]])

    # ---------- Pantallas ----------
    def _limpiar(self):
        for w in self.contenido.winfo_children():
            w.destroy()

    def _pantalla_vacia(self):
        self._limpiar()
        self.btn_quitar.habilitar(False)
        caja = tk.Frame(self.contenido, bg=FONDO)
        caja.place(relx=0.5, rely=0.45, anchor="center")
        tk.Label(caja, text="Suelta aquí una foto", bg=FONDO, fg=TEXTO,
                 font=(FUENTE, 15, "bold")).pack()

    def _ficha(self, datos):
        """Enseña los datos de una foto: miniatura, resumen y la tabla completa."""
        self._limpiar()
        arriba = tk.Frame(self.contenido, bg=FONDO)
        arriba.pack(fill="x")

        # Miniatura (girada como la vería un visor de fotos)
        marco = tk.Frame(arriba, bg=SUPERFICIE, width=LADO_MINIATURA + 20,
                         height=LADO_MINIATURA + 20)
        marco.pack(side="left", anchor="n")
        marco.pack_propagate(False)
        self.miniatura = None
        try:
            with Image.open(datos["archivo"]["ruta"]) as img:
                img = ImageOps.exif_transpose(img)
                img.thumbnail((MAXIMO_VISOR, MAXIMO_VISOR))  # de sobra para acercarse
                img = img.convert("RGB")
        except (OSError, ValueError):
            img = None
        if img is None:
            tk.Label(marco, text="Sin vista previa", bg=SUPERFICIE, fg=GRIS,
                     font=(FUENTE, 9)).pack(expand=True)
        else:
            self.miniatura = VisorFoto(marco, img)  # rueda: zoom; arrastrar: moverse
            self.miniatura.pack(fill="both", expand=True)

        # Resumen
        resumen = tk.Frame(arriba, bg=FONDO)
        resumen.pack(side="left", fill="both", expand=True, padx=(20, 0))
        a, i, r, g = datos["archivo"], datos["imagen"], datos["resumen"], datos["gps"]
        self._dato(resumen, "FECHA DE LA FOTO", r.get("fecha"))
        self._dato(resumen, "DISPOSITIVO", " · ".join(x for x in (r.get("dispositivo"),
                                                                  r.get("software")) if x))
        if r.get("edicion"):
            self._dato(resumen, "EDICIÓN (XMP)", r["edicion"], pequeño=True)
        if g:
            texto = metadatos.formato_gps(g)
            self._dato(resumen, "UBICACIÓN GPS", texto, botones=[
                ("Copiar", lambda: self._copiar(f"{g['lat']:.6f}, {g['lon']:.6f}")),
                ("Ver en el mapa", lambda: self._ver_mapa(g))])
        else:
            self._dato(resumen, "UBICACIÓN GPS", None)
        self._dato(resumen, "IMAGEN", f"{i['formato']}  ·  {i['ancho']} x {i['alto']} px  ·  "
                   f"{metadatos.tamaño_bonito(a['tamaño'])}")
        self._dato(resumen, "SHA-256 (HUELLA DEL ARCHIVO)", a["sha256"], pequeño=True,
                   botones=[("Copiar", lambda: self._copiar(a["sha256"]))])

        if not datos["todos"]:
            tk.Label(self.contenido, text="⚠  Esta foto no tiene metadatos. Las redes sociales "
                     "y WhatsApp suelen borrarlos al enviarla.", bg=FONDO, fg=AVISO,
                     font=(FUENTE, 10), anchor="w").pack(fill="x", pady=(14, 0))

        # Abajo: guardar informe (se empaqueta antes que la tabla para que no la tape)
        abajo = tk.Frame(self.contenido, bg=FONDO)
        abajo.pack(side="bottom", fill="x", pady=(12, 0))
        Boton(abajo, "Guardar informe…", lambda: self.guardar_informe(datos),
              principal=True).pack(side="right")

        # Tabla con todos los metadatos
        tk.Label(self.contenido, text="TODOS LOS METADATOS", bg=FONDO, fg=GRIS,
                 font=(FUENTE, 8, "bold")).pack(anchor="w", pady=(18, 6))
        tabla_marco = tk.Frame(self.contenido, bg=SUPERFICIE)
        tabla_marco.pack(fill="both", expand=True)
        tabla = ttk.Treeview(tabla_marco, columns=("grupo", "campo", "valor"), show="headings",
                             style="Datos.Treeview")
        for col, titulo, ancho, estirar in (("grupo", "GRUPO", 130, False),
                                            ("campo", "CAMPO", 220, False),
                                            ("valor", "VALOR", 400, True)):
            tabla.heading(col, text=titulo, anchor="w")
            tabla.column(col, width=ancho, anchor="w", stretch=estirar)
        barra = ttk.Scrollbar(tabla_marco, orient="vertical", command=tabla.yview)
        tabla.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        tabla.pack(side="left", fill="both", expand=True)
        for grupo, campo, valor in datos["todos"]:
            # Los valores son pruebas: se enseñan tal cual, solo se traduce el aviso de binarios
            if valor.startswith("(datos binarios"):
                valor = t(valor)
            tabla.insert("", "end", values=(t(grupo), campo, valor))
        self.tabla = tabla

    def _dato(self, padre, titulo, valor, botones=(), pequeño=False):
        """Una línea del resumen: título gris pequeño y el valor debajo."""
        fila = tk.Frame(padre, bg=FONDO)
        fila.pack(fill="x", pady=(0, 10))
        tk.Label(fila, text=titulo, bg=FONDO, fg=GRIS, font=(FUENTE, 8, "bold")).pack(anchor="w")
        linea = tk.Frame(fila, bg=FONDO)
        linea.pack(fill="x")
        tk.Label(linea, text=valor or "No aparece", bg=FONDO, fg=TEXTO if valor else GRIS,
                 font=(FUENTE, 9 if pequeño else 12)).pack(side="left")
        for texto, comando in botones:
            Boton(linea, texto, comando, padx=8, pady=2).pack(side="left", padx=(8, 0))

    # ---------- Acciones ----------
    def _copiar(self, texto):
        self.clipboard_clear()
        self.clipboard_append(texto)

    def _ver_mapa(self, g):
        """Abre OpenStreetMap en el navegador (esto sí usa internet)."""
        lat, lon = f"{g['lat']:.6f}", f"{g['lon']:.6f}"
        webbrowser.open(f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=17/{lat}/{lon}")

    def guardar_informe(self, datos):
        destino = filedialog.asksaveasfilename(
            parent=self, title="Guardar informe", defaultextension=".txt",
            initialfile=f"metadatos_{Path(datos['archivo']['nombre']).stem}.txt",
            filetypes=[("Texto", "*.txt"), ("Todos", "*")])
        if not destino:
            return
        try:
            texto = "".join(t(linea) + "\n" for linea in metadatos.informe(datos).splitlines())
            Path(destino).write_text(texto, encoding="utf-8")
        except OSError as error:
            messagebox.showerror("No se pudo guardar", str(error))
            return
        messagebox.showinfo("Guardado", f"Informe guardado en:\n{destino}")


def usar_entorno_del_proyecto():
    """Si falta alguna librería, vuelve a arrancar con el Python del .venv del proyecto."""
    if DND_FILES is not None:
        return  # ya está todo (Pillow se importa arriba: si faltara, ni llegaría aquí)
    carpeta = Path(__file__).resolve().with_name(".venv")
    python = carpeta / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if python.exists() and Path(sys.prefix).resolve() != carpeta.resolve():
        os.execv(python, [str(python), str(Path(__file__).resolve()), *sys.argv[1:]])


if __name__ == "__main__":
    usar_entorno_del_proyecto()
    App().mainloop()
