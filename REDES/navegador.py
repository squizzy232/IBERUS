"""El navegador de REDES: la web oficial de Instagram, Twitter, YouTube o LinkedIn.

Es el mismo que el de IA (pywebview con Qt WebEngine, en otro proceso, colgado del marco
cuyo id de X le pasan): si arreglas algo allí, mira si también hace falta aquí.

Cada navegador es de una sola red (ver SITIOS) y solo deja estar en ella: no hay barra de
direcciones y la página no puede irse de su web (ni de las de iniciar sesión). Cualquier
otro enlace se abre en tu navegador de siempre. Lo que va por debajo no se toca.

Usa el Qt del sistema, no uno de pip: el de pip no trae H.264 ni AAC, y sin ellos no se
ven los vídeos de Instagram, Twitter y LinkedIn (ver README.md).

La sesión de cada red se guarda en perfil/<red>/: inicias sesión una vez y se acuerda.

Escucha avisos por la entrada estándar (una línea JSON cada uno):
- {"tamano": [ancho, alto]}: el marco ha cambiado de tamaño (en píxeles).
- {"salir": true}: que se ponga a la vista (ver salir_al_cargar).
- {"soltar": [rutas], "x": x, "y": y}: han soltado esos archivos en ese punto del marco
  (en píxeles). Se le dan a la página como si los hubieras soltado encima.
- {"mutuals": {"carpeta": ...}}: solo Instagram: sacar las listas del perfil que se ve
  (ver mutuals_ig.py). Cuenta cómo va, una línea JSON cada vez, por el canal cuyo número
  está en la variable de entorno AVISOS_RED. {"mutuals_parar": true}: dejarlo.
- {"atras": true}, {"adelante": true}: ir a la página de antes o a la de después. Por el mismo
  canal cuenta si se puede: {"historial": red, "atras": sí/no, "adelante": sí/no}.
Cuando se cierra la entrada (se ha cerrado la ventana), se cierra él también.

Uso (lo llama interfaz.py): python navegador.py <red> <id del marco> <ancho> <alto>
Suelto, en su propia ventana: python navegador.py instagram   (o twitter, youtube, linkedin)
"""
import ctypes
import json
import os
import re
import sys
import threading
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

import copiar

AQUI = Path(__file__).resolve().parent
PERFIL = AQUI / "perfil"  # tus sesiones, una carpeta por red, como el perfil de un navegador
# Donde puede estar la página de cada red (con sus subdominios): su web y las de iniciar sesión.
# "sitio/ruta" deja solo las direcciones de ese sitio (sin subdominios) que empiezan así.
GOOGLE = ("accounts.google.com", "consent.google.com")
SITIOS = {
    # Instagram deja entrar con la cuenta de Facebook: solo sus páginas de inicio de sesión
    "instagram": {"nombre": "Instagram", "inicio": "https://www.instagram.com/",
                  "permitidos": ("instagram.com", "accountscenter.meta.com", "auth.meta.com",
                                 "www.facebook.com/login", "www.facebook.com/dialog/",
                                 "www.facebook.com/oidc/", "www.facebook.com/privacy/consent")},
    "twitter": {"nombre": "Twitter", "inicio": "https://x.com/",
                "permitidos": ("x.com", "twitter.com", "appleid.apple.com", *GOOGLE)},
    "linkedin": {"nombre": "LinkedIn", "inicio": "https://www.linkedin.com/",
                 "permitidos": ("linkedin.com", "appleid.apple.com", "login.microsoftonline.com",
                                "login.live.com", *GOOGLE)},
    # Google, al iniciar sesión, pasa por google.com/accounts para dejarla puesta en YouTube
    "youtube": {"nombre": "YouTube", "inicio": "https://www.youtube.com/",
                "permitidos": ("youtube.com", "www.google.com/accounts/", *GOOGLE)},
}
FALTAN_LIBRERIAS = 3  # código de salida si no están pywebview o Qt WebEngine (lo mira interfaz.py)
FONDO = "#0c0a14"     # el de estilo.py: lo que se ve mientras carga


