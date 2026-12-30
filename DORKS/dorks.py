"""Las búsquedas avanzadas (dorks) para encontrar dónde sale un usuario.

Cada buscador entiende unos operadores, así que cada uno lleva su manera de pedir lo mismo. Van
delante los que hacen más caso (probado en diciembre de 2026). Para otra red: otra entrada en REDES, con lo mismo dentro.
"""
import re
from urllib.parse import quote_plus, urlsplit

BUSCADORES = {  # nombre -> dirección, a falta de la búsqueda
    "Google": "https://www.google.com/search?q=",
    "DuckDuckGo": "https://duckduckgo.com/?q=",
    "Bing": "https://www.bing.com/search?q=",
    "Yandex": "https://yandex.com/search/?text=",
}

_CON_RUTA = ('site:instagram.com/p/ "{u}"', 'site:instagram.com/reel/ "{u}"',
             'site:instagram.com "{u}" -site:instagram.com/{u}/')
REDES = {
    "instagram": {
        "titulos": ("Publicaciones", "Reels", "Todo Instagram"),
        "busquedas": {  # en el orden de los títulos
            "Google": _CON_RUTA,
            "DuckDuckGo": _CON_RUTA,  # con inurl: afina menos
            "Bing": _CON_RUTA,        # su ayuda dice que vale, pero a veces no hace caso a site:
            # En Yandex el operador va detrás, y no dice que se pueda quitar una dirección
            "Yandex": ('"{u}" url:www.instagram.com/p/*', '"{u}" url:www.instagram.com/reel/*',
                       '"{u}" site:instagram.com'),
        },
        "dominio": "instagram.com",
        "usuario": re.compile(r"(?!\.)(?!.*\.\.)[a-z0-9._]{1,30}(?<!\.)"),
        "no_son": {"p", "reel", "reels", "tv", "explore", "accounts", "direct", "about", "legal", "stories"},
    },
}


def leer_usuario(texto, red="instagram"):
    """El usuario de lo escrito: con o sin @, o el enlace de su perfil. None si no vale."""
    red = REDES[red]
    texto = texto.strip().lower()
    if "/" in texto:
        try:
            partes = urlsplit(texto if "://" in texto else "https://" + texto)
            sitio = partes.hostname or ""
        except ValueError:
            return None
        if sitio != red["dominio"] and not sitio.endswith("." + red["dominio"]):
            return None
        trozos = [t for t in partes.path.split("/") if t]
        if trozos[:1] == ["stories"]:
            trozos = trozos[1:]
        texto = trozos[0] if trozos else ""
        if texto in red["no_son"]:
            return None
    texto = texto.removeprefix("@")
    return texto if red["usuario"].fullmatch(texto) else None


def busquedas(usuario, buscador, palabra="", red="instagram"):
    """[(título, búsqueda), ...] de ese usuario. palabra: que salga también."""
    palabra = " ".join(palabra.replace('"', " ").split())
    extra = f' "{palabra}"' if palabra else ""
    red = REDES[red]
    return [(titulo, busqueda.format(u=usuario) + extra)
            for titulo, busqueda in zip(red["titulos"], red["busquedas"][buscador])]


def direccion(buscador, busqueda):
    return BUSCADORES[buscador] + quote_plus(busqueda)
