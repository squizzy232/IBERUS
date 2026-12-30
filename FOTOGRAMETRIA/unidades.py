"""Las medidas, en texto y en el idioma que toque: 1,78 m ± 3 cm · 5.84 ft · 34,5° ± 0,4°.

Por dentro todo va en metros; aquí solo se escribe (y se lee lo que escribe el usuario).
"""
import math

import idioma

UNIDADES = {"m": 1.0, "cm": 0.01, "mm": 0.001, "ft": 0.3048, "in": 0.0254}
IMPERIALES = ("ft", "in")


def sistema_de(unidad):
    return "imperial" if unidad in IMPERIALES else "metrico"


def leer(texto):
    """Un número escrito a mano (1,78 · 1.78 · 1 780,5 · 1.780,5). ValueError si no es un
    número mayor que 0."""
    t = texto.strip().replace(" ", "").replace("\u00a0", "").replace("'", "")
    if "," in t and "." in t:  # el que va más a la derecha separa los decimales
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    else:
        t = t.replace(",", ".")
    numero = float(t)
    if not math.isfinite(numero) or numero <= 0:
        raise ValueError("tiene que ser mayor que 0")
    return numero


def numero(x, decimales):
    """x con esos decimales, con coma o punto según el idioma."""
    texto = f"{x:.{decimales}f}"
    return texto if idioma.actual in ("en", "ar") else texto.replace(".", ",")


def en_unidad(metros, unidad):
    """Lo que vale metros en esa unidad, para escribirlo en un campo (sin ceros de más)."""
    texto = f"{metros / UNIDADES[unidad]:.4f}".rstrip("0").rstrip(".")
    return texto if idioma.actual in ("en", "ar") else texto.replace(".", ",")


def _unidad(metros, sistema):
    if sistema == "imperial":
        return ("ft", 0.3048) if metros >= 0.3048 else ("in", 0.0254)
    if metros >= 1000:
        return "km", 1000.0
    if metros >= 1:
        return "m", 1.0
    return ("cm", 0.01) if metros >= 0.01 else ("mm", 0.001)


def _decimales(margen, por_defecto):
    """Los de siempre; si el margen es muy pequeño, los que hagan falta para verlo."""
    if not margen or margen <= 0:
        return por_defecto
    return max(por_defecto, min(3, math.ceil(-math.log10(margen))))


def longitud(metros, sistema="metrico", margen=None):
    """1,78 m · 35,2 cm · 5.84 ft... y, si se da el margen, «± 3 cm» detrás."""
    unidad, k = _unidad(metros, sistema)
    decimales = _decimales(margen / k if margen else None, 2 if unidad in ("m", "km", "ft") else 1)
    texto = f"{numero(metros / k, decimales)} {unidad}"
    return texto + "  ± " + _margen(margen, sistema) if margen else texto


def _margen(metros, sistema):
    unidad, k = _unidad(metros, sistema)
    if unidad == "km":
        unidad, k = "m", 1.0
    x = metros / k
    return f"{numero(x, 0 if x >= 3 else 1 if x >= 0.1 else 2)} {unidad}"


def grados(valor, margen=None):
    """34,5° y, si se da el margen, «± 0,4°» detrás."""
    texto = f"{numero(valor, _decimales(margen, 1) if margen and margen < 0.1 else 1)}°"
    if margen:
        texto += f"  ± {numero(margen, 0 if margen >= 3 else 1 if margen >= 0.1 else 2)}°"
    return texto


def pixeles(valor):
    return f"{numero(valor, 0 if valor >= 10 else 1)} px"
