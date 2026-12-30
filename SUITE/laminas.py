"""Los textos del tutorial (ver tutorial.py), con el neón de los botones: en líneas que llenan justo
el hueco que hay hasta la calavera, y las páginas de las explicaciones, con su imagen y sus números."""
import json
import math
import re
import subprocess
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

AQUI = Path(__file__).resolve().parent
LETRA = AQUI / "fuentes" / "Tomorrow-SemiBold.ttf"
# En los idiomas que esa no tiene
LETRAS = {"ru": ("/usr/share/fonts/TTF/DejaVuSansCondensed-Bold.ttf", "DejaVu Sans Condensed:bold:lang=ru"),
          "ar": ("/usr/share/fonts/noto/NotoKufiArabic-Bold.ttf", "Noto Kufi Arabic:bold:lang=ar")}


def _letra_de(idioma):
    """Dónde está la de ese idioma. En cada Linux van en un sitio: si no, la que diga fontconfig."""
    if idioma not in LETRAS:
        return str(LETRA)
    archivo, pide = LETRAS[idioma]
    if not Path(archivo).is_file():
        try:
            archivo = subprocess.run(["fc-match", "-f", "%{file}", pide], capture_output=True, text=True,
                                     timeout=10).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    LETRAS[idioma] = archivo, pide
    return archivo


LINEA = 1.4            # de una línea a otra, en letras
ENTRE_PARRAFOS = 0.3   # lo que se separan los párrafos, en líneas
ENTRE_PALABRAS = 6     # al estirar una línea, cuánto más se abren los espacios que las letras
ESTIRAR = 0.12         # lo que se estira una línea para llenar su hueco, como mucho (partes de él)
SANGRIA = 2.0          # de los párrafos con número, en letras
NOTA_AIRE = 0.45       # lo que sobresale el cuadro negro del párrafo de abajo, en letras
CUADRO = 1.5           # el lado del cuadro negro de los números, en letras
FINO = 3               # se dibuja más grande y se reduce: así cada letra cae en su sitio exacto
# El neón de los letreros: (color, desenfoque para una letra de 185)
NEON = (("#7A1FFF", 22), ("#7A1FFF", 13), ("#B026FF", 6), ("#B026FF", 2))
TITULO = 30            # el título de la página, a la altura de ventana de referencia
TEXTO, TEXTO_MINIMO = 22, 17  # el texto: antes de bajar de aquí, se encoge la imagen
IMAGEN_ALTO = 0.62     # lo que ocupa la imagen del alto, como mucho


def _neon(mascara, tamano):
    """Lo que hay en la máscara, en blanco y con su brillo."""
    imagen = Image.new("RGBA", mascara.size)
    for color, desenfoque in (*NEON, ("#FFFFFF", 0)):
        capa = Image.new("RGBA", mascara.size, color)
        capa.putalpha(mascara.filter(ImageFilter.GaussianBlur(desenfoque * tamano / 185))
                      if desenfoque else mascara)
        imagen.alpha_composite(capa)
    return imagen


@lru_cache(maxsize=64)
def rotulo(texto, tamano):
    """Una línea suelta, sin aire alrededor (aparte del brillo). Todas igual de altas."""
    letra = _letra("", tamano * FINO)
    aire = round(tamano * 0.35)
    ancho, alto = round(letra.getlength(texto) / FINO) + 2 * aire, round(tamano * 1.3) + 2 * aire
    mascara = Image.new("L", (ancho * FINO, alto * FINO))
    ImageDraw.Draw(mascara).text((ancho * FINO / 2, alto * FINO / 2), texto, font=letra, fill=255, anchor="mm")
    return _neon(mascara.resize((ancho, alto), Image.LANCZOS), tamano)


@lru_cache(maxsize=16)
def flecha(alto, hacia):
    """La punta de pasar página: hacia -1 (atrás) o 1."""
    lado = round(alto * 1.6)
    c, r = lado * FINO / 2, alto * FINO / 2
    mascara = Image.new("L", (lado * FINO, lado * FINO))
    ImageDraw.Draw(mascara).polygon([(c + hacia * r * 0.8, c), (c - hacia * r * 0.7, c - r), (c - hacia * r * 0.7, c + r)],
                                    fill=255)
    return _neon(mascara.resize((lado, lado), Image.LANCZOS), alto * 1.4)


