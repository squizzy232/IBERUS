import codecs
import copy
import fcntl
import json
import os
import pwd
import re
import shlex
import shutil
import sqlite3
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import messagebox

if getattr(sys, "frozen", False):
    AQUI = Path(sys.executable).resolve().parent
else:
    AQUI = Path(getattr(__loader__, "archive", __file__)).resolve().parent

try:
    import pyte
except ImportError:
    PYTHON_VENV = AQUI / ".venv" / "bin" / "python"
    if not getattr(sys, "frozen", False) and sys.prefix == sys.base_prefix and PYTHON_VENV.exists():
        os.execv(PYTHON_VENV, [str(PYTHON_VENV), "-B", str(AQUI / "kerminal.py"), *sys.argv[1:]])
    raise SystemExit("Falta pyte. En esta carpeta: python3 -m venv .venv && "
                     ".venv/bin/python -m pip install -r requirements.txt")

import idioma  # noqa: E402  (antes de crear ninguna ventana: así todo sale traducido)
import uso  # noqa: E402


CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", ""))
if not CONFIG.is_absolute():
    CONFIG = Path.home() / ".config"
BASE = AQUI / "comandos.db"
AJUSTES = AQUI / "ajustes.json"
SHELL = pwd.getpwuid(os.getuid()).pw_shell or "/bin/bash"
SHELLS = {Path(SHELL).name[:15], "fish", "bash", "zsh", "sh", "dash"}

TERMINALES = {
    "konsole": ["-e"],
    "ptyxis": ["--new-window", "--"],
    "gnome-terminal": ["--"],
    "kgx": ["--"],
    "xfce4-terminal": ["-x"],
    "mate-terminal": ["-x"],
    "qterminal": ["-e"],
    "lxterminal": ["-e"],
    "io.elementary.terminal": ["-x"],
    "deepin-terminal": ["-e"],
    "terminology": ["-e"],
    "tilix": ["-e"],
    "terminator": ["-x"],
    "kitty": [],
    "alacritty": ["-e"],
    "foot": [],
    "wezterm": ["start", "--"],
    "ghostty": ["-e"],
    "rio": ["-e"],
    "sakura": ["-e"],
    "cool-retro-term": ["-e"],
    "urxvt": ["-e"],
    "st": ["-e"],
    "xdg-terminal-exec": [],
    "x-terminal-emulator": ["-e"],
    "xterm": ["-e"],
}
TERMINAL_DEL_ESCRITORIO = {
    "KDE": ["konsole"],
    "GNOME": ["ptyxis", "kgx", "gnome-terminal"],
    "UNITY": ["gnome-terminal"],
    "X-CINNAMON": ["gnome-terminal"],
    "CINNAMON": ["gnome-terminal"],
    "BUDGIE": ["tilix", "gnome-terminal"],
    "XFCE": ["xfce4-terminal"],
    "MATE": ["mate-terminal"],
    "LXQT": ["qterminal"],
    "LXDE": ["lxterminal"],
    "PANTHEON": ["io.elementary.terminal"],
    "DEEPIN": ["deepin-terminal"],
    "ENLIGHTENMENT": ["terminology"],
}

MAX_HISTORIAL = 5000
MAX_ESTILOS = 256  # a partir de aquí se quitan los que ya no se usan: a Tk le pesan

FONDO = "#0c0a14"
SUPERFICIE = "#15111f"
SUPERFICIE2 = "#1d1729"
BORDE = "#2d2440"
TEXTO = "#f1edff"
GRIS = "#8f87a8"
ACENTO = "#8b3dff"
ACENTO_HOVER = "#a160ff"
ROJO = "#ff4d6d"
VERDE = "#06d6a0"
FUENTE = "Noto Sans"
MONO = "Noto Sans Mono"
MONOS_ALTERNATIVAS = ("DejaVu Sans Mono", "Liberation Mono", "Ubuntu Mono",
                      "Hack", "JetBrains Mono", "Source Code Pro")
FONDO_TERMINAL = SUPERFICIE

COLORES_TERMINAL = {
    "black": "#3a3150", "red": ROJO, "green": VERDE, "brown": "#ffd166",
    "blue": "#5c9dff", "magenta": "#b77dff", "cyan": "#3dd6e0", "white": "#d9d3ec",
    "brightblack": "#6f6790", "brightred": "#ff7a92", "brightgreen": "#4ef0c4",
    "brightbrown": "#ffe08a", "brightblue": "#86b6ff", "brightmagenta": "#cfa3ff",
    "brightcyan": "#7ae9f0", "brightwhite": "#ffffff",
}

COLORES_BOTON = {
    "normal": (SUPERFICIE2, BORDE),
    "principal": (ACENTO, ACENTO_HOVER),
    "parar": (ROJO, "#ff6b85"),
    "apagado": (SUPERFICIE2, SUPERFICIE2),
}

COLORES_USO = {"fondo": FONDO, "texto": TEXTO, "gris": GRIS, "borde": BORDE, "acento": ACENTO,
               "claro": ACENTO_HOVER, "amarillo": "#ffd166", "rojo": ROJO}
# Los textos de uso.py, que se traducen aquí
TEXTOS_USO = ("Sesión", "Semana", "sin datos", "sin empezar", "{} d {} h", "{} h {} min", "{} min")


class Boton(tk.Label):

    def __init__(self, padre, texto, comando, tipo="normal", **kw):
        super().__init__(padre, text=texto, fg=TEXTO, cursor="hand2",
                         font=(FUENTE, 10, "normal" if tipo == "normal" else "bold"),
                         padx=kw.pop("padx", 14), pady=kw.pop("pady", 7), **kw)
        self.comando = comando
        self.tipo = tipo
        self._pintar()
        self.bind("<Enter>", lambda _e: self._pintar(encima=True))
        self.bind("<Leave>", lambda _e: self._pintar())
        self.bind("<ButtonRelease-1>", self._soltar)

    def _soltar(self, e):
        dentro = 0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height()
        if dentro and self.tipo != "apagado":
            self.comando()

    def _pintar(self, encima=False):
        self.configure(bg=COLORES_BOTON[self.tipo][encima],
                       fg=GRIS if self.tipo == "apagado" else TEXTO,
                       cursor="arrow" if self.tipo == "apagado" else "hand2")

    def cambiar(self, texto, tipo):
        self.tipo = tipo
        self.configure(text=texto)
        self._pintar()


def menu(padre):
    return tk.Menu(padre, tearoff=False, bg=SUPERFICIE, fg=TEXTO, bd=0,
                   activebackground=ACENTO, activeforeground=TEXTO,
                   font=(FUENTE, 10), relief="flat")


def etiqueta(padre, texto, **kw):
    return tk.Label(padre, text=texto, bg=kw.pop("bg", FONDO), fg=kw.pop("fg", GRIS),
                    font=kw.pop("font", (FUENTE, 10)), **kw)


def con_datos(plantilla, *datos):
    """La plantilla traducida y, en sus {}, los datos tal cual: los nombres que pone el usuario
    no se traducen nunca, aunque se llamen como un botón."""
    texto = idioma.t(plantilla)
    return texto.format(*datos) if datos else texto


def poner(etiq, texto):
    """Pone un texto sin que idioma.py lo traduzca, ni ahora ni al cambiar de idioma."""
    etiq.tk.call(etiq._w, "configure", "-text", idioma._para_tk(etiq._w, texto))


def rellenar(etiq, plantilla, *datos):
    """Pone con_datos(...) en una etiqueta, y lo rehace si se cambia de idioma. Las que se
    rellenan así, siempre así: con configure(text=...) lo cogería idioma.py."""
    if not hasattr(etiq, "relleno"):
        idioma.al_cambiar(lambda: poner(etiq, con_datos(*etiq.relleno)))
    etiq.relleno = (plantilla, *datos)
    poner(etiq, con_datos(plantilla, *datos))


def recortar(texto, fuente, ancho):
    if fuente.measure(texto) <= ancho:
        return texto
    poco, mucho = 0, len(texto)
    while poco < mucho:
        medio = (poco + mucho + 1) // 2
        if fuente.measure(texto[:medio] + "…") <= ancho:
            poco = medio
        else:
            mucho = medio - 1
    return texto[:poco] + "…"


class Base:

    def __init__(self, archivo):
        if isinstance(archivo, Path):
            archivo.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            if not archivo.exists():
                archivo.touch(mode=0o600, exist_ok=True)
        self.con = sqlite3.connect(archivo)
        self.con.row_factory = sqlite3.Row
        with self.con:
            self.con.execute("""
                CREATE TABLE IF NOT EXISTS comandos (
                    id       INTEGER PRIMARY KEY,
                    nombre   TEXT NOT NULL,
                    comando  TEXT NOT NULL,
                    posicion INTEGER NOT NULL,
                    creado   TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                    cambiado TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
                )""")

    def lista(self):
        filas = self.con.execute("SELECT id, nombre, comando FROM comandos "
                                 "ORDER BY posicion, id")
        return [dict(f) for f in filas]

    def nuevo(self, nombre, comando):
        with self.con:
            cursor = self.con.execute(
                "INSERT INTO comandos (nombre, comando, posicion) VALUES "
                "(?, ?, (SELECT COALESCE(MAX(posicion), -1) + 1 FROM comandos))",
                (nombre, comando))
        return {"id": cursor.lastrowid, "nombre": nombre, "comando": comando}

    def cambiar(self, c):
        with self.con:
            self.con.execute("UPDATE comandos SET nombre = ?, comando = ?, "
                             "cambiado = datetime('now', 'localtime') WHERE id = ?",
                             (c["nombre"], c["comando"], c["id"]))

    def borrar(self, c):
        with self.con:
            self.con.execute("DELETE FROM comandos WHERE id = ?", (c["id"],))

    def ordenar(self, comandos):
        with self.con:
            self.con.executemany("UPDATE comandos SET posicion = ? WHERE id = ?",
                                 [(i, c["id"]) for i, c in enumerate(comandos)])

    def cerrar(self):
        self.con.close()


def cargar_ajustes():
    try:
        with open(AJUSTES, encoding="utf-8") as f:
            ajustes = json.load(f)
        return ajustes if isinstance(ajustes, dict) else {}
    except (OSError, ValueError):
        return {}


def _guardar_texto(destino, texto):
    destino.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, nombre = tempfile.mkstemp(dir=destino.parent, prefix=destino.stem + "-", suffix=".tmp")
    temporal = Path(nombre)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texto)
        temporal.replace(destino)
    finally:
        temporal.unlink(missing_ok=True)


