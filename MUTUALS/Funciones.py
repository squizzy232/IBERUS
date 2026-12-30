import base64
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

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


def extraer_listas(rutas):
    """Recorre los HAR y separa los usuarios en seguidores y seguidos."""
    seguidores = set()
    seguidos = set()
    for ruta in rutas:
        for entrada in leer_entradas(ruta):
            url = entrada.get("request", {}).get("url", "")
            if "/friendships/" not in url:
                continue
            if "/followers" in url:
                destino = seguidores
            elif "/following" in url:
                destino = seguidos
            else:
                continue
            datos = cuerpo_json(entrada)
            if not isinstance(datos, dict):
                continue
            for usuario in datos.get("users", []):
                nombre = usuario.get("username")
                if nombre:
                    destino.add(nombre)
    return seguidores, seguidos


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


def extraer_de_todas(ruta):
    """Las listas de un HAR, de la red que sean: {red: (seguidores, seguidos)}."""
    listas = {"ig": extraer_listas([ruta]), "x": (set(), set())}
    for entrada in leer_entradas(ruta):
        partes = urlsplit(entrada.get("request", {}).get("url", ""))
        operacion = partes.path.rsplit("/", 1)[-1]
        if "/graphql/" in partes.path and operacion in LISTAS_X and (
                partes.netloc.endswith(("x.com", "twitter.com"))):
            listas["x"][LISTAS_X[operacion]].update(_usuarios_x(cuerpo_json(entrada)))
    return listas


def main():
    # Uso: python "mutuals,mio.py" seguidores.har seguidos.har
    if len(sys.argv) < 2:
        print('Uso: python "mutuals,mio.py" archivo1.har [archivo2.har]')
        return

    rutas = [Path(r) for r in sys.argv[1:]]
    for ruta in rutas:
        if not ruta.is_file():
            print(f"No encuentro el archivo: {ruta}")
            return

    try:
        seguidores, seguidos = extraer_listas(rutas)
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
