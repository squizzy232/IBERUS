import base64
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

# Colores para la terminal
VERDE = "\033[92m"
CIAN = "\033[96m"
ROJO = "\033[91m"
GRIS = "\033[90m"
NEGRITA = "\033[1m"
RESET = "\033[0m"

# Plantilla de perfil: se le añade el nombre al final
BASE_IG = "https://www.instagram.com/"
BASES = {"ig": BASE_IG, "x": "https://x.com/"}  # la de cada red


def carpeta_escritorio():
    """Devuelve la carpeta del escritorio (Escritorio, Desktop...)."""
    try:
        ruta = subprocess.run(["xdg-user-dir", "DESKTOP"],
                              capture_output=True, text=True).stdout.strip()
        if ruta and Path(ruta).is_dir():
            return Path(ruta)
    except FileNotFoundError:
        pass
    for nombre in ("Escritorio", "Desktop"):
        if (Path.home() / nombre).is_dir():
            return Path.home() / nombre
    return Path.home()


def archivo_salida(fecha, lista="mutuals"):
    """Ruta en el escritorio para guardar; nunca pisa un archivo que ya exista."""
    base = carpeta_escritorio() / f"{lista}_{fecha:%Y-%m-%d_%H-%M-%S}"
    salida, n = base.with_suffix(".txt"), 2
    while salida.exists():
        salida = Path(f"{base}_{n}.txt")
        n += 1
    return salida


def leer_entradas(ruta):
    """Abre un .har y devuelve la lista de peticiones que contiene."""
    with open(ruta, encoding="utf-8") as f:
        datos = json.load(f)
    return datos["log"]["entries"]


def cuerpo_json(entrada):
    """Devuelve la respuesta de una petición como dict, o None si no es JSON."""
    content = entrada.get("response", {}).get("content", {})
    texto = content.get("text")
    if not texto:
        return None
    # A veces la respuesta viene codificada en base64
    if content.get("encoding") == "base64":
        texto = base64.b64decode(texto).decode("utf-8", errors="replace")
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        return None


class VariasCuentas(ValueError):
    """Los HAR tienen listas de más de una cuenta: hay que decir de cuál (no se mezclan)."""

    def __init__(self, cuentas):
        super().__init__("Hay listas de varias cuentas")
        self.cuentas = cuentas  # como las da juntar()


# En X, qué lista es cada petición (el final de su dirección). Los verificados salen en su
# propia pestaña, pero también son seguidores
LISTAS_X = {"Followers": 0, "BlueVerifiedFollowers": 0, "Following": 1}


def _usuarios_x(datos):
    """Los nombres de una respuesta de X, que los trae muy adentro: cada uno es una entrada
    "user-...". Las demás (a quién seguir, los cursores) no son de la lista."""
    if isinstance(datos, list):
        for dato in datos:
            yield from _usuarios_x(dato)
    elif isinstance(datos, dict):
        if str(datos.get("entryId", "")).startswith("user-"):
            persona = datos
            for clave in ("content", "itemContent", "user_results", "result"):
                persona = persona.get(clave) if isinstance(persona, dict) else None
            for clave in ("core", "legacy"):  # según la versión de la web
                parte = persona.get(clave) if isinstance(persona, dict) else None
                nombre = parte.get("screen_name") if isinstance(parte, dict) else None
                if nombre:
                    yield nombre
                    return
            return
        for dato in datos.values():
            yield from _usuarios_x(dato)


_LISTA_IG = re.compile(r"/friendships/([^/]+)/(followers|following)(?:/|$)")


def _usuario_de(entrada, red):
    """El usuario del perfil desde el que se hizo la petición (la página en la que se estaba:
    su Referer), en minúsculas, o None. La petición solo lleva el número de la cuenta."""
    for cabecera in entrada.get("request", {}).get("headers") or ():
        if str(cabecera.get("name", "")).lower() == "referer":
            partes = urlsplit(str(cabecera.get("value", "")))
            trozos = [t for t in partes.path.split("/") if t]
            dominios = ("instagram.com",) if red == "ig" else ("x.com", "twitter.com")
            if (partes.netloc.endswith(dominios) and len(trozos) == 2
                    and trozos[1] in ("followers", "following", "verified_followers")):
                return trozos[0].lower()
    return None


