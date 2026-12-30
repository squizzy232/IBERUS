"""El navegador de DRIVE: la web de Google Drive de verdad (pywebview con Qt WebEngine).

interfaz.py lo arranca en otro proceso y él se mete dentro de su ventana: en X11
una ventana puede ser hija de la de otro programa, así que se cuelga del marco
cuyo número (id de X) le pasan. En Wayland funciona igual a través de XWayland,
que es por donde va también Tk.

Escucha los avisos de interfaz.py por la entrada estándar (una línea JSON cada uno):
- {"tamano": [ancho, alto]}: el marco ha cambiado de tamaño (en píxeles).
- {"idioma": "en"}: volver a cargar Google Maps en otro idioma, en el mismo sitio.
- {"captura": ruta}: guardar en ruta (PNG) lo que se ve ahora del mapa. El archivo
  aparece de golpe (se escribe aparte y se renombra): interfaz.py lo espera.
Y cuenta por la salida, igual:
- {"descarga": nombre, "estado": "empezada" | "terminada" | "fallida"}. Lo que se descarga
  va a tu carpeta de Descargas.
Cuando se cierra la entrada (se ha cerrado la ventana del mapa), se cierra él también.

No sabe nada de Tk. Los errores (los de Qt incluidos) acaban en perfil/navegador.log.

Uso (lo llama interfaz.py): python navegador.py <id del marco> <ancho> <alto> <idioma>
Suelto, en su propia ventana: python navegador.py
"""
import ctypes
import json
import os
import re
import sys
import threading
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import copiar

AQUI = Path(__file__).resolve().parent
PERFIL = AQUI / "perfil"  # la sesión de Google (cookies) y la caché, como el perfil de un navegador
GOOGLE_DRIVE = "https://drive.google.com/drive/my-drive"
FALTAN_LIBRERIAS = 3  # código de salida si no están pywebview o Qt WebEngine (lo mira interfaz.py)
FONDO = "#0c0a14"     # el de estilo.py: lo que se ve mientras carga


# ---------- Direcciones ----------
def url_inicial(idioma):
    return f"{GOOGLE_DRIVE}?hl={idioma}"


def url_en_idioma(url, idioma):
    """La misma vista de Google Maps en otro idioma (solo cambia hl=...).

    Si no se está en Google Maps (por ejemplo, en el aviso de cookies), vuelve al principio.
    """
    partes = urlsplit(url or "")
    if (partes.hostname or "") != "drive.google.com":  # iniciando sesión, por ejemplo
        return url_inicial(idioma)
    consulta = [(k, v) for k, v in parse_qsl(partes.query, keep_blank_values=True) if k != "hl"]
    return urlunsplit(partes._replace(query=urlencode(consulta + [("hl", idioma)])))


def agente_normal(agente):
    """El agente de Chrome, sin la marca de QtWebEngine (como en REDES)."""
    return re.sub(r"\s*QtWebEngine/\S+", "", agente)


def salir_al_cargar(vista, pagina, espera=15000):
    """Deja la ventana fuera de la vista, a un lado del hueco, hasta que la página casi ha
    cargado: mientras, se ve la pantalla de carga de interfaz.py y no una página en blanco."""
    from qtpy.QtCore import QTimer

    vista.move(20000, 0)
    vista.fuera = True

    def salir(*_):
        if vista.fuera:
            vista.fuera = False
            vista.move(0, 0)

    pagina.loadProgress.connect(lambda parte: parte >= 80 and salir())
    pagina.loadFinished.connect(salir)
    QTimer.singleShot(espera, salir)  # por si no acaba nunca


def _logicos(ancho, alto, escala):
    """Píxeles de la pantalla a píxeles de Qt (no son iguales si la pantalla está escalada)."""
    return max(1, round(ancho / escala)), max(1, round(alto / escala))


# ---------- Foco del teclado ----------
class _FocoX11:
    """Da el foco del teclado de X a una ventana (lo mínimo de Xlib, con ctypes).

    Una ventana de Qt metida en la de otro programa no coge el foco al hacer clic:
    espera a que se lo dé el contenedor (protocolo XEmbed), y Tk no lo hace.
    Sin esto no se podría escribir en el buscador de Google Maps.
    """

    def __init__(self):
        self.x11 = ctypes.CDLL("libX11.so.6")
        self.x11.XOpenDisplay.restype = ctypes.c_void_p
        self.x11.XGetInputFocus.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong),
                                            ctypes.POINTER(ctypes.c_int)]
        self.x11.XSetInputFocus.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int,
                                            ctypes.c_ulong]
        self.x11.XFlush.argtypes = [ctypes.c_void_p]
        self.pantalla = self.x11.XOpenDisplay(None)
        if not self.pantalla:
            raise OSError("no se pudo abrir la pantalla de X")

    def dar(self, ventana):
        actual, _vuelta = ctypes.c_ulong(), ctypes.c_int()
        self.x11.XGetInputFocus(self.pantalla, ctypes.byref(actual), ctypes.byref(_vuelta))
        if actual.value != ventana:
            self.x11.XSetInputFocus(self.pantalla, ventana, 2, 0)  # 2: RevertToParent, 0: ahora
            self.x11.XFlush(self.pantalla)


