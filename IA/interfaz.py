"""IA: la web oficial de Claude, ChatGPT o Gemini, con tu cuenta, dentro de la suite.

La suite lo enseña en el panel que se despliega con el botón "💬 IA" de abajo a la
izquierda. También se puede abrir solo, en su propia ventana.

Al abrirse pide que escojas un agente con las pestañas de arriba, que quedan ahí
para cambiar cuando quieras. Cada una va en su propio navegador (navegador.py: pywebview + Qt WebEngine,
en otro proceso, metido en un hueco de esta ventana) y al cambiar de una a otra la
que se deja sigue abierta por detrás, con su conversación. Aquí se les hace sitio,
se les avisa si cambia el tamaño, y si fallan se dice.

Los archivos que se sueltan encima (desde el Baúl de la suite o desde el explorador)
los recibe esta ventana y se los pasa al navegador que se ve, que los suelta en el chat.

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

import idioma  # antes de crear ninguna ventana: así todo sale traducido
from estilo import BORDE, FONDO, FUENTE, GRIS, SUPERFICIE, TEXTO, Boton, PantallaCarga, Telon
from navegador import FALTAN_LIBRERIAS, PERFIL, SITIOS

# Soltar archivos: sin tkinterdnd2 todo lo demás funciona
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    VentanaBase = TkinterDnD.Tk
except ImportError:
    DND_FILES, VentanaBase = None, tk.Tk

AQUI = Path(__file__).resolve().parent


def registro(ia):
    """Donde escribe el navegador de esa IA lo que le pasa: sirve para ver por qué falla."""
    return PERFIL / f"{ia}.log"


class App(VentanaBase):
    def __init__(self):
        super().__init__()
        self.title("IA")
        self.geometry("480x800")
        self.minsize(360, 480)
        self.configure(bg=FONDO)
        self.actual = None     # la IA que se ve ahora (None: la pantalla de elegir)
        self.huecos = {}       # ia -> marco donde se dibuja su web
        self.navegadores = {}  # ia -> su proceso de navegador.py
        self.cargando = set()  # las que aún enseñan la pantalla de carga
        self.avisos = {}       # ia -> la pantalla de carga o el aviso del fallo, en su hueco

        self._barra()
        self.cuerpo = tk.Frame(self, bg=FONDO)
        self.cuerpo.pack(fill="both", expand=True)
        self.eleccion = self._pantalla_eleccion()
        self.eleccion.pack(fill="both", expand=True)
        self.telon = Telon(self.cuerpo)  # los cambios, fundiendo a negro
        # Lo que puede pedir la suite (ver SUITE/incrustar.py): enseñar una IA
        self.ordenes = {ia: lambda i=ia: self.elegir(i) for ia in SITIOS}
        self.listas = queue.Queue()      # los navegadores cuya web ya se puede enseñar

        self.protocol("WM_DELETE_WINDOW", self.cerrar)
        self._vigilar()
        self._leer_listas()

    # ---------- Elegir IA ----------
    def _barra(self):
        """Arriba, una pestaña por IA para cambiar cuando quieras."""
        barra = tk.Frame(self, bg=SUPERFICIE, padx=10, pady=6)
        barra.pack(fill="x")
        self.pestanas = {}
        for ia, sitio in SITIOS.items():
            self.pestanas[ia] = Boton(barra, sitio["nombre"], lambda i=ia: self.elegir(i),
                                      padx=12, pady=5)
            self.pestanas[ia].pack(side="left", padx=(0, 6))
        tk.Frame(self, bg=BORDE, height=1).pack(fill="x")

    def _pantalla_eleccion(self):
        """Lo primero que se ve: que escojas con las pestañas de arriba."""
        pantalla = tk.Frame(self.cuerpo, bg=FONDO)
        self.titulo = tk.Label(pantalla, text="Escoge un agente", bg=FONDO, fg=TEXTO,
                               font=(FUENTE, 15, "bold"))
        self.titulo.place(relx=0.5, rely=0.42, anchor="center")
        return pantalla

    def elegir(self, ia):
        """Enseña esa IA. La primera vez arranca su navegador; las demás, ya estaba abierto."""
        if ia == self.actual:
            return
        self.actual = ia
        for otra, pestana in self.pestanas.items():
            pestana.marcar(otra == ia)
        self.telon.fundir(self._ensenar, lambda: self.actual in self.cargando)

    def _ensenar(self):
        """Pone a la vista la que toca (actual) y esconde las demás. Con el telón en negro."""
        ia = self.actual
        self.eleccion.pack_forget()
        for hueco in self.huecos.values():
            hueco.pack_forget()
        if ia not in self.huecos:
            hueco = tk.Frame(self.cuerpo, bg=FONDO)
            hueco.bind("<Configure>",
                       lambda e: self._enviar(ia, {"tamano": [e.width, e.height]}))
            if DND_FILES:
                hueco.drop_target_register(DND_FILES)
                hueco.dnd_bind("<<Drop>>", lambda e: self._soltar(ia, e))
            self.huecos[ia] = hueco
        self.huecos[ia].pack(fill="both", expand=True)
        if ia not in self.navegadores:
            self.abrir_navegador(ia)

    # ---------- Los navegadores ----------
    def abrir_navegador(self, ia):
        """Arranca navegador.py de esa IA metido en su hueco."""
        hueco = self.huecos[ia]
        if ia in self.avisos:
            self.avisos[ia].destroy()
        self.avisos[ia] = PantallaCarga(hueco)  # la web la tapa cuando ya se ve
        self.avisos[ia].place(x=0, y=0, relwidth=1, relheight=1)
        self.cargando.add(ia)
        self.update_idletasks()  # que el hueco exista y tenga ya su tamaño
        PERFIL.mkdir(exist_ok=True)
        PERFIL.chmod(0o700)  # ahí están tus sesiones: que solo las lea tu usuario
        with open(registro(ia), "w", encoding="utf-8") as salida:
            leer, escribir = os.pipe()  # por aquí avisa de que su web ya se puede ver
            self.navegadores[ia] = subprocess.Popen(
                [sys.executable, str(AQUI / "navegador.py"), ia, str(hueco.winfo_id()),
                 str(hueco.winfo_width()), str(hueco.winfo_height())],
                cwd=AQUI, stdin=subprocess.PIPE, stdout=salida, stderr=subprocess.STDOUT,
                text=True, pass_fds=(escribir,), env={**os.environ, "AVISAR_LISTA": str(escribir)})

        os.close(escribir)
        threading.Thread(target=self._esperar_lista, args=(ia, leer), daemon=True).start()

    def _esperar_lista(self, ia, canal):
        """Hilo aparte: el navegador escribe algo cuando su web ya está (tkinter, solo desde
        el principal). Si se cierra antes, no llega nada."""
        with open(canal, "rb") as avisos:
            if avisos.read(1):
                self.listas.put(ia)

    def _leer_listas(self):
        while not self.listas.empty():
            ia = self.listas.get()
            self.cargando.discard(ia)
            salir = lambda ia=ia: self._enviar(ia, {"salir": True})  # que se ponga a la vista
            if ia == self.actual:
                self.telon.destapar(salir)
            else:
                salir()
        self.after(40, self._leer_listas)

    def _soltar(self, ia, ev):
        """Archivos soltados en el hueco de esa IA: que su navegador los suelte en el chat."""
        hueco = self.huecos[ia]
        # Una nota (o identidad) del Baúl: su texto y su foto (ver SUITE/incrustar.py)
        extra, self.soltado_extra = getattr(self, "soltado_extra", None) or {}, None
        self._enviar(ia, {"soltar": list(self.tk.splitlist(ev.data)),
                          "x": ev.x_root - hueco.winfo_rootx(),
                          "y": ev.y_root - hueco.winfo_rooty(), **extra})
        return ev.action

    def _enviar(self, ia, aviso):
        """Manda un aviso al navegador de esa IA (ver navegador.py)."""
        proceso = self.navegadores.get(ia)
        if proceso is None or proceso.poll() is not None:
            return
        try:
            proceso.stdin.write(json.dumps(aviso) + "\n")
            proceso.stdin.flush()
        except OSError:
            pass  # se acaba de cerrar: ya lo verá _vigilar

    def _vigilar(self):
        """Si un navegador se cierra solo (o no llega a arrancar), lo dice y deja reintentarlo."""
        for ia, proceso in list(self.navegadores.items()):
            if proceso.poll() is None:
                continue
            del self.navegadores[ia]
            self.cargando.discard(ia)
            if proceso.returncode == FALTAN_LIBRERIAS:
                self._avisar(ia, "Falta instalar el navegador de IA",
                             "En la carpeta IA: pip install -r requirements.txt",
                             reintentar=True)
            else:
                self._avisar(ia, f"{SITIOS[ia]['nombre']} se ha cerrado",
                             f"Lo que pasó está en IA/perfil/{ia}.log", reintentar=True)
        self.after(500, self._vigilar)

    # ---------- Avisos ----------
    def _avisar(self, ia, titulo, detalle="", reintentar=False):
        """Un aviso en medio del hueco de esa IA (cuando sale su web, queda tapado)."""
        if ia in self.avisos:
            self.avisos[ia].destroy()
        aviso = self.avisos[ia] = tk.Frame(self.huecos[ia], bg=FONDO)
        aviso.place(relx=0.5, rely=0.45, anchor="center")
        tk.Label(aviso, text=titulo, bg=FONDO, fg=TEXTO, font=(FUENTE, 14, "bold")).pack()
        if detalle:
            tk.Label(aviso, text=detalle, bg=FONDO, fg=GRIS, font=(FUENTE, 9),
                     wraplength=320, justify="center").pack(pady=(4, 0))
        if reintentar:
            Boton(aviso, "Reintentar", lambda: self.abrir_navegador(ia),
                  principal=True).pack(pady=(14, 0))

    def cerrar(self):
        for proceso in self.navegadores.values():
            try:
                proceso.stdin.close()  # lo nota y se cierra solo, guardando la sesión
            except OSError:
                pass
        self.destroy()


def usar_entorno_del_proyecto():
    """Si falta pywebview, vuelve a arrancar con el Python del .venv del proyecto."""
    if find_spec("webview") is not None:
        return
    carpeta = AQUI / ".venv"
    python = carpeta / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if python.exists() and Path(sys.prefix).resolve() != carpeta.resolve():
        os.execv(python, [str(python), str(AQUI / "interfaz.py"), *sys.argv[1:]])


if __name__ == "__main__":
    usar_entorno_del_proyecto()
    App().mainloop()
