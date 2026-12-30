"""Sacar las listas de seguidores y seguidos de un perfil de Instagram, desde la propia web
que se ve en el panel (la de tu sesión), como lo haría una persona, para hacer sus mutuals.

Lo que hace, con una pausa de PAUSA segundos (o más) entre cada cosa:
1. Mira que lo que se ve sea un perfil (instagram.com/<usuario>/). Si no, lo dice y ya.
2. Pulsa en "seguidores" con el ratón (moviéndolo hasta allí antes), espera a que salga la
   lista y la va bajando con la rueda: a golpes irregulares, unos rápidos y otros lentos,
   y alguna vez un poco hacia arriba. Va leyendo los nombres hasta que no salen más, y los
   compara con los que dice el perfil: cada lista queda completa, incompleta o sin comprobar.
3. La cierra (Escape) y hace lo mismo con "seguidos".
4. Guarda las dos listas como .har (en el formato que lee MUTUALS), con su estado dentro, y lo
   cuenta.

La página no se toca: los nombres se leen desde un mundo aparte (el de la aplicación, que
el código de Instagram no ve), y el ratón, la rueda y el teclado son eventos de verdad que
le llegan a la vista como si vinieran de ti. Aun así, Instagram puede limitar o bloquear
cuentas que hacen esto: es mejor no hacerlo muy seguido ni con listas enormes.

Va en un hilo aparte del navegador (navegador.py): lo de Qt lo hace pidiéndoselo al hilo de
Qt (ver Mano). Cuenta cómo va con avisar(dict).
"""
import json
import random
import re
import threading
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit

# Pausas, en segundos. PAUSA es lo mínimo entre una cosa y otra; a veces se descansa más
PAUSA = (5.0, 8.5)
DESCANSO = (10.0, 18.0)     # de vez en cuando, uno más largo...
PROB_DESCANSO = 0.15        # ...con esta probabilidad
ESPERA_LISTA = (5.5, 9.0)   # tras pulsar en la lista, hasta empezar a bajar
# La rueda: cada golpe son de 1 a 6 "muescas" (120 cada una, como una rueda de verdad),
# con esta separación entre muesca y muesca (rápido o lento, según el golpe)
MUESCAS = (1, 6)
ENTRE_MUESCAS = {"rapido": (0.03, 0.07), "medio": (0.08, 0.16), "lento": (0.18, 0.35)}
PROB_SUBIR = 0.08           # a veces, un poco hacia arriba, como quien se pasa
SIN_NUEVOS = 4              # golpes seguidos sin nombres nuevos (y abajo del todo): se acabó
SIN_NUEVOS_NUNCA = 12       # ...y estos, aunque no parezca el final (algo sigue cargando)
MAXIMO_GOLPES = 1500        # por si acaso: nunca más que esto por lista
# Los que pueden faltar sin que la lista esté incompleta (una parte de los que dice el perfil):
# también cuenta cuentas desactivadas, que en la lista no salen
MARGEN = 0.02

# Lo que no es un perfil, aunque tenga la misma forma (instagram.com/<algo>/)
NO_PERFILES = {"explore", "reels", "reel", "direct", "accounts", "p", "stories", "tv",
               "about", "legal", "developer", "web", "challenge", "emails", "session",
               "privacy", "help", "api", "graphql", "ar", "topics", "directory"}
_USUARIO = re.compile(r"^[A-Za-z0-9._]{1,30}$")

# En X: lo que no es un perfil, cómo es un usuario, y lo que puede ir detrás (sus pestañas)
NO_PERFILES_X = {"home", "explore", "notifications", "messages", "i", "settings", "search",
                 "compose", "jobs", "communities", "premium", "lists", "bookmarks", "tos",
                 "privacy", "login", "logout", "signup", "account", "hashtag", "intent"}
_USUARIO_X = re.compile(r"^[A-Za-z0-9_]{1,15}$")
PESTANAS_X = ("followers", "following", "verified_followers", "with_replies", "media",
              "likes", "highlights", "articles", "superfollows")
PAUSA_X = 0.75  # en X, las mismas esperas pero algo más cortas (un factor)


