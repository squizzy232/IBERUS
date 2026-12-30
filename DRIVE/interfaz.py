"""DRIVE: Google Drive de verdad (con tu cuenta), dentro de la suite o en su propia ventana.

Es el mismo montaje que MAPA, cambiando la web.

El mapa lo enseña navegador.py: un navegador (pywebview + Qt WebEngine) que va
en otro proceso y se mete dentro del hueco de esta ventana. Aquí se le hace
sitio, se le avisa si cambia el tamaño o el idioma, y si falla se dice.

Arriba, la barra de herramientas:
- Captura: el navegador hace una foto del mapa, se enseña congelada encima
  (recorte.py) para dibujar el recuadro, y se guarda en el ordenador o se manda
  al tablón (al_tablon.py).

Uso: python interfaz.py
"""
import json
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from datetime import datetime
from importlib.util import find_spec
from pathlib import Path
from tkinter import filedialog, messagebox

import idioma  # antes de crear ninguna ventana: así todo sale traducido
import al_tablon
import portapapeles
from estilo import (FONDO, FUENTE, FUENTE_TITULO, GRIS, TEXTO, Boton, PantallaCarga,
                    menu, mostrar_menu, pedir_texto)
from navegador import FALTAN_LIBRERIAS, PERFIL, ruta_oscura
from recorte import Recorte

AQUI = Path(__file__).resolve().parent
REGISTRO = PERFIL / "navegador.log"  # lo que dice el navegador: sirve para ver por qué falla
CAPTURA = PERFIL / "captura.png"     # la foto del mapa que hace el navegador al pedírsela
ESPERA_CAPTURA = 6                   # segundos: si no llega antes, algo ha fallado


