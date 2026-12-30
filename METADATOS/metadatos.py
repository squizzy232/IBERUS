"""Leer los metadatos escondidos en una foto: fecha, móvil, GPS y todo lo demás.

No usa internet: todo se saca del propio archivo con Pillow (y pillow-heif, para los HEIC del iPhone).
Este archivo no sabe nada de la ventana; la ventana está en interfaz.py.

Uso sin ventana: python metadatos.py foto.jpg
"""
import hashlib
import io
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

from PIL import ExifTags, Image, TiffImagePlugin

try:  # Pillow solo no abre los HEIC: con esto, sí (aquí y en la ventana)
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

# Lo que no merece la pena enseñar: datos binarios enormes sin significado y
# "punteros" internos del archivo (dicen dónde empieza cada grupo, nada más)
OCULTOS = {"MakerNote", "PrintImageMatching", "ComponentsConfiguration",
           "GPSInfo", "ExifOffset", "ExifInteroperabilityOffset", "XMLPacket"}

# De qué campo es la zona horaria de cada fecha de EXIF
ZONAS = {"DateTimeOriginal": "OffsetTimeOriginal", "DateTime": "OffsetTime"}
RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
LENGUA = "{http://www.w3.org/XML/1998/namespace}lang"

ORIENTACIONES = {1: "Normal", 2: "Espejo horizontal", 3: "Girada 180°", 4: "Espejo vertical",
                 5: "Espejo + girada 90°", 6: "Girada 90° a la derecha",
                 7: "Espejo + girada 90° a la izquierda", 8: "Girada 90° a la izquierda"}


def leer(ruta):
    """Devuelve un diccionario con todo lo que se sabe de la foto.

    {
      "archivo": {"nombre", "ruta", "tamaño", "modificado", "sha256"},
      "imagen":  {"formato", "ancho", "alto"},
      "resumen": {"fecha", "dispositivo", "software", "orientacion", "edicion"} (los que haya),
      "gps":     {"lat", "lon", "altitud"} o None,
      "todos":   [(grupo, campo, valor), ...]   todo lo encontrado, como texto
    }
    """
    ruta = Path(ruta)
    datos = {"archivo": _info_archivo(ruta), "resumen": {}, "gps": None, "todos": []}
    with Image.open(ruta) as img:
        datos["imagen"] = {"formato": img.format or ruta.suffix[1:].upper(),
                           "ancho": img.width, "alto": img.height}
        exif = img.getexif()
        base = _etiquetas(exif, ExifTags.TAGS)
        detalle = _etiquetas(exif.get_ifd(ExifTags.IFD.Exif), ExifTags.TAGS)
        gps = _etiquetas(exif.get_ifd(ExifTags.IFD.GPSInfo), ExifTags.GPSTAGS)
        # Otros textos que guardan algunos formatos (por ejemplo, PNG)
        otros = {k: v for k, v in img.info.items()
                 if isinstance(v, str) and k not in ("exif", "icc_profile", "xmp", XMP_PNG)}
        crudo = img.info.get("xmp") or img.info.get(XMP_PNG) or base.get("XMLPacket")
        # pillow-heif da los HEIC ya girados: cómo estaba de verdad lo deja aparte
        if img.info.get("original_orientation"):
            base["Orientation"] = img.info["original_orientation"]
    xmp = _leer_xmp(crudo)

    for grupo, tabla in (("General", base), ("Cámara", detalle), ("GPS", gps), ("XMP", xmp), ("Otros", otros)):
        for campo, valor in tabla.items():
            if campo not in OCULTOS:
                datos["todos"].append((grupo, campo, _texto(valor)))

    r = datos["resumen"]
    for campo, tabla in (("DateTimeOriginal", detalle), ("DateTime", base)):
        if tabla.get(campo):
            r["fecha"] = _fecha_bonita(_texto(tabla[campo]), _texto(detalle.get(ZONAS[campo], "")))
            break
    dispositivo = " ".join(_texto(base[c]).strip() for c in ("Make", "Model") if base.get(c))
    if dispositivo:
        r["dispositivo"] = dispositivo
    if base.get("Software"):
        r["software"] = _texto(base["Software"]).strip()
    if base.get("Orientation") in ORIENTACIONES:
        r["orientacion"] = ORIENTACIONES[base["Orientation"]]
    edicion = _edicion(xmp, r.get("software"))
    if edicion:
        r["edicion"] = edicion
    datos["gps"] = _coordenadas(gps)
    return datos