def permitido(url, red="instagram"):
    """¿Puede la página de esa red ir a url? Solo su web y el inicio de sesión (y nada más)."""
    partes = urlsplit(url or "")
    if partes.scheme not in ("http", "https"):
        return partes.scheme in ("about", "data", "blob")  # páginas internas del navegador
    if partes.scheme != "https":
        return False
    host = (partes.hostname or "").lower()
    for sitio in SITIOS[red]["permitidos"]:
        dominio, barra, ruta = sitio.partition("/")
        if barra:
            if host == dominio and partes.path.startswith("/" + ruta):
                return True
        elif host == dominio or host.endswith("." + dominio):
            return True
    return False


def agente_normal(agente):
    """El de un Chrome de esa misma versión, sin la marca de Qt: con ella, algunas redes
    dicen que el navegador no vale (como en NAVEGADOR)."""
    return re.sub(r"\s*QtWebEngine/\S+", "", agente)


def salir_al_cargar(vista, pagina, espera=15000):
    """Deja la ventana fuera de la vista, a un lado del hueco, hasta que la página casi ha
    cargado: mientras, se ve la pantalla de carga de interfaz.py. Entonces avisa por el canal
    AVISAR_LISTA y espera a que le digan que salga (devuelve la función para hacerlo)."""
    from qtpy.QtCore import QTimer

    vista.move(20000, 0)
    vista.fuera = vista.sin_avisar = True

    def salir():
        if vista.fuera:
            vista.fuera = False
            vista.move(0, 0)

    def lista(*_):
        if not vista.sin_avisar:
            return
        vista.sin_avisar = False
        try:
            os.write(int(os.environ["AVISAR_LISTA"]), b"1")
        except (KeyError, ValueError, OSError):
            salir()  # nadie escucha: sale sin más
        QTimer.singleShot(1500, salir)  # por si no contestan

    pagina.loadProgress.connect(lambda parte: parte >= 80 and lista())
    pagina.loadFinished.connect(lista)
    QTimer.singleShot(espera, lista)  # por si no acaba nunca
    return salir


def _logicos(ancho, alto, escala):
    """Píxeles de la pantalla a píxeles de Qt (no son iguales si la pantalla está escalada)."""
    return max(1, round(ancho / escala)), max(1, round(alto / escala))


# ---------- Solo su red ----------
def portero(red, abrir_fuera):
    """Interceptor de Qt: para las páginas principales fuera de la web de esa red y se las
    pasa a abrir_fuera(url). Lo de dentro de una página (imágenes, scripts, marcos) pasa."""
    from qtpy.QtWebEngineCore import QWebEngineUrlRequestInfo, QWebEngineUrlRequestInterceptor

    principal = QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMainFrame

    class Portero(QWebEngineUrlRequestInterceptor):
        def interceptRequest(self, info):
            url = info.requestUrl().toString()
            if info.resourceType() == principal and not permitido(url, red):
                info.block(True)
                # Solo enlaces web: un archivo soltado donde no toca quiere "abrirse"
                # como página (file://...) y eso no se manda a ningún sitio
                if url.startswith(("http://", "https://")):
                    abrir_fuera(url)

    return Portero()


