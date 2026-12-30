"""De un enlace: adónde lleva de verdad, y de qué red social es.

Los buscadores y las redes no siempre ponen el enlace tal cual, sino uno suyo que lleva a él (y de paso
apunta que lo has pulsado): destino() saca el de verdad, sin ir a ningún sitio.
"""
import base64
import binascii
import re
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

# dominio -> red (los nombres, los de SITIOS, en REDES/navegador.py)
REDES = {"instagram.com": "instagram", "x.com": "twitter", "twitter.com": "twitter",
         "linkedin.com": "linkedin", "youtube.com": "youtube", "youtu.be": "youtube"}
NOMBRES = {"instagram": "Instagram", "twitter": "Twitter", "linkedin": "LinkedIn", "youtube": "YouTube"}


def _partes(url):
    """(sitio, partes) de una dirección web. (None, None) si no lo es."""
    try:
        partes = urlsplit(url)
        sitio = (partes.hostname or "").rstrip(".")
    except ValueError:
        return None, None
    return (sitio, partes) if partes.scheme in ("http", "https") and sitio else (None, None)


def _de(sitio, dominio):
    return sitio == dominio or sitio.endswith("." + dominio)


def _es_google(sitio):
    return re.fullmatch(r"(www\.)?google\.(com?\.)?[a-z]{2,3}", sitio) is not None


def opaco(url):
    """¿Es de los de Google que llevan la dirección cifrada? Solo Google sabe adónde van."""
    sitio, partes = _partes(url)
    return sitio is not None and _es_google(sitio) and partes.path == "/goto"


def _salto(url):
    """El enlace que lleva dentro uno de redirección, o None si no es uno de ellos."""
    sitio, partes = _partes(url)
    if sitio is None:
        return None
    datos = parse_qs(partes.query)

    def dato(*nombres):
        return next((datos[n][0] for n in nombres if n in datos), None)
    if _es_google(sitio) and partes.path == "/url":
        return dato("q", "url")
    if _de(sitio, "duckduckgo.com") and partes.path == "/l/":
        return dato("uddg")
    if _de(sitio, "bing.com") and partes.path == "/ck/a":  # en base64, detrás de "a1"
        dentro = dato("u") or ""
        try:
            return base64.urlsafe_b64decode(dentro[2:] + "=" * (-len(dentro[2:]) % 4)).decode()
        except (binascii.Error, ValueError):
            return None
    if sitio in ("l.instagram.com", "l.facebook.com", "lm.facebook.com"):
        return dato("u")
    if _de(sitio, "youtube.com") and partes.path == "/redirect":
        return dato("q")
    return None


def destino(url):
    """Adónde lleva de verdad (él mismo, si no es de redirección)."""
    for _ in range(4):  # uno puede llevar a otro
        dentro = _salto(url)
        if dentro is None or _partes(dentro)[0] is None:
            break
        url = dentro
    return url


def red_de(url):
    """La red social de esa dirección, o None. Mira el sitio, no si su nombre sale por ahí escrito."""
    sitio, _ = _partes(url)
    return next((red for dominio, red in REDES.items() if sitio and _de(sitio, dominio)), None)


def para_la_red(url):
    """La dirección tal como la admite REDES: segura, las cortas de YouTube, enteras, y si es la de
    "inicia sesión para verlo", la de lo que se quería ver."""
    sitio, partes = _partes(url)
    if re.search(r"/(login|authwall)\b", partes.path):
        datos = parse_qs(partes.query)
        for nombre in ("next", "redirect_after_login", "sessionRedirect", "session_redirect"):
            if nombre in datos:
                detras = urljoin(url, datos[nombre][0])
                if red_de(detras) == red_de(url):  # que no se vaya a otro sitio
                    sitio, partes = _partes(detras)
                    break
    if _de(sitio, "youtu.be"):
        datos = {"v": partes.path.strip("/"), **{k: v[0] for k, v in parse_qs(partes.query).items() if k in ("t", "list")}}
        return "https://www.youtube.com/" + ("watch?" + urlencode(datos) if datos["v"] else "")
    return partes._replace(scheme="https").geturl()