def _info_archivo(ruta):
    sha = hashlib.sha256()
    with open(ruta, "rb") as f:
        for trozo in iter(lambda: f.read(1 << 20), b""):
            sha.update(trozo)
    estado = ruta.stat()
    return {"nombre": ruta.name, "ruta": str(ruta.resolve()), "tamaño": estado.st_size,
            "modificado": _con_zona(datetime.fromtimestamp(estado.st_mtime).astimezone()),
            "sha256": sha.hexdigest()}


def _etiquetas(tabla, nombres):
    """{número de etiqueta: valor} -> {nombre legible: valor}."""
    return {nombres.get(clave, f"Etiqueta {clave}"): valor for clave, valor in tabla.items()}


def _texto(valor):
    """Cualquier valor de EXIF convertido en texto que se pueda leer."""
    if isinstance(valor, bytes):
        limpio = valor.rstrip(b"\0")
        if not limpio or (len(valor) <= 4 and not limpio.isascii()):
            return ", ".join(str(b) for b in valor)  # números pequeños: b"\x00" -> "0"
        try:
            texto = limpio.decode("utf-8")
            if texto.isprintable():
                return texto
        except UnicodeDecodeError:
            pass
        return f"(datos binarios, {len(valor)} bytes)"
    if isinstance(valor, TiffImagePlugin.IFDRational):
        return f"{float(valor):g}"
    if isinstance(valor, tuple):
        return ", ".join(_texto(v) for v in valor)
    return str(valor)


def _fecha_bonita(texto, zona=""):
    """"2024:05:01 10:20:30" y "+02:00" -> "01/05/2024 10:20:30 UTC+02:00" (si no se entiende,
    tal cual). Sin zona se dice: puede ser la hora de cualquier sitio."""
    try:
        bonita = datetime.strptime(texto.strip(), "%Y:%m:%d %H:%M:%S").strftime("%d/%m/%Y %H:%M:%S")
    except ValueError:
        bonita = texto
    zona = zona.strip()
    if zona == "Z":
        zona = "+00:00"
    return f"{bonita} UTC{zona}" if re.fullmatch(r"[+-]\d\d:\d\d", zona) else f"{bonita} (sin zona horaria)"


def _con_zona(fecha):
    """Una fecha con zona -> "01/05/2024 10:20:30 UTC+02:00"."""
    return f"{fecha:%d/%m/%Y %H:%M:%S} UTC{fecha.isoformat()[-6:]}"


# ---------- XMP: el XML donde los programas de edición apuntan lo que hacen ----------
XMP_PNG = "XML:com.adobe.xmp"  # cómo se llama en los PNG


def _leer_xmp(crudo):
    """{campo: valor} de un bloque XMP ("xmp:CreatorTool", "xmpMM:History[1]/stEvt:action"...).
    Si no se entiende, el bloque entero, tal cual: que se vea que está."""
    if not crudo:
        return {}
    if isinstance(crudo, str):
        crudo = crudo.encode()
    crudo = bytes(crudo).strip(b"\0 \r\n\t")
    if not crudo:
        return {}
    # Un XMP no declara tipos ni entidades: con ellas se puede colgar a quien lo lea
    if b"<!DOCTYPE" in crudo.replace(b"\0", b"") or b"<!ENTITY" in crudo.replace(b"\0", b""):
        return {"XMP": _texto(crudo)}
    prefijos, campos = {}, {}
    try:
        raiz = None
        for que, dato in ET.iterparse(io.BytesIO(crudo), events=("start-ns", "start")):
            if que == "start-ns":
                prefijos.setdefault(dato[1], dato[0])
            elif raiz is None:
                raiz = dato
        for rdf in raiz.iter(f"{RDF}RDF"):
            for descripcion in rdf.findall(f"{RDF}Description"):
                _aplanar(descripcion, "", prefijos, campos)
    except (ET.ParseError, ValueError, LookupError, RecursionError):
        return {"XMP": crudo.decode("utf-8", errors="replace")}
    return campos


def _aplanar(nodo, camino, prefijos, campos):
    """Mete en campos lo que hay en un nodo, con el camino hasta cada valor."""
    def nombre(etiqueta):
        espacio, _, corto = etiqueta[1:].rpartition("}") if etiqueta[0] == "{" else ("", "", etiqueta)
        return f"{prefijos[espacio]}:{corto}" if prefijos.get(espacio) else corto

    def poner(donde, valor):
        valor = (valor or "").strip()
        if valor:
            clave, n = donde or "XMP", 2
            while clave in campos and campos[clave] != valor:
                clave, n = f"{donde} ({n})", n + 1
            campos[clave] = valor

    def dentro(etiqueta):
        return f"{camino}/{nombre(etiqueta)}" if camino else nombre(etiqueta)

    for atributo, valor in nodo.attrib.items():
        if atributo == f"{RDF}resource":
            poner(camino, valor)
        elif not atributo.startswith(RDF) and atributo != LENGUA:
            poner(dentro(atributo), valor)
    hijos = list(nodo)
    if not hijos:
        poner(camino, nodo.text)
    for hijo in hijos:
        if hijo.tag in (f"{RDF}Seq", f"{RDF}Bag", f"{RDF}Alt"):
            elementos = hijo.findall(f"{RDF}li")
            for i, elemento in enumerate(elementos, 1):
                _aplanar(elemento, camino if len(elementos) == 1 and not (len(elemento) or elemento.attrib)
                         else f"{camino}[{i}]", prefijos, campos)
        elif hijo.tag == f"{RDF}Description":
            _aplanar(hijo, camino, prefijos, campos)
        else:
            _aplanar(hijo, dentro(hijo.tag), prefijos, campos)


