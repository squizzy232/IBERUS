"""El navegador: un Chromium básico (Qt WebEngine) para el panel lateral de la suite.

interfaz.py lo arranca en otro proceso y él se cuelga del marco cuyo id de X le pasan.
Colgarse, el tamaño y el foco del teclado funcionan igual que en IA/navegador.py y
MAPA/navegador.py (si arreglas algo de eso allí, mira si también hace falta aquí).

A diferencia del de IA, este va a cualquier web. Empieza en Google, y lo que se escribe
en la barra, si no es una dirección, se busca en Google (ver direccion()). Las cookies y
las sesiones se guardan en perfil/: inicias sesión una vez y se acuerda. Lo que se
descarga va a tu carpeta de Descargas. Lo que se abriría en otra pestaña o ventana se abre
en la misma. Es una sola página: cada pestaña de interfaz.py arranca el suyo.

Avisos que recibe por la entrada estándar (una línea JSON cada uno):
- {"tamano": [ancho, alto]}: el marco ha cambiado de tamaño (en píxeles).
- {"ir": url}, {"atras": true}, {"adelante": true}, {"recargar": true}, {"parar": true}.
- {"soltar": [rutas], "x": x, "y": y}: han soltado esos archivos en ese punto del marco
  (en píxeles). Se le dan a la página como si los hubieras soltado encima.
- {"foco": true}: su pestaña se acaba de poner delante; que coja el teclado.
Cuando se cierra la entrada (se ha cerrado la ventana), se cierra él también.

Avisos que manda por la salida estándar (los lee interfaz.py, para su barra):
- {"url": ..., "titulo": ..., "atras": sí/no, "adelante": sí/no, "cargando": sí/no}
  cada vez que cambia algo de eso.
- {"clic": true}: has hecho clic en la página.
- {"barra": true}: has pulsado Ctrl+L en la página (quieres escribir en la barra).
- {"idioma_listo": true}: la página ya está en el idioma nuevo.
- {"descarga": nombre, "estado": "empezada" | "terminada" | "fallida"}.
- {"en_red": red, "enlace": url} y {"en_pestana": n, "enlace": url}: has elegido abrir un enlace en
  Redes sociales o en otra pestaña, en el menú del clic derecho.

Con Tor (variable de entorno NAVEGADOR_TOR=<puerto SOCKS de Tor>), todo va por la red Tor:
empieza en DuckDuckGo (Google, por Tor, no para de pedir que demuestres que no eres un
robot), busca ahí, puede abrir webs .onion, y no guarda nada en disco (es un perfil de
incógnito). Las direcciones también se resuelven por Tor, y WebRTC no puede saltárselo.
No es el Tor Browser: la web puede reconocer el navegador, aunque no sepa tu IP.

Uso (lo llama interfaz.py): python navegador.py <id del marco> <ancho> <alto>
Suelto, en su propia ventana (sin barra): python navegador.py
"""
import ctypes
import json
import os
import re
import sys
import threading
from pathlib import Path
from urllib.parse import quote_plus

import copiar
import enlaces
import menu_web

AQUI = Path(__file__).resolve().parent
# (cada pestaña de interfaz.py, la suya)
PERFIL = Path(os.environ.get("NAVEGADOR_PERFIL") or AQUI / "perfil")  # tus cookies y sesiones, como el perfil de un navegador
INICIO = "https://www.google.com/"
BUSCAR = "https://www.google.com/search?q="
INICIO_TOR = "https://duckduckgo.com/"
BUSCAR_TOR = "https://duckduckgo.com/?q="
FALTAN_LIBRERIAS = 3  # código de salida si no está Qt WebEngine (lo mira interfaz.py)
FONDO = "#0c0a14"     # el de estilo.py: lo que se ve mientras carga

# Algo con pinta de web: nombre.dominio (el último trozo, letras), con puerto y ruta si acaso
_WEB = re.compile(r"^[\w-]+(\.[\w-]+)*\.[^\W\d_]{2,}(:\d+)?([/?#].*)?$")
# El propio ordenador o una IP (de casa, de un router...): esas van sin https
_LOCAL = re.compile(r"^(localhost|\d{1,3}(\.\d{1,3}){3})(:\d+)?([/?#].*)?$", re.IGNORECASE)


def direccion(texto, buscar=BUSCAR):
    """Lo escrito en la barra, como dirección: tal cual si ya lo es, con https:// delante si
    tiene pinta de web (ejemplo.com/algo) y, si no, buscado (en Google, o en buscar). None
    si está vacío."""
    texto = (texto or "").strip()
    if not texto:
        return None
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", texto) or texto.lower().startswith("about:"):
        return texto
    if " " not in texto:
        if _LOCAL.match(texto):
            return "http://" + texto
        if _WEB.match(texto):
            return "https://" + texto
    return buscar + quote_plus(texto)


