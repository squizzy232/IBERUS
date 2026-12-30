"""Navegador: un Chromium básico dentro de la suite, para ir a cualquier web.

La suite lo enseña en el panel lateral, con el botón "Navegador" de la izquierda.
También se puede abrir solo, en su propia ventana.

Arriba, la barra de siempre: atrás, adelante, recargar (o parar, mientras carga), inicio
(Google) y la barra de direcciones, donde se escribe una web o lo que quieras buscar en
Google. Debajo, la web: va en otro proceso (navegador.py: Qt WebEngine) metido en un hueco
de esta ventana. Aquí se le hace sitio, se le avisa si cambia el tamaño, se le dice lo que
pides en la barra, y él cuenta adónde ha ido para que la barra lo enseñe.

Son cuatro pestañas (PESTANAS), cada una un navegador aparte: su barra, su historial, sus
sesiones y su modo. La primera arranca sola y las demás, la primera vez que se eligen; la que
se deja de ver sigue por detrás. Los botones (1, 2, 3 y 4) los pone la suite junto al título
del panel, y manda la orden "pestana"; suelto, salen encima de la barra.

A la derecha de la barra se elige por dónde va: Google (lo de siempre, con tus sesiones) o
Tor (por la red Tor, sin guardar nada: ver navegador.py y tor.py). Al cambiar, el
navegador se vuelve a abrir en el otro modo.

Los archivos que se sueltan encima (desde el Baúl de la suite o desde el explorador) los
recibe esta ventana y se los pasa al navegador, que los suelta en la web.

Uso: python interfaz.py
"""
import json
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from importlib.util import find_spec
from pathlib import Path
from tkinter import messagebox

import idioma  # (antes de crear ninguna ventana: así todo sale traducido)
from estilo import (BORDE, FONDO, FUENTE, GRIS, SUPERFICIE, TEXTO, Boton, PantallaCarga, campo,
                    menu, mostrar_menu)
from enlaces import NOMBRES, red_de
from navegador import BUSCAR, BUSCAR_TOR, FALTAN_LIBRERIAS, INICIO, INICIO_TOR, PERFIL, direccion
from tor import Tor

# Soltar archivos: sin tkinterdnd2 todo lo demás funciona
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    VentanaBase = TkinterDnD.Tk
except ImportError:
    DND_FILES, VentanaBase = None, tk.Tk

AQUI = Path(__file__).resolve().parent
PESTANAS = 4
SEGUNDOS_AVISO_DESCARGA = 6


def avisar_a_la_suite(aviso):
    try:
        os.write(int(os.environ["IBERUS_AVISOS"]), (json.dumps(aviso) + "\n").encode())
    except (KeyError, ValueError, OSError):
        pass  # suelto, sin la suite


class App(VentanaBase):
    """La ventana: las pestañas, una encima de otra, y delante la que se ve."""

    def __init__(self):
        super().__init__()
        self.title("Navegador")
        self.geometry("480x800")
        self.minsize(360, 400)
        self.configure(bg=FONDO)
        # Lo que puede pedir la suite (ver incrustar.py)
        self.ordenes = {"ir": lambda datos: self.pestana.abrir_direccion(datos),
                        "pestana": self.elegir}
        self.botones = []
        if "IBERUS_AVISOS" not in os.environ:  # en la suite están junto al título del panel
            fila = tk.Frame(self, bg=SUPERFICIE, padx=8, pady=6)
            fila.pack(fill="x")
            for n in range(1, PESTANAS + 1):
                boton = Boton(fila, str(n), lambda n=n: self.elegir(n), padx=8, pady=2)
                boton.pack(side="left", padx=(0, 4))
                self.botones.append(boton)
        cuerpo = tk.Frame(self, bg=FONDO)
        cuerpo.pack(fill="both", expand=True)
        self.pestanas = [Pestana(cuerpo, n) for n in range(1, PESTANAS + 1)]
        for pestana in self.pestanas:  # todas de su tamaño, también las que no se ven
            pestana.place(x=0, y=0, relwidth=1, relheight=1)
        self.pestana = None  # la que se ve
        self.elegir(1)
        self.protocol("WM_DELETE_WINDOW", self.cerrar)

    def elegir(self, n):
        """Pone delante la pestaña n. La primera vez, arranca su navegador."""
        if not isinstance(n, int) or not 1 <= n <= PESTANAS:
            return
        nueva, anterior = self.pestanas[n - 1], self.pestana
        if nueva is anterior:
            return
        self.pestana = nueva
        tk.Misc.lift(nueva)
        for i, boton in enumerate(self.botones, 1):
            boton.marcar(i == n)
        avisar_a_la_suite({"pestana": n})
        nueva.empezar()
        if anterior is not None:  # que no se siga escribiendo en la que ya no se ve
            nueva.coger_teclado()

    def abrir_en_pestana(self, n, url, por_tor):
        """Un enlace, en la pestaña n. por_tor: si la suya va por Tor."""
        if not isinstance(n, int) or not 1 <= n <= PESTANAS:
            return
        if por_tor and self.pestanas[n - 1].modo != "tor" and not messagebox.askyesno(
                "Tor", "Esa pestaña no va por Tor. ¿Abrirlo ahí?", icon="warning", default="no", parent=self):
            return
        self.elegir(n)
        self.pestana.abrir_direccion({"url": url})

    def cerrar(self):
        for pestana in self.pestanas:
            pestana.cerrar()
        self.destroy()


