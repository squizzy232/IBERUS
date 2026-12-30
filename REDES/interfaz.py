"""REDES: Instagram, Twitter, YouTube y LinkedIn, con tu cuenta, dentro de la suite.

La suite lo enseña en el panel lateral, con el botón "REDES SOCIALES". También se puede
abrir solo, en su propia ventana.

Es como IA: arriba, una pestaña por red. Cada una va en su propio navegador (navegador.py,
en otro proceso, metido en un hueco de esta ventana) y al cambiar de una a otra la que se
deja sigue abierta por detrás. No es un navegador para buscar (para eso está NAVEGADOR):
cada pestaña solo enseña su red.

Los archivos que se sueltan encima (desde el Baúl de la suite o desde el explorador) los
recibe esta ventana y se los pasa a la red que se ve.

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


def registro(red):
    """Donde escribe el navegador de esa red lo que le pasa: sirve para ver por qué falla."""
    return PERFIL / f"{red}.log"


class App(VentanaBase):
    def __init__(self):
        super().__init__()
        self.title("Redes sociales")
        self.geometry("480x800")
        self.minsize(360, 480)
        self.configure(bg=FONDO)
        self.actual = None     # la red que se ve ahora (None: la pantalla de elegir)
        self.huecos = {}       # red -> marco donde se dibuja su web
        self.navegadores = {}  # red -> su proceso de navegador.py
        # Al cambiar de idioma, a todas las webs abiertas (recargan en el nuevo)
        idioma.al_cambiar(lambda: [self._enviar(red, {"idioma": idioma.actual})
                                   for red in list(self.navegadores)])
        self.cargando = set()  # las que aún enseñan la pantalla de carga
        self.avisos = {}       # red -> la pantalla de carga o el aviso del fallo, en su hueco

        # Lo que puede pedir la suite (ver incrustar.py): enseñar una red, o sacar mutuals
        self.ordenes = {red: lambda r=red: self.elegir(r) for red in SITIOS}
        self.ordenes["sacar_mutuals"] = self.sacar_mutuals
        self.ordenes["ir"] = self.ir  # abrir una dirección en su red (lo pide MUTUALS)
        self.ir_pendiente = {}         # red -> dirección, para cuando arranque su navegador
        self.de_redes = queue.Queue()  # lo que cuentan los navegadores al sacar mutuals
        self.capa = None               # el aviso o la barra de mutuals, encima de la web

        self._barra()
        self.cuerpo = tk.Frame(self, bg=FONDO)
        self.cuerpo.pack(fill="both", expand=True)
        self.eleccion = self._pantalla_eleccion()
        self.eleccion.pack(fill="both", expand=True)
        self.telon = Telon(self.cuerpo)  # los cambios, fundiendo a negro
        self.listas = queue.Queue()      # los navegadores cuya web ya se puede enseñar
        self._leer_de_redes()

        self.protocol("WM_DELETE_WINDOW", self.cerrar)
        self._vigilar()
        self._leer_listas()

    # ---------- Elegir red ----------
    def _barra(self):
        """Arriba, una pestaña por red para cambiar cuando quieras."""
        barra = tk.Frame(self, bg=SUPERFICIE, padx=10, pady=6)
        barra.pack(fill="x")
        # A la derecha del todo, ir atrás y adelante en la red que se ve (antes que las pestañas:
        # si no cabe todo, que no sean ellos los que se quedan fuera)
        self.historial = {}  # red -> (si se puede ir atrás, si se puede ir adelante)
        self.btn_adelante = Boton(barra, "→", lambda: self._mover("adelante"), padx=8, pady=5)
        self.btn_atras = Boton(barra, "←", lambda: self._mover("atras"), padx=8, pady=5)
        self.btn_adelante.pack(side="right", padx=(4, 0))
        self.btn_atras.pack(side="right")
        self._poner_flechas()
        self.pestanas = {}
        for red, sitio in SITIOS.items():
            self.pestanas[red] = Boton(barra, sitio["nombre"], lambda i=red: self.elegir(i),
                                      padx=12, pady=5)
            self.pestanas[red].pack(side="left", padx=(0, 6))
        tk.Frame(self, bg=BORDE, height=1).pack(fill="x")

    def _poner_flechas(self):
        """Encendidas solo si hay adónde ir."""
        atras, adelante = self.historial.get(self.actual, (False, False))
        self.btn_atras.habilitar(atras)
        self.btn_adelante.habilitar(adelante)

    def _mover(self, hacia):
        if not (self.capa is not None and getattr(self.capa, "sacando", False)):
            self._enviar(self.actual, {hacia: True})  # (sacando mutuals, no: lo cortaría)

    def _pantalla_eleccion(self):
        """Lo primero que se ve: que escojas con las pestañas de arriba."""
        pantalla = tk.Frame(self.cuerpo, bg=FONDO)
        self.titulo = tk.Label(pantalla, text="Escoge una red social", bg=FONDO, fg=TEXTO,
                               font=(FUENTE, 15, "bold"))
        self.titulo.place(relx=0.5, rely=0.42, anchor="center")
        return pantalla

    def ir(self, datos):
        """Enseña la red y abre en ella esa dirección (un perfil, por ejemplo)."""
        red, url = datos.get("red"), datos.get("url")
        if red not in SITIOS or not url:
            return
        self.elegir(red)
        if red in self.navegadores and self._sacando(red):
            self.ir_pendiente[red] = url  # ahora cortaría lo de los mutuals: cuando acabe
        elif red in self.navegadores:
            self._enviar(red, {"ir": url})
        else:  # aún no ha arrancado: en cuanto lo haga
            self.ir_pendiente[red] = url

    def elegir(self, red):
        """Enseña esa red. La primera vez arranca su navegador; las demás, ya estaba abierto."""
        if red == self.actual:
            return
        self.actual = red
        for otra, pestana in self.pestanas.items():
            pestana.marcar(otra == red)
        self._poner_flechas()
        self._avisar_suite({"red": red})
        self.telon.fundir(self._ensenar, lambda: self.actual in self.cargando)

    @staticmethod
    def _avisar_suite(aviso):
        """Le cuenta algo a la suite (qué red se ve, o que hay listas de mutuals). Devuelve
        si se ha podido (suelto, sin la suite, no)."""
        try:
            os.write(int(os.environ["IBERUS_AVISOS"]), (json.dumps(aviso) + "\n").encode())
            return True
        except (KeyError, ValueError, OSError):
            return False

    def _ensenar(self):
        """Pone a la vista la que toca (actual) y esconde las demás. Con el telón en negro."""
        red = self.actual
        self.eleccion.pack_forget()
        for hueco in self.huecos.values():
            hueco.pack_forget()
        if red not in self.huecos:
            hueco = tk.Frame(self.cuerpo, bg=FONDO)
            hueco.bind("<Configure>",
                       lambda e: self._enviar(red, {"tamano": [e.width, e.height]}))
            if DND_FILES:
                hueco.drop_target_register(DND_FILES)
                hueco.dnd_bind("<<Drop>>", lambda e: self._soltar(red, e))
            self.huecos[red] = hueco
        self.huecos[red].pack(fill="both", expand=True)
        if red not in self.navegadores:
            self.abrir_navegador(red)

    # ---------- Los navegadores ----------
    def abrir_navegador(self, red):
        """Arranca navegador.py de esa red metido en su hueco."""
        hueco = self.huecos[red]
        self.historial.pop(red, None)  # empieza de nuevo
        self._poner_flechas()
        if red in self.avisos:
            self.avisos[red].destroy()
        self.avisos[red] = PantallaCarga(hueco)  # la web la tapa cuando ya se ve
        self.avisos[red].place(x=0, y=0, relwidth=1, relheight=1)
        self.cargando.add(red)
        self.update_idletasks()  # que el hueco exista y tenga ya su tamaño
        PERFIL.mkdir(exist_ok=True)
        PERFIL.chmod(0o700)  # ahí están tus sesiones: que solo las lea tu usuario
        with open(registro(red), "w", encoding="utf-8") as salida:
            leer, escribir = os.pipe()  # por aquí avisa de que su web ya se puede ver
            leer_red, escribir_red = os.pipe()  # ...y por aquí, cómo va al sacar mutuals
            self.navegadores[red] = subprocess.Popen(
                [sys.executable, str(AQUI / "navegador.py"), red, str(hueco.winfo_id()),
                 str(hueco.winfo_width()), str(hueco.winfo_height())],
                cwd=AQUI, stdin=subprocess.PIPE, stdout=salida, stderr=subprocess.STDOUT,
                text=True, pass_fds=(escribir, escribir_red),
                env={**os.environ, "REDES_IDIOMA": idioma.actual, "AVISAR_LISTA": str(escribir),
                     "AVISOS_RED": str(escribir_red)})
            if red in self.ir_pendiente:
                self._enviar(red, {"ir": self.ir_pendiente.pop(red)})

        os.close(escribir)
        os.close(escribir_red)
        threading.Thread(target=self._esperar_lista, args=(red, leer), daemon=True).start()
        threading.Thread(target=self._escuchar_red, args=(leer_red,), daemon=True).start()

    def _escuchar_red(self, canal):
        """Hilo aparte: lo que cuenta un navegador al sacar mutuals (una línea JSON cada vez)."""
        with open(canal, encoding="utf-8") as avisos:
            for linea in avisos:
                try:
                    self.de_redes.put(json.loads(linea))
                except ValueError:
                    pass

    def _esperar_lista(self, red, canal):
        """Hilo aparte: el navegador escribe algo cuando su web ya está (tkinter, solo desde
        el principal). Si se cierra antes, no llega nada."""
        with open(canal, "rb") as avisos:
            if avisos.read(1):
                self.listas.put(red)

    def _leer_listas(self):
        while not self.listas.empty():
            red = self.listas.get()
            self.cargando.discard(red)
            salir = lambda red=red: self._enviar(red, {"salir": True})  # que se ponga a la vista
            if red == self.actual:
                self.telon.destapar(salir)
            else:
                salir()
        self.after(40, self._leer_listas)

    def _soltar(self, red, ev):
        """Archivos soltados en el hueco de esa red: que su navegador los suelte en la página."""
        hueco = self.huecos[red]
        self._enviar(red, {"soltar": list(self.tk.splitlist(ev.data)),
                          "x": ev.x_root - hueco.winfo_rootx(),
                          "y": ev.y_root - hueco.winfo_rooty()})
        return ev.action

    def _enviar(self, red, aviso):
        """Manda un aviso al navegador de esa red (ver navegador.py)."""
        proceso = self.navegadores.get(red)
        if proceso is None or proceso.poll() is not None:
            return
        try:
            proceso.stdin.write(json.dumps(aviso) + "\n")
            proceso.stdin.flush()
        except OSError:
            pass  # se acaba de cerrar: ya lo verá _vigilar

    def _vigilar(self):
        """Si un navegador se cierra solo (o no llega a arrancar), lo dice y deja reintentarlo."""
        for red, proceso in list(self.navegadores.items()):
            if proceso.poll() is None:
                continue
            del self.navegadores[red]
            self.cargando.discard(red)
            if proceso.returncode == FALTAN_LIBRERIAS:
                self._avisar(red, "Falta instalar el navegador de redes",
                             "En la carpeta REDES: mira cómo en README.md",
                             reintentar=True)
            else:
                self._avisar(red, f"{SITIOS[red]['nombre']} se ha cerrado",
                             f"Lo que pasó está en REDES/perfil/{red}.log", reintentar=True)
        self.after(500, self._vigilar)

    # ---------- Sacar mutuals (ver mutuals_ig.py) ----------
    def sacar_mutuals(self):
        """El botón "Obtener mutuals" de la suite: con Instagram o con X."""
        if self.capa is not None and getattr(self.capa, "sacando", False):
            return  # ya está en ello: la barra lo dice
        red = self.actual
        if red not in ("instagram", "twitter"):
            self._mensaje("De momento, solo con Instagram y X",
                          "Abre la pestaña de Instagram o la de X, entra en un perfil y vuelve a pulsar.")
            return
        if red in self.cargando or red not in self.navegadores:
            self._mensaje(f"{SITIOS[red]['nombre']} aún está cargando",
                          "Espera a que salga y vuelve a pulsar.")
            return
        from mutuals_ig import PAUSA_X
        self.red_mutuals = red
        datos = {"carpeta": str(PERFIL / "mutuals")}
        if red == "twitter":
            datos.update(dominio="x.com", pausa=PAUSA_X)
        self._enviar(red, {"mutuals": datos})

    def _sacando(self, red):
        """Si se están sacando los mutuals de un perfil de esa red."""
        return (self.capa is not None and getattr(self.capa, "sacando", False)
                and getattr(self, "red_mutuals", None) == red)

    def _acabado(self, hecho=None):
        """Los mutuals, terminados o parados: se le dice a la suite, y a la dirección que esperaba."""
        self._avisar_suite({"tarea": "mutuals", "fin": True, "hecho": hecho})
        red = getattr(self, "red_mutuals", None)
        if red in self.navegadores and red in self.ir_pendiente:
            self._enviar(red, {"ir": self.ir_pendiente.pop(red)})

    def _leer_de_redes(self):
        try:
            while not self.de_redes.empty():
                self._de_redes(self.de_redes.get())
        finally:
            self.after(100, self._leer_de_redes)

    def _de_redes(self, aviso):
        if "historial" in aviso:
            self.historial[aviso["historial"]] = aviso["atras"], aviso["adelante"]
            self._poner_flechas()
            return
        estado = aviso.get("estado")
        if estado == "sin_perfil":
            self._mensaje("Entra en un perfil",
                          "Abre el perfil del que quieras sacar los mutuals y "
                          "vuelve a pulsar «Obtener mutuals».")
        elif estado == "empieza":
            self.usuario_mutuals = aviso["usuario"]
            self._barra_mutuals("Empezando…")
            self._avisar_suite({"tarea": "mutuals", "parte": None})
        elif estado == "lista":
            nombre = "seguidores" if aviso["lista"] == "followers" else "seguidos"
            self._barra_mutuals(f"Sacando {nombre} de @{self.usuario_mutuals}: {aviso['nombres']}")
        elif estado == "parado":
            self._quitar_capa()
            self._acabado()
        elif estado == "listo":
            self._quitar_capa()
            datos = {k: aviso[k] for k in ("usuario", "rutas", "seguidores", "seguidos")}
            datos["red"] = aviso.get("red", "ig")
            # Para la suite, la peor de las dos (cada .har lleva la suya dentro, para MUTUALS)
            cuales = {e["estado"] for e in aviso.get("estados", {}).values()}
            datos["estado"] = next((e for e in ("incompleta", "sin_comprobar", "completa") if e in cuales),
                                   "sin_comprobar")
            if not self._avisar_suite({"mutuals_listos": datos}):
                self._mensaje({"incompleta": "Listas incompletas", "sin_comprobar": "Listas sin comprobar"}
                              .get(datos["estado"], "Listas guardadas"),
                              f"{aviso['seguidores']} seguidores y {aviso['seguidos']} seguidos, "
                              f"en {Path(aviso['rutas'][0]).parent}")
            self._acabado()  # de decirlo se encarga la suite, con MUTUALS
        elif estado == "fallo":
            motivos = {"sin_enlace": "No se ve la lista de seguidores o seguidos: ¿es una cuenta "
                                     "privada que no sigues, o no has iniciado sesión?",
                       "sin_ventana": "La lista no se ha abierto. Prueba otra vez dentro de un rato."}
            self._mensaje("No se han podido sacar los mutuals",
                          motivos.get(aviso.get("motivo"), "Algo ha fallado. Lo que pasó está en "
                                                            f"REDES/perfil/{getattr(self, 'red_mutuals', 'instagram')}.log"))
            self._acabado("No se han podido sacar los mutuals")

    def _quitar_capa(self):
        if self.capa is not None:
            self.capa.destroy()
            self.capa = None

    def _mensaje(self, titulo, detalle):
        """Un aviso en medio, por encima de la web, con un botón para quitarlo."""
        self._quitar_capa()
        capa = self.capa = tk.Frame(self.cuerpo, bg=SUPERFICIE, padx=26, pady=22,
                                    highlightthickness=1, highlightbackground=BORDE)
        tk.Label(capa, text=titulo, bg=SUPERFICIE, fg=TEXTO, font=(FUENTE, 14, "bold")).pack()
        tk.Label(capa, text=detalle, bg=SUPERFICIE, fg=GRIS, font=(FUENTE, 10), wraplength=300,
                 justify="center").pack(pady=(6, 0))
        Boton(capa, "Entendido", self._quitar_capa, principal=True).pack(pady=(16, 0))
        capa.place(relx=0.5, rely=0.42, anchor="center")
        capa.lift()

    def _barra_mutuals(self, texto):
        """Abajo, por encima de la web: cómo va, y un botón para pararlo."""
        if self.capa is None or not getattr(self.capa, "sacando", False):
            self._quitar_capa()
            capa = self.capa = tk.Frame(self.cuerpo, bg=SUPERFICIE, padx=12, pady=8,
                                        highlightthickness=1, highlightbackground=BORDE)
            capa.sacando = True
            capa.texto = tk.Label(capa, bg=SUPERFICIE, fg=TEXTO, font=(FUENTE, 10), anchor="w")
            capa.texto.pack(side="left", fill="x", expand=True)
            Boton(capa, "Parar", lambda: self._enviar(getattr(self, "red_mutuals", "instagram"),
                                                       {"mutuals_parar": True}),
                  padx=10, pady=3).pack(side="right")
            capa.place(relx=0, rely=1, relwidth=1, anchor="sw")
        self.capa.texto.configure(text=texto)
        self.capa.lift()

    # ---------- Avisos ----------
    def _avisar(self, red, titulo, detalle="", reintentar=False):
        """Un aviso en medio del hueco de esa red (cuando sale su web, queda tapado)."""
        if red in self.avisos:
            self.avisos[red].destroy()
        aviso = self.avisos[red] = tk.Frame(self.huecos[red], bg=FONDO)
        aviso.place(relx=0.5, rely=0.45, anchor="center")
        tk.Label(aviso, text=titulo, bg=FONDO, fg=TEXTO, font=(FUENTE, 14, "bold")).pack()
        if detalle:
            tk.Label(aviso, text=detalle, bg=FONDO, fg=GRIS, font=(FUENTE, 9),
                     wraplength=320, justify="center").pack(pady=(4, 0))
        if reintentar:
            Boton(aviso, "Reintentar", lambda: self.abrir_navegador(red),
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
