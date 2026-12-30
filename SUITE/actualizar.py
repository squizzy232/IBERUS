"""Poner al día lo que IBERUS usa de fuera, por detrás y sin que se note: las librerías de cada
herramienta (user-scanner, el navegador Qt, pywebview...) y el Tor del Navegador.

Cada vez que se abre la suite se mira si hay algo nuevo. Si lo hay, se instala en una copia
(.venv.nuevo, al lado de .venv), se comprueba que funciona y se deja lista; la de siempre no se
toca. El cambio de una por otra es un instante, y solo con la herramienta cerrada: al abrirla, o al
abrir o cerrar la suite. Si algo falla (sin internet, sin sitio, una versión que no va) o se cierra
a medias, la copia se tira y todo sigue como estaba.

Qué librerías: las de requirements.txt y las que ellas necesitan, sin pasar de lo que admitan.
Lo que se ha hecho queda en actualizaciones.log.
"""
import ctypes
import fcntl
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import threading
import time
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CARPETAS = {"KERMINAL": "KERMINAL(version IBERUS)"}  # las que no se llaman como su herramienta
LISTO = "iberus_listo"      # el archivo que dice que una copia está entera y comprobada
PRIMERO = ("USUARIOS",)     # la que más cambia
SIN_WEB = "import tkinterdnd2, PIL.Image, PIL.ImageTk"
QT = "from PyQt6 import QtWebEngineWidgets"
# Qué tiene que funcionar con lo nuevo antes de darlo por bueno
PRUEBAS = {
    "USUARIOS": "import busqueda; busqueda.comprobar()",
    CARPETAS["KERMINAL"]: "import wcwidth, pyte; pyte.Stream(pyte.Screen(80, 24)).feed('hola')",
    "NAVEGADOR": f"{QT}; import qtpy.QtWebEngineWidgets, tkinterdnd2",
    "IA": f"{QT}; import webview.platforms.qt, tkinterdnd2",
    "MAPA": f"{QT}; import webview.platforms.qt",
    "DRIVE": f"{QT}; import webview.platforms.qt",
    "REDES": "import webview.platforms.qt, tkinterdnd2",
    "MUTUALS": "import tkinterdnd2",
    **dict.fromkeys(("BAUL", "DATOS", "FOTOGRAMETRIA", "SUITE"), SIN_WEB),
    "METADATOS": f"{SIN_WEB}, pillow_heif",
}
TOR_VERSION = "https://aus1.torproject.org/torbrowser/update_3/release/download-linux-x86_64.json"
TOR_PAQUETE = "https://dist.torproject.org/torbrowser/{0}/tor-expert-bundle-linux-x86_64-{0}.tar.gz"
TOR_CLAVE = AQUI / "tor_clave.gpg"  # la de los Tor Browser Developers: EF6E286D...93298290


class Parado(Exception):
    """Se está cerrando la suite."""


def _nuevo(destino):
    return destino.with_name(destino.name + ".nuevo")


def _cambiar(destino):
    """Pone la copia nueva en el sitio de la de siempre. Devuelve dónde queda la vieja."""
    nuevo, viejo = _nuevo(destino), destino.with_name(destino.name + ".viejo")
    if viejo.exists():
        shutil.rmtree(viejo)
    (nuevo / LISTO).unlink()
    try:  # las dos a la vez: en ningún momento falta la herramienta
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.renameat2(-100, os.fsencode(nuevo), -100, os.fsencode(destino), 2):  # 2: RENAME_EXCHANGE
            raise OSError(ctypes.get_errno())
        nuevo.rename(viejo)
    except (OSError, AttributeError):
        destino.rename(viejo)
        nuevo.rename(destino)
    return viejo


