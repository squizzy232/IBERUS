"""El navegador de IA: la web oficial de Claude, ChatGPT o Gemini, con tu propia cuenta.

Es pywebview con Qt WebEngine, como el de MAPA: interfaz.py lo arranca en otro
proceso y él se cuelga del marco cuyo id de X le pasan. Colgarse, el tamaño y el
foco del teclado funcionan igual que en MAPA/navegador.py (si arreglas algo de
eso allí, mira si también hace falta aquí).

Cada navegador es de una sola IA (ver SITIOS) y solo deja estar en ella: la
página no puede irse de su web (ni de las de iniciar sesión con Google, Apple o
Microsoft). Cualquier otro enlace se abre en tu navegador de siempre. Lo que va
por debajo (imágenes, captchas...) no se toca.

La sesión de cada una se guarda en perfil/<ia>/: inicias sesión una vez y se
acuerda, y tienes tus conversaciones, proyectos y memoria como en la web.

Escucha avisos por la entrada estándar (una línea JSON cada uno):
- {"tamano": [ancho, alto]}: el marco ha cambiado de tamaño (en píxeles).
- {"salir": true}: que se ponga a la vista (ver salir_al_cargar).
- {"soltar": [rutas], "x": x, "y": y}: han soltado esos archivos en ese punto del
  marco (en píxeles). Se le dan a la página como si los hubieras soltado encima: así
  llegan del Baúl, o del explorador de archivos, al chat de la IA.
Cuando se cierra la entrada (se ha cerrado la ventana), se cierra él también.

Uso (lo llama interfaz.py): python navegador.py <ia> <id del marco> <ancho> <alto>
Suelto, en su propia ventana: python navegador.py claude   (o chatgpt, gemini)
"""
import ctypes
import json
import os
import sys
import threading
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

import copiar

AQUI = Path(__file__).resolve().parent
PERFIL = AQUI / "perfil"  # tus sesiones, una carpeta por IA, como el perfil de un navegador
# Donde puede estar la página de cada IA (con sus subdominios): su web y las de iniciar sesión.
# "sitio/ruta/" deja solo las direcciones de ese sitio (sin subdominios) que empiezan así.
SITIOS = {
    "claude": {"nombre": "Claude", "inicio": "https://claude.ai/",
               "permitidos": ("claude.ai", "accounts.google.com", "appleid.apple.com")},
    "chatgpt": {"nombre": "ChatGPT", "inicio": "https://chatgpt.com/",
                "permitidos": ("chatgpt.com", "openai.com", "accounts.google.com",
                               "appleid.apple.com", "login.microsoftonline.com",
                               "login.live.com")},
    # Google, al iniciar sesión, pasa por estas para dejar puesta la sesión en sus webs;
    # y la de consent es el aviso de cookies que sale en Europa
    "gemini": {"nombre": "Gemini", "inicio": "https://gemini.google.com/",
               "permitidos": ("gemini.google.com", "accounts.google.com", "consent.google.com",
                              "accounts.youtube.com", "www.google.com/accounts/")},
}
FALTAN_LIBRERIAS = 3  # código de salida si no están pywebview o Qt WebEngine (lo mira interfaz.py)
FONDO = "#0c0a14"     # el de estilo.py: lo que se ve mientras carga


def permitido(url, ia="claude"):
    """¿Puede la página de esa IA ir a url? Solo su web y el inicio de sesión (y nada más)."""
    partes = urlsplit(url or "")
    if partes.scheme not in ("http", "https"):
        return partes.scheme in ("about", "data", "blob")  # páginas internas del navegador
    if partes.scheme != "https":
        return False
    host = (partes.hostname or "").lower()
    for sitio in SITIOS[ia]["permitidos"]:
        dominio, barra, ruta = sitio.partition("/")
        if barra:
            if host == dominio and partes.path.startswith("/" + ruta):
                return True
        elif host == dominio or host.endswith("." + dominio):
            return True
    return False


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


# ---------- Solo su IA ----------
def portero(ia, abrir_fuera):
    """Interceptor de Qt: para las páginas principales fuera de la web de esa IA y se las
    pasa a abrir_fuera(url). Lo de dentro de una página (imágenes, scripts, marcos) pasa."""
    from qtpy.QtWebEngineCore import QWebEngineUrlRequestInfo, QWebEngineUrlRequestInterceptor

    principal = QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMainFrame

    class Portero(QWebEngineUrlRequestInterceptor):
        def interceptRequest(self, info):
            url = info.requestUrl().toString()
            if info.resourceType() == principal and not permitido(url, ia):
                info.block(True)
                # Solo enlaces web: un archivo soltado fuera del chat quiere "abrirse"
                # como página (file://...) y eso no se manda a ningún sitio
                if url.startswith(("http://", "https://")):
                    abrir_fuera(url)

    return Portero()