def avisar_a_la_suite(aviso):
    """Una línea para la suite, si está dentro de ella (ver SUITE/suite.py)."""
    canal = os.environ.get("IBERUS_AVISOS")
    if canal:
        try:
            os.write(int(canal), (json.dumps(aviso) + "\n").encode())
        except (OSError, ValueError):
            pass  # la suite se está cerrando


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Drive")
        self.geometry("1100x760")
        self.minsize(640, 480)
        self.configure(bg=FONDO)
        self.navegador = None  # el proceso de navegador.py
        self.aviso = None
        self.recorte = None    # la captura congelada mientras se elige el recuadro
        self._borrar_estado = None
        self.llegadas = queue.Queue()  # lo que cuenta navegador.py
        self.descargando = set()       # los nombres de lo que se está descargando

        self._barra()
        # Aquí dentro se dibuja Google Maps (tapa la pantalla de carga cuando sale)
        self.hueco = tk.Frame(self, bg=FONDO)
        self.hueco.pack(fill="both", expand=True)
        self.hueco.bind("<Configure>", lambda e: self._enviar({"tamano": [e.width, e.height]}))

        idioma.al_cambiar(lambda: self._enviar({"idioma": idioma.actual}))
        self.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.after(50, self.abrir_navegador)  # cuando el hueco ya esté en pantalla
        self._leer_llegadas()
        self._vigilar()

    # ---------- Barra de herramientas ----------
    def _barra(self):
        # El título, como en Metadatos, Mutuals y el Tablón: mismo tamaño y mismo fondo
        barra = tk.Frame(self, bg=FONDO, padx=22, pady=14)
        barra.pack(fill="x")
        tk.Label(barra, text="DRIVE", bg=FONDO, fg=TEXTO,
                 font=(FUENTE_TITULO, 24, "bold")).pack(side="left", padx=(0, 18))
        self.btn_captura = Boton(barra, "Captura", self.empezar_captura, padx=12, pady=5)
        if "IBERUS_AVISOS" not in os.environ:  # la suite tiene el suyo, para todo
            self.btn_captura.pack(side="left")
        self.estado = tk.Label(barra, text="", bg=FONDO, fg=GRIS, font=(FUENTE, 9))
        self.estado.pack(side="left", padx=14)

    def _decir(self, texto, fijo=False):
        """Un mensaje en la barra que se borra solo al rato (fijo: se queda hasta el siguiente)."""
        self.estado.configure(text=texto)
        if self._borrar_estado is not None:
            self.after_cancel(self._borrar_estado)
        self._borrar_estado = None if fijo else self.after(6000, lambda: self.estado.configure(text=""))

    # ---------- Captura ----------
    def empezar_captura(self):
        """Pide al navegador una foto del mapa y, cuando llega, deja elegir el recuadro."""
        if self.recorte is not None or self.navegador is None or self.navegador.poll() is not None:
            return
        CAPTURA.unlink(missing_ok=True)
        ruta_oscura(CAPTURA).unlink(missing_ok=True)
        self._enviar({"captura": str(CAPTURA)})
        self.btn_captura.habilitar(False)
        self._esperar_captura(time.monotonic() + ESPERA_CAPTURA)

    def _esperar_captura(self, limite):
        if CAPTURA.exists():
            self._elegir_recuadro()
        elif time.monotonic() > limite:
            self.btn_captura.habilitar(True)
            self._decir("No se pudo sacar la captura")
        else:
            self.after(50, self._esperar_captura, limite)

    def _elegir_recuadro(self):
        foto = tk.PhotoImage(master=self, file=str(CAPTURA))
        try:
            oscura = tk.PhotoImage(master=self, file=str(ruta_oscura(CAPTURA)))
        except tk.TclError:
            oscura = None  # sin ella se elige igual, solo que sin oscurecer
        CAPTURA.unlink(missing_ok=True)
        ruta_oscura(CAPTURA).unlink(missing_ok=True)
        self.recorte = Recorte(self, foto, oscura, [("📋  Copiar", self._copiar, True),
                                            ("💾  Guardar en el ordenador", self._guardar, True),
                                            ("🗂  Mandar al tablón", self._elegir_escritorio, True)],
                               al_cancelar=self._acabar_captura)
        # Encima del hueco: va después en la ventana, así que tapa también al navegador
        self.recorte.place(in_=self.hueco, x=0, y=0, relwidth=1, relheight=1)
        self.recorte.focus_force()  # para que llegue el Esc

    def _acabar_captura(self):
        if self.recorte is not None:
            self.recorte.destroy()
            self.recorte = None
        self.btn_captura.habilitar(True)

    @staticmethod
    def _nombre_captura():
        return f"drive_{datetime.now():%Y-%m-%d_%H-%M-%S}.png"

    def _copiar(self, caja, _boton):
        """Copia el recuadro, para pegarlo con Ctrl+V donde sea."""
        imagen = PERFIL / self._nombre_captura()
        try:
            self.recorte.foto.write(str(imagen), format="png", from_coords=caja)
            portapapeles.copiar_imagen(imagen)
        except (tk.TclError, OSError) as error:
            messagebox.showerror("No se pudo copiar", str(error), parent=self)
            return
        finally:
            imagen.unlink(missing_ok=True)
        self._acabar_captura()
        self._decir("Captura copiada")

    def _guardar(self, caja, _boton):
        destino = filedialog.asksaveasfilename(
            parent=self, title="Guardar captura", defaultextension=".png",
            initialfile=self._nombre_captura(), filetypes=[("Imagen PNG", "*.png")])
        if not destino:
            return  # sigue con el recuadro, por si quiere otra cosa
        try:
            self.recorte.foto.write(destino, format="png", from_coords=caja)
        except (tk.TclError, OSError) as error:
            messagebox.showerror("No se pudo guardar", str(error), parent=self)
            return
        self._acabar_captura()
        self._decir(f"Captura guardada en {destino}")

    def _elegir_escritorio(self, caja, boton):
        """Menú con los escritorios del tablón (y uno nuevo) para mandar el recuadro."""
        if not al_tablon.disponible():
            messagebox.showerror("No está el tablón",
                                 "No se encuentra la carpeta DATOS al lado de MAPA.", parent=self)
            return
        try:
            escritorios = al_tablon.escritorios()
        except Exception as error:  # la base de datos del tablón no se puede abrir
            messagebox.showerror("No se pudo abrir el tablón", str(error), parent=self)
            return
        m = menu(self)
        for tablon_id, nombre in escritorios:
            # Con icono delante: el nombre es tuyo y no se debe traducir
            m.add_command(label=f"🗂  {nombre}",
                          command=lambda i=tablon_id, n=nombre: self._al_tablon(caja, i, n))
        if escritorios:
            m.add_separator()
        m.add_command(label="＋ Nuevo escritorio", command=lambda: self._al_tablon_nuevo(caja))
        m.update_idletasks()
        mostrar_menu(m, boton.winfo_rootx(), boton.winfo_rooty() - m.winfo_reqheight())

    def _al_tablon_nuevo(self, caja):
        nombre = pedir_texto(self, "Nombre del escritorio nuevo", "Drive")
        if nombre:
            self._al_tablon(caja, None, nombre)

    def _al_tablon(self, caja, tablon_id, nombre):
        """Manda el recuadro al escritorio tablon_id (None: uno nuevo llamado nombre)."""
        imagen = PERFIL / self._nombre_captura()  # el tablón se queda con su propia copia
        try:
            self.recorte.foto.write(str(imagen), format="png", from_coords=caja)
            al_tablon.anadir_imagen(imagen, caja[2] - caja[0], caja[3] - caja[1],
                                    tablon_id, nombre_nuevo=nombre)
        except Exception as error:  # disco lleno, base de datos bloqueada...
            messagebox.showerror("No se pudo mandar al tablón", str(error), parent=self)
            return
        finally:
            imagen.unlink(missing_ok=True)
        self._acabar_captura()
        self._decir(f"Captura mandada al tablón: {nombre}")

    # ---------- El navegador ----------
    def abrir_navegador(self):
        """Arranca navegador.py metido en el hueco."""
        if self.aviso is not None:
            self.aviso.destroy()
        self.aviso = PantallaCarga(self.hueco)  # la web la tapa cuando ya se ve
        self.aviso.place(x=0, y=0, relwidth=1, relheight=1)
        self.update_idletasks()  # que el hueco exista y tenga ya su tamaño
        REGISTRO.parent.mkdir(exist_ok=True)
        REGISTRO.parent.chmod(0o700)  # ahí están tus sesiones: que solo las lea tu usuario
        with open(REGISTRO, "w", encoding="utf-8") as registro:
            self.navegador = subprocess.Popen(
                [sys.executable, str(AQUI / "navegador.py"), str(self.hueco.winfo_id()),
                 str(self.hueco.winfo_width()), str(self.hueco.winfo_height()), idioma.actual],
                cwd=AQUI, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=registro,
                text=True)
        threading.Thread(target=self._escuchar, args=(self.navegador.stdout,), daemon=True).start()

    def _escuchar(self, salida):
        """Otro hilo: apunta lo que cuenta el navegador (lo lee _leer_llegadas)."""
        for linea in salida:
            try:
                aviso = json.loads(linea)
            except ValueError:
                continue
            if isinstance(aviso, dict):
                self.llegadas.put(aviso)

    def _leer_llegadas(self):
        try:
            while not self.llegadas.empty():
                aviso = self.llegadas.get()
                if "descarga" in aviso:
                    self._avisar_descarga(aviso["descarga"], aviso.get("estado"))
        finally:
            self.after(100, self._leer_llegadas)

    def _avisar_descarga(self, nombre, estado):
        """Qué se está descargando y cuándo ha acabado: en la barra y a la suite (como NAVEGADOR)."""
        textos = {"empezada": "⬇  Descargando {}…",
                  "terminada": "✓  {} está en tu carpeta de Descargas",
                  "fallida": "✕  No se pudo descargar {}"}
        if estado not in textos:
            return
        if estado == "empezada":
            self.descargando.add(nombre)
            aviso = {"tarea": nombre, "parte": None}
        else:
            self.descargando.discard(nombre)
            aviso = {"tarea": nombre, "fin": True, "hecho": f"Descarga terminada: {nombre}"
                     if estado == "terminada" else f"No se pudo descargar {nombre}"}
        avisar_a_la_suite(aviso)
        self._decir(textos[estado].format(nombre), fijo=estado == "empezada")

    def _enviar(self, aviso):
        """Manda un aviso al navegador (ver navegador.py)."""
        if self.navegador is None or self.navegador.poll() is not None:
            return
        try:
            self.navegador.stdin.write(json.dumps(aviso) + "\n")
            self.navegador.stdin.flush()
        except OSError:
            pass  # se acaba de cerrar: ya lo verá _vigilar

    def _vigilar(self):
        """Si el navegador se cierra solo (o no llega a arrancar), lo dice y deja reintentarlo."""
        if self.navegador is not None and self.navegador.poll() is not None:
            codigo, self.navegador = self.navegador.returncode, None
            for nombre in list(self.descargando):  # se han quedado a medias
                self._avisar_descarga(nombre, "fallida")
            if codigo == FALTAN_LIBRERIAS:
                self._avisar("Falta instalar el navegador de Drive",
                             "En la carpeta DRIVE: pip install -r requirements.txt", reintentar=True)
            else:
                self._avisar("Google Drive se ha cerrado",
                             "Lo que pasó está en DRIVE/perfil/navegador.log", reintentar=True)
        self.after(500, self._vigilar)

    # ---------- Avisos ----------
    def _avisar(self, titulo, detalle="", reintentar=False):
        """Un aviso en medio del hueco (cuando sale el mapa, queda tapado)."""
        if self.aviso is not None:
            self.aviso.destroy()
        self.aviso = tk.Frame(self.hueco, bg=FONDO)
        self.aviso.place(relx=0.5, rely=0.45, anchor="center")
        tk.Label(self.aviso, text=titulo, bg=FONDO, fg=TEXTO,
                 font=(FUENTE, 15, "bold")).pack()
        if detalle:
            tk.Label(self.aviso, text=detalle, bg=FONDO, fg=GRIS,
                     font=(FUENTE, 10)).pack(pady=(4, 0))
        if reintentar:
            Boton(self.aviso, "Reintentar", self.abrir_navegador,
                  principal=True).pack(pady=(14, 0))

    def cerrar(self):
        if self.navegador is not None:
            try:
                self.navegador.stdin.close()  # lo nota y se cierra solo, guardando las cookies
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