def guardar_ajustes(ajustes):
    _guardar_texto(AJUSTES, json.dumps(ajustes, ensure_ascii=False, indent=2))


def _programa(orden):
    try:
        partes = shlex.split(orden)
    except ValueError:
        return None
    return Path(partes[0]).name if partes else None


def _ajuste(archivo, seccion, clave):
    try:
        lineas = archivo.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    dentro = seccion is None
    for linea in lineas:
        linea = linea.strip()
        if linea.startswith("["):
            dentro = linea == f"[{seccion}]"
        elif dentro and (m := re.fullmatch(rf"{clave}(?:\[\$e\])?\s*=\s*(.*)", linea)):
            return m.group(1)
    return None


def _terminal_elegida(escritorios):
    if "KDE" in escritorios:
        return _programa(_ajuste(CONFIG / "kdeglobals", "General", "TerminalApplication") or "")
    if "XFCE" in escritorios:
        valor = _ajuste(CONFIG / "xfce4" / "helpers.rc", None, "TerminalEmulator") or ""
        return None if valor.startswith("custom-") else _programa(valor)
    for escritorio, esquema in (("X-CINNAMON", "org.cinnamon.desktop.default-applications.terminal"),
                                ("CINNAMON", "org.cinnamon.desktop.default-applications.terminal"),
                                ("MATE", "org.mate.applications-terminal")):
        if escritorio in escritorios and shutil.which("gsettings"):
            try:
                r = subprocess.run(["gsettings", "get", esquema, "exec"], capture_output=True,
                                   text=True, timeout=3, env=_entorno_terminal())
            except (OSError, subprocess.TimeoutExpired):
                return None
            return _programa(r.stdout.strip()) if r.returncode == 0 else None
    return None


def _orden_terminales():
    escritorios = os.environ.get("XDG_CURRENT_DESKTOP", "").upper().split(":")
    nombres = [_programa(os.environ.get("TERMINAL", "")), _terminal_elegida(escritorios)]
    if any(CONFIG.glob("*xdg-terminals.list")):
        nombres.append("xdg-terminal-exec")
    for escritorio in escritorios:
        nombres += TERMINAL_DEL_ESCRITORIO.get(escritorio, [])
    nombres += ["xdg-terminal-exec", "x-terminal-emulator", *TERMINALES]
    return [n for n in dict.fromkeys(nombres) if n]


def _guion(comando):
    carpeta = os.environ.get("XDG_RUNTIME_DIR")
    fd, ruta = tempfile.mkstemp(prefix="kerminal-", suffix=".sh",
                                dir=carpeta if carpeta and os.path.isdir(carpeta) else None)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\n"
                'rm -f -- "$0"\n'
                'cd "$HOME"\n'
                f"{shlex.quote(SHELL)} -c {shlex.quote(comando)}\n"
                f"printf '\\n%s' {shlex.quote(idioma.t('[Terminado. Pulsa Intro para cerrar]'))}\n"
                "read _\n")
    os.chmod(ruta, 0o700)
    return ruta


def como_abrir(eleccion):
    try:
        partes = shlex.split(eleccion or "")
    except ValueError:
        return None
    programa = shutil.which(partes[0]) if partes else None
    if not programa:
        return None
    if len(partes) == 1:
        return [programa, *TERMINALES.get(Path(partes[0]).name, ["-e"])]
    return [programa, *partes[1:]]


def terminal_automatica():
    return next((n for n in _orden_terminales() if shutil.which(n)), None)


def _entorno_terminal():
    entorno = os.environ.copy()
    if getattr(sys, "frozen", False):
        original = entorno.pop("LD_LIBRARY_PATH_ORIG", None)
        if original is None:
            entorno.pop("LD_LIBRARY_PATH", None)
        else:
            entorno["LD_LIBRARY_PATH"] = original
        for clave in ("TCL_LIBRARY", "TK_LIBRARY"):
            entorno.pop(clave, None)
    activo = entorno.pop("VIRTUAL_ENV", None)
    entorno.pop("VIRTUAL_ENV_PROMPT", None)
    entorno.pop("_OLD_FISH_PROMPT_OVERRIDE", None)
    entorno.pop("_OLD_VIRTUAL_PATH", None)
    if "_OLD_VIRTUAL_PYTHONHOME" in entorno:
        entorno["PYTHONHOME"] = entorno.pop("_OLD_VIRTUAL_PYTHONHOME")

    excluir = {AQUI / ".venv" / "bin"}
    if activo:
        excluir.add(Path(activo) / "bin")
    if "PATH" in entorno:
        rutas = entorno["PATH"].split(os.pathsep)
        entorno["PATH"] = os.pathsep.join(r for r in rutas if Path(r) not in excluir)
    return entorno


