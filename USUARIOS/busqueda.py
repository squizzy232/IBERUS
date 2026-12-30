"""La búsqueda: en qué webs existe un nombre de usuario o está registrado un correo.

Las webs y la forma de preguntarle a cada una son de user-scanner (licencia MIT, ver
LICENCIA_user-scanner.txt). Solo se usa desde este archivo: para cambiarla por otra basta con
que Busqueda siga dejando los mismos avisos en su cola.
"""
import asyncio
import contextlib
import contextvars
import functools
import html
import inspect
import importlib.util
import os
import queue
import random
import re
import threading
from pathlib import Path

# Que no lea ni escriba ajustes en la carpeta personal
os.environ.setdefault("USER_SCANNER_CONFIG", str(Path(__file__).with_name("no_hay_ajustes.json")))

# Con un correo, estas no se consultan. user-scanner ya se salta las que avisan al dueño (su
# lista LOUD_MODULES); estas otras piden de verdad cambiar la contraseña (anilist) o mandan un
# registro completo, que si un día la web lo acepta crea una cuenta con ese correo.
EXCLUIDAS = {"anilist", "aiscore", "letterboxd", "lovescape", "thegay", "flickr", "addictinggames",
             "mastodon"}
# Webs cuyo "no" no es de fiar: Instagram contesta lo mismo si no está que si no quiere decirlo
# (y Quizlet dice "no vale" tanto si ya está como si no le gusta el correo: ver traducir)
NO_DUDOSO = {("correo", "instagram")}
# Las webs que ya se ha mirado qué hacen con un correo. user-scanner se actualiza solo (ver
# SUITE/actualizar.py): las que traiga nuevas no se consultan con correos hasta apuntarlas aquí
REVISADAS = Path(__file__).with_name("webs_correo_revisadas.txt")
A_LA_VEZ = {"correo": 20, "usuario": 60}  # webs consultadas al mismo tiempo
ESPERA = 25                               # segundos como mucho con cada una
# Las que fallan se repiten al acabar, menos a la vez y con más paciencia: muchas solo fallaban
# por el atasco (el DNS sin contestar, el tiempo agotado)
A_LA_VEZ_OTRA = {"correo": 8, "usuario": 15}
PACIENCIA = 15                            # segundos por petición la segunda vez
# Con un correo no se insiste a la que ha cerrado la puerta
CERRADA = re.compile(r"\b(401|403|410|429|451)\b|WAF|captcha|challenge|rate.?limit", re.I)
AL_FINAL = {"community", "learning", "finance"}  # casi todo foros y wikis pequeños: lo último


def _raiz(modo):
    paquete = importlib.util.find_spec("user_scanner")  # sin cargarlo, que tarda
    return Path(paquete.submodule_search_locations[0]) / ("email_scan" if modo == "correo" else "user_scan")


@functools.cache
def _revisadas():
    return frozenset(REVISADAS.read_text(encoding="utf-8").split())


def comprobar():
    """Que la versión instalada de user-scanner tiene todo lo que se usa de ella (si no, da error).
    Lo llama SUITE/actualizar.py antes de cambiar a una nueva. No consulta ninguna web."""
    from user_scanner.core import engine, impersonate, orchestrator
    from user_scanner.core.helpers import set_global_timeout
    from user_scanner.core.result import Result, Status
    engine.check, impersonate._timeout, impersonate._get_warm_session
    _donde_da_clientes(orchestrator)
    set_global_timeout(None)
    traducir("usuario", "prueba", "social", Result.error("prueba", site_name="prueba"))
    assert Status
    for modo in ("correo", "usuario"):
        busqueda = Busqueda.__new__(Busqueda)  # sin su __init__, que se pondría a buscar
        busqueda.modo, busqueda.elegidas, busqueda._parada = modo, set(categorias(modo)), False
        webs = busqueda._cargar()
        assert len(webs) > 50, f"solo {len(webs)} webs"


def _se_consulta(modo, nombre):
    from user_scanner.core.helpers import is_loud
    if nombre == "__init__":
        return False
    return not (modo == "correo" and (nombre not in _revisadas() or nombre in EXCLUIDAS or is_loud(nombre.replace("_", "."), is_email=True)))