class Actualizador:
    def __init__(self, proyectos=AQUI.parent):
        self.proyectos = Path(proyectos)
        self.registro = self.proyectos / "SUITE" / "actualizaciones.log"
        self.tocando = None    # la carpeta (.venv o tor-portable) que se está poniendo al día
        self._parada = False
        self._proceso = None
        self._llave = threading.Lock()

    # ---------- Lo que usa la suite ----------
    def empezar(self):
        threading.Thread(target=self._todo, daemon=True).start()

    def ocupada(self, carpeta):
        """Si a esa herramienta se le está instalando ahora algo nuevo."""
        return self.tocando is not None and self.tocando in self._piezas(carpeta)

    def aplicar(self, carpeta=None, cerrando=False):
        """Cambia a lo nuevo que esté listo y nadie esté usando (de una herramienta, o de todas)."""
        viejas = []
        for destino in self._piezas(carpeta):
            if not (_nuevo(destino) / LISTO).is_file():
                continue
            propia = destino == Path(sys.prefix).resolve()  # la de la propia suite
            if (propia and not cerrando) or self._en_uso(destino, salvo_yo=cerrando):
                continue
            try:
                viejas.append(_cambiar(destino))
                self._apuntar(f"{destino.relative_to(self.proyectos)}: puesta la versión nueva")
            except OSError as error:
                self._apuntar(f"{destino}: no se pudo cambiar ({error})")
        borrar = lambda: [shutil.rmtree(v, ignore_errors=True) for v in viejas]  # noqa: E731
        if cerrando:
            borrar()
        elif viejas:
            threading.Thread(target=borrar, daemon=True).start()

    def parar(self):
        with self._llave:
            self._parada = True
            if self._proceso is not None and self._proceso.poll() is None:
                try:
                    os.killpg(self._proceso.pid, signal.SIGTERM)
                except OSError:
                    pass

    # ---------- Qué hay ----------
    def _piezas(self, carpeta=None):
        """Las carpetas que se cambian enteras. Algunas herramientas comparten su .venv."""
        carpetas = [self.proyectos / CARPETAS.get(carpeta, carpeta)] if carpeta else sorted(
            self.proyectos.iterdir(), key=lambda c: (c.name not in PRIMERO, c.name))
        piezas = []
        for c in carpetas:
            for pieza in (c / ".venv", c / "tor-portable"):
                if pieza.is_dir() and pieza.resolve() not in piezas:
                    piezas.append(pieza.resolve())
        return piezas

    def _de_quien(self, venv):
        return [c for c in sorted(self.proyectos.iterdir())
                if (c / "requirements.txt").is_file() and (c / ".venv").resolve() == venv]

    def _en_uso(self, destino, salvo_yo=False):
        """Si algún programa abierto es de esa carpeta (se mira en con qué se arrancó)."""
        nombres = {str(destino)}
        if destino.name == ".venv":
            nombres |= {str(c / ".venv") for c in self._de_quien(destino)}
        for proceso in Path("/proc").glob("[0-9]*"):
            if salvo_yo and proceso.name == str(os.getpid()):
                continue
            try:
                orden = (proceso / "cmdline").read_bytes().decode(errors="replace")
            except OSError:
                continue
            if any(f"{n}/" in orden for n in nombres):
                return True
        return False

    # ---------- El trabajo, en su hilo ----------
    def _todo(self):
        try:
            with open(self.proyectos / "SUITE" / ".actualizando", "w") as llave:
                fcntl.flock(llave, fcntl.LOCK_EX | fcntl.LOCK_NB)  # solo una suite a la vez
                self._con = llave.fileno()  # la heredan los programas que arranca
                for destino in self._piezas():
                    try:
                        self._una(destino)
                    except Parado:
                        return
                    except Exception as error:  # sin internet, sin sitio...: otra vez será
                        self._apuntar(f"{destino.relative_to(self.proyectos)}: {error}")
                    finally:
                        self.tocando = None
        except OSError:
            pass  # ya lo está haciendo otra

    def _una(self, destino):
        nuevo = _nuevo(destino)
        if (nuevo / LISTO).is_file():
            return  # hay una esperando a que se cierre la herramienta
        for resto in (nuevo, destino.with_name(destino.name + ".viejo")):
            if resto.exists():
                shutil.rmtree(resto)
        try:
            hecho = self._venv(destino, nuevo) if destino.name == ".venv" else self._tor(destino, nuevo)
            if hecho:
                (nuevo / LISTO).touch()
                self._apuntar(f"{destino.relative_to(self.proyectos)}: lista {hecho}")
        finally:
            if nuevo.exists() and not (nuevo / LISTO).is_file():
                shutil.rmtree(nuevo, ignore_errors=True)

    def _venv(self, destino, nuevo):
        suyas = self._de_quien(destino)
        if not suyas:
            return None
        pip = ["-m", "pip", "install", "--quiet", "--upgrade", "--upgrade-strategy", "eager",
               "--only-binary", ":all:", "--disable-pip-version-check", "--no-input",
               "--timeout", "10", "--retries", "1"]
        for c in suyas:
            pip += ["-r", str(c / "requirements.txt")]
        informe = json.loads(self._hacer([destino / "bin" / "python", *pip, "--dry-run", "--report", "-"], 180))
        cambios = [(p["metadata"]["name"], p["metadata"]["version"]) for p in informe["install"]]
        if not cambios:
            return None
        self.tocando = destino
        self._hacer(["cp", "-a", "--reflink=auto", destino, nuevo], 300)
        self._hacer([nuevo / "bin" / "python", *pip], 1800)
        for c in suyas:
            self._hacer([nuevo / "bin" / "python", "-c", PRUEBAS.get(c.name, "pass")], 90, cwd=c)
        for programa in (nuevo / "bin").iterdir():  # los que ha creado pip apuntan a la copia
            if programa.is_file() and not programa.is_symlink():
                texto = programa.read_bytes()
                if texto.startswith(b"#!") and os.fsencode(nuevo) in texto:
                    programa.write_bytes(texto.replace(os.fsencode(nuevo), os.fsencode(destino)))
        return ", ".join(f"{nombre} {version}" for nombre, version in cambios)

    def _tor(self, destino, nuevo):
        """El Tor Expert Bundle, solo si lo firma el Tor Project."""
        leeme = (destino / "LEEME.txt").read_text(encoding="utf-8")
        actual = re.search(r"Bundle ([\d.]+)", leeme).group(1)
        with urllib.request.urlopen(TOR_VERSION, timeout=15) as r:
            ultima = json.load(r)["version"]
        if not re.fullmatch(r"\d+(\.\d+)+", ultima):
            raise ValueError("versión de Tor desconocida")
        numeros = lambda v: tuple(map(int, v.split(".")))  # noqa: E731
        if numeros(ultima) <= numeros(actual):
            return None
        self.tocando = destino
        nuevo.mkdir()
        paquete, firma, url = nuevo / "tor.tar.gz", nuevo / "tor.asc", TOR_PAQUETE.format(ultima)
        for direccion, archivo in ((url, paquete), (url + ".asc", firma)):
            with urllib.request.urlopen(direccion, timeout=20) as r, open(archivo, "wb") as f:
                while trozo := r.read(1 << 18):
                    if self._parada:
                        raise Parado
                    f.write(trozo)
        self._hacer(["gpgv", "--keyring", TOR_CLAVE, firma, paquete], 60)
        with tarfile.open(paquete) as tar:
            tar.extractall(nuevo, filter="data")
        paquete.unlink()
        firma.unlink()
        shutil.rmtree(nuevo / "debug", ignore_errors=True)  # no hace falta
        dice = self._hacer([nuevo / "tor" / "tor", "--version"], 20,
                           env={**os.environ, "LD_LIBRARY_PATH": str(nuevo / "tor")})
        version = re.search(r"Tor version ([\d.]+\d)", dice).group(1)
        (nuevo / "LEEME.txt").write_text(
            re.sub(r"\(Tor [\d.]+\)", f"(Tor {version})", leeme.replace(actual, ultima)), encoding="utf-8")
        return f"Tor {version}"

    def _hacer(self, orden, segundos, **mas):
        """Un programa, sin prisa (que no le quite sitio a nada). Devuelve lo que escribe."""
        orden = [str(x) for x in orden]
        for lento in (["ionice", "-c3"], ["nice", "-n19"]):
            if shutil.which(lento[0]):
                orden = lento + orden
        mas.setdefault("env", {**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONDONTWRITEBYTECODE": "1"})
        mas["env"].pop("IBERUS_AVISOS", None)
        with self._llave:
            if self._parada:
                raise Parado
            proceso = self._proceso = subprocess.Popen(
                orden, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, errors="replace", start_new_session=True, pass_fds=(self._con,), **mas)
        try:
            salida, errores = proceso.communicate(timeout=segundos)
        except subprocess.TimeoutExpired:
            os.killpg(proceso.pid, signal.SIGKILL)
            proceso.communicate()
            raise TimeoutError(f"{Path(orden[-1]).name}: ha tardado demasiado") from None
        if self._parada:
            raise Parado
        if proceso.returncode:
            raise RuntimeError(" ".join(errores.split())[-400:] or f"error {proceso.returncode}")
        return salida

    def _apuntar(self, texto):
        try:
            if self.registro.exists() and self.registro.stat().st_size > 200_000:
                self.registro.write_text("")
            with open(self.registro, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {texto}\n")
        except OSError:
            pass