# ---------- Foco del teclado (como en MAPA/navegador.py) ----------
class _FocoX11:
    """Da el foco del teclado de X a una ventana (lo mínimo de Xlib, con ctypes).

    Una ventana de Qt metida en la de otro programa no coge el foco al hacer clic:
    espera a que se lo dé el contenedor (protocolo XEmbed), y Tk no lo hace.
    Sin esto no se podría escribir.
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
            if evento.type() == QEvent.Type.MouseButtonPress:
                dar_foco(int(vista.winId()))
            return False  # el clic sigue su camino: solo se mira

    return ClicDaFoco(vista)


# ---------- Soltar archivos en la página ----------
def _puente(funcion):
    """Objeto de Qt para llamar a funcion(texto) en el hilo de Qt desde otro hilo."""
    from qtpy.QtCore import QObject, Signal

    class Puente(QObject):
        pedido = Signal(str)

    puente = Puente()
    puente.pedido.connect(funcion)
    return puente


def _ejecutor():
    """Objeto de Qt para hacer funcion() en el hilo de Qt desde otro hilo."""
    from qtpy.QtCore import QObject, Signal

    class Ejecutor(QObject):
        pedido = Signal(object)

    ejecutor = Ejecutor()
    ejecutor.pedido.connect(lambda funcion: funcion())
    return ejecutor


def _avisar_red(aviso):
    """Le cuenta algo a interfaz.py por su canal (AVISOS_RED). Suelto, por la salida."""
    linea = (json.dumps(aviso) + "\n").encode()
    try:
        os.write(int(os.environ["AVISOS_RED"]), linea)
    except (KeyError, ValueError, OSError):
        print(linea.decode(), end="", flush=True)


def soltar_archivos(vista_web, rutas, x, y, pausa=80):
    """Suelta los archivos rutas en el punto (x, y) de la página (en píxeles de Qt).

    Es lo mismo que le llega a Qt cuando arrastras algo desde otro programa: entrar,
    moverse un poco por encima y soltar. Con una pausa entre uno y otro, porque la
    página contesta a lo de "pasar por encima" un momento después, y si se suelta
    antes, no hace caso.
    """
    from qtpy.QtCore import QMimeData, QPoint, QPointF, Qt, QTimer, QUrl
    from qtpy.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent
    from qtpy.QtWidgets import QApplication

    datos = QMimeData()
    datos.setUrls([QUrl.fromLocalFile(str(ruta)) for ruta in rutas])
    vista_web.datos_soltados = datos  # que Qt no lo borre mientras dura
    punto = QPoint(round(x), round(y))
    copiar = Qt.DropAction.CopyAction
    boton, teclas = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    pasos = [QDragEnterEvent(punto, copiar, datos, boton, teclas)]
    pasos += [QDragMoveEvent(punto, copiar, datos, boton, teclas) for _ in range(3)]
    pasos.append(QDropEvent(QPointF(punto), copiar, datos, boton, teclas))

    def siguiente():
        QApplication.sendEvent(vista_web, pasos.pop(0))
        if pasos:
            QTimer.singleShot(pausa, siguiente)

    siguiente()


# ---------- El navegador ----------
class Navegador:
    def __init__(self, red="instagram", hueco=None, ancho=480, alto=760):
        import webview
        self.webview = webview
        self.red, self.sitio = red, SITIOS[red]
        self.hueco, self.ancho, self.alto = hueco, ancho, alto
        self.escala = 1.0
        self.ventana = webview.create_window(
            self.sitio["nombre"], self.sitio["inicio"], width=ancho, height=alto,
            background_color=FONDO,
            frameless=hueco is not None,
            text_select=True,  # si no, pywebview prohíbe marcar texto en la web
            easy_drag=False)  # si no, sin marco, arrastrar movería la ventana entera
        self.ventana.events.before_show += self._preparar
        self.salidor = None   # ...y para ponerse a la vista (ver salir_al_cargar)
        self.soltador = None  # el puente para soltar archivos (se hace en el hilo de Qt)
        self.vista = None       # la ventana de Qt, cuando ya existe
        self.ejecutor = None    # el puente para hacer cosas en el hilo de Qt (mutuals_ig.py)
        self.mutuals = None     # lo de sacar las listas, si está en marcha

    def arrancar(self):
        """Abre el navegador y no vuelve hasta que se cierra."""
        if self.hueco is not None:
            threading.Thread(target=self._escuchar, daemon=True).start()
        # Cada red con su perfil: dos navegadores a la vez no pueden compartir uno
        self.webview.start(gui="qt", private_mode=False, storage_path=str(PERFIL / self.red))

    def _preparar(self, window):
        """Antes de enseñarse (hilo de Qt): el portero y, si va dentro de otra ventana, colgarse."""
        vista = window.native  # la ventana de Qt (un QMainWindow)
        copiar.instalar(vista.webview)  # el clic derecho
        vista.portero = portero(self.red, webbrowser.open)  # guardado: que no se borre
        vista.profile.setUrlRequestInterceptor(vista.portero)
        vista.profile.setHttpUserAgent(agente_normal(vista.profile.httpUserAgent()))
        # Sin sesión, que la web salga en el idioma de la suite (lo pasa interfaz.py)
        idioma = os.environ.get("REDES_IDIOMA", "es")
        vista.profile.setHttpAcceptLanguage(f"{idioma},en;q=0.7")
        vista.ultima_buena = self.sitio["inicio"]  # la última dirección buena en la que se estuvo
        pagina = vista.webview.page()
        pagina.urlChanged.connect(lambda url: self._apuntar(vista, url.toString()))
        pagina.loadFinished.connect(lambda _bien: self._si_fuera_volver(vista))
        self.soltador = vista.soltador = _puente(lambda texto: self._soltar(vista, texto))
        # Cambiar de idioma con la web ya abierta (ver _cambiar_idioma)
        self.idiomas = vista.idiomas = _puente(lambda codigo: self._cambiar_idioma(vista, codigo))
        self.esperando_idioma = False
        # YouTube y las demás pintan después de cargar: listo al acabar, y un poco más
        from qtpy.QtCore import QTimer
        pagina.loadFinished.connect(lambda _bien: QTimer.singleShot(350, self._idioma_listo))
        # Para los botones de ir atrás y adelante (un instante después: el historial va con retraso)
        self.historial = (False, False)
        for senal in (pagina.urlChanged, pagina.loadFinished):
            senal.connect(lambda *_: [QTimer.singleShot(ms, self._contar_historial) for ms in (0, 300)])
        self.vista = vista
        self.ejecutor = vista.ejecutor = _ejecutor()
        if self.hueco is not None:
            self._colgar(vista)

    def _contar_historial(self):
        historial = self.vista.webview.page().history()
        ahora = historial.canGoBack(), historial.canGoForward()
        if ahora != self.historial:
            self.historial = ahora
            _avisar_red({"historial": self.red, "atras": ahora[0], "adelante": ahora[1]})

    def _mover_historial(self, accion):
        pagina = self.vista.webview.page()
        pagina.triggerAction(getattr(pagina.WebAction, accion))

    def _cambiar_idioma(self, vista, codigo):
        """Hilo de Qt: la web en otro idioma, ya. Se pide ese idioma y se recarga; en YouTube,
        además, con hl= (si no, se queda en el de la primera vez). Con la sesión iniciada,
        Instagram o Twitter salen en el de la cuenta. Sin mutuals en marcha: los cortaría."""
        from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

        from qtpy.QtCore import QUrl

        if self.mutuals is not None and getattr(self, "hilo_mutuals", None) is not None \
                and self.hilo_mutuals.is_alive():
            return
        vista.profile.setHttpAcceptLanguage(f"{codigo},en;q=0.7")
        pagina = vista.webview.page()
        self.esperando_idioma = True
        partes = urlsplit(pagina.url().toString())
        if (partes.hostname or "").endswith("youtube.com"):
            consulta = [(k, v) for k, v in parse_qsl(partes.query, keep_blank_values=True) if k != "hl"]
            pagina.setUrl(QUrl(urlunsplit(partes._replace(query=urlencode(consulta + [("hl", codigo)])))))
        else:
            pagina.triggerAction(pagina.WebAction.Reload)

    def _idioma_listo(self):
        if self.esperando_idioma:
            self.esperando_idioma = False
            (PERFIL / "idioma_listo").touch()

    def _apuntar(self, vista, url):
        if permitido(url, self.red):
            vista.ultima_buena = url

    def _si_fuera_volver(self, vista):
        """Lo bloqueado deja una página de error con su dirección: se vuelve a la última
        buena. Cuando ha acabado de cargar y un instante después (antes, o con "atrás",
        Chromium no hace caso)."""
        from qtpy.QtCore import QTimer, QUrl

        if not permitido(vista.webview.page().url().toString(), self.red):
            QTimer.singleShot(0, lambda: vista.webview.setUrl(QUrl(vista.ultima_buena)))

    def _soltar(self, vista, texto):
        """Hilo de Qt: suelta en la página lo que ha llegado por la entrada estándar."""
        aviso = json.loads(texto)
        x, y = _logicos(aviso["x"], aviso["y"], self.escala)
        soltar_archivos(vista.webview, aviso["soltar"], x, y)

    def _colgar(self, vista):
        """Hacerse hija del marco de la ventana de interfaz.py y ocuparlo."""
        from qtpy.QtGui import QWindow

        vista.winId()  # que exista ya en X, para poder cambiarla de padre
        vista.windowHandle().setParent(QWindow.fromWinId(self.hueco))
        self.escala = vista.devicePixelRatioF()
        vista.setGeometry(0, 0, *_logicos(self.ancho, self.alto, self.escala))
        salir = salir_al_cargar(vista, vista.webview.page())
        self.salidor = vista.salidor = _puente(lambda _texto: salir())
        try:
            foco = _FocoX11()
        except OSError:
            return  # sin X11 no hay a quién pedírselo
        vista.filtro_foco = filtro_clic_da_foco(vista, foco.dar)
        # Solo en su ventana: puesto en toda la aplicación, como en IA, PySide6 entra en un
        # bucle sin fin (avisa al filtro de lo que hace para avisar al filtro) y se cierra
        vista.manejador = vista.windowHandle()  # guardado: que no se borre
        vista.manejador.installEventFilter(vista.filtro_foco)

    def _sacar_mutuals(self, datos):
        """Las listas del perfil que se ve, en otro hilo (ver mutuals_ig.py)."""
        from mutuals_ig import Mano, SacarMutuals

        if self.red not in ("instagram", "twitter") or self.vista is None:
            return
        if self.mutuals is not None and not self.mutuals.parado.is_set() and (
                self.hilo_mutuals.is_alive()):
            return  # ya está en ello
        mano = Mano(self.vista.webview, self.ejecutor.pedido.emit)
        self.mutuals = SacarMutuals(mano, datos["carpeta"], _avisar_red,
                                    dominio=datos.get("dominio", "instagram.com"),
                                    pausa=float(datos.get("pausa", 1.0)))
        self.hilo_mutuals = threading.Thread(target=self.mutuals.hacer, daemon=True)
        self.hilo_mutuals.start()

    def _escuchar(self):
        """Lee los avisos de interfaz.py hasta que se cierra la entrada estándar."""
        for linea in sys.stdin:
            try:
                aviso = json.loads(linea)
                if "tamano" in aviso:
                    self.ventana.resize(*_logicos(*aviso["tamano"], self.escala))
                elif "salir" in aviso and self.salidor is not None:
                    self.salidor.pedido.emit("")
                elif "soltar" in aviso and self.soltador is not None:
                    self.soltador.pedido.emit(json.dumps(aviso))
                elif "idioma" in aviso and getattr(self, "idiomas", None) is not None:
                    self.idiomas.pedido.emit(aviso["idioma"])
                elif "ir" in aviso:  # una dirección (un perfil), cuando la vista ya esté
                    self.ventana.events.shown.wait(30)
                    url = aviso["ir"]
                    if self.ejecutor is not None and permitido(url, self.red):
                        from qtpy.QtCore import QUrl
                        vista = self.vista
                        self.ejecutor.pedido.emit(lambda: vista.webview.setUrl(QUrl(url)))
                elif ("atras" in aviso or "adelante" in aviso) and self.ejecutor is not None:
                    accion = "Back" if "atras" in aviso else "Forward"
                    self.ejecutor.pedido.emit(lambda accion=accion: self._mover_historial(accion))
                elif "mutuals" in aviso:
                    self._sacar_mutuals(aviso["mutuals"])
                elif "mutuals_parar" in aviso and self.mutuals is not None:
                    self.mutuals.parar()
            except Exception as error:  # un aviso que falla no debe dejarlo sordo
                print(f"No se pudo aplicar {linea.strip()}: {error!r}", file=sys.stderr, flush=True)
        # Se ha cerrado la ventana: cerrar con calma (así se guarda la sesión)
        # y, si en unos segundos no lo ha hecho, a la fuerza
        reloj = threading.Timer(5, os._exit, (0,))
        reloj.daemon = True
        reloj.start()
        self.ventana.destroy()


def main(argv):
    red = argv[1] if len(argv) > 1 else "instagram"
    if red not in SITIOS:
        print(f"Red desconocida: {red}. Puede ser: {', '.join(SITIOS)}", file=sys.stderr)
        return 2
    hueco = int(argv[2]) if len(argv) > 2 else None
    ancho, alto = (int(argv[3]), int(argv[4])) if len(argv) > 4 else (480, 760)
    if hueco is not None and sys.platform.startswith("linux"):
        os.environ["QT_QPA_PLATFORM"] = "xcb"  # colgarse de otra ventana solo se puede en X11
    try:
        import webview  # noqa: F401
        from qtpy import QtWebEngineWidgets  # noqa: F401  (el motor del navegador)
    except ImportError as error:
        print(f"Falta {error.name or error}. En esta carpeta: pip install -r requirements.txt",
              file=sys.stderr)
        return FALTAN_LIBRERIAS
    Navegador(red, hueco, ancho, alto).arrancar()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
