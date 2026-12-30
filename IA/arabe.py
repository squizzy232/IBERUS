"""Árabe para Tk: en Linux, Tk pinta las letras sueltas y de izquierda a derecha. Aquí se
le da el texto ya hecho: cada letra con su forma (unida a las de al lado), en el orden en
que se ve, y las líneas partidas antes de darles la vuelta.

pintar(texto) es solo para lo que se enseña con Tk; lo que se guarda, se copia o va a una
web se queda como está. Este archivo es igual en todos los proyectos (ver idioma.py).
"""
import re
import sys
import unicodedata

HACE_FALTA = sys.platform not in ("win32", "darwin")  # allí Tk ya lo hace bien


def _cargar_formas():
    """letra -> {"isolated", "final", "initial", "medial"}: sus formas, según Unicode; y las
    de lam + alef, que se escriben juntas."""
    formas, ligaduras = {}, {}
    for codigo in (*range(0xFB50, 0xFBFF), *range(0xFE80, 0xFEFD)):
        partes = unicodedata.decomposition(chr(codigo)).split()
        if not partes or partes[0][0] != "<":
            continue
        cual, letras = partes[0][1:-1], "".join(chr(int(p, 16)) for p in partes[1:])
        destino = formas if len(letras) == 1 else ligaduras if codigo >= 0xFEF5 else None
        if destino is not None:
            destino.setdefault(letras, {})[cual] = chr(codigo)
    return formas, ligaduras


_FORMAS, _LIGADURAS = _cargar_formas()
_LETRA = re.compile("[\u0620-\u064a\u066e-\u06d3]")
_VOCALES = re.compile("[\u064b-\u0652\u0670]")  # los signos de encima: no se ponen
_PAREJAS = {"(": ")", "[": "]", "{": "}", "«": "»", "<": ">"}
_ESPEJO = {**_PAREJAS, **{b: a for a, b in _PAREJAS.items()}}


def tiene(texto):
    return bool(_LETRA.search(texto))


def _unir(texto):
    """Cada letra, con la forma que le toca según las de al lado."""
    letras, i = [], 0
    while i < len(texto):
        if texto[i:i + 2] in _LIGADURAS:
            letras.append((texto[i], _LIGADURAS[texto[i:i + 2]]))
            i += 2
        else:
            letras.append((texto[i], _FORMAS.get(texto[i])))
            i += 1

    def sigue(n):  # ¿se une con la siguiente?
        if not 0 <= n < len(letras) - 1:
            return False
        una, otra = letras[n][1], letras[n + 1][1]
        una_sigue = letras[n][0] == "ـ" or bool(una) and "initial" in una
        otra_admite = letras[n + 1][0] == "ـ" or bool(otra) and "final" in otra
        return una_sigue and otra_admite

    salida = []
    for n, (letra, formas) in enumerate(letras):
        if formas:
            antes, despues = sigue(n - 1), sigue(n)
            cual = ("medial" if antes and despues else "final" if antes
                    else "initial" if despues else "isolated")
            letra = formas.get(cual) or formas.get("isolated", letra)
        salida.append(letra)
    return "".join(salida)


def _ordenar(linea):
    """La línea, ya en el orden en que se ve. Lo escrito en letras latinas y los números
    siguen de izquierda a derecha, también si van varios seguidos («1,5 m», «IMG 2.jpg»)."""
    def clase(c):
        if "\ufb50" <= c <= "\ufefc" or _LETRA.match(c) or c in "·،؛؟":
            return "R"
        return "L" if c.isalnum() else ""
    clases = [clase(c) for c in linea]
    n = len(linea)
    # Los signos pegados a algo latino van con ello: @usuario, /ruta, -5, 25 %, 90°
    for i in range(n - 1, -1, -1):
        if not clases[i] and linea[i] in "@#/~-+±.$" and i + 1 < n and clases[i + 1] == "L" and (
                i == 0 or linea[i - 1].isspace() or linea[i - 1] in "@#/~-+±.$([{«\""):
            clases[i] = "L"
    for i in range(1, n):
        if not clases[i] and linea[i] in "%°²/" and clases[i - 1] == "L":
            clases[i] = "L"
    # Los paréntesis, los dos hacia el mismo lado
    abiertos = []
    for i, c in enumerate(linea):
        if c in _PAREJAS:
            abiertos.append(i)
        elif abiertos and c == _PAREJAS[linea[abiertos[-1]]]:
            a = abiertos.pop()
            antes = next((k for k in reversed(clases[:a]) if k), "R")
            clases[a] = clases[i] = "R" if "R" in clases[a:i] else antes
    # Lo demás (espacios, comas...): latino solo si lo tiene a los dos lados
    i = 0
    while i < n:
        if clases[i]:
            i += 1
            continue
        fin = i
        while fin < n and not clases[fin]:
            fin += 1
        lado = "L" if i > 0 and fin < n and clases[i - 1] == clases[fin] == "L" else "R"
        clases[i:fin] = [lado] * (fin - i)
        i = fin
    trozos, i = [], 0
    while i < n:
        fin = i
        while fin < n and clases[fin] == clases[i]:
            fin += 1
        trozo = linea[i:fin]
        if clases[i] == "R":
            trozo = "".join(_ESPEJO.get(c, c) for c in reversed(trozo))
            trozo = re.sub("(\ufe0f)(.)", r"\2\1", trozo)  # el de «en color», tras su emoji
        trozos.append(trozo)
        i = fin
    return "".join(reversed(trozos))


def _linea(linea):
    return _ordenar(_unir(_VOCALES.sub("", linea))) if tiene(linea) else linea


def pintar(texto, ancho=0, medir=None):
    """El texto como hay que dárselo a Tk. Con ancho (y medir(texto) -> píxeles), partido en
    líneas que quepan: si las partiera Tk, el principio saldría abajo."""
    if not HACE_FALTA or not isinstance(texto, str) or not tiene(texto):
        return texto
    lineas = []
    for linea in texto.split("\n"):
        if ancho > 0 and medir is not None and tiene(linea):
            actual = ""
            for palabra in re.findall(r"\s*\S+", linea):
                if actual and medir(_linea(actual + palabra)) > ancho:
                    lineas.append(_linea(actual))
                    palabra = palabra.lstrip()
                    actual = palabra
                else:
                    actual += palabra
            lineas.append(_linea(actual))
        else:
            lineas.append(_linea(linea))
    return "\n".join(lineas)