def abrir_en_terminal(comando, eleccion=None):
    for nombre in [eleccion] if eleccion else _orden_terminales():
        orden = como_abrir(nombre)
        if not orden:
            continue
        guion = _guion(comando)
        try:
            subprocess.Popen([*orden, guion], cwd=Path.home(), env=_entorno_terminal(),
                             start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            os.unlink(guion)
            continue
        return Path(orden[0]).name
    return None


CODIGO = re.compile(r"\x1b(?:\[(?P<csi>[0-?]*[ -/]*[@-~])"
                    r"|\](?P<osc>.*?)(?:\x07|\x1b\\)"
                    r"|[P_^X].*?(?:\x07|\x1b\\))", re.S)
CSI_A_MEDIAS = re.compile(r"\x1b\[[0-?]*[ -/]*")


def _sgr_sin_dos_puntos(cuerpo):
    partes = []
    for p in cuerpo.split(";"):
        if ":" not in p:
            partes.append(p)
            continue
        sub = p.split(":")
        if sub[0] in ("38", "48") and len(sub) > 2:
            if sub[1] == "2":
                rgb = [s for s in sub[2:] if s][-3:]
                if len(rgb) == 3:
                    partes += [sub[0], "2", *rgb]
            elif sub[1] == "5":
                partes += [sub[0], "5", sub[2]]
        elif sub[0] == "4":
            partes.append("24" if sub[1] in ("", "0") else "4")
    return ";".join(partes)


class Filtro:

    def __init__(self, contestar):
        self.contestar = contestar
        self.pendiente = ""

    def __call__(self, texto):
        texto = self.pendiente + texto
        self.pendiente = ""
        if "\x1b" not in texto:
            return texto
        trozos = []
        i = 0
        while (j := texto.find("\x1b", i)) >= 0:
            trozos.append(texto[i:j])
            m = CODIGO.match(texto, j)
            if m:
                trozos.append(self._arreglar(m))
                i = m.end()
                continue
            resto = texto[j:]
            if self._a_medias(resto):
                self.pendiente = resto
                return "".join(trozos)
            trozos.append("\x1b")
            i = j + 1
        trozos.append(texto[i:])
        return "".join(trozos)

    @staticmethod
    def _a_medias(resto):
        if len(resto) == 1:
            return True
        if len(resto) > 65536:
            return False
        if resto[1] == "[":
            return CSI_A_MEDIAS.fullmatch(resto) is not None
        return resto[1] in "]P_^X"

    def _arreglar(self, m):
        csi, osc = m.group("csi"), m.group("osc")
        if csi is not None:
            cuerpo, final = csi[:-1], csi[-1]
            if cuerpo[:1] in ("<", "=", ">") or re.search(r"[ -/]", cuerpo):
                return ""
            if cuerpo[:1] == "?":
                return m.group(0) if final in "hlJK" else ""
            if ":" in cuerpo:
                arreglado = _sgr_sin_dos_puntos(cuerpo) if final == "m" else ""
                return f"\x1b[{arreglado}m" if arreglado else ""
            return m.group(0)
        if osc is not None:
            codigo, _, valor = osc.partition(";")
            if codigo in ("10", "11") and valor == "?":
                color = TEXTO if codigo == "10" else FONDO_TERMINAL
                rgb = "/".join(color[k:k + 2] * 2 for k in (1, 3, 5))
                self.contestar(f"\x1b]{codigo};rgb:{rgb}\x1b\\")
                return ""
            return m.group(0) if codigo in ("0", "2") else ""
        return ""


class Pantalla(pyte.Screen):

    ALTERNATIVA = {47, 1047, 1049}

    def __init__(self, columnas, filas, contestar):
        self.contestar = contestar
        self.subidas = []
        self.borrar_historial = False
        self._letras = {}  # estilo -> {letra: su celda}, para no hacerlas cada vez
        super().__init__(columnas, filas)

    def reset(self):
        self.principal = None
        super().reset()
        self.principal = None

    def write_process_input(self, data):
        self.contestar(data)

    def index(self):
        arriba, abajo = self.margins or (0, self.lines - 1)
        if self.cursor.y == abajo and arriba == 0 and self.principal is None:
            self.subidas.append(self.buffer[0])
        super().index()

    def draw(self, data):
        """Lo de siempre, letra corriente que cabe en la línea, de golpe; lo demás, como lo hace pyte."""
        c = self.cursor
        fin = c.x + len(data)
        if (fin > self.columns or not data.isascii() or not data.isprintable() or self.charset
                or self.g0_charset is not pyte.charsets.LAT1_MAP or pyte.modes.IRM in self.mode):
            super().draw(data)
            return
        letras = self._letras.get(c.attrs)
        if letras is None:
            if len(self._letras) >= 512:
                self._letras.clear()
            letras = self._letras[c.attrs] = {}
        linea = self.buffer[c.y]
        for x, letra in enumerate(data, c.x):
            celda = letras.get(letra)
            if celda is None:
                celda = letras[letra] = c.attrs._replace(data=letra)
            linea[x] = celda
        c.x = fin
        self.dirty.add(c.y)

    def delete_lines(self, count=None):
        for y in range(self.lines):  # si falta alguna, pyte deja lo que había en vez de una vacía
            self.buffer[y]
        super().delete_lines(count)

    def erase_in_display(self, how=0, *args, **kwargs):
        if how == 3:
            self.borrar_historial = True
            self.subidas.clear()
        super().erase_in_display(how, *args, **kwargs)

    def set_mode(self, *modes, **kwargs):
        if kwargs.get("private") and self.ALTERNATIVA & set(modes) and self.principal is None:
            self.principal = (self.buffer, copy.copy(self.cursor))
            self.buffer = type(self.buffer)(self.buffer.default_factory)
            self.dirty.update(range(self.lines))
        super().set_mode(*modes, **kwargs)

    def reset_mode(self, *modes, **kwargs):
        if kwargs.get("private") and self.ALTERNATIVA & set(modes) and self.principal:
            self.buffer, self.cursor = self.principal
            self.principal = None
            self.cursor.x = min(self.cursor.x, self.columns - 1)
            self.cursor.y = min(self.cursor.y, self.lines - 1)
            self.dirty.update(range(self.lines))
        super().reset_mode(*modes, **kwargs)

    def resize(self, lines=None, columns=None):
        lines, columns = lines or self.lines, columns or self.columns
        if (lines, columns) == (self.lines, self.columns):
            return
        if lines < self.lines:
            sobran = self.lines - lines
            de_abajo = min(sobran, self.lines - 1 - self.cursor.y)
            de_arriba = sobran - de_abajo
            if self.principal is None:
                self.subidas.extend(self.buffer[y] for y in range(de_arriba))
            if de_arriba:
                for y in range(self.lines - de_arriba):
                    self.buffer[y] = self.buffer[y + de_arriba]
            for y in range(lines, self.lines):
                self.buffer.pop(y, None)
            self.cursor.y = max(0, self.cursor.y - de_arriba)
        if columns < self.columns:
            for linea in self.buffer.values():
                for x in range(columns, self.columns):
                    linea.pop(x, None)
        self.lines, self.columns = lines, columns
        self.cursor.x = min(self.cursor.x, columns - 1)
        self.cursor.y = min(self.cursor.y, lines - 1)
        self.set_margins()
        self.dirty.update(range(lines))


def _stat(pid):
    try:
        datos = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return None
    campos = datos[datos.rindex(")") + 2:].split()
    return int(campos[1]), int(campos[2]), int(campos[5])


def _nombre(pid):
    try:
        return Path(f"/proc/{pid}/comm").read_text().strip()
    except OSError:
        return ""


def _es_root(pid):
    try:
        for linea in Path(f"/proc/{pid}/status").read_text().splitlines():
            if linea.startswith("Uid:"):
                return linea.split()[1] == "0"
    except OSError:
        pass
    return False


def _shell_root_debajo(pid):
    hijos = {}
    for nombre in os.listdir("/proc"):
        if nombre.isdigit() and (s := _stat(nombre)):
            hijos.setdefault(s[0], []).append(int(nombre))
    pendientes = list(hijos.get(pid, []))
    while pendientes:
        p = pendientes.pop()
        if _nombre(p) in SHELLS and _es_root(p):
            return p
        pendientes.extend(hijos.get(p, []))
    return None


PEGADO, FIN_PEGADO = b"\x1b[200~", b"\x1b[201~"


def _donde_cortar(datos, enviado):
    """Dónde dejar un texto a medio enviar sin partir una letra ni una marca de pegado."""
    while enviado < len(datos) and datos[enviado] & 0xC0 == 0x80:
        enviado += 1
    for marca in (PEGADO, FIN_PEGADO):
        for k in range(1, len(marca)):
            if enviado >= k and datos[enviado - k:enviado - k + len(marca)] == marca:
                return enviado - k + len(marca)
    return enviado


class Sesion:

    def __init__(self, filas, columnas):
        self.cola = []  # lo que el programa aún no ha aceptado, en orden
        self.enviado = 0  # cuánto del primero de la cola se ha enviado ya
        self.al_cambiar_cola = lambda: None  # estas dos las pone Terminal
        self.despues = None
        self.pantalla = Pantalla(columnas, filas, self.escribir)
        self.flujo = pyte.Stream(self.pantalla)
        self.leido = 0  # bytes de la última lectura
        self.filtro = Filtro(self.escribir)
        self.decodificar = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self.maestro = None
        self.proceso = None
        self.empezo = time.monotonic()
        self.ocupada = False
        self.pid_root = None
        self._mirado = None
        self._proxima_busqueda = 0
        self.entrando_hasta = 0

    def arrancar(self):
        maestro, esclavo = os.openpty()
        self.maestro = maestro
        os.set_blocking(maestro, False)
        self._poner_tamano()
        entorno = {k: v for k, v in _entorno_terminal().items()
                   if not k.startswith(("KONSOLE_", "VTE_", "TERM_PROGRAM", "KITTY_",
                                        "ALACRITTY_", "WT_", "TMUX", "COLUMNS", "LINES"))}
        entorno.update(TERM="xterm-256color", COLORTERM="truecolor", SHELL=SHELL)
        orden = ["setsid", "-c", SHELL]
        if Path(SHELL).name == "fish":
            orden.extend(["-C", "function fish_greeting; end"])
        try:
            self.proceso = subprocess.Popen(orden, stdin=esclavo, stdout=esclavo,
                                            stderr=esclavo, cwd=Path.home(), env=entorno)
        except OSError:
            self.cerrar()
            raise
        finally:
            os.close(esclavo)

    def _poner_tamano(self):
        p = self.pantalla
        fcntl.ioctl(self.maestro, termios.TIOCSWINSZ, struct.pack("HHHH", p.lines, p.columns, 0, 0))

    def redimensionar(self, filas, columnas):
        self.pantalla.resize(filas, columnas)
        if self.maestro is not None:
            self._poner_tamano()

    def leer(self):
        try:
            datos = os.read(self.maestro, 65536)
        except BlockingIOError:
            return True
        except OSError:
            datos = b""
        if not datos:
            return False
        self.leido = len(datos)
        texto = self.filtro(self.decodificar.decode(datos))
        try:
            self.flujo.feed(texto)
        except Exception:
            pass
        return True

    def escribir(self, texto):
        if self.maestro is None:
            return
        habia = bool(self.cola)
        self.cola.append(texto.encode())
        if not habia:
            self.enviar()

    def enviar(self):
        """Envía lo que el programa acepte ahora, sin esperar. El resto sigue en la cola."""
        try:
            while self.cola:
                datos = self.cola[0]
                while self.enviado < len(datos):
                    trozo = datos[self.enviado:self.enviado + 65536]
                    self.enviado += os.write(self.maestro, trozo)
                del self.cola[0]
                self.enviado = 0
        except BlockingIOError:
            pass
        except OSError:
            self.cola.clear()
            self.enviado = 0
        self.al_cambiar_cola()

    def ejecutar(self, comando):
        if (2004 << 5) in self.pantalla.mode:
            comando = f"\x1b[200~{comando}\x1b[201~"
        else:
            comando = comando.replace("\n", "\r")
        self.escribir("\x05\x15" + comando + "\r")

    PASO_CHATS = 40  # (ver abrir_conversaciones)

    def caja_claude(self):
        """Lo que hay escrito en el recuadro de Claude Code, o None si no está a la vista (porque
        pregunta algo, enseña una lista...)."""
        p = self.pantalla
        filas = ["".join(p.buffer[y][x].data for x in range(p.columns)).rstrip() for y in range(p.lines)]
        rayas = [y for y, fila in enumerate(filas) if fila.startswith("─" * 10)]
        for arriba, abajo in reversed(list(zip(rayas, rayas[1:]))):
            if abajo > arriba + 1 and filas[arriba + 1].startswith("❯"):
                dentro = [filas[arriba + 1][1:], *filas[arriba + 2:abajo]]
                return " ".join(fila.strip() for fila in dentro).strip()
        return None

    def abrir_conversaciones(self):
        """Abre /resume en Claude Code sin perder lo que haya a medias en su recuadro: Ctrl+S lo aparta
        y él mismo lo devuelve luego. Es un generador, y hay que seguirlo cada PASO_CHATS milisegundos.
        Solo pulsa Intro si en el recuadro pone justo /resume: si no, podría contestar a otra cosa."""
        for _ in range(2):
            if self.caja_claude() is None:
                return
            self.escribir("\x13")
            for _ in range(6):
                yield
            if self.caja_claude() is None:
                return
            self.escribir("/resume")
            for _ in range(25):
                yield
                if self.caja_claude() == "/resume":
                    self.escribir("\r")
                    return
            if self.caja_claude() is None:
                return
            # Con el recuadro vacío, Ctrl+S devuelve lo que se apartó antes: se quita /resume y otra vez
            self.escribir("\x7f" * len("/resume"))
            for _ in range(6):
                yield

    def parar(self):
        """Ctrl+C: se adelanta a lo que quede por enviar, que se descarta."""
        if self.maestro is None:
            return
        resto = b""
        quedaba = bool(self.cola)
        corchetes = (2004 << 5) in self.pantalla.mode
        if quedaba and self.enviado:
            datos = self.cola[0]
            corte = _donde_cortar(datos, self.enviado)
            resto = datos[self.enviado:corte]
            if datos.rfind(PEGADO, 0, corte) > datos.rfind(FIN_PEGADO, 0, corte):
                resto += FIN_PEGADO
        self.cola.clear()
        self.enviado = 0
        if (quedaba or not corchetes) and self._vaciar_entrada():
            if corchetes:
                # Con lo que se tira se va el final del pegado, y la shell lo seguiría esperando.
                # El Ctrl+C va cuando lo haya leído: si no, el sistema lo tiraría también.
                self.escribir(FIN_PEGADO.decode())
                self.despues(50, self._cortar_al_leer)
                return
            resto = b""
        self.cola.append(resto + b"\x03")
        self.enviar()

    def _cortar_al_leer(self, intentos=20):
        if self.maestro is None:
            return
        if intentos and self._sin_leer():
            self.despues(50, lambda: self._cortar_al_leer(intentos - 1))
        else:
            self.escribir("\x03")

    def _en_esclavo(self, hacer):
        esclavo = os.open(os.ptsname(self.maestro), os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            return hacer(esclavo)
        finally:
            os.close(esclavo)

    def _sin_leer(self):
        """Cuántos bytes tiene el programa esperando a que los lea."""
        try:
            return struct.unpack("i", self._en_esclavo(
                lambda e: fcntl.ioctl(e, termios.FIONREAD, bytes(4))))[0]
        except OSError:
            return 0

    def _vaciar_entrada(self):
        """Si Ctrl+C corta el programa, el sistema tira lo que este no ha leído. Se hace antes
        de mandarlo porque, con la entrada llena, el Ctrl+C no llegaría."""
        try:
            _, _, _, local, _, _, teclas = termios.tcgetattr(self.maestro)
            if not local & termios.ISIG or local & termios.NOFLSH or teclas[termios.VINTR] != b"\x03":
                return False
            termios.tcflush(self.maestro, termios.TCOFLUSH)
            self._en_esclavo(lambda e: termios.tcflush(e, termios.TCIFLUSH))
        except (OSError, termios.error):
            return False
        return True

    def cerrar(self):
        if self.proceso and self.proceso.poll() is None:
            try:
                os.killpg(self.proceso.pid, signal.SIGHUP)
            except OSError:
                pass
        if self.maestro is not None:
            os.close(self.maestro)
            self.maestro = None
            self.cola.clear()
            self.enviado = 0
        if self.proceso:
            try:
                self.proceso.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass

    def entrar_root(self):
        self.entrando_hasta = time.monotonic() + 15
        self.escribir("\x05\x15sudo -s\r")

    def salir_root(self):
        self.escribir("\x05\x15exit\r")

    def estado_root(self):
        if self.pid_root:
            return "si"
        if time.monotonic() < self.entrando_hasta:
            return "entrando"
        return "no"

    def vigilar(self):
        if self.maestro is None:
            return
        try:
            delante = os.tcgetpgrp(self.maestro)
        except OSError:
            return
        if delante == self.proceso.pid:
            if self.ocupada:
                self.entrando_hasta = 0
            self.pid_root = None
            self.ocupada = False
            return
        if self.pid_root and _stat(self.pid_root) is None:
            self.pid_root = None
        ahora = time.monotonic()
        if self.pid_root is None and (
                delante != self._mirado or (_nombre(delante) in ("sudo", "su", "doas")
                                            and ahora >= self._proxima_busqueda)):
            self._mirado = delante
            self._proxima_busqueda = ahora + (0.3 if self.estado_root() == "entrando" else 2)
            self.pid_root = _shell_root_debajo(self.proceso.pid)
            if self.pid_root:
                self.entrando_hasta = 0
        if self.pid_root:
            s = _stat(self.pid_root)
            self.ocupada = s is not None and s[2] != s[1]
        else:
            self.ocupada = True


FLECHAS = {"Up": "A", "Down": "B", "Right": "C", "Left": "D", "Home": "H", "End": "F",
           "KP_Up": "A", "KP_Down": "B", "KP_Right": "C", "KP_Left": "D",
           "KP_Home": "H", "KP_End": "F"}
TECLAS_TILDE = {"Insert": "2", "Delete": "3", "Prior": "5", "Next": "6",
                "KP_Insert": "2", "KP_Delete": "3", "KP_Prior": "5", "KP_Next": "6",
                "F5": "15", "F6": "17", "F7": "18", "F8": "19", "F9": "20", "F10": "21",
                "F11": "23", "F12": "24"}
TECLAS_F = {"F1": "P", "F2": "Q", "F3": "R", "F4": "S"}
NORMAL = ("default", "default", False, False, False, False, False)


def _bloques():
    """Los caracteres que son solo rectángulos: letra -> [(x1, y1, x2, y2)], en octavos de celda."""
    b = {" ": [], "▀": [(0, 0, 8, 4)], "▐": [(4, 0, 8, 8)], "▔": [(0, 0, 8, 1)], "▕": [(7, 0, 8, 8)]}
    for n in range(1, 9):
        b[chr(0x2580 + n)] = [(0, 8 - n, 8, 8)]
    for n in range(1, 8):
        b[chr(0x2590 - n)] = [(0, 0, n, 8)]
    cuartos = (0, 0, 4, 4), (4, 0, 8, 4), (0, 4, 4, 8), (4, 4, 8, 8)
    for letra, cuales in zip("▖▗▘▙▚▛▜▝▞▟", ("2", "3", "0", "023", "03", "012", "013", "1", "12", "123")):
        b[letra] = [cuartos[int(c)] for c in cuales]
    return b


BLOQUES = _bloques()
MIN_DIBUJO = 24  # cambios de color en una línea de bloques para ponerla como imagen


class Terminal(tk.Frame):

    def __init__(self, padre):
        super().__init__(padre, bg=FONDO_TERMINAL, highlightthickness=1,
                         highlightbackground=BORDE)
        self.fuentes = {(negrita, cursiva): tkfont.Font(
            family=MONO, size=10, weight="bold" if negrita else "normal",
            slant="italic" if cursiva else "roman")
            for negrita in (False, True) for cursiva in (False, True)}
        fuente = self.fuentes[False, False]
        self.ancho_celda = fuente.measure("M")
        self.alto_celda = fuente.metrics("linespace")

        barra = tk.Scrollbar(self, orient="vertical", bg=SUPERFICIE2, troughcolor=FONDO_TERMINAL,
                             activebackground=BORDE, bd=0, highlightthickness=0, relief="flat")
        self.texto = tk.Text(self, bg=FONDO_TERMINAL, fg=TEXTO, font=fuente, relief="flat",
                             bd=0, highlightthickness=0, padx=8, pady=6, wrap="none",
                             cursor="xterm", insertwidth=0, insertofftime=0,
                             selectbackground=ACENTO, selectforeground=TEXTO,
                             inactiveselectbackground=BORDE, yscrollcommand=barra.set,
                             spacing1=0, spacing2=0, spacing3=0, takefocus=True)
        barra.configure(command=self.texto.yview)
        barra.pack(side="right", fill="y")
        self.texto.pack(fill="both", expand=True)
        self.texto.tag_configure("cursor", background=BORDE, foreground=TEXTO)
        self.texto.tag_configure("nota", foreground=GRIS, font=self.fuentes[False, True])

        t = self.texto
        t.bind("<Key>", self._tecla)
        t.bind("<Button-1>", lambda _e: t.focus_set())
        t.bind("<ButtonRelease-2>", lambda _e: self._pegar("PRIMARY") or "break")
        t.bind("<ButtonRelease-3>", self._menu)
        # No se pone en «disabled»: cambiarlo en cada pintado obliga a Tk a redibujarlo todo
        for evento in ("<<Cut>>", "<<Paste>>", "<<PasteSelection>>", "<<Clear>>", "<<Undo>>", "<<Redo>>"):
            t.bind(evento, lambda _e: "break")
        t.bind("<Configure>", self._al_cambiar_tamano)
        t.bind("<FocusIn>", lambda _e: t.tag_configure("cursor", background=ACENTO_HOVER))
        t.bind("<FocusOut>", lambda _e: t.tag_configure("cursor", background=BORDE))

        self.sesion = None
        self.fallo = False
        self.historial = 0
        self.filas_texto = 1
        self._puestas = [[]]  # los trozos de cada línea de la pantalla, tal como están en el texto
        self._tecleado = float("-inf")
        self._tardo = 0  # milisegundos del último pintado
        self._cursor_ant = None
        self._estilos = {}
        self._dibujos = {}  # nombre de la imagen -> (la imagen, sus celdas)
        self._limpiar_dibujos_en = 256
        self._estilos_hechos, self._limpiar_en = 0, MAX_ESTILOS
        self._pintar_pendiente = False
        self._ajuste_pendiente = None

    def _arrancar(self, filas, columnas):
        self.sesion = Sesion(filas, columnas)
        try:
            self.sesion.arrancar()
        except OSError as error:
            self.sesion = None
            self.fallo = True
            self._nota(con_datos("No se pudo iniciar la terminal. {}", error))
            return
        self._cursor_ant = None
        self.filas_texto = -1
        self._esperando = False
        self.sesion.al_cambiar_cola = self._atender
        self.sesion.despues = self.after
        self.tk.createfilehandler(self.sesion.maestro, tk.READABLE, self._al_leer)

    def _atender(self):
        """Mientras quede texto por enviar, avisa también cuando se pueda seguir enviando."""
        quedan = bool(self.sesion.cola)
        if quedan == self._esperando:
            return
        self._esperando = quedan
        maestro = self.sesion.maestro
        self.tk.deletefilehandler(maestro)
        self.tk.createfilehandler(maestro, tk.READABLE | tk.WRITABLE if quedan else tk.READABLE,
                                  self._al_leer)

    def _al_leer(self, _fd, mascara):
        if mascara & tk.WRITABLE:
            self.sesion.enviar()
        if not mascara & tk.READABLE:
            return
        if not self.sesion.leer():
            self._terminada()
            return
        if self._pintar_pendiente:
            return
        if self.sesion.leido <= 512 and time.monotonic() - self._tecleado < 0.1:
            self._pintar()  # lo que se acaba de teclear, sin esperar
            return
        self._pintar_pendiente = True
        self.after(max(12, min(100, self._tardo)), self._pintar)

    def _terminada(self):
        vieja = self.sesion
        self.tk.deletefilehandler(vieja.maestro)
        duro = time.monotonic() - vieja.empezo
        vieja.cerrar()
        p = vieja.pantalla
        p.subidas.extend(p.buffer[y] for y in range(p.cursor.y + 1))
        self._pintar()
        if duro < 2:
            self._nota(con_datos("No se puede abrir la shell ({}).", SHELL))
            self.sesion = None
            self.fallo = True
            return
        self._nota(idioma.t("— La shell se cerró: esta es una nueva —"))
        self._arrancar(p.lines, p.columns)
        self._pintar()

    def cerrar(self):
        if self.sesion:
            self.tk.deletefilehandler(self.sesion.maestro)
            self.sesion.cerrar()

    def _nota(self, texto):
        t = self.texto
        t.insert(f"{self.historial + 1}.0", idioma.pintar(texto) + "\n", "nota")
        self.historial += 1
        t.yview_moveto(1.0)

    def _pintar(self):
        """Pone en el texto solo las líneas que han cambiado. Las que suben al historial ya están escritas
        encima: se quedan donde están y las nuevas se añaden por abajo."""
        self._pintar_pendiente = False
        if not self.sesion:
            return
        empezo = time.monotonic()
        p = self.sesion.pantalla
        t = self.texto
        # Por líneas: con el historial lleno, una parte de mil ya son varias y no dejaría subir.
        abajo = int(t.index(f"@0,{t.winfo_height()}").split(".")[0]) >= int(t.index("end-1c").split(".")[0])

        if p.borrar_historial:
            p.borrar_historial = False
            if self.historial:
                t.delete("1.0", f"{self.historial + 1}.0")
                self.historial = 0
        if self.filas_texto != p.lines:
            t.delete(f"{self.historial + 1}.0", "end-1c")
            t.insert(f"{self.historial + 1}.0", "\n" * (p.lines - 1))
            self.filas_texto = p.lines
            self._puestas = [[] for _ in range(p.lines)]
            p.dirty.update(range(p.lines))

        c = p.cursor
        cursor = None if c.hidden else (c.y, min(c.x, p.columns - 1))
        if cursor != self._cursor_ant:
            for pos in (cursor, self._cursor_ant):
                if pos:
                    p.dirty.add(pos[0])
            self._cursor_ant = cursor

        lineas = [self._trozos(linea, None) for linea in p.subidas[-MAX_HISTORIAL:]]
        suben = len(lineas)
        p.subidas.clear()
        for y in range(p.lines):
            if suben or y in p.dirty:
                lineas.append(self._trozos(p.buffer[y], cursor[1] if cursor and cursor[0] == y else None))
            else:
                lineas.append(self._puestas[y])
        p.dirty.clear()
        cambian = [y for y, (nueva, puesta) in enumerate(zip(lineas, self._puestas)) if nueva != puesta]
        self._cambiar_lineas(lineas, cambian, abajo)
        if suben:
            trozos = []
            for nueva in lineas[p.lines:]:
                trozos += ["\n", (), *self._letras(nueva)]
            t.insert(f"{self.historial + p.lines}.end", *trozos)
            for y in range(p.lines, len(lineas)):
                self._poner_dibujo(self.historial + 1 + y, lineas[y])
            self.historial += suben
        self._puestas = lineas[suben:]
        if self.historial > MAX_HISTORIAL:
            sobran = self.historial - MAX_HISTORIAL
            t.delete("1.0", f"{sobran + 1}.0")
            self.historial -= sobran
        if len(self._estilos) > self._limpiar_en:
            self._quitar_estilos()

        if abajo:
            t.yview_moveto(1.0)
        self._tardo = int((time.monotonic() - empezo) * 1000)

    def _cambiar_lineas(self, lineas, cambian, juntas):
        """juntas: las seguidas, de golpe. Es mucho más rápido, pero mueve la vista: solo vale si luego se
        vuelve abajo. Y siempre borrar todo antes de escribir: alternando, a Tk le cuesta el triple."""
        tramos = []
        for y in cambian:
            if juntas and tramos and tramos[-1][1] == y - 1:
                tramos[-1][1] = y
            else:
                tramos.append([y, y])
        base = self.historial + 1
        for y1, y2 in tramos:
            self.texto.delete(f"{base + y1}.0", f"{base + y2}.end")
            if y2 > y1:  # que no cambien de número las de abajo
                self.texto.insert(f"{base + y1}.0", "\n" * (y2 - y1), ())
        for y1, y2 in tramos:
            if y2 > y1:
                self.texto.delete(f"{base + y1}.0", f"{base + y2}.0")
            trozos = list(self._letras(lineas[y1]))
            for y in range(y1 + 1, y2 + 1):
                trozos += ["\n", (), *self._letras(lineas[y])]
            if trozos:
                self.texto.insert(f"{base + y1}.0", *trozos)
            for y in range(y1, y2 + 1):
                self._poner_dibujo(base + y, lineas[y])

    @staticmethod
    def _es_dibujo(celdas):
        """Si son solo bloques de muchos colores. Con letras harían falta miles de estilos, y a Tk le
        cuesta repasarlos en cada tecla."""
        cambios, antes = 0, None
        for c in celdas:
            if c.data not in BLOQUES or c.underscore or c.strikethrough:
                return False
            color = c.fg, c.bg, c.reverse
            cambios += color != antes
            antes = color
        return cambios >= MIN_DIBUJO

    @staticmethod
    def _letras(trozos):
        """Lo que se escribe de esa línea: de un dibujo, nada."""
        return trozos if trozos and trozos[0] else ()

    def _poner_dibujo(self, linea, trozos):
        """Si esa línea es un dibujo (ver _trozos), pone su imagen, que con insert() no se puede."""
        if len(trozos) != 2 or trozos[0] or not trozos[1]:
            return
        if len(self._dibujos) >= self._limpiar_dibujos_en:  # las que ya no están en el texto
            puestas = {self.texto.image_cget(n, "image") for n in self.texto.image_names()}
            self._dibujos = {n: d for n, d in self._dibujos.items() if n in puestas}
            self._limpiar_dibujos_en = max(256, 2 * len(self._dibujos))
        celdas = trozos[1][1]
        foto = tk.PhotoImage(master=self)
        self._dibujos[str(foto)] = foto, celdas
        self._dibujar(foto, celdas)
        self.texto.image_create(f"{linea}.0", image=foto, align="top")

    def _dibujar(self, foto, celdas):
        ancho, alto, hechas = self.ancho_celda, self.alto_celda, {}
        filas = [[] for _ in range(alto)]
        for celda in celdas:
            clave = celda.data, celda.fg, celda.bg, celda.reverse
            trozo = hechas.get(clave)
            if trozo is None:
                letra, fondo = self._color(celda.fg, TEXTO), self._color(celda.bg, FONDO_TERMINAL)
                if celda.reverse:
                    letra, fondo = fondo, letra
                letra, fondo = bytes.fromhex(letra[1:]), bytes.fromhex(fondo[1:])
                trozo = [[fondo] * ancho for _ in range(alto)]
                for x1, y1, x2, y2 in BLOQUES[celda.data]:
                    x1, x2 = (int(x * ancho / 8 + 0.5) for x in (x1, x2))
                    y1, y2 = (int(y * alto / 8 + 0.5) for y in (y1, y2))
                    for y in range(y1, y2):
                        trozo[y][x1:x2] = [letra] * (x2 - x1)
                trozo = hechas[clave] = [b"".join(fila) for fila in trozo]
            for fila, puntos in zip(filas, trozo):
                fila.append(puntos)
        foto.configure(data=b"P6 %d %d 255\n" % (ancho * len(celdas), alto) + b"".join(map(b"".join, filas)),
                       format="ppm")

    def _quitar_estilos(self):
        """Los que ya no lleva ninguna letra. Si vuelven a salir, se hacen otra vez."""
        for clave, nombre in list(self._estilos.items()):
            if not self.texto.tag_nextrange(nombre, "1.0"):
                self.texto.tag_delete(nombre)
                del self._estilos[clave]
        self._limpiar_en = max(MAX_ESTILOS, 2 * len(self._estilos))

    def _trozos(self, linea, cursor_x):
        ancho = max(self.sesion.pantalla.columns, max(linea.keys(), default=-1) + 1)
        defecto = self.sesion.pantalla.default_char
        celdas = [linea[x] for x in range(ancho)]
        fin = ancho
        while fin and celdas[fin - 1] == defecto:
            fin -= 1
        if self._es_dibujo(celdas[:fin]):  # el cursor, encima de un dibujo, no se enseña
            return ["", ("dibujo", tuple(celdas[:fin]))]
        if cursor_x is not None:
            fin = max(fin, cursor_x + 1)
        trozos, letras, actuales, clave = [], [], None, None
        for x in range(fin):
            celda = celdas[x]
            if celda[1:8] != clave:  # en el orden de NORMAL
                clave = celda[1:8]
                estilo = self._estilo(celda)
            tags = estilo
            dato = celda.data
            if x == cursor_x:
                tags += ("cursor",)
                dato = dato or " "
            if tags != actuales:
                if letras:
                    trozos += ["".join(letras), actuales]
                letras, actuales = [], tags
            letras.append(dato)
        if letras:
            trozos += ["".join(letras), actuales]
        return trozos

    def _estilo(self, celda):
        clave = (celda.fg, celda.bg, celda.bold, celda.italics, celda.underscore,
                 celda.strikethrough, celda.reverse)
        if clave == NORMAL:
            return ()
        nombre = self._estilos.get(clave)
        if nombre is None:
            nombre = f"estilo{self._estilos_hechos}"
            self._estilos_hechos += 1
            letra, fondo = self._color(celda.fg, TEXTO), self._color(celda.bg, "")
            if celda.reverse:
                letra, fondo = fondo or FONDO_TERMINAL, letra
            # Solo lo que se salga de lo normal: con letra o rayas propias, Tk vuelve a medir las líneas
            otros = {}
            if celda.bold or celda.italics:
                otros["font"] = self.fuentes[celda.bold, celda.italics]
            if celda.underscore:
                otros["underline"] = True
            if celda.strikethrough:
                otros["overstrike"] = True
            self.texto.tag_configure(nombre, foreground=letra, background=fondo, **otros)
            self.texto.tag_raise("cursor")
            self.texto.tag_raise("sel")
            self._estilos[clave] = nombre
        return (nombre,)

    @staticmethod
    def _color(nombre, defecto):
        if nombre in COLORES_TERMINAL:
            return COLORES_TERMINAL[nombre]
        if re.fullmatch(r"[0-9a-fA-F]{6}", nombre):
            return "#" + nombre
        return defecto

    def _al_cambiar_tamano(self, _e=None):
        if self._ajuste_pendiente:
            self.after_cancel(self._ajuste_pendiente)
        self._ajuste_pendiente = self.after(60, self._ajustar)

    def _ajustar(self):
        self._ajuste_pendiente = None
        ancho = self.texto.winfo_width() - 2 * 8 - 2
        alto = self.texto.winfo_height() - 2 * 6
        columnas = max(20, ancho // self.ancho_celda)
        filas = max(4, alto // self.alto_celda)
        if self.fallo:
            return
        if self.sesion is None:
            self._arrancar(filas, columnas)
        else:
            self.sesion.redimensionar(filas, columnas)
        self._pintar()

    def enfocar(self):
        self.texto.focus_set()

    def _tecla(self, e):
        if not self.sesion:
            return "break"
        ks = e.keysym
        mayus, ctrl, alt = e.state & 0x1, e.state & 0x4, e.state & 0x8
        if ctrl and mayus and ks.lower() == "c":
            self._copiar()
            return "break"
        if ctrl and mayus and ks.lower() == "v":
            self._pegar("CLIPBOARD")
            return "break"
        mod = 1 + (1 if mayus else 0) + (2 if alt else 0) + (4 if ctrl else 0)
        if ks in FLECHAS:
            if mod > 1:
                datos = f"\x1b[1;{mod}{FLECHAS[ks]}"
            elif (1 << 5) in self.sesion.pantalla.mode:
                datos = "\x1bO" + FLECHAS[ks]
            else:
                datos = "\x1b[" + FLECHAS[ks]
        elif ks in TECLAS_TILDE:
            datos = f"\x1b[{TECLAS_TILDE[ks]}" + (f";{mod}~" if mod > 1 else "~")
        elif ks in TECLAS_F:
            datos = "\x1bO" + TECLAS_F[ks]
        elif ks == "BackSpace":
            datos = ("\x1b" if alt else "") + ("\x08" if ctrl else "\x7f")
        elif ks == "ISO_Left_Tab":
            datos = "\x1b[Z"
        elif ctrl and ks == "space":
            datos = "\x00"
        elif e.char:
            datos = ("\x1b" if alt else "") + e.char
        else:
            return "break"
        if datos == "\x03":
            self.sesion.parar()
        else:
            self._tecleado = time.monotonic()
        self.sesion.escribir(datos)
        self.texto.yview_moveto(1.0)
        return "break"

    def _copiar(self):
        try:
            seleccion = self.texto.get("sel.first", "sel.last")
        except tk.TclError:
            return
        self.clipboard_clear()
        self.clipboard_append(seleccion)

    def _pegar(self, de_donde):
        try:
            texto = self.selection_get(selection=de_donde)
        except tk.TclError:
            return
        if not self.sesion or not texto:
            return
        texto = texto.replace("\r\n", "\n").replace("\n", "\r")
        if (2004 << 5) in self.sesion.pantalla.mode:
            texto = f"\x1b[200~{texto}\x1b[201~"
        self.sesion.escribir(texto)
        self.texto.focus_set()
        self.texto.yview_moveto(1.0)

    def _menu(self, e):
        m = menu(self)
        m.add_command(label="Copiar   (Ctrl+Mayús+C)", command=self._copiar)
        m.add_command(label="Pegar   (Ctrl+Mayús+V)", command=lambda: self._pegar("CLIPBOARD"))
        m.add_separator()
        m.add_command(label="Limpiar", command=self.limpiar)
        m.tk_popup(e.x_root, e.y_root)
        return "break"

    def limpiar(self):
        if not self.sesion:
            return
        self.sesion.pantalla.borrar_historial = True
        self.sesion.vigilar()
        if not self.sesion.ocupada:
            self.sesion.escribir("\x0c")
        self._pintar()


class App:
    def __init__(self, raiz):
        self.raiz = raiz
        self.base = Base(BASE)
        self.comandos = self.base.lista()
        self.ajustes = cargar_ajustes()
        self.en_marcha = None
        self._gracia = 0
        self.botones = {}
        self.textos = []
        self._estado = None
        self._abriendo_chats = False

        raiz.title("KERMINAL")
        raiz.configure(bg=FONDO)
        raiz.geometry("1180x700")
        raiz.minsize(760, 420)
        raiz.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.f_mono = tkfont.Font(family=MONO, size=9)
        self.f_nombre = tkfont.Font(family=FUENTE, size=11, weight="bold")

        partes = tk.PanedWindow(raiz, orient="horizontal", bg=FONDO, bd=0, sashwidth=10,
                                sashrelief="flat", sashcursor="sb_h_double_arrow")
        partes.pack(fill="both", expand=True, padx=16, pady=14)

        izquierda = tk.Frame(partes, bg=FONDO)
        cabecera = self.cabecera = tk.Frame(izquierda, bg=FONDO)
        cabecera.pack(fill="x", pady=(0, 8))
        self.titulo = etiqueta(cabecera, "TERMINAL", fg=TEXTO, font=(FUENTE, 15, "bold"))
        self.titulo.pack(side="left")
        self.estado = etiqueta(cabecera, "", font=(FUENTE, 10), anchor="w")
        Boton(cabecera, "Limpiar", lambda: self.terminal.limpiar(),
              padx=10, pady=4).pack(side="right")
        Boton(cabecera, "Ajustes", self.ventana_ajustes,
              padx=10, pady=4).pack(side="right", padx=(0, 8))
        # El último: si no cabe todo, se corta este y no los botones
        self.estado.pack(side="left", padx=(12, 0), pady=(4, 0))
        # El uso de Claude: solo se ve mientras Claude Code está en marcha en la terminal
        self.uso, self.uso_puesto = uso.BarrasUso(izquierda, COLORES_USO, FUENTE, _entorno_terminal, idioma.t), ""
        cabecera.bind("<Configure>", lambda _e: self._colocar_uso())
        self.terminal = Terminal(izquierda)
        self.terminal.pack(fill="both", expand=True)
        self.boton_chats = Boton(izquierda, "💬", self.abrir_chats, padx=10, pady=4)  # solo con Claude Code
        partes.add(izquierda, minsize=400, stretch="always")

        derecha = tk.Frame(partes, bg=FONDO)
        arriba = tk.Frame(derecha, bg=FONDO)
        arriba.pack(fill="x", pady=(0, 8))
        etiqueta(arriba, "COMANDOS", fg=TEXTO, font=(FUENTE, 15, "bold")).pack(side="left")
        Boton(arriba, "+ Nuevo", self.nuevo, "principal", pady=4).pack(side="right")

        self._caja_root(derecha)

        caja = tk.Frame(derecha, bg=SUPERFICIE, highlightthickness=1, highlightbackground=BORDE)
        caja.pack(fill="both", expand=True)
        barra = tk.Scrollbar(caja, orient="vertical", bg=SUPERFICIE2, troughcolor=SUPERFICIE,
                             activebackground=BORDE, bd=0, highlightthickness=0, relief="flat")
        self.lienzo = tk.Canvas(caja, bg=SUPERFICIE, highlightthickness=0,
                                yscrollcommand=barra.set)
        barra.configure(command=self.lienzo.yview)
        barra.pack(side="right", fill="y")
        self.lienzo.pack(fill="both", expand=True)
        self.lista = tk.Frame(self.lienzo, bg=SUPERFICIE)
        hueco = self.lienzo.create_window(0, 0, window=self.lista, anchor="nw")
        self.lista.bind("<Configure>", lambda _e: self.lienzo.configure(
            scrollregion=self.lienzo.bbox("all")))
        self.lienzo.bind("<Configure>", lambda e: (
            self.lienzo.itemconfigure(hueco, width=e.width), self._recortar_textos(e.width)))
        for evento in ("<Button-4>", "<Button-5>", "<MouseWheel>"):
            raiz.bind_all(evento, self._rueda, add=True)
        partes.add(derecha, minsize=260, width=330, stretch="never")

        self.pintar_lista()
        self.terminal.enfocar()
        self._vigilar()
        idioma.al_cambiar(self._otro_idioma)
        if not _ruta_acceso().exists() and self.ajustes.get("ofrecer_acceso", True):
            raiz.after(300, self._ofrecer_acceso)

    def _colocar_uso(self):
        """Entre el estado y los botones; si ahí no cabe, en su propia fila, debajo."""
        sitio = ""
        if self.uso.activa:
            otros = sum(w.winfo_reqwidth() for w in self.cabecera.winfo_children())
            hueco = self.cabecera.winfo_width() - otros - 12 - 8 - 24  # lo que las separa
            sitio = "cabecera" if hueco >= self.uso.minimo() else "fila"
            if sitio == "cabecera":
                self.uso.configure(width=min(hueco, self.uso.MAXIMO))
        if sitio == self.uso_puesto:
            return
        self.uso_puesto = sitio
        self.uso.pack_forget()
        if sitio == "cabecera":
            self.uso.pack(in_=self.cabecera, side="right", padx=12, before=self.estado)
        elif sitio:
            self.uso.pack(fill="x", pady=(0, 8), after=self.cabecera)

    def _otro_idioma(self):
        """Lo que idioma.py no cambia solo: los nombres (en árabe se pintan distinto) y el estado."""
        self._recortar_textos(self.lienzo.winfo_width())

        def estado():
            self._estado = None
            self._pintar_estado()
        estado()
        # y otra vez cuando los textos dejen de moverse, por si algo empezó o acabó mientras
        self.raiz.after(idioma.PASOS_REVUELTO * idioma.PAUSA_REVUELTO + 150, estado)

    def _ofrecer_acceso(self):
        if _ruta_acceso().exists():
            return
        if messagebox.askyesno("KERMINAL", "¿Añadir KERMINAL al menú de aplicaciones?",
                               detail="También puedes hacerlo más tarde desde Ajustes.",
                               parent=self.raiz):
            self._crear_acceso(self.raiz)
            return
        self.ajustes["ofrecer_acceso"] = False
        try:
            guardar_ajustes(self.ajustes)
        except OSError as error:
            messagebox.showwarning("KERMINAL", con_datos("No se pudo guardar tu preferencia.\n{}", error),
                                   parent=self.raiz)

    def _crear_acceso(self, ventana):
        if _ruta_acceso().exists() and not messagebox.askyesno(
                "KERMINAL", "¿Actualizar el acceso del menú para abrir esta copia de KERMINAL?",
                parent=ventana):
            return
        try:
            instalar_acceso()
        except (OSError, ValueError) as error:
            messagebox.showerror("KERMINAL", con_datos("No se pudo crear el acceso.\n{}",
                                                       idioma.t(str(error))), parent=ventana)
            return
        if ventana is not self.raiz:
            messagebox.showinfo("KERMINAL", "Acceso al menú actualizado.", parent=ventana)


    def _caja_root(self, padre):
        caja = tk.Frame(padre, bg=SUPERFICIE, highlightthickness=1, highlightbackground=BORDE)
        caja.pack(side="bottom", fill="x", pady=(10, 0))
        dentro = tk.Frame(caja, bg=SUPERFICIE)
        dentro.pack(fill="x", padx=12, pady=10)
        linea = tk.Frame(dentro, bg=SUPERFICIE)
        linea.pack(fill="x")
        etiqueta(linea, "SUPERUSUARIO", bg=SUPERFICIE, fg=TEXTO,
                 font=(FUENTE, 11, "bold")).pack(side="left")
        self.marca_root = etiqueta(linea, "ROOT", bg=ROJO, fg="#ffffff",
                                   font=(FUENTE, 8, "bold"), padx=6, pady=1)
        self.boton_root = Boton(dentro, "", self.superusuario, "principal")
        self.boton_root.pack(fill="x", pady=(8, 0))

    def _pintar_root(self, estado):
        if estado == "si":
            self.marca_root.pack(side="left", padx=(8, 0))
            self.boton_root.cambiar("Salir de superusuario", "parar")
        elif estado == "entrando":
            self.marca_root.pack_forget()
            self.boton_root.cambiar("Entrando…", "apagado")
        else:
            self.marca_root.pack_forget()
            self.boton_root.cambiar("Entrar como superusuario", "principal")

    def superusuario(self):
        s = self.terminal.sesion
        if not s:
            return
        s.vigilar()
        estado = s.estado_root()
        if estado == "entrando":
            return
        if s.ocupada:
            messagebox.showinfo(
                "SUPERUSUARIO", "Hay algo en marcha en la terminal. Espera a que acabe (o páralo) "
                "para salir." if estado == "si" else "Hay algo en marcha en la terminal. Espera a "
                "que acabe (o páralo) para entrar como superusuario.", parent=self.raiz)
            return
        if estado == "si":
            s.salir_root()
            self.terminal.enfocar()
        else:
            if not shutil.which("sudo", path=_entorno_terminal().get("PATH")):
                messagebox.showerror("SUPERUSUARIO", "No se encontró sudo.", parent=self.raiz)
                return
            if messagebox.askokcancel(
                    "SUPERUSUARIO", "¿Abrir una sesión como root? Los comandos de esta "
                    "terminal tendrán permisos de administrador.\n\nSi sudo te pide la "
                    "contraseña, escríbela en la terminal.", parent=self.raiz):
                s.vigilar()
                if not s.ocupada and s.estado_root() == "no":
                    s.entrar_root()
                    self._vigilar_ya()
                    self.terminal.enfocar()

    def pintar_lista(self):
        for w in self.lista.winfo_children():
            w.destroy()
        self.botones.clear()
        self.textos.clear()
        if not self.comandos:
            etiqueta(self.lista, "No hay comandos.\nPulsa «+ Nuevo» para añadir uno.",
                     bg=SUPERFICIE, justify="center").pack(pady=40)
        for i, c in enumerate(self.comandos):
            if i:
                tk.Frame(self.lista, bg=BORDE, height=1).pack(fill="x", padx=10)
            fila = tk.Frame(self.lista, bg=SUPERFICIE)
            fila.pack(fill="x", padx=10, pady=8)

            boton = Boton(fila, "", lambda c=c: self.pulsar(c), width=2, padx=6, pady=5)
            boton.pack(side="left", padx=(0, 10))
            self.botones[id(c)] = boton

            mas = Boton(fila, "⋯", None, padx=8, pady=5)
            mas.comando = lambda c=c, m=mas: self.menu_de(
                c, m.winfo_rootx(), m.winfo_rooty() + m.winfo_height())
            mas.pack(side="right")

            textos = tk.Frame(fila, bg=SUPERFICIE)
            textos.pack(side="left", fill="x", expand=True)
            nombre = etiqueta(textos, "", bg=SUPERFICIE, fg=TEXTO, font=self.f_nombre, anchor="w")
            nombre.pack(anchor="w")
            resumen = etiqueta(textos, "", bg=SUPERFICIE, font=self.f_mono, anchor="w")
            resumen.pack(anchor="w")
            for etiq, texto, fuente in (
                    (nombre, c["nombre"], self.f_nombre),
                    (resumen, " ⏎ ".join(c["comando"].strip().splitlines()), self.f_mono)):
                poner(etiq, texto)  # es del usuario: sin traducir
                self.textos.append((etiq, texto, fuente))

            for w in (fila, textos, nombre, resumen):
                w.bind("<ButtonRelease-3>", lambda e, c=c: self.menu_de(c, e.x_root, e.y_root))
                w.bind("<Double-Button-1>", lambda _e, c=c: self.dialogo(c))
        self._poner_botones()
        self._recortar_textos(self.lienzo.winfo_width())

    def _recortar_textos(self, ancho):
        sitio = ancho - 110
        if sitio < 40:
            return
        for etiq, texto, fuente in self.textos:
            poner(etiq, recortar(texto, fuente, sitio))

    def _poner_botones(self):
        s = self.terminal.sesion
        for c in self.comandos:
            boton = self.botones.get(id(c))
            if not boton:
                continue
            if c is self.en_marcha and s and s.ocupada:
                boton.cambiar("■", "parar")
            else:
                boton.cambiar("▶", "principal")

    def _rueda(self, e):
        if not str(e.widget).startswith(str(self.lienzo)):
            return
        if self.lienzo.yview() == (0.0, 1.0):
            return
        abajo = e.num == 5 or getattr(e, "delta", 0) < 0
        self.lienzo.yview_scroll(1 if abajo else -1, "units")

    def menu_de(self, c, x, y):
        s = self.terminal.sesion
        m = menu(self.raiz)
        parar = c is self.en_marcha and s and s.ocupada
        m.add_command(label="■  Parar" if parar else "▶  Ejecutar", command=lambda: self.pulsar(c))
        m.add_command(label="✎  Editar…", command=lambda: self.dialogo(c))
        i = self.comandos.index(c)
        m.add_command(label="↑  Subir", command=lambda: self.mover(c, -1),
                      state="normal" if i > 0 else "disabled")
        m.add_command(label="↓  Bajar", command=lambda: self.mover(c, 1),
                      state="normal" if i < len(self.comandos) - 1 else "disabled")
        m.add_separator()
        m.add_command(label="🗑  Borrar", command=lambda: self.borrar(c))
        m.tk_popup(x, y)

    def mover(self, c, paso):
        i = self.comandos.index(c)
        j = i + paso
        self.comandos[i], self.comandos[j] = self.comandos[j], self.comandos[i]
        self.base.ordenar(self.comandos)
        self.pintar_lista()

    def borrar(self, c):
        if not messagebox.askyesno("BORRAR", con_datos("¿Borrar «{}» de la lista?", c["nombre"]),
                                   parent=self.raiz):
            return
        if c is self.en_marcha:
            self.en_marcha = None
        self.base.borrar(c)
        self.comandos.remove(c)
        self.pintar_lista()

    def nuevo(self):
        self.dialogo(None)

    def dialogo(self, c):
        v = tk.Toplevel(self.raiz, bg=FONDO)
        v.title("EDITAR COMANDO" if c else "NUEVO COMANDO")
        v.transient(self.raiz)
        nombre = tk.StringVar(value=c["nombre"] if c else "")

        marco = tk.Frame(v, bg=FONDO)
        marco.pack(fill="both", expand=True, padx=18, pady=16)
        etiqueta(marco, "Nombre").pack(anchor="w")
        campo = tk.Entry(marco, textvariable=nombre, bg=SUPERFICIE2, fg=TEXTO,
                         insertbackground=TEXTO, relief="flat", font=(FUENTE, 11),
                         highlightthickness=1, highlightbackground=BORDE, highlightcolor=ACENTO)
        campo.pack(fill="x", pady=(4, 12), ipady=4)

        etiqueta(marco, "Comando: lo que escribirías en la terminal (puede tener varias líneas)"
                 ).pack(anchor="w")
        texto = tk.Text(marco, height=5, width=64, bg=SUPERFICIE2, fg=TEXTO,
                        insertbackground=TEXTO, relief="flat", font=(MONO, 10), wrap="word",
                        highlightthickness=1, highlightbackground=BORDE, highlightcolor=ACENTO,
                        padx=8, pady=6, undo=True)
        texto.pack(fill="both", expand=True, pady=(4, 6))
        if c:
            texto.insert("1.0", c["comando"])
        etiqueta(marco, "Se ejecuta en la terminal de la izquierda: si pide algo (como la "
                        "contraseña de sudo), se escribe allí.", font=(FUENTE, 9)
                 ).pack(anchor="w")
        aviso = etiqueta(marco, "", fg=ROJO)
        aviso.pack(anchor="w", pady=(6, 0))

        def aceptar():
            datos = {"nombre": nombre.get().strip(), "comando": texto.get("1.0", "end").strip()}
            if not datos["nombre"] or not datos["comando"]:
                aviso.configure(text="Falta el nombre o el comando.")
                return
            if c is None:
                self.comandos.append(self.base.nuevo(datos["nombre"], datos["comando"]))
            elif c in self.comandos:
                c.update(datos)
                self.base.cambiar(c)
            self.pintar_lista()
            v.destroy()

        botones = tk.Frame(marco, bg=FONDO)
        botones.pack(fill="x", pady=(4, 0))
        Boton(botones, "Guardar", aceptar, "principal").pack(side="right")
        Boton(botones, "Cancelar", v.destroy).pack(side="right", padx=(0, 8))
        etiqueta(botones, "Ctrl+Intro para guardar", font=(FUENTE, 8)).pack(side="left")

        v.bind("<Escape>", lambda _e: v.destroy())
        v.bind("<Control-Return>", lambda _e: aceptar() or "break")
        campo.bind("<Return>", lambda _e: texto.focus_set())
        campo.focus_set()

    def abrir_aparte(self, comando):
        eleccion = self.ajustes.get("terminal")
        if abrir_en_terminal(comando, eleccion):
            return
        motivo = (con_datos("No se pudo abrir la terminal elegida («{}»).", eleccion) if eleccion
                  else idioma.t("No encuentro ninguna terminal donde abrirlo."))
        if messagebox.askyesno("TERMINAL APARTE",
                               motivo + "\n\n" + idioma.t("¿Quieres elegir cuál usar?"),
                               parent=self.raiz):
            self.ventana_ajustes()

    def ventana_ajustes(self):
        v = tk.Toplevel(self.raiz, bg=FONDO)
        v.title("AJUSTES")
        v.transient(self.raiz)
        v.resizable(False, False)
        marco = tk.Frame(v, bg=FONDO)
        marco.pack(fill="both", expand=True, padx=20, pady=18)
        etiqueta(marco, "TERMINAL APARTE", fg=TEXTO, font=(FUENTE, 13, "bold")).pack(anchor="w")
        etiqueta(marco, "Se abre cuando la terminal de la izquierda está ocupada y quieres "
                        "ejecutar otra cosa.", justify="left").pack(anchor="w", pady=(2, 10))

        OTRA = "\x00otra"
        instaladas = [n for n in TERMINALES if shutil.which(n)]
        actual = self.ajustes.get("terminal") or ""
        eleccion = tk.StringVar(value=actual if actual in instaladas or not actual else OTRA)
        escrita = tk.StringVar(value=actual if eleccion.get() == OTRA else "")

        def opcion(texto, valor, padre=marco):
            boton = tk.Radiobutton(padre, text=texto, variable=eleccion, value=valor,
                                   # si no, con "" (la automática) Tk las pinta todas a medias
                                   tristatevalue="\x00ninguna",
                                   bg=FONDO, fg=TEXTO, selectcolor=SUPERFICIE2,
                                   activebackground=FONDO, activeforeground=TEXTO,
                                   highlightthickness=0, bd=0, font=(FUENTE, 10),
                                   cursor="hand2", anchor="w")
            boton.pack(anchor="w", pady=1)
            return boton

        automatica = terminal_automatica()
        opcion(f"Automática  ·  ahora mismo: {automatica or 'no se encuentra ninguna'}", "")
        for nombre in instaladas:
            opcion(nombre, nombre)
        linea = tk.Frame(marco, bg=FONDO)
        linea.pack(fill="x", pady=(2, 0))
        opcion("Otra:", OTRA, padre=linea).pack(side="left")
        campo = tk.Entry(linea, textvariable=escrita, bg=SUPERFICIE2, fg=TEXTO,
                         insertbackground=TEXTO, relief="flat", font=(MONO, 10), width=26,
                         highlightthickness=1, highlightbackground=BORDE, highlightcolor=ACENTO)
        campo.pack(side="left", fill="x", expand=True, padx=(6, 0), ipady=3)
        campo.bind("<Key>", lambda _e: eleccion.set(OTRA))
        etiqueta(marco, "Escribe cómo se abre con un comando, lo que va delante de lo que "
                        "tiene que ejecutar\n(por ejemplo «mi-terminal -e»).", font=(FUENTE, 8),
                 justify="left").pack(anchor="w", pady=(4, 0))
        aviso = etiqueta(marco, "", justify="left", wraplength=420)
        aviso.pack(anchor="w", pady=(8, 0))

        def avisar(color, *texto):
            aviso.configure(fg=color)
            rellenar(aviso, *texto)

        def elegida():
            if eleccion.get() != OTRA:
                return eleccion.get() or None, None
            texto = escrita.get().strip()
            if not texto:
                return None, ("Escribe cómo se abre tu terminal.",)
            if not como_abrir(texto):
                return None, ("No encuentro «{}» instalada.", _programa(texto) or texto)
            return texto, None

        def probar():
            valor, error = elegida()
            if error:
                avisar(ROJO, *error)
                return
            mensaje = idioma.t("Si ves esto, esta terminal funciona.")
            nombre = abrir_en_terminal(f"echo; echo {shlex.quote('  ' + mensaje)}", valor)
            if nombre:
                avisar(VERDE, "Abierta {}: si ves el mensaje, funciona. Si no se abre o se "
                              "cierra sola, prueba con otra.", nombre)
            else:
                avisar(ROJO, "No se pudo abrir.")

        def guardar_y_cerrar():
            valor, error = elegida()
            if error:
                avisar(ROJO, *error)
                return
            if valor:
                self.ajustes["terminal"] = valor
            else:
                self.ajustes.pop("terminal", None)
            try:
                guardar_ajustes(self.ajustes)
            except OSError as error:
                avisar(ROJO, "No se pudieron guardar los ajustes. {}", error)
                return
            v.destroy()

        botones = tk.Frame(marco, bg=FONDO)
        botones.pack(fill="x", pady=(12, 0))
        Boton(botones, "Probar", probar).pack(side="left")
        Boton(botones, "Añadir al menú", lambda: self._crear_acceso(v)).pack(side="left", padx=8)
        Boton(botones, "Guardar", guardar_y_cerrar, "principal").pack(side="right")
        Boton(botones, "Cancelar", v.destroy).pack(side="right", padx=(0, 8))
        v.bind("<Escape>", lambda _e: v.destroy())
        v.bind("<Return>", lambda _e: guardar_y_cerrar())

    def pulsar(self, c):
        s = self.terminal.sesion
        if not s:
            return
        s.vigilar()
        if c is self.en_marcha and s.ocupada:
            s.parar()
            self.terminal.enfocar()
            return
        if s.ocupada:
            que = (con_datos("En la terminal está en marcha «{}».", self.en_marcha["nombre"])
                   if self.en_marcha in self.comandos
                   else idioma.t("En la terminal está en marcha otra cosa."))
            if messagebox.askyesno(
                    "TERMINAL OCUPADA", que + "\n\n" + con_datos(
                        "¿Abrir «{}» en una ventana de terminal aparte?", c["nombre"]),
                    parent=self.raiz):
                self.abrir_aparte(c["comando"])
            return
        s.ejecutar(c["comando"])
        self.en_marcha = c
        self._gracia = time.monotonic() + 1
        s.ocupada = True
        self._poner_botones()
        self.terminal.enfocar()

    def abrir_chats(self):
        """Las conversaciones anteriores de Claude Code (ver Sesion.abrir_conversaciones)."""
        s = self.terminal.sesion
        self.terminal.enfocar()
        if not s or self._abriendo_chats:
            return
        pasos = s.abrir_conversaciones()

        def seguir():
            self._abriendo_chats = s is self.terminal.sesion and next(pasos, self) is None
            if self._abriendo_chats:
                self.raiz.after(s.PASO_CHATS, seguir)
        seguir()

    def _vigilar_ya(self):
        s = self.terminal.sesion
        if s:
            s.vigilar()
            if not s.ocupada and time.monotonic() > self._gracia:
                self.en_marcha = None
        self._pintar_estado()
        if self.uso.vigilar(s) != bool(self.boton_chats.winfo_manager()):
            if self.uso.activa:
                self.boton_chats.pack(side="bottom", anchor="w", pady=(8, 0), before=self.terminal)
            else:
                self.boton_chats.pack_forget()
        self._colocar_uso()

    def _vigilar(self):
        self._vigilar_ya()
        self.raiz.after(400, self._vigilar)

    def _pintar_estado(self):
        s = self.terminal.sesion
        root = s.estado_root() if s else "no"
        if not s:
            texto, color = ((idioma.t("no se pudo abrir la shell"), ROJO) if self.terminal.fallo
                            else (idioma.t("abriendo…"), GRIS))
        elif self.en_marcha in self.comandos and s.ocupada:
            texto, color = con_datos("en marcha: {}", self.en_marcha["nombre"]), ACENTO_HOVER
        elif s.ocupada and root != "si":
            texto, color = idioma.t("algo en marcha"), ACENTO_HOVER
        else:
            texto, color = "", GRIS
        if root == "si":
            if texto:
                texto += "  ·  "
            texto += idioma.t("como superusuario (root)")
            color = ROJO
        estado = (texto, color, root, id(self.en_marcha), s and s.ocupada)
        if estado == self._estado:
            return
        self._estado = estado
        self.estado.configure(fg=color)
        poner(self.estado, texto)
        self._pintar_root(root)
        self._poner_botones()

    def cerrar(self):
        s = self.terminal.sesion
        if s:
            s.vigilar()
        if s and s.ocupada and not messagebox.askyesno(
                "CERRAR", "Hay algo en marcha en la terminal.\nSi cierras, se para. "
                          "¿Cerrar igualmente?", parent=self.raiz):
            return
        self.terminal.cerrar()
        self.base.cerrar()
        self.raiz.destroy()


def _recurso(nombre):
    if getattr(__loader__, "archive", None):
        return __loader__.get_data(nombre)
    return Path(__file__).with_name(nombre).read_bytes()


def _ruta_acceso():
    datos = Path(os.environ.get("XDG_DATA_HOME", ""))
    if not datos.is_absolute():
        datos = Path.home() / ".local/share"
    return datos / "applications" / "kerminal.desktop"


def _argumento_acceso(ruta):
    texto = str(ruta).replace("%", "%%")
    for signo in ('\\', '"', '$', '`'):
        texto = texto.replace(signo, '\\' + signo)
    return '"' + texto.replace('\\', '\\\\') + '"'


def instalar_acceso():
    destino = _ruta_acceso()
    if getattr(sys, "frozen", False):
        orden = [Path(sys.executable).resolve()]
    else:
        archivo = Path(getattr(__loader__, "archive", __file__)).resolve()
        orden = [Path(sys.executable), "-B", archivo]
    empaquetado = getattr(sys, "frozen", False) or getattr(__loader__, "archive", None)
    icono = AQUI / ("kerminal.png" if empaquetado else "Logo.png")
    if any(c in str(ruta) for ruta in [*orden, icono] for c in "\r\n"):
        raise ValueError("La ruta de la aplicación contiene un salto de línea.")
    if not icono.exists():
        datos = _recurso("Logo.png")
        with icono.open("xb") as f:
            f.write(datos)

    plantilla = _recurso("kerminal.desktop").decode("utf-8")
    programa = " ".join(_argumento_acceso(arg) for arg in orden)
    entrada = plantilla.replace("Exec=kerminal\n", f"Exec={programa}\n")
    entrada = entrada.replace("Icon=kerminal\n", "Icon=" + str(icono).replace("\\", "\\\\") + "\n")
    _guardar_texto(destino, entrada)


def poner_icono(raiz):
    datos = _recurso("Logo.png")
    logo = tk.PhotoImage(master=raiz, data=datos, format="png")
    paso = (max(logo.width(), logo.height()) + 255) // 256
    raiz.iconphoto(True, logo.subsample(paso))


def elegir_mono():
    """Devuelve una fuente monoespaciada instalada: Tk cambia en silencio a otra
    (a veces proporcional) si la pedida no existe, y eso rompe las columnas."""
    instaladas = {f.lower() for f in tkfont.families()}
    for familia in (MONO, *MONOS_ALTERNATIVAS):
        if familia.lower() in instaladas and tkfont.Font(family=familia, size=10).metrics("fixed"):
            return familia
    return tkfont.nametofont("TkFixedFont").actual("family")


def main():
    global MONO
    raiz = tk.Tk(className="kerminal")
    MONO = elegir_mono()
    try:
        poner_icono(raiz)
    except (OSError, tk.TclError) as error:
        print(f"No se pudo cargar Logo.png: {error}", file=sys.stderr)
    if not shutil.which("setsid", path=_entorno_terminal().get("PATH")):
        raiz.withdraw()
        messagebox.showerror("KERMINAL", "Falta setsid. Instala el paquete util-linux.")
        return
    if not os.access(AQUI, os.W_OK) or (BASE.exists() and not os.access(BASE, os.W_OK)):
        raiz.withdraw()
        messagebox.showerror("KERMINAL", con_datos(
            "No se puede escribir en {}.\nMueve KERMINAL a una carpeta donde puedas guardar tus "
            "datos.", BASE))
        return
    try:
        App(raiz)
    except (sqlite3.Error, ValueError, KeyError, TypeError, OSError) as error:
        raiz.withdraw()
        messagebox.showerror("KERMINAL", con_datos("No se pudo abrir {}.\n\n{}", BASE, error))
        return
    raiz.mainloop()


if __name__ == "__main__":
    main()