def _cuenta_x(consulta):
    """El número de la cuenta en una petición de X (va en variables), o "" si no lo lleva."""
    try:
        variables = json.loads(parse_qs(consulta).get("variables", ["{}"])[0])
    except ValueError:
        return ""
    return str(variables.get("userId") or "") if isinstance(variables, dict) else ""


# Cómo está cada lista (lo decide REDES: ver valorar en REDES/mutuals_ig.py)
ESTADOS = ("completa", "incompleta", "sin_comprobar")
MARGEN = 0.02           # los que pueden faltar sin estar incompleta, como en REDES (cuentas desactivadas)
MARGEN_REDONDEO = 0.06  # ...y si el total está redondeado ("12,3 mil")


def sin_comprobar(sacados, total=None, exacto=False):
    return {"estado": "sin_comprobar", "sacados": sacados, "total": total, "exacto": exacto}


def _estado_de(entrada, sacados):
    """El estado que lleva dentro un .har de REDES, o None: en los que se guardan a mano no hay
    forma de saberlo. Si no cuadra con los nombres que trae, tampoco vale."""
    dato = entrada.get("_iberus")
    if not isinstance(dato, dict) or dato.get("estado") not in ESTADOS or dato.get("sacados") != sacados:
        return None
    total = dato.get("total")
    total = total if type(total) is int and total >= 0 else None
    exacto = total is not None and dato.get("exacto") is True
    if dato["estado"] == "completa" and not exacto:
        return None  # sin total no se ha podido comprobar
    return {"estado": dato["estado"], "sacados": sacados, "total": total, "exacto": exacto}


def _una(nombres=()):
    return {"nombres": set(nombres), "seguidores": set(), "seguidos": set(),
            "partes": {"seguidores": [], "seguidos": []}}


def extraer_cuentas(ruta):
    """Las listas de un HAR, sin mezclar cuentas: {red: {cuenta: {"nombres": posibles usuarios,
    "seguidores": set, "seguidos": set, "partes": {lista: [su estado o None, ...]}}}}. La cuenta es la de la petición: su número (o su
    usuario, en los HAR que hace REDES), o "" si no se sabe."""
    redes = {"ig": {}, "x": {}}
    for entrada in leer_entradas(ruta):
        partes = urlsplit(entrada.get("request", {}).get("url", ""))
        operacion = partes.path.rsplit("/", 1)[-1]
        ig = _LISTA_IG.search(partes.path)
        if ig:
            red, cuenta, cual = "ig", ig[1], 0 if ig[2] == "followers" else 1
            datos = cuerpo_json(entrada)
            nombres = [u.get("username") for u in datos.get("users", [])] if isinstance(datos, dict) else []
        elif "/graphql/" in partes.path and operacion in LISTAS_X and (
                partes.netloc.endswith(("x.com", "twitter.com"))):
            red, cuenta, cual = "x", _cuenta_x(partes.query), LISTAS_X[operacion]
            nombres = _usuarios_x(cuerpo_json(entrada))
        else:
            continue
        nombres = {n for n in nombres if n}
        if not nombres:
            continue  # una página vacía o rota no dice nada
        suya = redes[red].setdefault(cuenta, _una())
        lista = "seguidos" if cual else "seguidores"
        suya[lista].update(nombres)
        estado, partes = _estado_de(entrada, len(nombres)), suya["partes"][lista]
        if estado is not None or None not in partes:  # las páginas de uno a mano, todas una
            partes.append(estado)
        usuario = _usuario_de(entrada, red) or (cuenta.lower() if cuenta and not cuenta.isdigit() else None)
        if usuario:
            suya["nombres"].add(usuario)
    return redes


