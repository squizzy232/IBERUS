"""Los ruiditos de la suite: el zumbido de aparato viejo al encenderse una línea de fuego (ver
fuego.py), o sea, al pasar el ratón por un botón o una tarjeta de los que la llevan, y por la bola
de la columna; y al pulsarlos, la tecla de una grabadora. Se callan con los botones del altavoz (ver
Altavoz y BotonSonido, en suite.py), y así se queda guardado."""
import shutil
import sqlite3
import subprocess
import threading
import time
import wave
from array import array
from contextlib import closing
from pathlib import Path

AJUSTES = Path(__file__).resolve().parent / "ajustes.db"  # la tabla es la de idioma.py
RADIO = Path(__file__).resolve().parent / "radio.wav"
CLIC = Path(__file__).resolve().parent / "clic.wav"
SEPARACION = 0.09  # segundos, como mínimo, entre uno y otro: al cruzar varios botones de golpe
QUIETO = 12         # píxeles: si no se ha movido más desde que pulsó, no es que haya entrado en nada


def _leer_mudo():
    try:
        with closing(sqlite3.connect(AJUSTES.as_uri() + "?mode=ro", uri=True)) as bd:
            fila = bd.execute("SELECT valor FROM ajustes WHERE clave = 'radio'").fetchone()
    except sqlite3.Error:
        return False  # aún no existe la base de datos
    return bool(fila) and fila[0] == "no"


def _guardar_mudo(mudo):
    with closing(sqlite3.connect(AJUSTES)) as bd:
        bd.execute("CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL)")
        bd.execute("INSERT OR REPLACE INTO ajustes (clave, valor) VALUES ('radio', ?)", ("no" if mudo else "si",))
        bd.commit()


_estado = {"ultima": 0.0, "hasta": 0.0, "pulsado": None, "mudo": _leer_mudo()}


TROZO = 0.02     # segundos de cada medida de _medir
SE_OYE = 0.08    # por debajo de esta parte de lo más fuerte, el zumbido ya se da por acabado


def _medir():
    """Lo fuerte que va el zumbido en cada TROZO, de 0 a 1, hasta que deja de oírse: los glitches de
    al pasar el ratón duran lo mismo y aflojan con él."""
    try:
        with wave.open(str(RADIO)) as archivo:
            muestras = array("h", archivo.readframes(archivo.getnframes()))
            n = int(archivo.getframerate() * TROZO) * archivo.getnchannels()
    except (OSError, EOFError, wave.Error):
        return [1.0] * 15
    fuerza = [(sum(v * v for v in muestras[i:i + n]) / n) ** 0.5 for i in range(0, len(muestras), n)]
    tope = max(fuerza, default=0) or 1
    fuerza = [f / tope for f in fuerza]
    while len(fuerza) > 1 and fuerza[-1] < SE_OYE:
        fuerza.pop()
    # Sin los altibajos de la vibración: en cada momento, lo más fuerte de alrededor
    return [max(fuerza[max(0, i - 2):i + 3]) for i in range(len(fuerza))]


_fuerzas = _medir()
DURA = len(_fuerzas) * TROZO  # segundos que se oye el zumbido


def fuerza(segundos):
    """La del zumbido a esos segundos de empezar, de 0 a 1."""
    return _fuerzas[max(0, min(len(_fuerzas) - 1, int(segundos / TROZO)))]


def mudo():
    return _estado["mudo"]


def alternar():
    """Lo calla o lo devuelve, y lo guarda. Al volver, suena el clic: que se note."""
    _estado["mudo"] = not _estado["mudo"]
    try:
        _guardar_mudo(_estado["mudo"])
    except sqlite3.Error as error:
        print(f"No se ha podido guardar el sonido: {error!r}", flush=True)
    clic()


def esperar(segundos):
    """Sin zumbidos un momento: al cambiar de pantalla, lo que aparece debajo del ratón se
    enciende solo, y no es que se haya pasado por encima."""
    _estado["hasta"] = time.monotonic() + segundos


def radio(widget):
    """El de pasar el ratón. No suena si el ratón sigue donde pulsó: al soltar, el botón se vuelve a
    encender como si acabara de entrar."""
    ahora = time.monotonic()
    if ahora < _estado["hasta"] or ahora - _estado["ultima"] < SEPARACION:
        return
    x, y = widget.winfo_pointerxy()
    if _estado["pulsado"] is not None:
        if max(abs(x - _estado["pulsado"][0]), abs(y - _estado["pulsado"][1])) <= QUIETO:
            return
        _estado["pulsado"] = None
    _estado["ultima"] = ahora
    _lanzar(RADIO)


def clic(widget=None):
    """El de pulsar."""
    if widget is not None:
        _estado["pulsado"] = widget.winfo_pointerxy()
    _lanzar(CLIC)


def _lanzar(archivo):
    """Suena, si no está callado. Sin con qué reproducirlo, silencio."""
    if not _estado["mudo"] and archivo.is_file():
        threading.Thread(target=_tocar, args=(archivo,), daemon=True).start()  # que no dé tirones


def _tocar(archivo):
    from intro import REPRODUCTORES  # aquí: intro.py necesita Pillow
    for programa, *opciones in REPRODUCTORES:
        if shutil.which(programa):
            try:
                subprocess.run([programa, *opciones, str(archivo)], stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
                return
            except (OSError, subprocess.SubprocessError):
                continue
