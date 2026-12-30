"""Copiar y pegar imágenes. Tk solo sabe con texto, así que lo hace Qt, que ya está puesto para el
Navegador, la IA y el Mapa, en un programa aparte.

En X quien copia tiene que seguir abierto para poder dar la imagen a quien la pegue: ese programa
se queda esperando, sin ventana, hasta que se copia otra cosa.

Este archivo es igual en SUITE, MAPA, DRIVE y DATOS.
"""
import os
import select
import subprocess
import sys
from pathlib import Path

PROYECTOS = Path(__file__).resolve().parent.parent


def _lanzar(que, ruta):
    for carpeta in ("NAVEGADOR", "IA", "MAPA"):
        python = PROYECTOS / carpeta / ".venv" / "bin" / "python"
        if python.exists():
            return subprocess.Popen([str(python), str(Path(__file__).resolve()), que, str(ruta)],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    start_new_session=True, env={**os.environ, "QT_QPA_PLATFORM": "xcb"})
    raise OSError("Falta instalar el Navegador")


def copiar_imagen(ruta):
    """Copia esa imagen, para pegarla con Ctrl+V donde sea. OSError si no se puede."""
    proceso = _lanzar("copiar", ruta)
    listo, _, _ = select.select([proceso.stdout], [], [], 8)
    if not listo or proceso.stdout.readline().strip() != b"ok":
        proceso.kill()
        raise OSError("No se pudo copiar la imagen")


def leer_imagen(ruta):
    """Guarda en ruta, como PNG, la imagen que haya copiada. Devuelve si la había."""
    try:
        proceso = _lanzar("leer", ruta)
        return proceso.communicate(timeout=8)[0].strip() == b"ok"
    except subprocess.TimeoutExpired:
        proceso.kill()
        return False
    except OSError:
        return False


def _en_qt(que, ruta):
    from PyQt6.QtCore import QTimer
    from PyQt6.QtGui import QGuiApplication, QImage
    app = QGuiApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    copiado = app.clipboard()
    if que == "leer":
        imagen = copiado.image()
        print("ok" if not imagen.isNull() and imagen.save(ruta, "PNG") else "nada", flush=True)
        return
    imagen = QImage(ruta)
    if imagen.isNull():
        return
    copiado.setImage(imagen)

    def empezar():
        if not copiado.ownsClipboard():
            return app.quit()
        print("ok", flush=True)
        copiado.dataChanged.connect(lambda: copiado.ownsClipboard() or app.quit())
    QTimer.singleShot(50, empezar)
    app.exec()


if __name__ == "__main__":
    _en_qt(sys.argv[1], sys.argv[2])