def juntar(partes):
    """Une las cuentas de varios HAR (de una red): {cuenta: {"nombre", "seguidores", "seguidos",
    "estados": {lista: su estado}}}.
    Dos números distintos nunca se juntan. Una cuenta que solo se conoce por su usuario va con
    el número que tenga ese mismo usuario, si es uno solo."""
    todas = {}
    for cuentas in partes:
        for cuenta, suya in cuentas.items():
            _sumar(todas.setdefault(cuenta, _una()), suya)
    # Un usuario que sale en dos números no sirve para saber de quién es ninguno
    de_quien = {}
    for cuenta, una in todas.items():
        if cuenta.isdigit():
            for nombre in una["nombres"]:
                de_quien.setdefault(nombre, set()).add(cuenta)
    for cuenta in [c for c in todas if c and not c.isdigit()]:
        numeros = de_quien.get(cuenta.lower(), ())
        if len(numeros) == 1:
            _sumar(todas[next(iter(numeros))], todas.pop(cuenta))
    juntas = {}
    for cuenta, una in todas.items():
        claros = [n for n in una["nombres"] if len(de_quien.get(n, ())) < 2]
        juntas[cuenta] = {"nombre": claros[0] if len(claros) == 1 else None,
                          "seguidores": una["seguidores"], "seguidos": una["seguidos"],
                          "estados": {lista: _valorar(una["partes"][lista], len(una[lista]))
                                      for lista in ("seguidores", "seguidos")}}
    return juntas


def _sumar(una, otra):
    for que in ("nombres", "seguidores", "seguidos"):
        una[que] |= otra[que]
    for lista, partes in otra["partes"].items():
        una["partes"][lista] += partes


def _valorar(partes, sacados):
    """El estado de una lista. De un solo .har, el suyo. De varios, el que diga el total para todos
    juntos: que uno esté completo no basta, porque los demás pueden ser de otro día y traer a
    gente que ya no está. sacados: los nombres distintos que hay entre todos."""
    if len(partes) == 1:
        return partes[0] or sin_comprobar(sacados)
    sabidas = [p for p in partes if p]
    cortadas = bool(partes) and all(p and p["estado"] == "incompleta" for p in partes)
    totales = {p["total"] for p in sabidas if p["exacto"]}
    if not totales:
        redondos = [p["total"] for p in sabidas if p["total"] is not None]
        total = max(redondos, default=None)
        falta = total is not None and total - sacados > total * MARGEN_REDONDEO
        return {**sin_comprobar(sacados, total), "estado": "incompleta" if falta or cortadas else "sin_comprobar"}
    total = max(totales)
    margen = max(1, total * MARGEN)
    if total - sacados > margen or cortadas and sacados < total:
        estado = "incompleta"
    elif len(totales) == 1 and (sacados == total or sacados < total and any(
            p["estado"] == "completa" for p in sabidas)):
        estado = "completa"
    else:  # faltan unos pocos, el perfil ha cambiado de uno a otro, o hay más nombres de los que tiene
        estado = "sin_comprobar"
    return {"estado": estado, "sacados": sacados, "total": total, "exacto": True}


def texto_estado(lista, estado):
    """Una línea que dice cómo está esa lista ("seguidores" o "seguidos")."""
    nombre, sacados, total = lista.capitalize(), estado["sacados"], estado["total"]
    de = "" if total is None else f" de {total}" if estado["exacto"] else f" de unos {total}"
    if estado["estado"] == "completa":
        return f"✔ {nombre} completos: {sacados}{de}"
    if estado["estado"] == "incompleta":
        return f"⚠ {nombre} incompletos: {sacados}{de or ', la lista dejó de cargar'}"
    return f"? {nombre} sin comprobar: {sacados}{de}"


def rotulo(cuenta, datos):
    """Cómo se llama una cuenta para quien la ve: su @usuario o, si no se sabe, su número."""
    return f"@{datos['nombre']}" if datos["nombre"] else cuenta or "?"