def partir(medidas, espacio, cabe, lineas):
    """Reparte un párrafo en líneas de modo que queden todas lo más llenas posible (y no solo
    cada una lo que pueda, que deja cortas a las siguientes). medidas: el ancho de cada palabra;
    cabe[n]: el de la línea n; lineas: cuántas puede haber. Devuelve dónde empieza cada línea y
    dónde acaba la última, o None si no cabe."""
    total = len(medidas)
    mejor = {(0, 0): (0, None)}  # (palabras puestas, líneas) -> (lo que falta por llenar, de dónde)
    finales = []
    for n in range(lineas):
        for i in [i for i, m in mejor if m == n and i < total]:
            falta, largo = mejor[i, n][0], -espacio
            for j in range(i, total):
                largo += espacio + medidas[j]
                if largo > cabe[n]:
                    break
                hueco = 0 if j + 1 == total else (1 - largo / cabe[n]) ** 2
                clave = (j + 1, n + 1)
                if clave not in mejor or falta + hueco < mejor[clave][0]:
                    mejor[clave] = (falta + hueco, i)
        if (total, n + 1) in mejor:
            finales.append((mejor[total, n + 1][0], n + 1))
    if not finales:
        return None
    n = min(finales)[1]
    cortes = [total]
    while n:
        cortes.append(mejor[cortes[-1], n][1])
        n -= 1
    return cortes[::-1]


@lru_cache(maxsize=64)
def _letra(idioma, tamano):
    try:
        return ImageFont.truetype(_letra_de(idioma), tamano)
    except OSError:
        return ImageFont.truetype(str(LETRA), tamano)


def _trozos(palabra, idioma):
    """Una palabra, en trozos [(texto, idioma de su letra)]. En árabe, lo que va en letra latina
    (Instagram, .har, F12) no está en la suya: con la de siempre, y su puntuación aparte."""
    if idioma != "ar":
        return [(palabra, idioma)]
    return [(trozo, "ar" if ARABE.search(trozo) else "") for trozo in TROZOS_AR.findall(palabra)]


ARABE = re.compile("[\u0600-\u06ff]")
TROZOS_AR = re.compile(r"[\u0600-\u06ff]+|[^\u0600-\u06ff]+?(?=[.:!]?$|[\u0600-\u06ff])|[.:!]$")


def _palabras(texto, idioma):
    """Las de un párrafo. En árabe, las latinas seguidas (Claude Code) van juntas, como una sola:
    de una en una, de derecha a izquierda, saldrían al revés."""
    palabras = []
    for palabra in texto.split():
        latina = idioma == "ar" and bool(LATINA.fullmatch(palabra))
        if latina and palabras and LATINA.fullmatch(palabras[-1].split()[-1]):
            palabras[-1] += " " + palabra
        else:
            palabras.append(palabra)
    return palabras


LATINA = re.compile(r"[A-Za-z][^\u0600-\u06ff]*")


def _mide(palabra, idioma, tamano):
    return sum(_letra(suya, tamano).getlength(trozo) for trozo, suya in _trozos(palabra, idioma))


@lru_cache(maxsize=2000)
def _medida(palabra, idioma):
    return _mide(palabra, idioma, 200) / 200


def repartir(parrafos, tamano, desde, alto, ancho, idioma="es"):
    """Dónde va cada línea: [(y, x, lo que hay para ella, palabras, si es la última de su párrafo)],
    los números [(y, número)] y dónde acaba todo. parrafos: (número o None, texto). None: no cabe.
    ancho(y1, y2): lo que hay libre entre esas alturas."""
    paso, espacio = tamano * LINEA, _letra(idioma, 200).getlength(" ") / 200 * tamano
    lineas, numeros, y = [], [], desde
    for numero, texto in parrafos:
        palabras = _palabras(texto, idioma)
        x = tamano * SANGRIA if numero else 0
        cuantas = math.floor((alto - y - tamano * 1.2) / paso) + 1
        cabe = [ancho(y + n * paso, y + n * paso + tamano * 1.2) - x for n in range(max(0, cuantas))]
        cortes = partir([_medida(p, idioma) * tamano for p in palabras], espacio, cabe, len(cabe))
        if cortes is None:
            return None
        if numero:
            numeros.append((y, numero))
        for n, (a, b) in enumerate(zip(cortes, cortes[1:])):
            lineas.append((y + n * paso, x, cabe[n], palabras[a:b], b == len(palabras)))
        y += (len(cortes) - 1 + ENTRE_PARRAFOS) * paso
    return lineas, numeros, y