def filtro_clic_da_foco(vista, dar_foco):
    """Filtro de eventos de Qt: cada clic en la ventana vista llama a dar_foco(su id de X)."""
    from qtpy.QtCore import QEvent, QObject

    class ClicDaFoco(QObject):
        def eventFilter(self, objeto, evento):
            if evento.type() == QEvent.Type.MouseButtonPress and objeto is vista.windowHandle():
                dar_foco(int(vista.winId()))
            return False  # el clic sigue su camino: solo se mira

    return ClicDaFoco(vista)


def ruta_oscura(ruta):
    """Dónde va la copia oscurecida de la captura de ruta (captura.png -> captura_oscura.png)."""
    ruta = Path(ruta)
    return ruta.with_name(f"{ruta.stem}_oscura{ruta.suffix}")


def capturar(vista, ruta):
    """Guarda en ruta (PNG) lo que enseña ahora la vista web. Va en el hilo de Qt.

    Guarda también una copia oscurecida (ruta_oscura), que es la que se ve fuera
    del recuadro al elegirlo. La de ruta se escribe la última y de golpe: cuando
    aparece, están las dos.
    """
    from qtpy.QtGui import QColor, QPainter

    imagen = vista.webview.grab()
    oscura = imagen.copy()
    pintor = QPainter(oscura)
    pintor.fillRect(oscura.rect(), QColor(0, 0, 0, 150))
    pintor.end()
    temporal = f"{ruta}.a_medias"
    if (imagen.isNull() or not oscura.save(str(ruta_oscura(ruta)), "PNG")
            or not imagen.save(temporal, "PNG")):
        print(f"No se pudo sacar la captura en {ruta}", file=sys.stderr, flush=True)
        return
    os.replace(temporal, ruta)


def descargar(descarga):
    """Lo que se descarga va a la carpeta de Descargas de siempre (como en NAVEGADOR)."""
    from qtpy.QtWebEngineCore import QWebEngineDownloadRequest

    if descarga.isSavePageDownload():
        return  # "guardar página" no se usa
    descarga.accept()
    nombre = descarga.downloadFileName()
    estados = QWebEngineDownloadRequest.DownloadState

    def decir(estado):
        print(json.dumps({"descarga": nombre, "estado": estado}), flush=True)

    def al_cambiar(estado):
        if estado == estados.DownloadCompleted:
            decir("terminada")
        elif estado in (estados.DownloadInterrupted, estados.DownloadCancelled):
            decir("fallida")  # (cortada a medias, Qt no la da por acabada: isFinished no vale)

    decir("empezada")
    descarga.stateChanged.connect(al_cambiar)


def _puente(funcion):
    """Objeto de Qt para llamar a funcion(texto) en el hilo de Qt desde otro hilo."""
    from qtpy.QtCore import QObject, Signal

    class Puente(QObject):
        pedido = Signal(str)

    puente = Puente()
    puente.pedido.connect(funcion)
    return puente