# ---------- Foco del teclado (como en MAPA/navegador.py) ----------
class _FocoX11:
    """Da el foco del teclado de X a una ventana (lo mínimo de Xlib, con ctypes).

    Una ventana de Qt metida en la de otro programa no coge el foco al hacer clic:
    espera a que se lo dé el contenedor (protocolo XEmbed), y Tk no lo hace.
    Sin esto no se podría escribir en el chat.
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


# ---------- Soltar archivos en la página ----------
def _puente(funcion):
    """Objeto de Qt para llamar a funcion(texto) en el hilo de Qt desde otro hilo."""
    from qtpy.QtCore import QObject, Signal

    class Puente(QObject):
        pedido = Signal(str)

    puente = Puente()
    puente.pedido.connect(funcion)
    return puente


# Dónde está el cuadro donde se escribe al chat (el más grande de los que se pueden escribir
# y se ven), como texto JSON: Qt no pasa bien las listas
_JS_CUADRO = r"""JSON.stringify((() => {
  const sitios = [...document.querySelectorAll('textarea, [contenteditable="true"]')]
    .filter(e => e.getClientRects().length && !e.closest('[aria-hidden="true"]'));
  if (!sitios.length) return null;
  const area = e => e.getBoundingClientRect().width * e.getBoundingClientRect().height;
  const r = sitios.sort((a, b) => area(b) - area(a))[0].getBoundingClientRect();
  return [r.left, r.top, r.width, r.height];
})())"""

# Escribe un texto al final del cuadro donde se escribe al chat (ChatGPT, Claude o Gemini:
# el más grande de los que se pueden escribir y se ven), como si lo tecleases: así lo
# recogen sus editores. Devuelve si ha podido
_JS_ESCRIBIR = r"""(() => {
  const texto = %s;
  const sitios = [...document.querySelectorAll('textarea, [contenteditable="true"]')]
    .filter(e => e.getClientRects().length && !e.closest('[aria-hidden="true"]'));
  if (!sitios.length) return false;
  const area = e => e.getBoundingClientRect().width * e.getBoundingClientRect().height;
  const cuadro = sitios.sort((a, b) => area(b) - area(a))[0];
  cuadro.focus();
  if (cuadro.tagName === 'TEXTAREA') {
    cuadro.selectionStart = cuadro.selectionEnd = cuadro.value.length;
  } else {
    const rango = document.createRange();
    rango.selectNodeContents(cuadro);
    rango.collapse(false);
    const sel = getSelection(); sel.removeAllRanges(); sel.addRange(rango);
  }
  const antes = cuadro.tagName === 'TEXTAREA' ? cuadro.value : cuadro.innerText;
  const hay = antes.trim().length > 0;
  return document.execCommand('insertText', false, (hay ? "\n" : "") + texto);
})()"""


def soltar_texto(vista_web, texto, x, y, pausa=80):
    """Suelta texto en el punto (x, y) de la página, como si lo arrastraras: en el cuadro
    del chat se queda escrito."""
    from qtpy.QtCore import QMimeData

    datos = QMimeData()
    datos.setText(texto)
    _soltar_datos(vista_web, datos, x, y, pausa)


def soltar_archivos(vista_web, rutas, x, y, pausa=80):
    """Suelta los archivos rutas en el punto (x, y) de la página (en píxeles de Qt).

    Es lo mismo que le llega a Qt cuando arrastras algo desde otro programa: entrar,
    moverse un poco por encima y soltar. Con una pausa entre uno y otro, porque la
    página contesta a lo de "pasar por encima" un momento después, y si se suelta
    antes, no hace caso.
    """
    from qtpy.QtCore import QMimeData, QUrl

    datos = QMimeData()
    datos.setUrls([QUrl.fromLocalFile(str(ruta)) for ruta in rutas])
    _soltar_datos(vista_web, datos, x, y, pausa)


def _soltar_datos(vista_web, datos, x, y, pausa):
    from qtpy.QtCore import QPoint, QPointF, Qt, QTimer
    from qtpy.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent
    from qtpy.QtWidgets import QApplication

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
    def __init__(self, ia="claude", hueco=None, ancho=480, alto=760):
        import webview
        self.webview = webview
        self.ia, self.sitio = ia, SITIOS[ia]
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

    def arrancar(self):
        """Abre el navegador y no vuelve hasta que se cierra."""
        if self.hueco is not None:
            threading.Thread(target=self._escuchar, daemon=True).start()
        # Cada IA con su perfil: dos navegadores a la vez no pueden compartir uno
        self.webview.start(gui="qt", private_mode=False, storage_path=str(PERFIL / self.ia))

    def _preparar(self, window):
        """Antes de enseñarse (hilo de Qt): el portero y, si va dentro de otra ventana, colgarse."""
        vista = window.native  # la ventana de Qt (un QMainWindow)
        copiar.instalar(vista.webview)  # el clic derecho
        vista.portero = portero(self.ia, webbrowser.open)  # guardado: que no se borre
        vista.profile.setUrlRequestInterceptor(vista.portero)
        vista.ultima_buena = self.sitio["inicio"]  # la última dirección buena en la que se estuvo
        pagina = vista.webview.page()
        pagina.urlChanged.connect(lambda url: self._apuntar(vista, url.toString()))
        pagina.loadFinished.connect(lambda _bien: self._si_fuera_volver(vista))
        self.soltador = vista.soltador = _puente(lambda texto: self._soltar(vista, texto))
        if self.hueco is not None:
            self._colgar(vista)

    def _apuntar(self, vista, url):
        if permitido(url, self.ia):
            vista.ultima_buena = url

    def _si_fuera_volver(self, vista):
        """Lo bloqueado deja una página de error con su dirección: se vuelve a la última
        buena. Cuando ha acabado de cargar y un instante después (antes, o con "atrás",
        Chromium no hace caso)."""
        from qtpy.QtCore import QTimer, QUrl

        if not permitido(vista.webview.page().url().toString(), self.ia):
            QTimer.singleShot(0, lambda: vista.webview.setUrl(QUrl(vista.ultima_buena)))

    def _soltar(self, vista, texto):
        """Hilo de Qt: suelta en la página lo que ha llegado por la entrada estándar. Los
        archivos, en el cuadro donde se escribe al chat (algunos chats solo los cogen ahí);
        si no se encuentra, donde ha caído. Una nota (o identidad) del Baúl: su texto, escrito
        en ese cuadro, y luego su foto, si tiene, como un archivo."""
        from qtpy.QtCore import QTimer
        from qtpy.QtWebEngineCore import QWebEngineScript

        aviso = json.loads(texto)
        x, y = _logicos(aviso["x"], aviso["y"], self.escala)
        archivos = (aviso.get("adjuntos") or []) if "texto" in aviso else aviso["soltar"]
        pagina = vista.webview.page()
        mundo = QWebEngineScript.ScriptWorldId.ApplicationWorld

        def con_cuadro(caja):
            punto = (caja[0] + caja[2] / 2, caja[1] + caja[3] / 2) if caja else (x, y)
            print(f"soltar: {len(archivos)} archivo(s) en {tuple(round(n) for n in punto)} "
                  f"({'cuadro del chat' if caja else 'donde ha caído'})", flush=True)
            if archivos:
                soltar_archivos(vista.webview, archivos, *punto)

        def escrito(bien):
            print(f"soltar: texto {'escrito en el cuadro' if bien else 'soltado donde ha caído'}",
                  flush=True)
            if not bien:
                soltar_texto(vista.webview, aviso["texto"], x, y)
            QTimer.singleShot(700, buscar_cuadro)

        def buscar_cuadro():
            pagina.runJavaScript(_JS_CUADRO, mundo, lambda r: con_cuadro(
                json.loads(r) if isinstance(r, str) and r and r != "null" else None))

        if "texto" in aviso:
            pagina.runJavaScript(_JS_ESCRIBIR % json.dumps(aviso["texto"]), mundo,
                                 lambda r: escrito(r is True))
        else:
            buscar_cuadro()

    def _colgar(self, vista):
        """Hacerse hija del marco de la ventana de interfaz.py y ocuparlo."""
        from qtpy.QtGui import QWindow
        from qtpy.QtWidgets import QApplication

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
        QApplication.instance().installEventFilter(vista.filtro_foco)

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
            except Exception as error:  # un aviso que falla no debe dejarlo sordo
                print(f"No se pudo aplicar {linea.strip()}: {error!r}", file=sys.stderr, flush=True)
        # Se ha cerrado la ventana: cerrar con calma (así se guarda la sesión)
        # y, si en unos segundos no lo ha hecho, a la fuerza
        reloj = threading.Timer(5, os._exit, (0,))
        reloj.daemon = True
        reloj.start()
        self.ventana.destroy()


def main(argv):
    ia = argv[1] if len(argv) > 1 else "claude"
    if ia not in SITIOS:
        print(f"IA desconocida: {ia}. Puede ser: {', '.join(SITIOS)}", file=sys.stderr)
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
    Navegador(ia, hueco, ancho, alto).arrancar()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