def agente_normal(agente):
    """El "soy tal navegador" de Qt sin la marca QtWebEngine: queda el de un Chrome normal
    de la misma versión. Con la marca, algunas webs (Google, por ejemplo) salen peor o
    dicen que tu navegador no vale."""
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


# ---------- Foco del teclado (como en IA/navegador.py) ----------
class _FocoX11:
    """Da el foco del teclado de X a una ventana (lo mínimo de Xlib, con ctypes).

    Una ventana de Qt metida en la de otro programa no coge el foco al hacer clic:
    espera a que se lo dé el contenedor (protocolo XEmbed), y Tk no lo hace.
    Sin esto no se podría escribir en las webs.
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


def filtro_clic(vista, al_clic):
    """Filtro de eventos de Qt: cada clic en la ventana vista llama a al_clic()."""
    from qtpy.QtCore import QEvent, QObject

    class Clic(QObject):
        def eventFilter(self, objeto, evento):
            if evento.type() == QEvent.Type.MouseButtonPress and objeto is vista.windowHandle():
                al_clic()
            return False  # el clic sigue su camino: solo se mira

    return Clic(vista)


# ---------- Soltar archivos en la página (como en IA/navegador.py) ----------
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


# ---------- Las piezas de Qt ----------
def crear_perfil(carpeta, tor=False):
    """El perfil del navegador, guardado en carpeta: cookies, sesiones, caché. Con Tor, uno
    de incógnito: nada en disco."""
    from qtpy.QtWebEngineCore import QWebEngineProfile

    if tor:
        perfil = QWebEngineProfile()  # sin nombre: de incógnito
        perfil.setHttpUserAgent(agente_normal(perfil.httpUserAgent()))
        return perfil

    perfil = QWebEngineProfile("navegador")  # con nombre: se guarda en disco, no es de incógnito
    perfil.setPersistentStoragePath(str(carpeta / "datos"))
    perfil.setCachePath(str(carpeta / "cache"))
    perfil.setPersistentCookiesPolicy(
        QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
    perfil.setHttpUserAgent(agente_normal(perfil.httpUserAgent()))
    return perfil


def crear_pagina(perfil, padre):
    """La página: lo que se abriría en otra pestaña o ventana se abre en ella misma."""
    from qtpy.QtWebEngineCore import QWebEnginePage

    class Atrapa(QWebEnginePage):
        """La página de una ventana nueva: no carga nada, le pasa su dirección a la principal."""

        def __init__(self, principal):
            super().__init__(principal.profile(), principal)
            self.principal = principal

        def acceptNavigationRequest(self, url, _tipo, _es_principal):
            if url.isValid() and url.toString() not in ("", "about:blank"):
                self.principal.setUrl(url)
                self.principal.atrapadas.discard(self)
                self.deleteLater()
            return False

    class Pagina(QWebEnginePage):
        def __init__(self):
            super().__init__(perfil, padre)
            self.atrapadas = set()  # las de ventanas nuevas que aún no han dicho adónde van

        def createWindow(self, _tipo):
            atrapa = Atrapa(self)
            self.atrapadas.add(atrapa)
            return atrapa

    return Pagina()


def averiguar(pagina, url, al_saber, espera=2500):
    """Adónde lleva un enlace cifrado de Google (ver enlaces.opaco): al_saber(dirección), o None si no
    se sabe a tiempo. Lo pregunta con el perfil de la página (y por Tor, si va por Tor) y se para
    antes de entrar en la web."""
    from qtpy.QtCore import QTimer, QUrl
    from qtpy.QtWebEngineCore import QWebEnginePage

    class Sonda(QWebEnginePage):
        dicho = False

        def acceptNavigationRequest(self, destino, _tipo, es_principal):
            if not es_principal:
                return False
            if enlaces.opaco(destino.toString()):
                return not self.dicho
            self.decir(enlaces.destino(destino.toString()))
            return False

        def decir(self, real):
            if not self.dicho:
                self.dicho = True
                QTimer.singleShot(0, lambda: (al_saber(real), self.deleteLater()))

    sonda = Sonda(pagina.profile(), pagina)
    limite = QTimer(sonda)  # suyo: se borra con ella
    limite.setSingleShot(True)
    limite.timeout.connect(lambda: sonda.decir(None))
    limite.start(espera)
    sonda.setUrl(QUrl(url))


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
    def __init__(self, hueco=None, ancho=900, alto=700, salida=None):
        self.hueco, self.ancho, self.alto = hueco, ancho, alto
        self.salida = salida or sys.stdout  # por donde se le cuenta a interfaz.py lo que pasa
        self.escala = 1.0
        self.dar_foco = lambda: None  # le da el teclado de X (ver _colgar)
        self.ultimo = None  # lo último que se contó del estado (para no repetirlo)

    def arrancar(self):
        """Abre el navegador y no vuelve hasta que se cierra."""
        from qtpy.QtCore import Qt, QUrl
        from qtpy.QtGui import QColor
        from qtpy.QtWebEngineWidgets import QWebEngineView
        from qtpy.QtWidgets import QApplication

        self.app = QApplication(sys.argv[:1])
        self.app.setApplicationName("IBERUS Navegador")
        PERFIL.mkdir(exist_ok=True)
        self.tor = bool(os.environ.get("NAVEGADOR_TOR"))
        self.perfil = crear_perfil(PERFIL, self.tor)
        self.perfil.downloadRequested.connect(self._descargar)
        self.vista = QWebEngineView()
        self.vista.setWindowTitle("Navegador")
        self.pagina = crear_pagina(self.perfil, self.vista)
        self.pagina.setBackgroundColor(QColor(FONDO))
        self.vista.setPage(self.pagina)
        self.vista.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.vista.customContextMenuRequested.connect(lambda _punto: self._clic_derecho())
        self._atajos()
        for senal in (self.pagina.urlChanged, self.pagina.titleChanged, self.pagina.loadStarted,
                      self.pagina.loadFinished):
            senal.connect(lambda *_: self._contar_estado())
        self.cargando = False
        self.pagina.loadStarted.connect(lambda: self._cargando(True))
        self.pagina.loadFinished.connect(lambda _bien: self._cargando(False))
        self.puente = _puente(self._aviso)
        # Al cambiar de idioma: cuando la página casi ha cargado, lo cuenta (la
        # suite quita entonces el glitch que la tapa)
        self.esperando_idioma = False
        self.pagina.loadProgress.connect(lambda parte: parte >= 85 and self._idioma_listo())
        if self.tor:  # que WebRTC no enseñe la IP de verdad
            from qtpy.QtWebEngineCore import QWebEngineSettings
            self.pagina.settings().setAttribute(
                QWebEngineSettings.WebAttribute.WebRTCPublicInterfacesOnly, True)
        self.vista.setUrl(QUrl(INICIO_TOR if self.tor else INICIO))
        if self.hueco is not None:
            self._colgar()
        else:
            self.vista.resize(self.ancho, self.alto)
        self.vista.show()
        threading.Thread(target=self._escuchar, daemon=True).start()
        self.app.exec()

    def _clic_derecho(self):
        """El menú, según lo que haya donde se ha pulsado (ver menu_web.py)."""
        from qtpy.QtGui import QCursor

        pulsado = self.vista.lastContextMenuRequest()
        if pulsado is None:
            return
        enlace = pulsado.linkUrl().toString()
        enlace = enlaces.destino(enlace) if enlace.startswith(("https://", "http://")) else ""
        esta, historial = os.environ.get("NAVEGADOR_PESTANA"), self.pagina.history()
        punto = QCursor.pos()  # la del ratón: metida en la suite, Qt no sabe bien dónde está
        hay = {"pestanas": [n for n in range(1, 5) if str(n) != esta] if esta else (),
               "imagen": pulsado.mediaType() == pulsado.MediaType.MediaTypeImage,
               "marcado": self.pagina.hasSelection(), "campo": pulsado.isContentEditable(),
               "atras": historial.canGoBack(), "adelante": historial.canGoForward()}
        self.clic = clic = object()  # si se pulsa en otro sitio mientras se averigua, vale el último
        if enlaces.opaco(enlace):
            averiguar(self.pagina, enlace,
                      lambda real: self._abrir_menu(real or enlace, punto, hay) if self.clic is clic else None)
        else:
            self._abrir_menu(enlace, punto, hay)

    def _abrir_menu(self, enlace, punto, hay):
        a_la_red = enlace or self.pagina.url().toString()  # fuera de un enlace, la página que se ve
        red = enlaces.red_de(a_la_red) if "IBERUS_AVISOS" in os.environ else None  # suelto no hay REDES
        self.menu = menu_web.crear(  # guardado: que no se borre
            self.vista, copiar._idioma(), lambda que, *datos: self._del_menu(
                que, a_la_red if que == "red" else enlace, *datos),
            enlace=bool(enlace), red=enlaces.NOMBRES.get(red), **hay)
        self.menu.aboutToHide.connect(self.menu.deleteLater)
        self.menu.popup(punto)

    def _del_menu(self, que, enlace, *datos):
        """Lo que se ha elegido en el menú del clic derecho."""
        from qtpy.QtCore import QUrl
        from qtpy.QtWidgets import QApplication

        accion = self.pagina.WebAction
        acciones = {"copiar_imagen": accion.CopyImageToClipboard, "guardar_imagen": accion.DownloadImageToDisk,
                    "cortar": accion.Cut, "copiar": accion.Copy, "pegar": accion.Paste, "todo": accion.SelectAll,
                    "atras": accion.Back, "adelante": accion.Forward, "recargar": accion.Reload}
        if que in acciones:
            self.pagina.triggerAction(acciones[que])
        elif que == "abrir":
            self.pagina.setUrl(QUrl(enlace))
        elif que == "copiar_enlace":
            QApplication.clipboard().setText(enlace)
        elif que == "guardar_enlace":
            self.pagina.download(QUrl(enlace))
        elif que == "red":
            self._decir({"en_red": enlaces.red_de(enlace), "enlace": enlaces.para_la_red(enlace)})
        elif que == "pestana":
            self._decir({"en_pestana": datos[0], "enlace": enlace})

    def _atajos(self):
        """Los atajos de teclado de siempre, en la página."""
        from qtpy.QtGui import QKeySequence, QShortcut

        pagina, accion = self.pagina, self.pagina.WebAction
        for teclas, hacer in (("Alt+Left", lambda: pagina.triggerAction(accion.Back)),
                              ("Alt+Right", lambda: pagina.triggerAction(accion.Forward)),
                              ("F5", lambda: pagina.triggerAction(accion.Reload)),
                              ("Ctrl+R", lambda: pagina.triggerAction(accion.Reload)),
                              ("Ctrl+L", lambda: self._decir({"barra": True}))):
            QShortcut(QKeySequence(teclas), self.vista).activated.connect(hacer)

    # ---------- Contarle a interfaz.py ----------
    def _decir(self, aviso):
        try:
            self.salida.write(json.dumps(aviso, ensure_ascii=False) + "\n")
            self.salida.flush()
        except (OSError, ValueError):
            pass  # interfaz.py ya no está: se cerrará al cerrarse la entrada

    def _cargando(self, cargando):
        self.cargando = cargando
        self._contar_estado()

    def _contar_estado(self):
        historial = self.pagina.history()
        estado = {"url": self.pagina.url().toString(), "titulo": self.pagina.title(),
                  "atras": historial.canGoBack(), "adelante": historial.canGoForward(),
                  "cargando": self.cargando}
        if estado != self.ultimo:
            self.ultimo = estado
            self._decir(estado)

    def _descargar(self, descarga):
        """Lo que se descarga va a la carpeta de Descargas de siempre (la del perfil de Qt)."""
        from qtpy.QtWebEngineCore import QWebEngineDownloadRequest

        if descarga.isSavePageDownload():
            return  # "guardar página" no se usa
        descarga.accept()
        nombre = descarga.downloadFileName()
        self._decir({"descarga": nombre, "estado": "empezada"})
        terminada = QWebEngineDownloadRequest.DownloadState.DownloadCompleted

        def al_acabar():
            if descarga.isFinished():
                self._decir({"descarga": nombre, "estado": "terminada"
                             if descarga.state() == terminada else "fallida"})

        descarga.isFinishedChanged.connect(al_acabar)

    # ---------- Lo que pide interfaz.py ----------
    def _aviso(self, linea):
        """Hilo de Qt: hace lo que pide una línea de la entrada estándar."""
        from qtpy.QtCore import QUrl

        if linea is None or linea == "":
            return self._cerrar()
        aviso = json.loads(linea)
        pagina = self.pagina
        if "tamano" in aviso:
            self.vista.resize(*_logicos(*aviso["tamano"], self.escala))
        elif "ir" in aviso:
            self.vista.setUrl(QUrl(aviso["ir"]))
            self.vista.setFocus()
        elif "foco" in aviso:
            self.dar_foco()
            self.vista.setFocus()
        elif "atras" in aviso:
            pagina.triggerAction(pagina.WebAction.Back)
        elif "adelante" in aviso:
            pagina.triggerAction(pagina.WebAction.Forward)
        elif "idioma" in aviso:
            self._cambiar_idioma(aviso["idioma"])
        elif "recargar" in aviso:
            pagina.triggerAction(pagina.WebAction.Reload)
        elif "parar" in aviso:
            pagina.triggerAction(pagina.WebAction.Stop)
        elif "soltar" in aviso:
            x, y = _logicos(aviso["x"], aviso["y"], self.escala)
            soltar_archivos(self.vista, aviso["soltar"], x, y)

    def _escuchar(self):
        """Otro hilo: lee los avisos de interfaz.py hasta que se cierra la entrada estándar."""
        for linea in sys.stdin:
            if linea.strip():
                self.puente.pedido.emit(linea)
        # Se ha cerrado la ventana: cerrar con calma (así se guardan las sesiones)
        # y, si en unos segundos no lo ha hecho, a la fuerza
        reloj = threading.Timer(5, os._exit, (0,))
        reloj.daemon = True
        reloj.start()
        self.puente.pedido.emit("")

    def _cambiar_idioma(self, codigo):
        """La página de ahora en otro idioma, en seguida: en Google, con hl=; en las demás,
        recargándola pidiendo ese idioma."""
        from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

        from qtpy.QtCore import QUrl

        self.perfil.setHttpAcceptLanguage(f"{codigo},en;q=0.7")
        self.esperando_idioma = True
        partes = urlsplit(self.pagina.url().toString())
        if re.fullmatch(r"(www\.)?google\.[a-z.]+", partes.hostname or ""):
            consulta = [(k, v) for k, v in parse_qsl(partes.query, keep_blank_values=True) if k != "hl"]
            self.pagina.setUrl(QUrl(urlunsplit(partes._replace(query=urlencode(consulta + [("hl", codigo)])))))
        else:
            self.pagina.triggerAction(self.pagina.WebAction.Reload)

    def _idioma_listo(self):
        if self.esperando_idioma:
            self.esperando_idioma = False
            self._decir({"idioma_listo": True})

    def _cerrar(self):
        """Primero la página (va con la vista) y luego el perfil: al revés, Qt se queja y
        puede no guardar lo último."""
        from qtpy.QtCore import QTimer

        self.vista.hide()
        self.vista.deleteLater()

        def acabar():
            self.perfil.deleteLater()
            QTimer.singleShot(100, self.app.quit)

        QTimer.singleShot(100, acabar)

    def _colgar(self):
        """Hacerse hija del marco de la ventana de interfaz.py y ocuparlo."""
        from qtpy.QtGui import QWindow
        from qtpy.QtWidgets import QApplication

        vista = self.vista
        vista.winId()  # que exista ya en X, para poder cambiarla de padre
        vista.windowHandle().setParent(QWindow.fromWinId(self.hueco))
        self.escala = vista.devicePixelRatioF()
        vista.setGeometry(0, 0, *_logicos(self.ancho, self.alto, self.escala))
        salir_al_cargar(vista, self.pagina)
        try:
            foco = _FocoX11()
        except OSError:
            foco = None  # sin X11 no hay a quién pedírselo

        if foco is not None:
            self.dar_foco = lambda: foco.dar(int(vista.winId()))

        def al_clic():
            self.dar_foco()
            self._decir({"clic": True})

        vista.filtro_clic = filtro_clic(vista, al_clic)
        QApplication.instance().installEventFilter(vista.filtro_clic)


def main(argv):
    hueco = int(argv[1]) if len(argv) > 1 else None
    ancho, alto = (int(argv[2]), int(argv[3])) if len(argv) > 3 else (900, 700)
    puerto = os.environ.get("NAVEGADOR_TOR")
    if puerto:  # todo por Tor: las webs, los nombres (nada de DNS por fuera) y WebRTC
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = " ".join([
            os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", ""),
            f"--proxy-server=socks5://127.0.0.1:{int(puerto)}",
            '--host-resolver-rules="MAP * ~NOTFOUND , EXCLUDE 127.0.0.1"',
            "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"]).strip()
    if hueco is not None and sys.platform.startswith("linux"):
        os.environ["QT_QPA_PLATFORM"] = "xcb"  # colgarse de otra ventana solo se puede en X11
    try:
        from qtpy import QtWebEngineWidgets  # noqa: F401  (el motor del navegador)
    except ImportError as error:
        print(f"Falta {error.name or error}. En esta carpeta: pip install -r requirements.txt",
              file=sys.stderr)
        return FALTAN_LIBRERIAS
    # La salida estándar es el canal con interfaz.py: lo que escriba Chromium por su
    # cuenta (avisos, errores) va al registro, no al canal
    salida = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    Navegador(hueco, ancho, alto, salida).arrancar()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