def _escribir_arabe(pintar, lineas, tamano, aire, borde):
    """De derecha a izquierda, desde borde, y palabra a palabra: sus letras van unidas."""
    grande = tamano * FINO
    for y, x0, cabe, palabras, ultima in lineas:
        medidas = [_mide(p, "ar", grande) for p in palabras]
        hueco = _letra("ar", grande).getlength(" ")
        sobra = cabe * FINO - sum(medidas) - hueco * (len(palabras) - 1)
        if len(palabras) > 1 and sobra <= ESTIRAR * cabe * FINO:
            hueco += sobra / (len(palabras) - 1)
        x = (aire + borde - x0) * FINO
        base = (aire + y) * FINO + grande
        for palabra, medida in zip(palabras, medidas):
            suya = x
            for trozo, cual in _trozos(palabra, "ar"):
                letra = _letra(cual, grande)
                suya -= letra.getlength(trozo)
                pintar.text((suya, base), trozo, font=letra, fill=255, anchor="ls",
                            direction="rtl" if cual else "ltr")
            x -= medida + hueco


def _escribir(pintar, lineas, tamano, aire, idioma):
    letra = _letra(idioma, tamano * FINO)
    for y, x0, cabe, palabras, ultima in lineas:
        frase = " ".join(palabras)
        sobra = cabe * FINO - letra.getlength(frase)
        # Lo que falta para llenarla, repartido: un poco entre las letras y más entre las palabras
        partes = len(frase) - 1 + ENTRE_PALABRAS * frase.count(" ")
        poco = sobra / partes if partes and sobra <= ESTIRAR * cabe * FINO else 0
        corrido = 0
        for k, signo in enumerate(frase):
            x = letra.getlength(frase[:k + 1]) - letra.getlength(signo) + corrido
            if signo != " ":
                pintar.text(((aire + x0) * FINO + x, (aire + y) * FINO), signo, font=letra, fill=255)
            corrido += poco * (1 + ENTRE_PALABRAS * (signo == " "))


def _numero(n, tamano):
    """En su cuadro negro, como los botones y los de las flechas de las imágenes."""
    lado = round(tamano * CUADRO)
    mascara = Image.new("L", (lado * FINO, lado * FINO))
    ImageDraw.Draw(mascara).text((lado * FINO / 2, lado * FINO / 2), str(n), font=_letra("", tamano * 1.1 * FINO),
                                 fill=255, anchor="mm")
    imagen = Image.new("RGBA", (lado, lado), "#000000")
    imagen.alpha_composite(_neon(mascara.resize((lado, lado), Image.LANCZOS), tamano * 1.5))
    return imagen


def pagina(que, idioma, escala, alto, ancho):
    """Una página de ayuda_textos.py en ese hueco: su título, su imagen y sus puntos. Devuelve la
    imagen de todo, lo que sobresale el brillo por cada lado, y los trozos que tienen que ser
    opacos (los marcos de las capturas y los números), en píxeles desde la esquina del hueco."""
    borde = None
    if idioma == "ar":  # empieza por la derecha: que ese borde sea recto, y no el del círculo
        borde = min(ancho(y, y + 1) for y in range(0, round(alto), 4))
        ancho = lambda _y1, _y2: borde  # noqa: E731
    titulo = TITULO * escala
    while not (arriba := repartir([(None, que["titulo"])], titulo, 0, titulo * 1.6, ancho, idioma)):
        titulo -= 0.5
    lamina = Image.open(AQUI / "ayuda" / f"{que['imagen']}_{idioma}.png").convert("RGBA")
    antes = [(None, que["antes"])] if que.get("antes") else []
    despues = [*enumerate(que["puntos"], que.get("desde", 1))]

    def probar(letra, parte):
        """Con esa letra, y la imagen a esa parte de lo que podría ocupar: dónde va todo, o None."""
        primero = repartir(antes, letra, titulo * 1.75, alto, ancho, idioma)
        if primero is None:
            return None
        y = primero[2] + letra * 0.2
        w = min(lamina.width / 2 * 1.1 * escala, lamina.width * IMAGEN_ALTO * alto / lamina.height) * parte
        for _ in range(6):  # lo que cabe a lo ancho depende de hasta dónde baje
            w = min(w, ancho(y, min(alto, y + w * lamina.height / lamina.width)))
        h = w * lamina.height / lamina.width
        segundo = repartir(despues, letra, y + h + letra * 0.35, alto, ancho, idioma)
        if segundo is None:
            return None
        nota = [], [], 0
        if que.get("despues"):  # con sitio para su cuadro
            desde, hasta = segundo[2] + letra * (0.2 + NOTA_AIRE), 0
            for _ in range(4):  # recto: todas sus líneas, con lo que haya libre en la más estrecha
                recto = min(ancho(desde - letra, desde), ancho(desde, max(desde + letra, hasta)))
                recto -= letra * (NOTA_AIRE + 0.25)
                nota = repartir([(None, que["despues"])], letra, desde, alto - letra * NOTA_AIRE,
                                lambda _y1, _y2: recto, idioma)
                if nota is None:
                    return None
                if nota[2] <= hasta:
                    break
                hasta = nota[2]
        return primero, segundo, nota, ((ancho(y, y + h) - w) / 2, y, w, h)

    puesto = None
    for minimo in (TEXTO_MINIMO, 12, 8):  # si no cabe ni con la imagen encogida, la letra más pequeña
        for parte in (1, 0.93, 0.86, 0.8, 0.74, 0.68, 0.62):
            letra = TEXTO * escala
            while letra >= minimo * escala and not (puesto := probar(letra, parte)):
                letra -= 0.5 * escala
            if puesto:
                break
        if puesto:
            break
    aire = round(titulo * 0.4)
    if not puesto:
        return _montar([(arriba[0], titulo)], [], titulo, aire, alto, ancho, idioma, borde)[0], aire, []
    primero, segundo, nota, (x, y, w, h) = puesto
    imagen, cuadros = _montar([(arriba[0], titulo), (primero[0] + segundo[0], letra)], segundo[1], letra, aire,
                              alto, ancho, idioma, borde, nota[0])
    imagen.alpha_composite(lamina.resize((round(w), round(h)), Image.LANCZOS), (round(x) + aire, round(y) + aire))
    marcos = json.loads((AQUI / "ayuda" / "marcos.json").read_text())[f"{que['imagen']}_{idioma}"]
    return imagen, aire, [(x + x1 * w, y + y1 * h, x + x2 * w, y + y2 * h) for x1, y1, x2, y2 in marcos] + cuadros