def _edicion(xmp, software=None):
    """Los programas que se nombran en el XMP (menos el que ya dice EXIF) y cuántos pasos tiene
    su historial. Es lo que está escrito en la foto: no demuestra por sí solo qué se cambió."""
    programas, pasos = [], set()
    for campo, valor in xmp.items():
        paso = re.match(r"xmpMM:History\[(\d+)\]", campo)
        if paso:
            pasos.add(paso.group(1))
        if (campo == "xmp:CreatorTool" or paso and campo.endswith("stEvt:softwareAgent")) and (
                valor != software and valor not in programas):
            programas.append(valor)
    partes = [", ".join(programas)] if programas else []
    if pasos:
        partes.append(f"pasos en el historial: {len(pasos)}")
    return "  ·  ".join(partes)


def _coordenadas(gps):
    """Latitud y longitud en grados decimales (o None si la foto no tiene)."""
    try:
        lat = _grados(gps["GPSLatitude"], gps.get("GPSLatitudeRef", "N"))
        lon = _grados(gps["GPSLongitude"], gps.get("GPSLongitudeRef", "E"))
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return None  # 0,0 suele ser un GPS sin señal, no una ubicación de verdad
    altitud = gps.get("GPSAltitude")
    try:
        altitud = float(altitud) * (-1 if gps.get("GPSAltitudeRef") in (1, b"\x01") else 1)
    except (TypeError, ValueError, ZeroDivisionError):
        altitud = None
    return {"lat": lat, "lon": lon, "altitud": altitud}


def _grados(gms, referencia):
    """(grados, minutos, segundos) + "N/S/E/W" -> grados con signo."""
    g, m, s = (float(x) for x in gms)
    valor = g + m / 60 + s / 3600
    if isinstance(referencia, bytes):
        referencia = referencia.decode(errors="ignore")
    return -valor if referencia.strip().upper() in ("S", "W") else valor


def tamaño_bonito(n):
    for unidad in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unidad == "GB":
            return f"{n:.0f} {unidad}" if unidad == "bytes" else f"{n:.1f} {unidad}"
        n /= 1024


def informe(datos):
    """Texto con todos los datos, para guardarlo o pegarlo en un informe."""
    a, i, r, g = datos["archivo"], datos["imagen"], datos["resumen"], datos["gps"]
    lineas = [
        "INFORME DE METADATOS",
        f"Generado: {_con_zona(datetime.now().astimezone())}",
        "",
        f"Archivo:      {a['nombre']}",
        f"Ruta:         {a['ruta']}",
        f"Tamaño:       {tamaño_bonito(a['tamaño'])} ({a['tamaño']} bytes)",
        f"Modificado:   {a['modificado']}",
        f"SHA-256:      {a['sha256']}",
        f"Imagen:       {i['formato']}, {i['ancho']} x {i['alto']} px",
        "",
        f"Fecha foto:   {r.get('fecha', '—')}",
        f"Dispositivo:  {r.get('dispositivo', '—')}",
        f"Software:     {r.get('software', '—')}",
        f"Edición XMP:  {r.get('edicion', '—')}",
        f"Ubicación:    {formato_gps(g) if g else '—'}",
        "",
        "TODOS LOS METADATOS",
    ]
    if not datos["todos"]:
        lineas.append("(la foto no tiene metadatos)")
    for grupo, campo, valor in datos["todos"]:
        lineas.append(f"[{grupo}] {campo}: {valor}")
    return "\n".join(lineas) + "\n"


def formato_gps(g):
    texto = f"{g['lat']:.6f}, {g['lon']:.6f}"
    if g["altitud"] is not None:
        texto += f"  ·  {g['altitud']:.0f} m de altitud"
    return texto


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python metadatos.py foto.jpg")
    else:
        print(informe(leer(sys.argv[1])), end="")