def extraer_listas(rutas, cuenta=None):
    """Seguidores y seguidos de Instagram de esos HAR. Si son de varias cuentas, hay que decir
    cuál (su usuario o su número); si no, VariasCuentas."""
    cuentas = juntar(extraer_cuentas(ruta)["ig"] for ruta in rutas)
    if cuenta is not None:
        cuenta = cuenta.lstrip("@").lower()
        cuentas = {c: d for c, d in cuentas.items() if cuenta in (c.lower(), d["nombre"])}
    if len(cuentas) > 1:
        raise VariasCuentas(cuentas)
    for datos in cuentas.values():
        return datos["seguidores"], datos["seguidos"]
    return set(), set()


def main():
    # Uso: python Funciones.py seguidores.har seguidos.har
    if len(sys.argv) < 2:
        print("Uso: python Funciones.py archivo1.har [archivo2.har] [--cuenta usuario]")
        return

    argumentos, cuenta = sys.argv[1:], None
    if "--cuenta" in argumentos:
        n = argumentos.index("--cuenta")
        cuenta = argumentos[n + 1] if n + 1 < len(argumentos) else None
        del argumentos[n:n + 2]
    rutas = [Path(r) for r in argumentos]
    for ruta in rutas:
        if not ruta.is_file():
            print(f"No encuentro el archivo: {ruta}")
            return

    try:
        seguidores, seguidos = extraer_listas(rutas, cuenta)
    except VariasCuentas as error:
        print(f"{ROJO}Hay listas de varias cuentas{RESET} y no se pueden mezclar. Di cuál con --cuenta:")
        for c, datos in error.cuentas.items():
            print(f"  {rotulo(c, datos)}  ({len(datos['seguidores'])} seguidores, "
                  f"{len(datos['seguidos'])} seguidos)")
        return
    except (json.JSONDecodeError, KeyError, UnicodeDecodeError):
        print(f"{ROJO}No es un HAR válido.{RESET} Vuelve a guardarlo desde "
              "las DevTools (Red → Guardar todo como HAR).")
        return

    if not seguidores or not seguidos:
        print(f"{ROJO}Falta una de las dos listas.{RESET} Abre Seguidores y "
              "Seguidos y baja hasta el final antes de guardar el HAR.")
        return

    # Mutuals = los que están en las dos listas
    mutuals = sorted(seguidores & seguidos, key=str.lower)

    # Resumen en la terminal, con colores
    linea = "─" * 34
    print(f"\n{NEGRITA}{CIAN}  MUTUALS DE INSTAGRAM{RESET}")
    print(f"{GRIS}{linea}{RESET}")
    print(f"  Seguidores  {NEGRITA}{len(seguidores):>6}{RESET}")
    print(f"  Seguidos    {NEGRITA}{len(seguidos):>6}{RESET}")
    print(f"  Mutuals     {NEGRITA}{VERDE}{len(mutuals):>6}{RESET}")
    print(f"{GRIS}{linea}{RESET}")
    ancho = max((len(n) for n in mutuals), default=0) + 1  # para alinear las URLs
    for i, nombre in enumerate(mutuals, 1):
        usuario = f"@{nombre}"
        print(f"  {GRIS}{i:>3}.{RESET} {usuario:<{ancho}}  "
              f"{CIAN}{BASE_IG}{nombre}/{RESET}")

    # Archivo bonito en el escritorio
    fecha = datetime.now()
    texto = [
        "MUTUALS DE INSTAGRAM",
        f"Generado el {fecha:%d/%m/%Y a las %H:%M}",
        "=" * 34,
        f"Seguidores: {len(seguidores)}",
        f"Seguidos:   {len(seguidos)}",
        f"Mutuals:    {len(mutuals)}",
        "=" * 34,
        "",
    ]
    for i, nombre in enumerate(mutuals, 1):
        usuario = f"@{nombre}"
        texto.append(f"{i:>3}. {usuario:<{ancho}}  {BASE_IG}{nombre}/")

    salida = archivo_salida(fecha)
    salida.write_text("\n".join(texto) + "\n", encoding="utf-8")

    print(f"{GRIS}{linea}{RESET}")
    print(f"  {VERDE}✔ Guardado en:{RESET} {salida}\n")


if __name__ == "__main__":
    main()