def categorias(modo):
    """{categoría: cuántas webs tiene} de "correo" o "usuario"."""
    cuantas = {}
    for carpeta in sorted(_raiz(modo).iterdir()):
        if carpeta.is_dir() and not carpeta.name.startswith("_"):
            n = sum(_se_consulta(modo, archivo.stem) for archivo in carpeta.glob("*.py"))
            if n:
                cuantas[carpeta.name] = n
    return cuantas


_de_este_hilo = threading.local()


def _cliente(http2, proxy, verificar=True):
    """En lugar del de user-scanner, que es uno para todas las webs y mezcla sus cookies (con
    las de otra, Instagram fallaba): uno por hilo, que se vacía al empezar cada web."""
    import httpx
    clientes = _de_este_hilo.__dict__.setdefault("clientes", {})
    clave = (http2, proxy, verificar)
    if clave not in clientes:
        clientes[clave] = httpx.Client(http2=http2, proxy=proxy, verify=verificar)
    return clientes[clave]


@contextlib.contextmanager
def _prestar_cliente(http2, proxy, verificar=True):
    """_cliente, para usarlo con «with». No se cierra al salir: sigue siendo el de este hilo."""
    yield _cliente(http2, proxy, verificar)


def _donde_da_clientes(orchestrator):
    """De dónde saca user-scanner sus clientes: _acquire_client desde la 1.5.2.8, get_client antes."""
    if hasattr(orchestrator, "_acquire_client"):
        return "_acquire_client"
    orchestrator.get_client  # si tampoco está, da error
    return "get_client"


_navegador = contextvars.ContextVar("navegador")  # la sesión de la web que se está consultando


def _sesion(imita, proxy, antes):
    """Lo mismo para las webs a las que se va con curl_cffi: una sesión por web y no una para
    todas. antes: la página que hay que abrir primero, si hace falta."""
    from curl_cffi import requests
    from user_scanner.core import impersonate
    suya = _navegador.get()
    if imita not in suya:
        suya[imita] = requests.Session(impersonate=imita, proxies={"http": proxy, "https": proxy} if proxy else None)
    if antes and (imita, antes) not in suya:
        suya[imita].get(antes, timeout=impersonate._timeout())
        suya[imita, antes] = True
    return suya[imita]


def _sin_cookies_de_otras(modulo):
    """Hace que la función de esa web empiece de cero, sin las cookies de ninguna otra."""
    from user_scanner.core import helpers
    funcion = getattr(modulo, f"validate_{modulo.__name__.split('.')[-1]}", None) or helpers.get_scan_func(modulo)
    if funcion is None or hasattr(funcion, "__wrapped__"):
        return

    @functools.wraps(funcion)
    async def limpia_async(objetivo):
        _navegador.set({})
        return await funcion(objetivo)

    @functools.wraps(funcion)
    def limpia(objetivo):
        _navegador.set({})
        for cliente in _de_este_hilo.__dict__.get("clientes", {}).values():
            cliente.cookies.clear()
        return funcion(objetivo)
    setattr(modulo, funcion.__name__, limpia_async if inspect.iscoroutinefunction(funcion) else limpia)


def _en_una_linea(texto):
    return " ".join(html.unescape(str(texto)).split())


def traducir(modo, nombre, categoria, r):
    """Lo que contesta user-scanner, en un diccionario sencillo (o None si se la ha saltado)."""
    from user_scanner.core.result import Status
    if r.status == Status.SKIPPED or "format required" in str(r.reason):
        return None  # (Riot solo busca Nombre#Etiqueta: con otra cosa no hay nada que preguntar)
    estado = {Status.TAKEN: "si", Status.AVAILABLE: "no"}.get(r.status, "nose")
    if (estado == "no" and (modo, nombre) in NO_DUDOSO) or (
            (modo, nombre, estado) == ("correo", "quizlet", "si") and not r.extra.get("existing_account")):
        estado = "nose"
    url = str(r.url or "")
    return {"web": _en_una_linea(r.site_name or nombre), "categoria": categoria, "estado": estado,
            "url": url if url.startswith(("https://", "http://")) else "", "clave": nombre,
            "datos": " · ".join(f"{k}: {_en_una_linea(v)}" for k, v in r.extra.items())[:300]
            if estado == "si" else ""}