# ---------- El navegador ----------
class Navegador:
    def __init__(self, hueco=None, ancho=1100, alto=760, idioma="es"):
        import webview
        self.webview = webview
        self.hueco, self.ancho, self.alto = hueco, ancho, alto
        self.escala = 1.0
        self.idiomas = None   # el de cambiar de idioma (ver _colgar)
        self.capturas = None  # el puente para sacar capturas en el hilo de Qt (ver _colgar)
        self.ventana = webview.create_window(
            "Google Drive", url_inicial(idioma), width=ancho, height=alto,
            frameless=hueco is not None, background_color=FONDO,
            text_select=True,  # si no, pywebview prohíbe marcar texto en la web
            easy_drag=False)  # si no, sin marco, arrastrar mueve la ventana en vez del mapa
        if hueco is not None:
            self.ventana.events.before_show += self._colgar

    def arrancar(self):
        """Abre el navegador y no vuelve hasta que se cierra."""
        if self.hueco is not None:
            threading.Thread(target=self._escuchar, daemon=True).start()
        self.webview.start(gui="qt", private_mode=False, storage_path=str(PERFIL))

    def _colgar(self, window):
        """Antes de enseñarse: hacerse hija del marco de la ventana del mapa y ocuparlo."""
        from qtpy.QtGui import QWindow
        from qtpy.QtWidgets import QApplication

        vista = window.native  # la ventana de Qt (un QMainWindow)
        copiar.instalar(vista.webview)  # el clic derecho
        # Sin "QtWebEngine" en el agente: si no, Google no deja iniciar sesión
        vista.profile.setHttpUserAgent(agente_normal(vista.profile.httpUserAgent()))
        vista.profile.downloadRequested.connect(descargar)  # pywebview, de serie, no descarga nada
        vista.winId()  # que exista ya en X, para poder cambiarla de padre
        vista.windowHandle().setParent(QWindow.fromWinId(self.hueco))
        self.escala = vista.devicePixelRatioF()
        vista.setGeometry(0, 0, *_logicos(self.ancho, self.alto, self.escala))
        salir_al_cargar(vista, vista.webview.page())
        self.capturas = _puente(lambda ruta: capturar(vista, ruta))
        self.idiomas = _puente(lambda codigo: self._idioma_ya(vista, codigo))
        self.esperando_idioma = False
        vista.webview.page().loadProgress.connect(lambda parte: parte >= 85 and self._idioma_listo())
        try:
            foco = _FocoX11()
        except OSError:
            return  # sin X11 no hay a quién pedírselo
        vista.filtro_foco = filtro_clic_da_foco(vista, foco.dar)  # guardado: que no se borre
        QApplication.instance().installEventFilter(vista.filtro_foco)

    def _escuchar(self):
        """Lee los avisos de interfaz.py hasta que se cierra la entrada estándar."""
        for linea in sys.stdin:
            try:
                aviso = json.loads(linea)
                if "tamano" in aviso:
                    self.ventana.resize(*_logicos(*aviso["tamano"], self.escala))
                elif "idioma" in aviso:
                    if self.idiomas is not None:  # ya, sin esperar a que acabe lo que carga
                        self.idiomas.pedido.emit(aviso["idioma"])
                    else:
                        threading.Thread(target=self._cambiar_idioma, args=(aviso["idioma"],),
                                         daemon=True).start()
                elif "captura" in aviso:
                    self.ventana.events.shown.wait(20)  # self.capturas se crea al enseñarse
                    self.capturas.pedido.emit(aviso["captura"])
            except Exception as error:  # un aviso que falla no debe dejarlo sordo
                print(f"No se pudo aplicar {linea.strip()}: {error!r}", file=sys.stderr, flush=True)
        # Se ha cerrado la ventana del mapa: cerrar con calma (así se guardan las cookies)
        # y, si en unos segundos no lo ha hecho, a la fuerza
        reloj = threading.Timer(5, os._exit, (0,))
        reloj.daemon = True
        reloj.start()
        self.ventana.destroy()

    def _idioma_ya(self, vista, codigo):
        """Hilo de Qt: la misma página en otro idioma, en seguida. Cuando casi ha cargado,
        perfil/idioma_listo (la suite quita entonces el glitch que la tapa)."""
        from qtpy.QtCore import QUrl

        vista.profile.setHttpAcceptLanguage(f"{codigo},en;q=0.7")
        self.esperando_idioma = True
        vista.webview.setUrl(QUrl(url_en_idioma(vista.webview.url().toString(), codigo)))

    def _idioma_listo(self):
        if self.esperando_idioma:
            self.esperando_idioma = False
            (PERFIL / "idioma_listo").touch()

    def _cambiar_idioma(self, idioma):
        try:
            self.ventana.load_url(url_en_idioma(self.ventana.get_current_url(), idioma))
        except Exception as error:
            print(f"No se pudo cambiar el idioma a {idioma}: {error!r}", file=sys.stderr,
                  flush=True)


def main(argv):
    hueco = int(argv[1]) if len(argv) > 1 else None
    ancho, alto = (int(argv[2]), int(argv[3])) if len(argv) > 3 else (1100, 760)
    idioma = argv[4] if len(argv) > 4 else "es"
    if hueco is not None and sys.platform.startswith("linux"):
        os.environ["QT_QPA_PLATFORM"] = "xcb"  # colgarse de otra ventana solo se puede en X11
    try:
        import webview  # noqa: F401
        from qtpy import QtWebEngineWidgets  # noqa: F401  (el motor del navegador)
    except ImportError as error:
        print(f"Falta {error.name or error}. En esta carpeta: pip install -r requirements.txt",
              file=sys.stderr)
        return FALTAN_LIBRERIAS
    Navegador(hueco, ancho, alto, idioma).arrancar()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
