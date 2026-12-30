"""Leer los metadatos escondidos en una foto: fecha, móvil, GPS y todo lo demás.

No usa internet: todo se saca del propio archivo con Pillow.
Este archivo no sabe nada de la ventana; la ventana está en interfaz.py.

Uso sin ventana: python metadatos.py foto.jpg
"""
import hashlib
import sys
from datetime import datetime
from pathlib import Path

from PIL import ExifTags, Image, TiffImagePlugin

# Lo que no merece la pena enseñar: datos binarios enormes sin significado y
# "punteros" internos del archivo (dicen dónde empieza cada grupo, nada más)
OCULTOS = {"MakerNote", "PrintImageMatching", "ComponentsConfiguration",
           "GPSInfo", "ExifOffset", "ExifInteroperabilityOffset"}

ORIENTACIONES = {1: "Normal", 2: "Espejo horizontal", 3: "Girada 180°", 4: "Espejo vertical",
                 5: "Espejo + girada 90°", 6: "Girada 90° a la derecha",
                 7: "Espejo + girada 90° a la izquierda", 8: "Girada 90° a la izquierda"}


def leer(ruta):
    """Devuelve un diccionario con todo lo que se sabe de la foto.

    {
      "archivo": {"nombre", "ruta", "tamaño", "modificado", "sha256"},
      "imagen":  {"formato", "ancho", "alto"},
      "resumen": {"fecha", "dispositivo", "software", "orientacion"} (los que haya),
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
                 if isinstance(v, str) and k not in ("exif", "icc_profile")}

    for grupo, tabla in (("General", base), ("Cámara", detalle), ("GPS", gps), ("Otros", otros)):
        for campo, valor in tabla.items():
            if campo not in OCULTOS:
                datos["todos"].append((grupo, campo, _texto(valor)))

    r = datos["resumen"]
    fecha = detalle.get("DateTimeOriginal") or base.get("DateTime")
    if fecha:
        r["fecha"] = _fecha_bonita(_texto(fecha))
    dispositivo = " ".join(_texto(base[c]).strip() for c in ("Make", "Model") if base.get(c))
    if dispositivo:
        r["dispositivo"] = dispositivo
    if base.get("Software"):
        r["software"] = _texto(base["Software"]).strip()
    if base.get("Orientation") in ORIENTACIONES:
        r["orientacion"] = ORIENTACIONES[base["Orientation"]]
    datos["gps"] = _coordenadas(gps)
    return datos


def _info_archivo(ruta):
    sha = hashlib.sha256()
    with open(ruta, "rb") as f:
        for trozo in iter(lambda: f.read(1 << 20), b""):
            sha.update(trozo)
    estado = ruta.stat()
    return {"nombre": ruta.name, "ruta": str(ruta.resolve()), "tamaño": estado.st_size,
            "modificado": datetime.fromtimestamp(estado.st_mtime).strftime("%d/%m/%Y %H:%M:%S"),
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


def _fecha_bonita(texto):
    """"2024:05:01 10:20:30" -> "01/05/2024 10:20:30" (si no se entiende, tal cual)."""
    try:
        return datetime.strptime(texto.strip(), "%Y:%m:%d %H:%M:%S").strftime("%d/%m/%Y %H:%M:%S")
    except ValueError:
        return texto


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
        f"Generado: {datetime.now():%d/%m/%Y %H:%M:%S}",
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