def usuario_del_perfil(url, dominio="instagram.com"):
    """El usuario si url es la página de un perfil (de Instagram o de X); si no, None."""
    partes = urlsplit(url or "")
    host = partes.hostname or ""
    if partes.scheme not in ("http", "https") or not (host == dominio or host.endswith("." + dominio)):
        return None
    trozos = [t for t in partes.path.split("/") if t]
    if dominio == "x.com":
        if not trozos or not _USUARIO_X.match(trozos[0]) or trozos[0].lower() in NO_PERFILES_X:
            return None
        return trozos[0] if len(trozos) == 1 or trozos[1] in PESTANAS_X else None
    if not trozos or not _USUARIO.match(trozos[0]) or trozos[0].lower() in NO_PERFILES:
        return None
    # instagram.com/<usuario>/ o sus pestañas (reels, etiquetadas...), y la lista abierta
    if len(trozos) > 1 and trozos[1] not in ("followers", "following", "reels", "tagged",
                                             "saved", "guides", "featured"):
        return None
    return trozos[0]


def har(usuario, lista, nombres, estado):
    """Un .har (lo justo para MUTUALS: ver Funciones.extraer_cuentas) con esa lista y su estado
    (ver valorar), en "_iberus": así no se pierde si se carga otro día."""
    url = f"https://www.instagram.com/api/v1/friendships/{usuario}/{lista}/"
    cuerpo = json.dumps({"users": [{"username": n} for n in sorted(nombres)]})
    return {"log": {"version": "1.2", "creator": {"name": "IBERUS", "version": "1"},
                    "entries": [{"_iberus": estado, "request": {"method": "GET", "url": url},
                                 "response": {"status": 200,
                                              "content": {"mimeType": "application/json",
                                                          "text": cuerpo}}}]}}


def har_x(usuario, lista, nombres, estado):
    """Un .har con esa lista como las de la web de X (lista: "Followers" o "Following"), que
    es como las lee MUTUALS (ver Funciones.extraer_cuentas)."""
    url = f"https://x.com/i/api/graphql/iberus/{lista}?" + urlencode(
        {"variables": json.dumps({"userId": usuario})})
    entradas = [{"entryId": f"user-{i}", "content": {"itemContent": {"user_results": {
        "result": {"legacy": {"screen_name": n}}}}}} for i, n in enumerate(sorted(nombres))]
    cuerpo = json.dumps({"data": {"entries": entradas}})
    return {"log": {"version": "1.2", "creator": {"name": "IBERUS", "version": "1"},
                    "entries": [{"_iberus": estado, "request": {"method": "GET", "url": url},
                                 "response": {"status": 200,
                                              "content": {"mimeType": "application/json",
                                                          "text": cuerpo}}}]}}


# En X, la lista es una página: el enlace (del perfil o la pestaña) por su dirección, y lo
# que hay en la columna del medio (cada persona, un UserCell con el enlace a su perfil)
_JS_X_ENLACE = r"""(() => {
  const objetivo = ("/" + %s + "/" + %s).toLowerCase();
  const a = [...document.querySelectorAll('a[href]')].filter(a => a.getClientRects().length)
    .find(a => { try { return new URL(a.getAttribute('href'), location.href).pathname.toLowerCase() === objetivo; }
                 catch (e) { return false; } });
  if (!a) return null;
  const r = a.getBoundingClientRect();
  return [r.left, r.top, r.width, r.height, innerWidth, innerHeight];
})()"""

