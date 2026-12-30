"""Dorks: encontrar dónde sale un usuario de Instagram, con búsquedas avanzadas ya preparadas.

Se escribe el usuario (y una palabra, si se quiere) y salen las búsquedas, cada una en su tarjeta.
"Abrir" la lleva al Navegador de la suite: los resultados se miran allí, aquí no se recoge nada.
"""
import json
import os
import tkinter as tk
import webbrowser
from tkinter import messagebox

import idioma  # noqa: F401  (antes de crear ninguna ventana: así todo sale traducido)
import dorks
from estilo import (ACENTO, ACENTO_HOVER, BORDE, FONDO, FUENTE, FUENTE_TITULO, GRIS, SUPERFICIE, TEXTO, Boton,
                    campo)

MAXIMO = 80  # letras de la palabra de más


def abrir_web(url):
    """En el Navegador del panel lateral. Suelto, sin la suite, en el navegador de siempre."""
    aviso = {"abrir": "NAVEGADOR", "orden": "ir", "datos": {"url": url}}
    try:
        os.write(int(os.environ["IBERUS_AVISOS"]), (json.dumps(aviso) + "\n").encode())
    except (KeyError, ValueError, OSError):
        webbrowser.open(url)


class Tarjeta(tk.Frame):
    """Una búsqueda, con el usuario en morado, y sus botones."""

    def __init__(self, padre, app, titulo):
        super().__init__(padre, bg=SUPERFICIE, highlightthickness=1, highlightbackground=BORDE)
        self.app, self.busqueda, self._vuelve = app, "", None
        tk.Frame(self, bg=ACENTO, width=3).pack(side="left", fill="y")
        dentro = tk.Frame(self, bg=SUPERFICIE, padx=18, pady=14)
        dentro.pack(side="left", fill="both", expand=True)
        self.btn_abrir = Boton(dentro, "Abrir", self.abrir, principal=True, padx=26)
        self.btn_abrir.pack(side="right", padx=(6, 0))
        self.btn_copiar = Boton(dentro, "Copiar", self.copiar)
        self.btn_copiar.pack(side="right", padx=(16, 0))
        letras = tk.Frame(dentro, bg=SUPERFICIE)
        letras.pack(side="left", fill="x", expand=True)
        tk.Label(letras, text=titulo, bg=SUPERFICIE, fg=TEXTO, font=(FUENTE, 12, "bold")).pack(anchor="w")
        # Un Text, que no se traduce ni se le da la vuelta en árabe: es lo que se busca, tal cual
        self.letra = tk.Text(letras, bg=SUPERFICIE, fg=GRIS, font=(FUENTE, 10), height=1, width=1, wrap="word", bd=0,
                             relief="flat", highlightthickness=0, padx=0, pady=0, cursor="arrow", state="disabled")
        self.letra.tag_configure("usuario", foreground=ACENTO_HOVER)
        self.letra.pack(fill="x", pady=(4, 0))
        self.letra.bind("<Configure>", lambda _e: self._ajustar_alto())

    def poner(self, busqueda, usuario):
        self.busqueda = busqueda
        self.letra.configure(state="normal")
        self.letra.delete("1.0", "end")
        trozos = busqueda.split(usuario)
        for n, trozo in enumerate(trozos):
            self.letra.insert("end", trozo)
            if n < len(trozos) - 1:
                self.letra.insert("end", usuario, "usuario")
        self.letra.configure(state="disabled")
        self._ajustar_alto()

    def _ajustar_alto(self):
        lineas = self.letra.count("1.0", "end-1c", "update", "displaylines")
        lineas = (lineas[0] if isinstance(lineas, tuple) else lineas or 0) + 1
        if self.letra.winfo_width() > 1 and lineas != self.letra.cget("height"):
            self.letra.configure(height=min(lineas, 5))

    def abrir(self):
        abrir_web(dorks.direccion(self.app.buscador, self.busqueda))

    def copiar(self):
        self.clipboard_clear()
        self.clipboard_append(self.busqueda)
        if self._vuelve:
            self.after_cancel(self._vuelve)
        self.btn_copiar.configure(text="Copiado")
        self._vuelve = self.after(1200, self._ya_copiado)

    def _ya_copiado(self):
        self._vuelve = None
        self.btn_copiar.configure(text="Copiar")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Dorks")
        self.geometry("1100x760")
        self.minsize(860, 600)
        self.configure(bg=FONDO)
        self.red, self.usuario, self.buscador = "instagram", None, "Google"
        raiz = tk.Frame(self, bg=FONDO, padx=22, pady=16)
        raiz.pack(fill="both", expand=True)
        tk.Label(raiz, text="DORKS", bg=FONDO, fg=TEXTO, font=(FUENTE_TITULO, 24, "bold")).pack(anchor="w")

        linea = tk.Frame(raiz, bg=FONDO)
        linea.pack(fill="x", pady=(12, 0))
        linea.columnconfigure((0, 1), weight=1, uniform="campos")
        self.texto, self.palabra = tk.StringVar(), tk.StringVar()
        self.entrada = self._campo(linea, 0, "USUARIO DE INSTAGRAM", self.texto)
        self.entrada_palabra = self._campo(linea, 1, "OTRA PALABRA", self.palabra)
        self.btn_buscar = Boton(linea, "Buscar", self.buscar, principal=True, padx=26, pady=9)
        self.btn_buscar.grid(row=1, column=2, sticky="ns")

        self.fila_buscadores = tk.Frame(raiz, bg=FONDO)
        self.fila_buscadores.pack(fill="x", pady=(14, 0))
        self.botones = {}
        for nombre in dorks.BUSCADORES:
            boton = self.botones[nombre] = Boton(self.fila_buscadores, nombre, lambda n=nombre: self.elegir(n))
            boton.pack(side="left", padx=(0, 6))

        self.sitio = tk.Frame(raiz, bg=FONDO)
        self.sitio.pack(fill="x", pady=(14, 0))
        self.tarjetas = [Tarjeta(self.sitio, self, titulo) for titulo in dorks.REDES[self.red]["titulos"]]
        self.elegir(self.buscador)
        self.entrada.focus_set()

    def _campo(self, linea, columna, titulo, variable):
        tk.Label(linea, text=titulo, bg=FONDO, fg=GRIS, font=(FUENTE, 8, "bold")).grid(
            row=0, column=columna, sticky="w", pady=(0, 4))
        entrada = campo(linea, variable)
        entrada.configure(font=(FUENTE, 13))
        entrada.copiable = True  # con el clic derecho, sin marcarlo (ver SUITE/seleccion.py)
        entrada.grid(row=1, column=columna, sticky="ew", padx=(0, 8), ipady=7)
        for tecla in ("<Return>", "<KP_Enter>"):
            entrada.bind(tecla, lambda _e: self.buscar())
        return entrada

    def buscar(self):
        """Prepara las búsquedas del usuario escrito."""
        if not self.texto.get().strip():
            self.entrada.focus_set()
            return
        usuario = dorks.leer_usuario(self.texto.get(), self.red)
        if usuario is None:
            messagebox.showwarning("Dorks", "Ese usuario no es válido", parent=self)
            self.entrada.focus_set()
            return
        self.usuario = usuario
        self.texto.set(usuario)
        self.palabra.set(self.palabra.get().strip()[:MAXIMO])
        self.palabra_buscada = self.palabra.get()
        self._pintar()

    def elegir(self, buscador):
        self.buscador = buscador
        for nombre, boton in self.botones.items():
            boton.marcar(nombre == buscador)
        self._pintar()

    def _pintar(self):
        if self.usuario is None:
            return
        for tarjeta, (_titulo, busqueda) in zip(self.tarjetas, dorks.busquedas(
                self.usuario, self.buscador, self.palabra_buscada, self.red)):
            tarjeta.poner(busqueda, self.usuario)
            tarjeta.pack(fill="x", pady=(0, 10))


if __name__ == "__main__":
    App().mainloop()