class Pestana(tk.Frame):
    """Una pestaña: su barra y, debajo, su navegador. La 1 guarda sus cosas en perfil/ y las
    demás en perfil/pestana2, perfil/pestana3..."""

    def __init__(self, padre, numero):
        super().__init__(padre, bg=FONDO)
        self.numero = numero
        self.perfil = PERFIL if numero == 1 else PERFIL / f"pestana{numero}"
        self.registro = self.perfil / "navegador.log"  # para ver por qué falla, si falla
        self.empezada = False
        self.navegador = None   # el proceso de navegador.py
        self.llegadas = queue.Queue()  # lo que cuenta navegador.py (lo lee otro hilo)
        self.url = None         # la dirección en la que está la web
        self.editando = False   # has escrito en la barra y aún no has pulsado Intro
        self.cargando = False
        self.aviso = None       # la pantalla de carga o el aviso del fallo, en el hueco
        self.reloj_descarga = None
        self.modo = "google"    # o "tor": por dónde va (ver elegir_modo)
        self.ir_pendiente = None  # la dirección pedida, si el navegador aún no ha arrancado
        self.tor = Tor(self.perfil / "tor", self.llegadas)

        self._barra()
        self.linea_descarga = tk.Label(self, bg=SUPERFICIE, fg=GRIS, font=(FUENTE, 9),
                                       anchor="w", padx=12, pady=3)
        self.hueco = tk.Frame(self, bg=FONDO)
        self.hueco.pack(fill="both", expand=True)
        self.hueco.bind("<Configure>", lambda e: self._enviar({"tamano": [e.width, e.height]}))
        if DND_FILES:
            self.hueco.drop_target_register(DND_FILES)
            self.hueco.dnd_bind("<<Drop>>", self._soltar)

        idioma.al_cambiar(lambda: self._enviar({"idioma": idioma.actual}))

    def empezar(self):
        """La primera vez que se ve: arranca su navegador."""
        if self.empezada:
            return
        self.empezada = True
        self.after(50, self.abrir_navegador)  # con el hueco ya en pantalla y con su tamaño
        self._vigilar()
        self._leer_llegadas()

    def coger_teclado(self):
        """Al ponerla delante: a la web, o a la barra si aún no hay web o la dejaste a medias."""
        if self.url and self.navegador is not None and not self.editando:
            self._enviar({"foco": True})
        else:
            self.entrada.focus_force()

    # ---------- La barra ----------
    def _barra(self):
        barra = tk.Frame(self, bg=SUPERFICIE, padx=8, pady=6)
        barra.pack(fill="x")
        self.btn_atras = Boton(barra, "←", lambda: self._enviar({"atras": True}), padx=8, pady=3)
        self.btn_adelante = Boton(barra, "→", lambda: self._enviar({"adelante": True}),
                                  padx=8, pady=3)
        self.btn_recargar = Boton(barra, "↻", self.recargar_o_parar, padx=8, pady=3)
        self.btn_inicio = Boton(barra, "⌂", lambda: self.ir(self._inicio()), padx=8, pady=3)
        for boton in (self.btn_atras, self.btn_adelante, self.btn_recargar, self.btn_inicio):
            boton.pack(side="left", padx=(0, 4))
        self.btn_atras.habilitar(False)
        self.btn_adelante.habilitar(False)

        # El selector: Google o Tor
        self.btn_modo = Boton(barra, "Google ▾", self._menu_modo, padx=8, pady=3)
        self.btn_modo.pack(side="right", padx=(4, 0))

        self.texto_barra = tk.StringVar()
        self.entrada = campo(barra, self.texto_barra)
        self.entrada.pack(side="left", fill="x", expand=True, padx=(4, 0), ipady=4)
        self.entrada.bind("<Return>", lambda _e: self.ir(self.texto_barra.get()))
        self.entrada.bind("<KP_Enter>", lambda _e: self.ir(self.texto_barra.get()))
        self.entrada.bind("<Escape>", self._deshacer_barra)
        self.entrada.bind("<KeyPress>", self._tecla_en_barra, add="+")
        for pegar_o_cortar in ("<<Paste>>", "<<Cut>>"):
            self.entrada.bind(pegar_o_cortar, lambda _e: setattr(self, "editando", True), add="+")
        # Como en los navegadores: el primer clic en la barra lo selecciona todo
        self.entrada.bind("<FocusIn>", lambda _e: setattr(self, "_recien_entrado", True))
        self.entrada.bind("<ButtonRelease-1>", self._seleccionar_si_recien_entrado)
        self._recien_entrado = False
        tk.Frame(self, bg=BORDE, height=1).pack(fill="x")

    def _tecla_en_barra(self, ev):
        if ev.char and ev.char.isprintable() or ev.keysym in ("BackSpace", "Delete"):
            self.editando = True

    def _seleccionar_si_recien_entrado(self, _ev=None):
        if self._recien_entrado and not self.entrada.selection_present():
            self.entrada.select_range(0, "end")
            self.entrada.icursor("end")
        self._recien_entrado = False

    def _deshacer_barra(self, _ev=None):
        """Escape: vuelve a poner la dirección de la web, sin lo que habías escrito."""
        self.editando = False
        self._poner_en_barra(self.url or "")
        self.entrada.select_range(0, "end")

    def _poner_en_barra(self, texto):
        self.texto_barra.set(texto)
        self.entrada.icursor("end")
        self.entrada.xview_moveto(0)  # que se vea el principio (https://sitio...)

    def ir(self, texto):
        """Va a lo escrito: una web o, si no lo es, lo busca en Google."""
        url = direccion(texto, BUSCAR_TOR if self.modo == "tor" else BUSCAR)
        if url is None:
            return "break"
        self.editando = False
        self._poner_en_barra(url)
        self._enviar({"ir": url})
        return "break"

    def abrir_direccion(self, datos):
        """Va a la dirección que pide otra herramienta (USUARIOS)."""
        url = str(datos.get("url") or "")
        if not url.startswith(("https://", "http://")):
            return
        if self.navegador is None or self.navegador.poll() is not None:
            self.ir_pendiente = url  # en cuanto arranque
        else:
            self.ir(url)

    def _inicio(self):
        return INICIO_TOR if self.modo == "tor" else INICIO

    # ---------- Google o Tor ----------
    def _menu_modo(self):
        m = menu(self)
        for modo, texto in (("google", "Google"), ("tor", "Tor")):
            marca = "✓   " if modo == self.modo else "      "
            m.add_command(label=marca + texto, command=lambda mo=modo: self.elegir_modo(mo))
        b = self.btn_modo
        mostrar_menu(m, b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    def elegir_modo(self, modo):
        """Cierra el navegador y lo vuelve a abrir por Google o por Tor."""
        if modo == self.modo:
            return
        self.modo = modo
        self.btn_modo.configure(text="Tor ▾" if modo == "tor" else "Google ▾")
        self.btn_modo.marcar(modo == "tor")  # en morado: se nota que vas por Tor
        self._cerrar_navegador()
        if modo == "google":
            self.tor.parar()
        self.url = None
        self._poner_en_barra("")
        self.abrir_navegador()

    def _cerrar_navegador(self):
        proceso, self.navegador = self.navegador, None
        if proceso is not None:
            try:
                proceso.stdin.close()  # lo nota y se cierra solo
            except OSError:
                pass

    def recargar_o_parar(self):
        self._enviar({"parar": True} if self.cargando else {"recargar": True})

    # ---------- Lo que cuenta navegador.py ----------
    def _leer_llegadas(self):
        try:
            while not self.llegadas.empty():
                self._llegada(self.llegadas.get())
        finally:  # un aviso que falla no debe dejar la barra sorda
            self.after(40, self._leer_llegadas)

    def _llegada(self, aviso):
        if isinstance(aviso, tuple):  # de Tor (ver tor.py)
            self._de_tor(*aviso)
        elif "url" in aviso:
            self._estado(aviso)
        elif aviso.get("clic"):
            if self.editando:  # dejaste la barra a medias: vuelve a decir dónde estás
                self._deshacer_barra()
                self.entrada.selection_clear()
        elif aviso.get("barra"):
            self.entrada.focus_force()
            self.entrada.select_range(0, "end")
            self.entrada.icursor("end")
        elif "idioma_listo" in aviso:
            if self.winfo_toplevel().pestana is self:  # la suite quita el glitch que la tapa
                (PERFIL / "idioma_listo").touch()
        elif "en_red" in aviso:
            self._abrir_en_red(aviso["en_red"], aviso["enlace"])
        elif "en_pestana" in aviso:
            self.winfo_toplevel().abrir_en_pestana(aviso["en_pestana"], aviso["enlace"], self.modo == "tor")
        elif "descarga" in aviso:
            self._avisar_descarga(aviso["descarga"], aviso.get("estado"))

    def _abrir_en_red(self, red, url):
        """Un enlace, en el panel de Redes sociales, con la sesión que tengas allí."""
        if red not in NOMBRES or red_de(url) != red:
            return
        if self.modo == "tor" and not messagebox.askyesno(
                "Tor", f"En {NOMBRES[red]} se abre sin Tor y con tu cuenta. ¿Abrirlo?", icon="warning",
                default="no", parent=self):
            return
        avisar_a_la_suite({"abrir": "REDES", "orden": "ir", "datos": {"red": red, "url": url}})

    def _estado(self, estado):
        """Pone la barra como dice el navegador (sin pisar lo que estás escribiendo)."""
        if estado["url"] != self.url:
            self.url = estado["url"]
            if not self.editando:
                self._poner_en_barra(self.url)
        self.btn_atras.habilitar(bool(estado.get("atras")))
        self.btn_adelante.habilitar(bool(estado.get("adelante")))
        self.cargando = bool(estado.get("cargando"))
        self.btn_recargar.configure(text="✕" if self.cargando else "↻")
        if self.aviso is not None and self.url and not self.cargando:
            self.aviso.destroy()  # ya hay web: la pantalla de carga sobra (y la web la tapa)
            self.aviso = None

    def _avisar_descarga(self, nombre, estado):
        """Una línea debajo de la barra: qué se está descargando y cuándo ha acabado."""
        textos = {"empezada": "⬇  Descargando {}…",
                  "terminada": "✓  {} está en tu carpeta de Descargas",
                  "fallida": "✕  No se pudo descargar {}"}
        if estado not in textos:
            return
        aviso = {"tarea": nombre, "parte": None}  # para la suite, por si se está viendo otra cosa
        if estado != "empezada":
            aviso = {"tarea": nombre, "fin": True, "hecho": f"Descarga terminada: {nombre}"
                     if estado == "terminada" else f"No se pudo descargar {nombre}"}
        avisar_a_la_suite(aviso)
        self.linea_descarga.configure(text=textos[estado].format(nombre))
        if not self.linea_descarga.winfo_ismapped():
            self.linea_descarga.pack(fill="x", before=self.hueco)
        if self.reloj_descarga is not None:
            self.after_cancel(self.reloj_descarga)
            self.reloj_descarga = None
        if estado != "empezada":
            self.reloj_descarga = self.after(round(SEGUNDOS_AVISO_DESCARGA * 1000),
                                             self.linea_descarga.pack_forget)

    def _de_tor(self, que, dato):
        if self.modo != "tor" or self.navegador is not None:
            return
        if que == "progreso":
            self._avisar("Conectando a Tor…", f"{dato} %")
        elif que == "listo":
            self._abrir(dato)
        elif dato == "falta":
            self._avisar("Falta instalar Tor",
                         "En una terminal: sudo pacman -S tor\n(o el instalador de tu sistema)",
                         reintentar=True)
        else:
            self._avisar("Tor se ha cerrado sin conectar",
                         "Comprueba que tienes internet y vuelve a intentarlo", reintentar=True)

    # ---------- El navegador ----------
    def abrir_navegador(self):
        """Arranca navegador.py metido en el hueco (por Tor, cuando Tor ya ha conectado)."""
        if self.modo == "tor":
            self._avisar("Conectando a Tor…", "")
            self.tor.arrancar()
            return
        self._abrir()

    def _abrir(self, puerto_tor=None):
        if self.aviso is not None:
            self.aviso.destroy()
        self.aviso = PantallaCarga(self.hueco)  # la web la tapa cuando ya se ve
        self.aviso.place(x=0, y=0, relwidth=1, relheight=1)
        self.update_idletasks()  # que el hueco exista y tenga ya su tamaño
        for carpeta in (PERFIL, self.perfil):  # ahí están tus sesiones: que solo las lea tu usuario
            carpeta.mkdir(exist_ok=True)
            carpeta.chmod(0o700)
        self.url = None
        with open(self.registro, "w", encoding="utf-8") as registro:
            self.navegador = subprocess.Popen(
                [sys.executable, str(AQUI / "navegador.py"), str(self.hueco.winfo_id()),
                 str(self.hueco.winfo_width()), str(self.hueco.winfo_height())],
                cwd=AQUI, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=registro,
                text=True, encoding="utf-8",
                env={**os.environ, "NAVEGADOR_TOR": str(puerto_tor or ""),
                     "NAVEGADOR_PERFIL": str(self.perfil), "NAVEGADOR_PESTANA": str(self.numero)})
        threading.Thread(target=self._escuchar, args=(self.navegador,), daemon=True).start()
        if self.ir_pendiente is not None:
            url, self.ir_pendiente = self.ir_pendiente, None
            self.ir(url)

    def _escuchar(self, proceso):
        """Otro hilo: lee lo que cuenta el navegador (tkinter solo desde el principal)."""
        for linea in proceso.stdout:
            try:
                self.llegadas.put(json.loads(linea))
            except ValueError:
                pass

    def _soltar(self, ev):
        """Archivos soltados encima: que el navegador los suelte en la web."""
        self._enviar({"soltar": list(self.tk.splitlist(ev.data)),
                      "x": ev.x_root - self.hueco.winfo_rootx(),
                      "y": ev.y_root - self.hueco.winfo_rooty()})
        return ev.action

    def _enviar(self, aviso):
        """Le pide algo al navegador (ver navegador.py)."""
        proceso = self.navegador
        if proceso is None or proceso.poll() is not None:
            return
        try:
            proceso.stdin.write(json.dumps(aviso) + "\n")
            proceso.stdin.flush()
        except OSError:
            pass  # se acaba de cerrar: ya lo verá _vigilar

    def _vigilar(self):
        """Si el navegador se cierra solo (o no llega a arrancar), lo dice y deja reintentarlo."""
        proceso = self.navegador
        if proceso is not None and proceso.poll() is not None:
            self.navegador = None
            if proceso.returncode == FALTAN_LIBRERIAS:
                self._avisar("Falta instalar el navegador",
                             "En la carpeta NAVEGADOR: pip install -r requirements.txt",
                             reintentar=True)
            else:
                self._avisar("El navegador se ha cerrado",
                             f"Lo que pasó está en {Path('NAVEGADOR/perfil') / self.registro.relative_to(PERFIL)}",
                             reintentar=True)
        self.after(500, self._vigilar)

    # ---------- Avisos ----------
    def _avisar(self, titulo, detalle="", reintentar=False):
        """Un aviso en medio del hueco (cuando sale la web, queda tapado)."""
        if self.aviso is not None:
            self.aviso.destroy()
        aviso = self.aviso = tk.Frame(self.hueco, bg=FONDO)
        aviso.place(relx=0.5, rely=0.45, anchor="center")
        tk.Label(aviso, text=titulo, bg=FONDO, fg=TEXTO, font=(FUENTE, 14, "bold")).pack()
        if detalle:
            tk.Label(aviso, text=detalle, bg=FONDO, fg=GRIS, font=(FUENTE, 9),
                     wraplength=320, justify="center").pack(pady=(4, 0))
        if reintentar:
            Boton(aviso, "Reintentar", self.abrir_navegador, principal=True).pack(pady=(14, 0))

    def cerrar(self):
        self.tor.parar()
        self._cerrar_navegador()  # se cierra solo, guardando las sesiones


def usar_entorno_del_proyecto():
    """Si falta Qt, vuelve a arrancar con el Python del .venv del proyecto."""
    if find_spec("qtpy") is not None:
        return
    carpeta = AQUI / ".venv"
    python = carpeta / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if python.exists() and Path(sys.prefix).resolve() != carpeta.resolve():
        os.execv(python, [str(python), str(AQUI / "interfaz.py"), *sys.argv[1:]])


if __name__ == "__main__":
    usar_entorno_del_proyecto()
    App().mainloop()