_JS_X_LISTA = r"""(() => {
  // La columna del medio (si la marca la web), o la página entera sin la barra de la derecha
  const lateral = document.querySelector('[data-testid="sidebarColumn"]');
  const zona = document.querySelector('[data-testid="primaryColumn"]') || document.querySelector('main') || document.body;
  const fuera = el => lateral && lateral.contains(el);
  const nombres = [], visto = new Set();
  const apuntar = n => { if (!visto.has(n.toLowerCase())) { visto.add(n.toLowerCase()); nombres.push(n); } };
  // Cada persona: su celda (UserCell) o, si no la hay, el enlace con su @nombre
  for (const celda of zona.querySelectorAll('[data-testid="UserCell"]')) {
    if (fuera(celda)) continue;
    for (const a of celda.querySelectorAll('a[href]')) {
      const m = (a.getAttribute('href') || '').match(/^\/([A-Za-z0-9_]{1,15})$/);
      if (m) { apuntar(m[1]); break; }
    }
  }
  if (!nombres.length) {
    for (const a of zona.querySelectorAll('a[href]')) {
      if (fuera(a)) continue;
      const m = (a.getAttribute('href') || '').match(/^\/([A-Za-z0-9_]{1,15})$/);
      if (m && a.textContent.trim().toLowerCase() === '@' + m[1].toLowerCase()) apuntar(m[1]);
    }
  }
  let r = zona.getBoundingClientRect();
  if (zona === document.body || r.width < 50 || Math.min(r.bottom, innerHeight) - Math.max(r.top, 0) < 50)
    r = {left: 0, top: 0, width: innerWidth, bottom: innerHeight};  // donde sea: la ventana
  const pagina = document.scrollingElement;
  return {caja: [r.left, Math.max(r.top, 0), r.width, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0)],
          nombres: nombres, ruta: location.pathname.toLowerCase(),
          abajo: pagina.scrollTop + innerHeight >= pagina.scrollHeight - 4,
          posicion: [Math.round(pagina.scrollTop), innerHeight, pagina.scrollHeight]};
})()"""


# Lo que se lee de la página (en el mundo de la aplicación: la página no lo ve)
# El enlace a una lista en el perfil (sin moverlo: si no se ve, se baja con la rueda). Por
# su dirección (/<usuario>/followers/, con lo que lleve detrás y en mayúsculas o no) o, si
# no, por su texto ("123 seguidores", "45 following"...)
_JS_ENLACE = r"""(() => {
  const usuario = %s, lista = %s;
  const objetivo = ("/" + usuario + "/" + lista + "/").toLowerCase();
  const anclas = [...document.querySelectorAll('a[href]')].filter(a => a.getClientRects().length);
  const ruta = a => { try { return new URL(a.getAttribute('href'), location.href).pathname.toLowerCase(); }
                      catch (e) { return ""; } };
  let a = anclas.find(x => ruta(x) === objetivo || ruta(x) === objetivo.slice(0, -1));
  if (!a) {
    const texto = lista === "followers" ? /seguidores|followers/i : /seguidos|following/i;
    a = anclas.find(x => texto.test(x.textContent) && /\d/.test(x.textContent) && x.textContent.length < 40);
  }
  if (!a) return null;
  const r = a.getBoundingClientRect();
  return [r.left, r.top, r.width, r.height, innerWidth, innerHeight];
})()"""

# Para el registro, si no se encuentra: los enlaces que se ven (dirección y texto, cortos)
_JS_ENLACES = r"""[...document.querySelectorAll('a[href]')].filter(a => a.getClientRects().length)
  .slice(0, 60).map(a => [a.getAttribute('href').slice(0, 60), a.textContent.trim().slice(0, 30)])"""

# La caja que se desplaza dentro de la ventana de la lista, y los nombres que hay en ella
# (en orden, sin pasar de un título de sugerencias, si lo hay)
_JS_LISTA = r"""(() => {
  const dialogo = document.querySelector('div[role="dialog"]');
  if (!dialogo) return null;
  let caja = null;
  for (const el of dialogo.querySelectorAll('div')) {
    const estilo = getComputedStyle(el);
    if (/(auto|scroll)/.test(estilo.overflowY) && el.scrollHeight > el.clientHeight + 4) {
      caja = el; break;
    }
  }
  if (!caja) return {caja: null, nombres: [], abajo: false};
  const nombres = [];
  const visto = new Set();
  const paseo = document.createTreeWalker(caja, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
  let nodo;
  while ((nodo = paseo.nextNode())) {
    if (nodo.nodeType === 3) {
      if (/^\s*(sugerencias|suggested|sugeridos)/i.test(nodo.textContent)) break;
      continue;
    }
    if (nodo.tagName === 'A') {
      const m = (nodo.getAttribute('href') || '').match(/^\/([A-Za-z0-9._]{1,30})\/$/);
      if (m && !visto.has(m[1])) { visto.add(m[1]); nombres.push(m[1]); }
    }
  }
  const r = caja.getBoundingClientRect();
  return {caja: [r.left, r.top, r.width, r.height], nombres: nombres,
          abajo: caja.scrollTop + caja.clientHeight >= caja.scrollHeight - 4,
          posicion: [Math.round(caja.scrollTop), caja.clientHeight, caja.scrollHeight]};
})()"""