class Busqueda:
    """Busca en un hilo aparte. Va dejando en su cola: ("total", cuántas webs), ("resultado",
    diccionario, o None si la web se salta), ("error", texto) y, siempre al final, ("fin", None)."""

    def __init__(self, modo, objetivo, elegidas):
        self.modo, self.objetivo, self.elegidas = modo, objetivo, set(elegidas)
        self.cola = queue.Queue()
        self._parada, self._bucle, self._tarea = False, None, None
        self._llave = threading.Lock()
        threading.Thread(target=self._hilo, daemon=True).start()

    def parar(self):
        with self._llave:
            self._parada = True
            if self._bucle is not None:
                self._bucle.call_soon_threadsafe(self._tarea.cancel)

    def _hilo(self):
        try:
            asyncio.run(self._todas())
        except asyncio.CancelledError:
            pass
        except Exception as error:
            self.cola.put(("error", str(error)))
        finally:
            self.cola.put(("fin", None))

    async def _todas(self):
        with self._llave:
            if self._parada:
                return
            self._bucle, self._tarea = asyncio.get_running_loop(), asyncio.current_task()
        self._otra_vez = []  # (web, su respuesta), las que han fallado a la primera
        try:
            from user_scanner.core.helpers import set_global_timeout
            webs = await asyncio.to_thread(self._cargar)
            self.cola.put(("total", len(webs)))
            set_global_timeout(None)
            await self._ronda(webs, A_LA_VEZ[self.modo], repetir=True)
            set_global_timeout(PACIENCIA)
            await self._ronda([web for web, _r in self._otra_vez], A_LA_VEZ_OTRA[self.modo])
        finally:
            with self._llave:
                self._bucle = None
            for (categoria, modulo), r in self._otra_vez:  # si se ha parado, las que no se han repetido
                self._dejar(categoria, modulo, r)

    async def _ronda(self, webs, a_la_vez, repetir=False):
        turno = asyncio.Semaphore(a_la_vez)
        await asyncio.gather(*(self._una(turno, web, repetir) for web in webs))

    def _dejar(self, categoria, modulo, r):
        self.cola.put(("resultado", traducir(self.modo, Path(modulo.__file__).stem, categoria, r)))

    def _cargar(self):
        from user_scanner.core import impersonate, orchestrator
        from user_scanner.core.helpers import load_categories, load_modules
        donde = _donde_da_clientes(orchestrator)
        setattr(orchestrator, donde, _prestar_cliente if donde == "_acquire_client" else _cliente)
        impersonate._get_warm_session = _sesion
        webs = []
        for categoria, carpeta in load_categories(is_email=self.modo == "correo").items():
            if categoria in self.elegidas and not self._parada:
                webs += [(categoria, m) for m in load_modules(carpeta)
                         if _se_consulta(self.modo, Path(m.__file__).stem)]
        for _categoria, modulo in webs:
            _sin_cookies_de_otras(modulo)
        random.shuffle(webs)  # que no vayan todas las de una categoría seguidas
        webs.sort(key=lambda web: web[0] in AL_FINAL)
        return webs

    async def _una(self, turno, web, repetir):
        from user_scanner.core.engine import check
        from user_scanner.core.result import Result, Status
        categoria, modulo = web
        async with turno:
            try:
                r = await asyncio.wait_for(check(modulo, self.objetivo), ESPERA)
            except Exception as error:
                r = Result.error(str(error), site_name=Path(modulo.__file__).stem)
        if repetir and r.status == Status.ERROR and not (
                self.modo == "correo" and CERRADA.search(str(r.reason))):
            self._otra_vez.append((web, r))
            return
        if not repetir:
            self._otra_vez = [(w, antes) for w, antes in self._otra_vez if w is not web]
        self._dejar(categoria, modulo, r)