def _montar(textos, numeros, tamano, aire, alto, ancho, idioma="es", borde=None, nota=()):
    """textos: [(líneas, tamaño de letra)]; numeros: los de los puntos, con letra de ese tamaño.
    borde: por dónde empieza el texto, si es de derecha a izquierda. nota: las líneas del
    párrafo que va en un cuadro negro. Devuelve la imagen y sus cuadros: los de los números y ese."""
    medida = round(max(ancho(0, 1), ancho(alto - 1, alto))) + 2 * aire, round(alto) + 2 * aire
    mascara = Image.new("L", (medida[0] * FINO, medida[1] * FINO))
    pintar = ImageDraw.Draw(mascara)
    for lineas, suyo in [*textos, (nota, tamano)]:
        if borde is None:
            _escribir(pintar, lineas, suyo, aire, idioma)
        else:
            _escribir_arabe(pintar, lineas, suyo, aire, borde)
    imagen = _neon(mascara.resize(medida, Image.LANCZOS), tamano)
    cuadros = []
    if nota:
        # Tan ancho como su línea más larga (las que se estiran llegan hasta el final)
        largo = 0
        for _y, _x, cabe, palabras, _u in nota:
            suyo = sum(_medida(p, idioma) for p in palabras) * tamano
            suyo += _letra(idioma, 200).getlength(" ") / 200 * tamano * (len(palabras) - 1)
            largo = max(largo, cabe if cabe - suyo <= ESTIRAR * cabe else suyo)
        margen = min(aire, tamano * NOTA_AIRE)
        x1, x2 = (-margen, largo + margen) if borde is None else (borde - NOTA_AIRE * tamano - largo, borde + margen)
        caja = [round(v) for v in (x1, nota[0][0] - tamano * NOTA_AIRE * 0.8,
                                   x2, nota[-1][0] + tamano * (1.2 + NOTA_AIRE * 0.8))]
        fondo = Image.new("RGBA", imagen.size)
        ImageDraw.Draw(fondo).rectangle([v + aire for v in caja], fill="#000000")
        fondo.alpha_composite(imagen)
        imagen = fondo
        cuadros.append(tuple(caja))
    for y, n in numeros:
        cuadro = _numero(n, tamano)
        x = 0 if borde is None else round(borde) - cuadro.width
        y = round(y + tamano * 0.66 - cuadro.height / 2)
        imagen.paste(cuadro, (aire + x, aire + y))
        cuadros.append((x, y, x + cuadro.width, y + cuadro.height))
    return imagen, cuadros