# Cuántos dice el perfil que tiene: lo que pone en su enlace, y los números enteros de los
# title (si son muchos, lo escrito va abreviado: "12,3 mil")
_JS_CUANTOS = r"""(() => {
  const usuario = %s.toLowerCase(), listas = %s, palabra = %s;
  const anclas = [...document.querySelectorAll('a[href]')].filter(a => a.getClientRects().length);
  const ruta = a => { try { return new URL(a.getAttribute('href'), location.href).pathname.toLowerCase().replace(/\/$/, ''); }
                      catch (e) { return ""; } };
  const suyas = anclas.filter(a => listas.some(l => ruta(a) === '/' + usuario + '/' + l) && /\d/.test(a.textContent));
  const a = suyas[0] || anclas.find(x => new RegExp(palabra, 'i').test(x.textContent) && /\d/.test(x.textContent)
                                         && x.textContent.length < 40);
  if (!a) return null;
  return [a.textContent.trim().slice(0, 60),
          [a, ...a.querySelectorAll('[title]')].map(e => e.getAttribute('title') || '').filter(t => /^[\d.,\s]+$/.test(t))];
})()"""
_ABREVIADO = {"k": 1_000, "mil": 1_000, "m": 1_000_000, "mill": 1_000_000, "b": 1_000_000_000,
              "tsd": 1_000, "mio": 1_000_000, "тыс": 1_000, "млн": 1_000_000, "ألف": 1_000, "مليون": 1_000_000}


def numero(texto):
    """El número de "1.234 seguidores", "12,3 mil" o "1.2M" -> (número, si es exacto), o None."""
    m = re.search(r"(\d[\d.,\s\u00a0\u202f]*)(mill|mil|tsd|mio|тыс|млн|ألف|مليون|[kmb])?(?![^\W\d_])", texto or "", re.IGNORECASE)
    if not m:
        return None
    cifras, abreviado = re.sub(r"\s", "", m[1]).rstrip(".,"), (m[2] or "").lower()
    if abreviado:
        if re.fullmatch(r"\d{1,3}([.,]\d{3})+", cifras):  # "1.234 mil": son miles, no decimales
            return int(re.sub(r"\D", "", cifras)) * _ABREVIADO[abreviado], False
        try:
            return round(float(cifras.replace(",", ".")) * _ABREVIADO[abreviado]), False
        except ValueError:
            return None
    if not re.fullmatch(r"\d+|\d{1,3}([.,]\d{2,3})*[.,]\d{3}", cifras):
        return None
    return int(re.sub(r"\D", "", cifras)), True


def faltan(sacados, total):
    """Si son menos de los que dice el perfil, más allá de lo normal. total: el de numero()."""
    if total is None:
        return False
    cuantos, exacto = total
    margen = max(1, cuantos * MARGEN) if exacto else cuantos * 0.06  # abreviado: está redondeado
    return cuantos - sacados > margen


def valorar(sacados, total, cortada):
    """El estado de una lista: {"estado", "sacados", "total", "exacto"}. total: el de numero(), o None.

    "completa": comprobada con el número entero que dice el perfil. "incompleta": faltan, o dejó
    de cargar antes del final. "sin_comprobar": llegó al final, pero no se sabe cuántos son (o
    solo redondeado: "12,3 mil" no dice si falta alguno)."""
    cuantos, exacto = total or (None, False)
    if faltan(sacados, total) or cortada and not (exacto and sacados >= cuantos):
        estado = "incompleta"
    else:
        estado = "completa" if exacto else "sin_comprobar"
    return {"estado": estado, "sacados": sacados, "total": cuantos, "exacto": exacto}


class Cancelado(Exception):
    pass


class SinLista(Exception):
    """No se encuentra el enlace o la ventana de una lista (cuenta privada, sin sesión...)."""


