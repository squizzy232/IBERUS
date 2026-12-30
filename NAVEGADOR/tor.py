"""Tor para el navegador: usa el del sistema si ya está en marcha (puerto 9050) y, si no,
arranca uno propio solo mientras haga falta, con sus datos en perfil/tor. Ese es el de
tor-portable/ (viene con IBERUS, con sus librerías: ver tor-portable/LEEME.txt) o, si no
está, uno instalado en el sistema.

Cuenta cómo va por una cola: ("progreso", %), ("listo", puerto) o ("fallo", motivo), con
motivo "falta" (no está instalado) o "cerrado" (se ha cerrado antes de conectar).
"""
import ctypes
import os
import re
import shutil
import signal
import socket
import subprocess
import threading
from pathlib import Path

PUERTO_SISTEMA = 9050
PORTABLE = Path(__file__).resolve().parent / "tor-portable"


def programa_tor():
    """(ruta del programa, variables de entorno que necesita), o None si no hay ninguno."""
    propio = PORTABLE / "tor" / "tor"
    if propio.is_file() and os.access(propio, os.X_OK):
        librerias = str(propio.parent)
        anteriores = os.environ.get("LD_LIBRARY_PATH")
        return str(propio), {**os.environ, "LD_LIBRARY_PATH": librerias + (
            os.pathsep + anteriores if anteriores else "")}
    instalado = shutil.which("tor")
    return (instalado, dict(os.environ)) if instalado else None


def _escucha(puerto):
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", puerto)) == 0


def _puerto_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _morir_con_el_padre():
    """En el proceso de Tor: si se cierra el navegador (o lo cierra la suite), él también."""
    try:
        ctypes.CDLL("libc.so.6").prctl(1, signal.SIGTERM)  # 1: PR_SET_PDEATHSIG
    except OSError:
        pass


class Tor:
    def __init__(self, carpeta, cola):
        self.carpeta, self.cola = carpeta, cola
        self.proceso = None

    def arrancar(self):
        if self.proceso is not None and self.proceso.poll() is None:
            return  # ya está (conectando o conectado)
        if _escucha(PUERTO_SISTEMA):
            self.cola.put(("listo", PUERTO_SISTEMA))
            return
        encontrado = programa_tor()
        if encontrado is None:
            self.cola.put(("fallo", "falta"))
            return
        programa, entorno = encontrado
        datos = PORTABLE / "data"  # los mapas de IP por país, si es el de tor-portable
        geoip = (["--GeoIPFile", str(datos / "geoip"), "--GeoIPv6File", str(datos / "geoip6")]
                 if programa.startswith(str(PORTABLE)) else [])
        self.carpeta.mkdir(parents=True, exist_ok=True)
        self.carpeta.chmod(0o700)  # Tor no arranca si otros pueden leerla
        puerto = _puerto_libre()
        self.proceso = subprocess.Popen(
            [programa, "--SocksPort", f"127.0.0.1:{puerto}", "--DataDirectory", str(self.carpeta),
             "--ControlPort", "0", "--Log", "notice stdout", *geoip],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, env=entorno, preexec_fn=_morir_con_el_padre)
        threading.Thread(target=self._leer, args=(self.proceso, puerto), daemon=True).start()

    def _leer(self, proceso, puerto):
        for linea in proceso.stdout:
            hecho = re.search(r"Bootstrapped (\d+)%", linea)
            if hecho:
                self.cola.put(("progreso", int(hecho.group(1))))
                if hecho.group(1) == "100":
                    self.cola.put(("listo", puerto))
        if proceso is self.proceso:
            self.cola.put(("fallo", "cerrado"))

    def parar(self):
        if self.proceso is not None and self.proceso.poll() is None:
            self.proceso.terminate()
        self.proceso = None