class Mano:
    """Lo que hace con la vista de Qt, pedido desde otro hilo: leer, mover el ratón, la rueda
    y teclas. Cada cosa se hace en el hilo de Qt (con ejecutar) y aquí se espera."""

    def __init__(self, vista_web, ejecutar):
        """vista_web: el QWebEngineView; ejecutar(funcion): la hace en el hilo de Qt."""
        self.vista, self.ejecutar = vista_web, ejecutar
        self.puntero = None  # dónde está "el ratón" (en la vista)

    def _en_qt(self, funcion, espera=10):
        hecho, caja = threading.Event(), {}

        def correr():
            try:
                caja["r"] = funcion()
            except Exception as error:  # que no se quede esperando
                caja["e"] = error
            hecho.set()
        self.ejecutar(correr)
        if not hecho.wait(espera):
            raise TimeoutError("Qt no contesta")
        if "e" in caja:
            raise caja["e"]
        return caja.get("r")

    def leer(self, codigo):
        """El resultado de un trozo de JavaScript, en el mundo de la aplicación. Va y vuelve
        como texto JSON: Qt no pasa bien las listas ni los objetos."""
        from qtpy.QtWebEngineCore import QWebEngineScript

        hecho, caja = threading.Event(), {}

        def correr():
            self.vista.page().runJavaScript(
                f"JSON.stringify({codigo})", QWebEngineScript.ScriptWorldId.ApplicationWorld,
                lambda r: (caja.update(r=r), hecho.set()))
        self.ejecutar(correr)
        if not hecho.wait(10):
            raise TimeoutError("La página no contesta")
        texto = caja.get("r")
        return json.loads(texto) if isinstance(texto, str) and texto else None

    def url(self):
        return self._en_qt(lambda: self.vista.page().url().toString())

    def _destino(self):
        return self.vista.focusProxy() or self.vista

    def _evento(self, crear):
        from qtpy.QtWidgets import QApplication
        self._en_qt(lambda: QApplication.sendEvent(self._destino(), crear()))

    def mover(self, x, y):
        """Lleva el ratón hasta (x, y) por un camino algo torcido, en unos pasos."""
        from qtpy.QtCore import QEvent, QPointF, Qt
        from qtpy.QtGui import QMouseEvent

        desde = self.puntero or (x + random.uniform(-160, 160), y + random.uniform(80, 220))
        pasos = random.randint(7, 14)
        curva = random.uniform(-40, 40)
        for i in range(1, pasos + 1):
            t = i / pasos
            suave = t * t * (3 - 2 * t)
            px = desde[0] + (x - desde[0]) * suave + curva * (1 - t) * t * 2
            py = desde[1] + (y - desde[1]) * suave + random.uniform(-1.5, 1.5)

            def crear(px=px, py=py):
                punto = QPointF(px, py)
                return QMouseEvent(QEvent.Type.MouseMove, punto, self._global(punto),
                                   Qt.MouseButton.NoButton, Qt.MouseButton.NoButton,
                                   Qt.KeyboardModifier.NoModifier)
            self._evento(crear)
            time.sleep(random.uniform(0.012, 0.035))
        self.puntero = (x, y)

    def _global(self, punto):
        return self._destino().mapToGlobal(punto.toPoint()).toPointF()

    def clic(self, x, y):
        from qtpy.QtCore import QEvent, QPointF, Qt
        from qtpy.QtGui import QMouseEvent

        self.mover(x, y)
        time.sleep(random.uniform(0.15, 0.45))
        punto = QPointF(x, y)
        izquierdo = Qt.MouseButton.LeftButton
        for tipo, botones in ((QEvent.Type.MouseButtonPress, izquierdo),
                              (QEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton)):
            self._evento(lambda tipo=tipo, botones=botones: QMouseEvent(
                tipo, punto, self._global(punto), izquierdo, botones,
                Qt.KeyboardModifier.NoModifier))
            time.sleep(random.uniform(0.07, 0.16))

    def rueda(self, x, y, muescas, hacia_abajo=True, ritmo="medio"):
        """Unas muescas de rueda, una tras otra, con el ritmo de ese golpe."""
        from qtpy.QtCore import QPoint, QPointF, Qt

        from qtpy.QtGui import QWheelEvent

        punto = QPointF(x, y)
        paso = -120 if hacia_abajo else 120
        for _ in range(muescas):
            self._evento(lambda: QWheelEvent(
                punto, self._global(punto), QPoint(0, 0), QPoint(0, paso),
                Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                Qt.ScrollPhase.NoScrollPhase, False))
            time.sleep(random.uniform(*ENTRE_MUESCAS[ritmo]))

    def tecla(self, nombre="Escape"):
        from qtpy.QtCore import QEvent, Qt
        from qtpy.QtGui import QKeyEvent

        codigo = getattr(Qt.Key, f"Key_{nombre}")
        for tipo in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            self._evento(lambda tipo=tipo: QKeyEvent(tipo, codigo, Qt.KeyboardModifier.NoModifier))
            time.sleep(random.uniform(0.06, 0.14))


class SacarMutuals:
    def __init__(self, mano, carpeta, avisar, dominio="instagram.com", pausa=1.0):
        """carpeta: dónde dejar los .har; avisar(dict): cómo va (ver hacer); pausa: un
        factor para todas las esperas (1 de verdad; las pruebas lo bajan)."""
        self.mano, self.carpeta, self.dominio, self.factor = mano, Path(carpeta), dominio, pausa

        def avisar_y_apuntar(aviso):  # y en el registro (perfil/<red>.log), para ver qué pasa
            import sys
            print(f"mutuals: {json.dumps(aviso, ensure_ascii=False)}", file=sys.stderr, flush=True)
            avisar(aviso)
        self.avisar = avisar_y_apuntar
        self.parado = threading.Event()

    def parar(self):
        self.parado.set()

    def _esperar(self, minimo_maximo):
        """Una pausa al azar entre esos dos, que se corta si se para."""
        if self.parado.wait(random.uniform(*minimo_maximo) * self.factor):
            raise Cancelado

    def _pausa(self):
        """Entre una cosa y otra: PAUSA, y de vez en cuando un descanso más largo."""
        self._esperar(DESCANSO if random.random() < PROB_DESCANSO else PAUSA)

    def hacer(self):
        """Todo, de principio a fin (en un hilo aparte). Cuenta con avisar:
        {"estado": "sin_perfil"}, {"estado": "lista", "lista": ..., "nombres": n},
        {"estado": "listo", "usuario": u, "rutas": [...], "estados": {lista: el de valorar()}},
        {"estado": "parado"} o
        {"estado": "fallo", "motivo": ...}."""
        try:
            usuario = usuario_del_perfil(self.mano.url(), self.dominio)
            if usuario is None:
                self.avisar({"estado": "sin_perfil"})
                return
            self.avisar({"estado": "empieza", "usuario": usuario})
            x = self.dominio == "x.com"
            listas = {}
            self.cortadas = set()  # las que dejaron de cargar sin llegar al final
            self.totales = self._cuantos(usuario, x)
            if x:  # en X: la pestaña «Seguidores» y luego «Siguiendo»
                self._pausa()
                listas["followers"] = self._sacar_x(usuario, "followers", set())
                self._pausa()
                listas["following"] = self._sacar_x(usuario, "following", set())
            else:
                for lista in ("followers", "following"):
                    self._pausa()
                    listas[lista] = self._sacar(usuario, lista)
            self.carpeta.mkdir(parents=True, exist_ok=True)
            self.carpeta.chmod(0o700)  # nombres de otras personas: solo para tu usuario
            estados = {lista: valorar(len(nombres), self.totales[lista], lista in self.cortadas)
                       for lista, nombres in listas.items()}
            rutas = []
            for lista, nombres in listas.items():
                if x:
                    ruta = self.carpeta / f"{usuario}_x_{lista}.har"
                    contenido = har_x(usuario, "Followers" if lista == "followers" else "Following", nombres,
                                      estados[lista])
                else:
                    ruta = self.carpeta / f"{usuario}_{lista}.har"
                    contenido = har(usuario, lista, nombres, estados[lista])
                ruta.write_text(json.dumps(contenido), encoding="utf-8")
                ruta.chmod(0o600)
                rutas.append(str(ruta))
            self.avisar({"estado": "listo", "usuario": usuario, "rutas": rutas,
                         "red": "x" if x else "ig",
                         "seguidores": len(listas["followers"]),
                         "seguidos": len(listas["following"]),
                         "estados": estados})
        except Cancelado:
            self.avisar({"estado": "parado"})
        except SinLista as error:
            self.avisar({"estado": "fallo", "motivo": str(error)})
        except Exception as error:  # que se sepa, y que no se quede a medias
            self.avisar({"estado": "fallo", "motivo": f"{type(error).__name__}: {error}"})

    def _cuantos(self, usuario, x):
        """Los seguidores y seguidos que dice el perfil: {lista: (número, si es exacto) o None}."""
        totales = {}
        for lista, palabra in (("followers", "seguidores|followers"),
                               ("following", "seguidos|siguiendo|following")):
            enlaces = ["verified_followers", "followers"] if x and lista == "followers" else [lista]
            try:
                leido = self.mano.leer(_JS_CUANTOS % (json.dumps(usuario), json.dumps(enlaces), json.dumps(palabra)))
                texto, titulos = leido
                exactos = [n for n in map(numero, titulos) if n and n[1]]
                totales[lista] = exactos[0] if exactos else numero(texto)
            except Exception:  # sin saberlo se sigue igual: no se puede comparar, y ya
                totales[lista] = None
        return totales

    def _acabada(self, lista, sacados, sin_nuevos, abajo):
        """Si ya se puede dejar de bajar. Abajo del todo y con los que tiene que haber, pronto; si
        no, se insiste más, y si ni así, se apunta que se ha cortado."""
        if abajo and sin_nuevos >= SIN_NUEVOS and not faltan(sacados, self.totales[lista]):
            return True
        if sin_nuevos < SIN_NUEVOS_NUNCA:
            return False
        if not abajo:
            self.cortadas.add(lista)
        return True

    def _apuntar_enlaces(self, usuario, lista):
        """En el registro, lo que se ve en la página: para saber por qué no se encuentra."""
        import sys
        try:
            enlaces = self.mano.leer(_JS_ENLACES)
            print(f"mutuals_ig: no encuentro la lista {lista} de @{usuario} en "
                  f"{self.mano.url()}. Enlaces: {json.dumps(enlaces, ensure_ascii=False)}",
                  file=sys.stderr, flush=True)
        except Exception as error:
            print(f"mutuals_ig: no encuentro la lista ({error!r})", file=sys.stderr, flush=True)

    def _enlace_a_la_vista(self, usuario, lista, codigo=_JS_ENLACE):
        """Dónde está el enlace a esa lista. Si no se ve, se va hasta él con la rueda (con
        sus pausas, como todo)."""
        for _ in range(12):
            caja = self.mano.leer(codigo % (json.dumps(usuario), json.dumps(lista)))
            if not caja:
                self._apuntar_enlaces(usuario, lista)
                raise SinLista("sin_enlace")
            x, y, ancho, alto, ancho_vista, alto_vista = caja
            if 40 <= y and y + alto <= alto_vista - 40:
                return caja
            centro = (ancho_vista * random.uniform(0.35, 0.65), alto_vista * random.uniform(0.4, 0.6))
            self.mano.mover(*centro)
            muescas = max(1, min(MUESCAS[1], round(abs(y - alto_vista / 2) / 100)))
            self.mano.rueda(*centro, muescas, hacia_abajo=y > alto_vista / 2,
                            ritmo=random.choice(("rapido", "medio", "lento")))
            self._pausa()
        raise SinLista("sin_enlace")

    def _sacar_x(self, usuario, pestana, ya):
        """En X: abre esa pestaña de la lista (pulsando su enlace, en el perfil o arriba en la
        lista), baja la página hasta el final y devuelve los nombres. ya: los que ya se tienen
        (para contarlos juntos). Sin pestaña de verificados (hay perfiles sin ella), nada."""
        estado = self.mano.leer(_JS_X_LISTA)
        if not estado or estado.get("ruta") != f"/{usuario}/{pestana}".lower():
            if pestana == "followers" and not self.mano.leer(
                    _JS_X_ENLACE % (json.dumps(usuario), json.dumps("followers"))):
                # En el perfil, «Seguidores» lleva a la página de las pestañas (la de
                # verificados): se entra ahí y luego se pulsa la pestaña «Seguidores»
                caja = self._enlace_a_la_vista(usuario, "verified_followers", _JS_X_ENLACE)
                x, y, ancho, alto = caja[:4]
                self.mano.clic(x + ancho * random.uniform(0.3, 0.7), y + alto * random.uniform(0.35, 0.65))
                self._esperar(ESPERA_LISTA)
            caja = self._enlace_a_la_vista(usuario, pestana, _JS_X_ENLACE)
            x, y, ancho, alto = caja[:4]
            self.mano.clic(x + ancho * random.uniform(0.3, 0.7), y + alto * random.uniform(0.35, 0.65))
            self._esperar(ESPERA_LISTA)
        lista = "following" if pestana == "following" else "followers"
        nombres, sin_nuevos = set(), 0
        for golpe in range(MAXIMO_GOLPES):
            estado = self.mano.leer(_JS_X_LISTA)
            # En la pestaña que toca (o en cualquier lista con gente, por si X cambia la dirección)
            bien = estado and (str(estado.get("ruta", "")).endswith("/" + pestana)
                               or estado.get("nombres"))
            if not bien:
                import sys
                print(f"mutuals: esperando la lista {pestana}: {self.mano.url()} -> "
                      f"{json.dumps(estado, ensure_ascii=False)[:300]}", file=sys.stderr, flush=True)
                if golpe < 4:  # aún cargando: otra oportunidad
                    self._pausa()
                    continue
                self._apuntar_enlaces(usuario, pestana)
                raise SinLista("sin_ventana")
            antes = len(nombres)
            nombres.update(n for n in estado["nombres"] if n.lower() != usuario.lower())
            sin_nuevos = sin_nuevos + 1 if len(nombres) == antes else 0
            self.avisar({"estado": "lista", "lista": lista, "nombres": len(nombres | ya),
                         "abajo": bool(estado.get("abajo")), "posicion": estado.get("posicion")})
            if self._acabada(lista, len(nombres), sin_nuevos, bool(estado.get("abajo"))):
                break
            cx, cy, cw, ch = estado["caja"]
            x = cx + cw * random.uniform(0.25, 0.75)
            y = cy + ch * random.uniform(0.3, 0.75)
            self.mano.mover(x, y)
            ritmo = random.choice(("rapido", "medio", "medio", "lento"))
            if random.random() < PROB_SUBIR and golpe > 2:
                self.mano.rueda(x, y, random.randint(1, 2), hacia_abajo=False, ritmo=ritmo)
                self._esperar((0.4, 0.9))
            self.mano.rueda(x, y, random.randint(*MUESCAS), ritmo=ritmo)
            self._pausa()
        else:
            self.cortadas.add(lista)
        return nombres

    def _sacar(self, usuario, lista):
        """Abre esa lista del perfil, la baja hasta el final y devuelve los nombres."""
        caja = self._enlace_a_la_vista(usuario, lista)
        x, y, ancho, alto = caja[:4]
        self.mano.clic(x + ancho * random.uniform(0.3, 0.7), y + alto * random.uniform(0.35, 0.65))
        self._esperar(ESPERA_LISTA)
        nombres, sin_nuevos = set(), 0
        for golpe in range(MAXIMO_GOLPES):
            estado = self.mano.leer(_JS_LISTA)
            if not estado or not estado.get("caja"):
                if golpe < 2:  # aún cargando: otra oportunidad
                    self._pausa()
                    continue
                raise SinLista("sin_ventana")
            antes = len(nombres)
            nombres.update(n for n in estado["nombres"] if n.lower() != usuario.lower())
            sin_nuevos = sin_nuevos + 1 if len(nombres) == antes else 0
            self.avisar({"estado": "lista", "lista": lista, "nombres": len(nombres),
                         "abajo": bool(estado.get("abajo")), "posicion": estado.get("posicion")})
            if self._acabada(lista, len(nombres), sin_nuevos, bool(estado.get("abajo"))):
                break
            cx, cy, cw, ch = estado["caja"]
            x = cx + cw * random.uniform(0.25, 0.75)
            y = cy + ch * random.uniform(0.3, 0.75)
            self.mano.mover(x, y)
            ritmo = random.choice(("rapido", "medio", "medio", "lento"))
            if random.random() < PROB_SUBIR and golpe > 2:  # se pasa y corrige: un solo gesto
                self.mano.rueda(x, y, random.randint(1, 2), hacia_abajo=False, ritmo=ritmo)
                self._esperar((0.4, 0.9))
            self.mano.rueda(x, y, random.randint(*MUESCAS), ritmo=ritmo)
            self._pausa()
        else:
            self.cortadas.add(lista)
        self.mano.tecla("Escape")  # cerrar la lista
        return nombres
